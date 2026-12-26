"""Daemon IPC plumbing. AF_UNIX socket on POSIX, TCP loopback on Windows."""

import asyncio
import json
import os
import re
import secrets
import socket
import sys

from . import paths

IS_WINDOWS = sys.platform == "win32"

_TMP = paths.tmp_dir()
_RUNTIME = paths.runtime_dir()
_NAME_RE = re.compile(r"\A[A-Za-z0-9_-]{1,64}\Z")
# One request is one JSON line. 32 MiB fits a 10 MB file sent as base64 inside
# a js() expression (10 MB * 4/3 = 13.3 MiB, plus JSON framing) with 2x headroom.
# asyncio's default line limit is 64 KiB.
MAX_REQUEST_BYTES = 32 << 20
# Only a matching source, version and protocol may reuse an endpoint.
PROTOCOL = 3


def owner():
    return os.environ["MSTACK_BROWSE_OWNER"]


# Set by serve() on Windows. Daemon's handle() requires every request to carry
# this token (TCP loopback has no chmod-equivalent so any local process could
# otherwise issue CDP commands). Stays None on POSIX where AF_UNIX + chmod 600
# is the boundary.
_server_token = None


def _check(name):  # path-traversal guard for BU_NAME
    if not _NAME_RE.match(name or ""):
        raise ValueError(f"invalid BU_NAME {name!r}: must match [A-Za-z0-9_-]{{1,64}}")
    return name


def _stem(name):
    return f"bu-{_check(name)}"


def log_path(name):
    return _TMP / f"{_stem(name)}.log"


def pid_path(name):
    return _RUNTIME / f"{_stem(name)}.pid"


def port_path(name):
    return _RUNTIME / f"{_stem(name)}.port"  # Windows-only: holds {"port","token"} JSON


def _sock_path(name):
    return _RUNTIME / f"{_stem(name)}.sock"


def state_path(name):
    return _RUNTIME / f"{_stem(name)}.owners.json"


def deny_path(name):
    return _RUNTIME / f"{_stem(name)}.deny"  # sticky BH_CDP_DENY mode of this daemon name


def _read_port_file(name):
    """(port, token) from the Windows port file, or (None, None) on any failure."""
    try:
        d = json.loads(port_path(name).read_text(encoding="utf-8"))
        return int(d["port"]), d["token"]
    except (FileNotFoundError, ValueError, KeyError, TypeError, OSError):
        return None, None


def sock_addr(name):  # display-only, used in log lines
    if not IS_WINDOWS:
        return str(_sock_path(name))
    port, _ = _read_port_file(name)
    return f"127.0.0.1:{port}" if port else f"tcp:{_stem(name)}"


def connect(name, timeout=1.0):
    """Blocking client. Returns (sock, token); token is None on POSIX, hex string on Windows.
    Callers sending JSON requests MUST include the token as req["token"] on Windows."""
    if not IS_WINDOWS:
        # uv-Python on Windows lacks socket.AF_UNIX, so this branch must be gated.
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(timeout)
        try:
            s.connect(str(_sock_path(name)))
        except OSError:
            s.close()
            raise
        return s, None
    port, token = _read_port_file(name)
    if port is None:
        raise FileNotFoundError(str(port_path(name)))
    s = socket.create_connection(("127.0.0.1", port), timeout=timeout)
    s.settimeout(timeout)
    return s, token


def request(c, token, req):
    """One-shot send + recv + parse on an open socket. Injects token on Windows.
    Returns the parsed JSON response. Caller closes the socket."""
    if token:
        req = {**req, "token": token}
    c.sendall((json.dumps(req) + "\n").encode())
    data = b""
    while not data.endswith(b"\n"):
        chunk = c.recv(1 << 16)
        if not chunk:
            break
        data += chunk
    return json.loads(data or b"{}")


class RequestTooLarge(ValueError):
    pass


async def read_request(reader):
    """One request line. An oversized request is drained to its newline before
    RequestTooLarge is raised, so the client finishes sending and can read the
    error reply instead of hitting a broken pipe."""
    try:
        return await reader.readuntil(b"\n")
    except asyncio.IncompleteReadError as e:
        return e.partial
    except asyncio.LimitOverrunError:
        size = 0
        while chunk := await reader.read(1 << 20):
            size += len(chunk)
            if b"\n" in chunk:
                break
        raise RequestTooLarge(
            f"IPC request is {size / (1 << 20):.1f} MiB, over the {MAX_REQUEST_BYTES >> 20} MiB limit"
        )


async def serve(name, handler):
    """Run the server until cancelled. handler(reader, writer) sees the same interface either way."""
    global _server_token
    if not IS_WINDOWS:
        path = str(_sock_path(name))
        if os.path.exists(path):
            os.unlink(path)
        # umask 0o077 makes bind() create the socket as 0600 — no TOCTOU window before chmod.
        old_umask = os.umask(0o077)
        try:
            server = await asyncio.start_unix_server(handler, path=path, limit=MAX_REQUEST_BYTES)
        except OSError as e:
            if "too long" not in str(e):
                raise
            raise RuntimeError(
                f"socket path {path} is {len(path.encode())} bytes, over the AF_UNIX limit -- set BH_RUNTIME_DIR to a shorter directory"
            ) from None
        finally:
            os.umask(old_umask)
        _server_token = None
        async with server:
            await asyncio.Event().wait()
        return
    server = await asyncio.start_server(handler, "127.0.0.1", 0, limit=MAX_REQUEST_BYTES)
    port = server.sockets[0].getsockname()[1]
    _server_token = secrets.token_hex(32)
    pf = port_path(name)
    # Atomic write so a concurrent reader never sees a half-written file.
    tmp = pf.with_name(pf.name + ".tmp")
    tmp.write_text(json.dumps({"port": port, "token": _server_token}), encoding="utf-8")
    paths.replace(tmp, pf)
    try:
        async with server:
            await asyncio.Event().wait()
    finally:
        try:
            pf.unlink()
        except FileNotFoundError:
            pass


def expected_token():
    """The token the running daemon will accept, or None on POSIX."""
    return _server_token


def cleanup_endpoint(name):  # best-effort; silent if already gone
    p = _sock_path(name) if not IS_WINDOWS else port_path(name)
    try:
        p.unlink()
    except FileNotFoundError:
        pass
