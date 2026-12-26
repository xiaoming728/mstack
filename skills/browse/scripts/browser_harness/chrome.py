"""Chrome selection and process lifecycle for the bundled browser runtime."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from urllib.parse import urlsplit

from . import ROOT, VERSION, _ipc as ipc, paths
from .cdp_urls import cdp_path


def dedicated_profile_dir() -> Path:
    custom = os.environ.get("BH_DEDICATED_PROFILE")
    if custom:
        return Path(custom).expanduser().resolve()
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / "bh-dedicated-profile"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/bh-dedicated-profile"
    return Path.home() / ".local/share/bh-dedicated-profile"


def chrome_executable() -> Path:
    if sys.platform == "win32":
        for base in (
            os.environ.get("PROGRAMFILES"),
            os.environ.get("PROGRAMFILES(X86)"),
            os.environ.get("LOCALAPPDATA"),
        ):
            if not base:
                continue
            cand = Path(base) / "Google/Chrome/Application/chrome.exe"
            if cand.exists():
                return cand
        raise RuntimeError("Chrome executable not found")
    if sys.platform == "darwin":
        cand = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        if cand.exists():
            return cand
        raise RuntimeError("Google Chrome.app not found")
    for name in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return Path(found)
    raise RuntimeError("Chrome/Chromium executable not found")


def owner():
    if explicit := os.environ.get("BH_OWNER", "").strip():
        return explicit
    if os.environ.get("CLAUDE_CODE_CHILD_SESSION") == "1":
        raise RuntimeError("owner-shared: 子任务需要独立的 BH_OWNER")
    candidates = (
        ("ag", "ANTIGRAVITY_CONVERSATION_ID"),
        ("cc", "CLAUDE_CODE_SESSION_ID"),
        ("cx", "CODEX_THREAD_ID"),
        ("t3", "T3CODE_THREAD_ID"),
    )
    for prefix, var in candidates:
        val = (os.environ.get(var) or "").strip()
        if val:
            digest = hashlib.sha1(val.encode("utf-8")).hexdigest()[:10]
            return f"{prefix}-{digest}"
    raise RuntimeError("请设置 BH_OWNER，为这个任务指定唯一名称")


def profile_for(name):
    if name == "dedicated":
        return dedicated_profile_dir()
    if name == "main":
        if sys.platform == "win32":
            return Path(os.environ["LOCALAPPDATA"]) / "Google/Chrome/User Data"
        if sys.platform == "darwin":
            return Path.home() / "Library/Application Support/Google/Chrome"
        return Path.home() / ".config/google-chrome"
    if not re.fullmatch("iso-[a-z0-9][a-z0-9-]{0,39}", name):
        raise ValueError("invalid isolated name")
    base = ipc._RUNTIME / "isolated"
    profile = base / name
    if base.resolve() != base or profile.resolve() != profile:
        raise RuntimeError("隔离目录不可指向其他目录")
    return profile


def identity(name, profile):
    return {
        "runtime": "mstack-browse",
        "version": VERSION,
        "source_root": str(ROOT),
        "protocol": ipc.PROTOCOL,
        "profile": str(profile),
        "name": name,
        "port": dedicated_port() if name == "dedicated" else 0,
    }


def dedicated_port():
    port = int(os.environ.get("BH_DEDICATED_PORT", "9333"))
    if not 1 <= port <= 65535:
        raise ValueError("BH_DEDICATED_PORT must be in 1..65535")
    return port


def request(name, owner, meta, timeout=3):
    sock, token = ipc.connect(name, timeout)
    with sock:
        response = ipc.request(sock, token, {"meta": meta, "owner": owner})
    if "error" in response:
        raise RuntimeError(response["error"])
    if not response:
        raise RuntimeError("browse 后台连接已断开")
    return response


def probe(name, key="", *, inspect_only=False):
    try:
        info = request(name, key, "ping", timeout=4)
    except (FileNotFoundError, ConnectionRefusedError):
        return None
    expected = identity(name, profile_for(name))
    if not isinstance(info, dict) or not info.get("pong") or info.get("runtime") != expected["runtime"]:
        raise RuntimeError(f"{name} 不属于本技能，拒绝接管")
    compatible = expected.items() <= info.items()
    if not inspect_only and not compatible:
        raise RuntimeError(f"{name} 的后台进程来源、版本或目标不同。请先释放原任务标签，确认空闲后用 --disconnect 断开旧连接")
    return {**info, "compatible": compatible}


def status():
    instances = {}
    names = ["main", "dedicated"]
    names.extend(folder.name for folder in (ipc._RUNTIME / "isolated").glob("iso-*") if folder.is_dir())
    for name in names:
        if info := probe(name, inspect_only=True):
            instances[name] = info
    occupied = False
    if "dedicated" not in instances and dedicated_profile_dir().is_dir():
        with socket.socket() as sock:
            sock.settimeout(0.25)
            occupied = sock.connect_ex(("127.0.0.1", dedicated_port())) == 0
    return {
        "unmanaged_dedicated_port": dedicated_port() if occupied else None,
        "runtime": "mstack-browse",
        "version": VERSION,
        "source_root": str(ROOT),
        "instances": instances,
        "dedicated": "dedicated" in instances,
        "main": "main" in instances,
        "isolated": sorted(n[4:] for n in instances if n.startswith("iso-")),
    }


@contextmanager
def startup_lock(name, timeout=30):
    """One cold start per browser, including the wait for an Allow decision."""
    paths.ensure_private_dir(ipc._RUNTIME)
    paths.ensure_private_dir(ipc._TMP)
    path = ipc.pid_path(name).with_suffix(".lock")
    with file_lock(path, timeout):
        yield


@contextmanager
def file_lock(path, timeout):
    deadline = time.monotonic() + timeout
    with path.open("a+b") as file:
        if not file.tell():
            file.write(b"1")
            file.flush()
        file.seek(0)
        while True:
            try:
                if ipc.IS_WINDOWS:
                    import msvcrt

                    msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
                if not ipc.IS_WINDOWS:
                    import fcntl

                    fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if time.monotonic() >= deadline:
                    raise RuntimeError("daemon-starting: 同名实例仍在启动") from exc
                time.sleep(0.1)
        yield


def browser_lock(name, profile):
    """Serialize controllers by physical profile, even across BH_RUNTIME_DIRs."""
    if name == "main":
        folder = paths.ensure_private_dir(Path.home() / ".config/mstack-browse")
        return file_lock(folder / "main.lock", 0)
    return file_lock(Path(profile) / ".mstack-controller.lock", 0)


def process_alive(pid):
    """Observe the recorded PID only. A stale PID is never used to send a signal."""
    if pid <= 0:
        raise RuntimeError("隔离实例没有有效进程记录，保留目录")
    if ipc.IS_WINDOWS:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE only
        if not handle:
            if ctypes.get_last_error() == 87:  # ERROR_INVALID_PARAMETER, no such PID
                return False
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            return kernel.WaitForSingleObject(wintypes.HANDLE(handle), 0) != 0
        finally:
            kernel.CloseHandle(wintypes.HANDLE(handle))
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def endpoint(name, profile):
    if name == "main" or name.startswith("iso-"):
        try:
            fields = (profile / "DevToolsActivePort").read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return None
        if len(fields) < 2 or not re.fullmatch(r"/devtools/browser/[a-zA-Z0-9-]+", fields[1]):
            return None
        port = int(fields[0])
        if not 0 < port <= 65535:
            raise ValueError("无效的 Chrome 本地调试端口")
        if name == "main":
            return f"ws://127.0.0.1:{port}{fields[1]}"
    if name == "dedicated":
        port = dedicated_port()
    url = cdp_path(f"http://127.0.0.1:{port}", "/json/version")
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        # Windows may take two seconds to report WSAECONNREFUSED after Chrome exits.
        with opener.open(url, timeout=4) as response:
            address = json.load(response)["webSocketDebuggerUrl"]
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, ConnectionRefusedError):
            return None
        raise RuntimeError("无法确认本地 Chrome 调试端点") from exc
    target = urlsplit(address)
    if target.scheme != "ws" or target.hostname != "127.0.0.1" or target.port != port:
        raise RuntimeError("调试端点与本地 Chrome 不匹配")
    if name.startswith("iso-") and target.path != fields[1]:
        raise RuntimeError("隔离实例的调试端口已被其他进程占用")
    return address


def spawn(argv, env=None, stderr=subprocess.DEVNULL):
    kwargs = {"start_new_session": True}
    if ipc.IS_WINDOWS:
        kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
    return subprocess.Popen(
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=stderr,
        env=env,
        cwd=Path.home(),
        **kwargs,
    )


def launch(name, profile, headed_url=None):
    if name == "main":
        raise RuntimeError("permission-blocked: 请在本人 Chrome 开启远程调试，并在提示时点 Allow")
    if name.startswith("iso-"):
        marker = profile / ".mstack-profile"
        if profile.exists():
            if not marker.is_file():
                raise RuntimeError("隔离目录并非由 browse 创建")
            if process_alive(int(marker.read_text(encoding="ascii"))):
                raise RuntimeError("隔离 Chrome 仍在运行，调试端点不可用")
        paths.ensure_private_dir(profile)
    if name == "dedicated":
        paths.ensure_private_dir(profile)
    port = dedicated_port() if name == "dedicated" else 0
    argv = [
        str(chrome_executable()),
        f"--user-data-dir={profile}",
        "--enable-automation",
        f"--remote-debugging-port={port}",
        "--remote-debugging-address=127.0.0.1",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1440,900",
    ]
    if not headed_url:
        argv.append("--headless=new")
    if headed_url and ipc.IS_WINDOWS:
        # A covered Windows login window otherwise reports hidden even after
        # activation, and Chrome drops actual click events.
        argv.append("--disable-features=CalculateNativeWinOcclusion")
    if name.startswith("iso-"):
        argv += [
            "--no-proxy-server",
            "--disable-background-networking",
            "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1, EXCLUDE ::1",
        ]
    process = spawn([*argv, headed_url or "about:blank"])
    try:
        if name.startswith("iso-"):
            marker.write_text(str(process.pid), encoding="ascii")
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if address := endpoint(name, profile):
                return address
            if process.poll() is not None:
                break
            time.sleep(0.15)
        raise RuntimeError("Chrome 未启动，请检查配置目录是否已被占用或调试端口被禁用")
    except (OSError, ValueError, RuntimeError, KeyError):
        # Only the handle returned by this launch belongs to us. Never stop
        # another process found by port or by a stale PID file.
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)
        raise


def disconnect(name):
    """Explicit upgrade path: release an idle controller, never its Chrome."""
    with startup_lock(name):
        info = probe(name, inspect_only=True)
        if not info:
            return
        expected = identity(name, profile_for(name))
        if any(info.get(k) != expected[k] for k in ("protocol", "name", "profile", "port")):
            raise RuntimeError("目标或协议不符，请从原安装目录断开")
        if info.get("active") != 0 or info.get("busy") != 0 or info.get("login_busy"):
            raise RuntimeError("仍有任务或登录窗口，请先释放标签并结束登录")
        if not request(name, "", "shutdown").get("ok"):
            raise RuntimeError("后台进程未确认断开")
        deadline = time.monotonic() + 5
        while probe(name, inspect_only=True):
            if time.monotonic() >= deadline:
                raise RuntimeError("后台进程仍在退出，请稍后检查 --status")
            time.sleep(0.05)


def start_worker(name, key, profile, address):
    env = {**os.environ, "MSTACK_BROWSE_WS": address, "MSTACK_BROWSE_PROFILE": str(profile),
           "MSTACK_BROWSE_OWNER": key}
    log = ipc.log_path(name)
    with log.open("wb") as error:
        process = spawn([sys.executable, str(ROOT.parent / "browse.py"), "--worker"], env, error)
    if name == "main":
        print("等待本人 Chrome 授权。如出现提示，请点一次 Allow。", file=sys.stderr, flush=True)
    deadline = time.monotonic() + 25
    while name == "main" or time.monotonic() < deadline:
        if info := probe(name, key):
            return info
        if process.poll() is not None:
            message = log.read_text(encoding="utf-8", errors="replace").strip().splitlines()
            raise RuntimeError(message[-1] if message else "browse 后台进程意外退出")
        time.sleep(0.1)
    raise RuntimeError("browse 后台进程启动超时，请检查 --status")


def ensure(name, key, headed_url=None):
    mode = os.environ.get("BH_CDP_DENY", "").lower().strip()
    if mode not in ("", "off", "tokens"):
        raise ValueError("BH_CDP_DENY must be tokens or off")
    profile = profile_for(name)
    if name == "dedicated" and profile.resolve() == profile_for("main").resolve():
        raise RuntimeError("专用 Chrome 不能使用本人配置目录")
    info = probe(name, key)
    if not info:
        address = endpoint(name, profile) or launch(name, profile, headed_url)
        info = start_worker(name, key, profile, address)
    if info.get("login_busy"):
        raise RuntimeError("专用窗口正在等待其他任务登录，请等该任务返回后台")
    if mode == "tokens" and info["cdp_deny"] != "tokens":
        raise RuntimeError("当前连接未启用 BH_CDP_DENY=tokens，已停止操作")
    request(name, key, "connection_status")
    return info


@contextmanager
def session(name, key):
    with startup_lock(name):
        info = ensure(name, key)
        lease, token = ipc.connect(name)
        if not ipc.request(lease, token, {"meta": "lease", "owner": key}).get("ok"):
            lease.close()
            raise RuntimeError("无法保留浏览器连接")
    with lease:
        yield info


def manage(name, key, args):
    with startup_lock(name):
        profile = profile_for(name)
        if args.close and not profile.exists():
            return
        marker = profile / ".mstack-profile"
        if args.close and not marker.is_file():
            raise RuntimeError("无法确认隔离目录归属，已取消清理")
        if probe(name, key) or endpoint(name, profile):
            info = ensure(name, key)
            if info["active"] or info["busy"]:
                raise RuntimeError("其他任务仍在使用 Chrome，无法关闭或切换")
            if args.headless and info["headless"]:
                return
            request(name, key, "close_managed")
            deadline = time.monotonic() + 15
            while probe(name, key) or endpoint(name, profile):
                if time.monotonic() > deadline:
                    raise RuntimeError("Chrome 尚未退出，未清理目录")
                time.sleep(0.1)
        if args.close:
            pid = int(marker.read_text(encoding="ascii"))
            deadline = time.monotonic() + 10
            while process_alive(pid):
                if time.monotonic() >= deadline:
                    raise RuntimeError("Chrome 进程尚未退出，保留隔离目录")
                time.sleep(0.1)
            # Chrome's generated icon cache can exceed MAX_PATH even when
            # the verified profile root is short. Extend only this local cleanup.
            if ipc.IS_WINDOWS and not str(profile).startswith("\\\\?\\"):
                path = str(profile)
                absolute = "UNC\\" + path[2:] if path.startswith("\\\\") else path
                profile = Path("\\\\?\\" + absolute)
                marker = profile / marker.name
            deadline = time.monotonic() + 5
            while True:
                try:
                    for item in profile.iterdir():
                        if item == marker:
                            continue
                        if item.is_symlink() or item.is_file():
                            item.unlink()
                            continue
                        shutil.rmtree(item)
                    marker.unlink()
                    try:
                        profile.rmdir()
                    except OSError:
                        marker.write_text(str(pid), encoding="ascii")
                        raise
                    break
                except PermissionError:
                    if time.monotonic() > deadline:
                        raise
                    time.sleep(0.1)
            ipc.state_path(name).unlink(missing_ok=True)
            return
        ensure(name, key, args.headed)
