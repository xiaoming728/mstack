"""Offline contract checks for the standalone browse skill."""

import re
import ast
import shutil
from unittest.mock import patch
import os
import subprocess
import socket
import tempfile
import sys
import json
from types import SimpleNamespace
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/browse"
ENTRY = SKILL / "scripts/browse.py"


sys.path.insert(0, str(ENTRY.parent))
from browser_harness import chrome


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        runs = SKILL.parents[1] / ".worktrees/runs"
        runs.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=runs)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("BH_", "BU_", "MSTACK_BROWSE_", "BROWSER_HARNESS_"))
        }
        self.env.update(
            BH_HOME=str(self.root / "home"),
            BH_OWNER="test",
            PYTHONUTF8="1",
            PYTHONNOUSERSITE="1",
            PYTHONDONTWRITEBYTECODE="1",
        )

    def cli(self, *args, entry=ENTRY, expected=0, code=""):
        result = subprocess.run(
            [sys.executable, "-B", entry, *args],
            env=self.env,
            cwd=self.root,
            encoding="utf-8",
            capture_output=True,
            input=code,
            timeout=10,
        )
        self.assertEqual(result.returncode, expected, result.stderr)
        return result

    def test_R001_locked_install(self):
        """R-001 The shipped lock must run the entry from a standalone copy."""
        copy = shutil.copytree(SKILL, self.root / "单独安装", ignore=shutil.ignore_patterns("__pycache__"))
        entry = copy / "scripts/browse.py"
        lock = entry.with_suffix(".py.lock")
        original = lock.read_bytes()
        result = subprocess.run(
            ["uv", "run", "--locked", "--script", entry, "--status"],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            encoding="utf-8",
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(json.loads(result.stdout)["source_root"]), entry.parent / "browser_harness")
        self.assertEqual(original, lock.read_bytes())
        self.assertFalse((self.root / "home").exists())

    def test_R001_portable_status_and_no_fallback(self):
        """R-001 Only load the local package, even if a global package exists."""
        skill = shutil.copytree(SKILL, self.root / "技能 副本", ignore=shutil.ignore_patterns("__pycache__"))
        entry = skill / "scripts/browse.py"
        shadow = self.root / "browser_harness"
        shadow.mkdir()
        (shadow / "__init__.py").write_text("raise RuntimeError('external runtime ran')", encoding="ascii")
        self.env["PYTHONPATH"] = str(self.root)
        info = json.loads(self.cli("--status", entry=entry).stdout)
        self.assertEqual(Path(info["source_root"]), entry.parent / "browser_harness")
        self.assertEqual(info["instances"], {})
        self.assertFalse((self.root / "home").exists())
        for name in ("daemon.py", "helpers.py", "memory.py", "visual.py"):
            module = entry.parent / "browser_harness" / name
            hidden = module.with_suffix(".absent")
            module.rename(hidden)
            result = self.cli("--status", entry=entry, expected=1)
            self.assertIn("安装不完整", result.stderr)
            self.assertIn(name, result.stderr)
            hidden.rename(module)
        (entry.parent / "browser_harness/__init__.py").unlink()
        result = self.cli("--status", entry=entry, expected=1)
        self.assertIn("安装不完整", result.stderr)
        self.assertNotIn("external runtime ran", result.stderr)

    def test_R002_invalid_targets_stop_before_launch(self):
        """R-002 Fail before launch instead of falling back to another profile."""
        for args in [
            ("--isolated", "../x"),
            ("--close",),
            ("--main", "--isolated", "one"),
            ("--headed", "--bad"),
            ("--isolated", "one", "--close", "--file", "ops.py"),
            (),
        ]:
            with self.subTest(args=args):
                self.cli(*args, expected=2)
        self.env["BH_TARGET"] = "main"
        self.cli("--isolated", "one", expected=2, code="print(1)")
        self.assertFalse((self.root / "home").exists())

    def test_R002_timeout_reaps_only_the_process_we_started(self):
        with (
            patch.object(chrome, "spawn") as launch,
            patch.object(chrome, "chrome_executable", return_value=Path("test-chrome")),
            patch.object(chrome.time, "monotonic", side_effect=[0, 21]),
        ):
            launch.return_value.poll.return_value = None
            with self.assertRaisesRegex(RuntimeError, "Chrome"):
                chrome.launch("dedicated", self.root)
            launch.return_value.terminate.assert_called_once()
            launch.return_value.wait.assert_called_once()

    def test_R002_startup_lock_timeout(self):
        with patch.object(chrome.ipc, "_RUNTIME", self.root), patch.object(chrome.ipc, "_TMP", self.root):
            with chrome.startup_lock("dedicated"):
                with self.assertRaisesRegex(RuntimeError, "daemon-starting"):
                    with chrome.startup_lock("dedicated", timeout=0):
                        self.fail("two cold starts entered the same lock")

    def test_R003_child_cannot_inherit_parent(self):
        """R-003 Never convert an inherited parent identity to an explicit owner."""
        del self.env["BH_OWNER"]
        self.env.update(CLAUDE_CODE_SESSION_ID="parent", CLAUDE_CODE_CHILD_SESSION="1")
        result = self.cli("--isolated", "parent", expected=1, code="release_tabs()")
        self.assertIn("owner-shared", result.stderr)
        self.assertFalse((self.root / "home").exists())

    def test_R002_foreign_process_not_reused(self):
        current = chrome.identity("main", chrome.profile_for("main"))
        for field in ("runtime", "version", "source_root", "profile", "protocol", "name"):
            with (
                self.subTest(field=field),
                patch.object(
                    chrome,
                    "request",
                    return_value={
                        **current,
                        "pong": True,
                        field: "wrong",
                    },
                ),
            ):
                with self.assertRaises(RuntimeError):
                    chrome.probe("main")

    def test_R002_physical_profile_cannot_have_two_controllers(self):
        with chrome.browser_lock("dedicated", self.root):
            with patch.object(chrome.ipc, "_RUNTIME", self.root / "another"):
                with self.assertRaisesRegex(RuntimeError, "daemon-starting"):
                    with chrome.browser_lock("dedicated", self.root):
                        self.fail("two controllers held the same Chrome profile")

    def test_R002_never_delete_a_live_process_profile(self):
        args = SimpleNamespace(close=True)
        with patch.multiple(chrome.ipc, _RUNTIME=self.root, _TMP=self.root):
            profile = chrome.profile_for("iso-test")
            profile.mkdir(parents=True)
            (profile / ".mstack-profile").write_text(str(os.getpid()), encoding="ascii")
            with patch.object(chrome.time, "monotonic", side_effect=[0, 0, 11]):
                with self.assertRaisesRegex(RuntimeError, "进程尚未退出"):
                    chrome.manage("iso-test", "test", args)
            self.assertTrue(profile.is_dir())

    def test_R002_no_takeover_while_waiting_for_login(self):
        info = {"login_busy": True, "active": 0, "busy": 0}
        with patch.object(chrome, "probe", return_value=info), patch.object(chrome, "request") as send:
            with self.assertRaisesRegex(RuntimeError, "其他任务登录"):
                chrome.ensure("dedicated", "other")
            send.assert_not_called()

    @unittest.skipUnless(chrome.ipc.IS_WINDOWS, "Windows TCP IPC")
    def test_R002_windows_stale_ipc_and_debugging_port(self):
        with socket.socket() as sock, patch.object(chrome.ipc, "_RUNTIME", self.root):
            sock.bind(("127.0.0.1", 0))
            record = {"port": sock.getsockname()[1], "token": "unused"}
            chrome.ipc.port_path("dedicated").write_text(json.dumps(record), encoding="utf-8")
            self.assertFalse(chrome.status()["dedicated"])

    def test_R002_version_change_keeps_status_and_permits_only_idle_disconnect(self):
        old = {**chrome.identity("main", chrome.profile_for("main")), "version": "old", "pong": True,
               "busy": 0, "active": 0}
        with patch.multiple(chrome.ipc, _RUNTIME=self.root, _TMP=self.root):
            with patch.object(chrome, "request", side_effect=[old, FileNotFoundError()]):
                self.assertFalse(chrome.status()["instances"]["main"]["compatible"])
            for field in ("active", "busy", "login_busy"):
                with patch.object(chrome, "request", return_value={**old, field: 1}) as send:
                    with self.assertRaisesRegex(RuntimeError, "仍有任务"):
                        chrome.disconnect("main")
                    self.assertEqual(send.call_count, 1)
            with patch.object(chrome, "request", side_effect=[old, {"ok": True}, FileNotFoundError()]) as send:
                chrome.disconnect("main")
                self.assertEqual([call.args[2] for call in send.call_args_list], ["ping", "shutdown", "ping"])

    @unittest.skipUnless(chrome.ipc.IS_WINDOWS, "Windows extended-length filenames")
    def test_R002_cleanup_deep_chrome_cache(self):
        """Chrome creates icon resources past MAX_PATH under a deep BH_HOME."""
        profile = self.root / "home/mstack-browse/isolated/iso-deep"
        profile.mkdir(parents=True)
        marker = profile / ".mstack-profile"
        with subprocess.Popen([sys.executable, "-c", "pass"]) as process:
            process.wait(timeout=10)
            marker.write_text(str(process.pid), encoding="ascii")
        root = Path("\\\\?\\" + str(profile))
        deep = root / "Default" / "Web Applications" / ("a" * 80) / ("b" * 80) / "Trusted Icons"
        self.assertGreater(len(str(deep)), 264)
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        deep.mkdir(parents=True)
        (deep / "icon.png").write_bytes(b"test")
        self.cli("--isolated", "deep", "--close")
        self.assertFalse(profile.exists())

    def test_R002_borrowed_directory_untouched(self):
        profile = self.root / "home/mstack-browse/isolated/iso-foreign"
        profile.mkdir(parents=True)
        self.cli("--isolated", "foreign", "--close", expected=1)
        self.assertTrue(profile.exists())

    def test_R005_no_upstream_code_at_runtime(self):
        lock = ENTRY.with_suffix(".py.lock").read_text(encoding="utf-8")
        self.assertNotRegex(lock, 'name = "browser[-_]harness"')
        files = list(ENTRY.parent.rglob("*.py"))
        self.assertIn(ENTRY, files)
        for file in files:
            source = file.read_text(encoding="utf-8")
            tree = ast.parse(source)
            launchers = {"Popen", "run", "system", "call", "check_output", "check_call", "spawn"}
            aliases = {item.asname for statement in ast.walk(tree)
                       if isinstance(statement, ast.ImportFrom) and statement.module in {"os", "subprocess"}
                       for item in statement.names if item.asname and item.name in launchers}
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    target = getattr(node.func, "attr", None) or getattr(node.func, "id", None)
                    if target in launchers | aliases:
                        for arg in ast.walk(node):
                            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                                self.assertNotRegex(arg.value, r"\bbrowser[-_]harness\b|\bbh-isolated\b",
                                                    f"{file}:{node.lineno}: launch only the bundled browse.py")
                if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                    continue
                self.assertNotRegex(node.value.replace(chr(92), "/"), r"(?:^|/)assets/helpers/install\.py",
                                    "Load built-in helpers directly, never reinstall the old injection")
                if file.name == "paths.py" and node.value == "browser-harness":
                    continue  # The existing data directory is part of the contract.
                self.assertNotRegex(
                    node.value,
                    r"^(?:.*[/\\])?(?:browser-harness(?:\.exe|\.cmd)?|browser_harness\.daemon|bh-isolated|bh-entry\.py)(?:\s|$)",
                    f"{file}:{node.lineno}: start the bundled browse.py directly",
                )
            self.assertNotRegex(source, r"posthog|api\.browser-use\.com|pypi\.org/pypi|fetch_use")

    def test_R002_closed_isolated_endpoint(self):
        """R-002 A closed port with a stale DevToolsActivePort allows cleanup."""
        with socket.socket() as sock:
            profile = self.root
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            (profile / "DevToolsActivePort").write_text(f"{port}\n/devtools/browser/closed", encoding="ascii")
            self.assertIsNone(chrome.endpoint("iso-test", profile))

    def test_R005_no_external_launcher(self):
        """R-005 The skill cannot depend on machine-local executables."""
        companions = [SKILL.parent / name / "SKILL.md" for name in ("demo", "show", "verify", "debug", "map")]
        docs = [SKILL / "SKILL.md", SKILL / "references/api.md", *companions, *SKILL.parents[1].glob("README*.md")]
        forbidden = re.compile(
            r"(?:^\s*|`|\$\s+)(?:bh-isolated\b|browser-harness(?!\s+\d+\.)\b)"
            r"|\buvx\s+browser-harness\b|\b(?:python[0-9.]*|py)\s+-m\s+browser_harness\b"
            r"|(?:\brequires?|\binstall|需要先[装裝]|需要安[装裝])\s*\[browser-harness\]\("
            r"|(?:pip(?:3)?|uv (?:tool|pip))\s+install\s+browser-harness\b|assets/helpers/install\.py",
            re.MULTILINE | re.IGNORECASE,
        )
        for doc in docs:
            with self.subTest(document=doc.name):
                content = doc.read_text(encoding="utf-8")
                if doc in companions:
                    self.assertIn("`browse`", content, f"{doc}: delegate browser work to browse")
                    self.assertIn("--isolated", content, f"{doc}: use an isolated Chrome for local pages")
                self.assertIsNone(forbidden.search(content), f"{doc}: use the bundled scripts/browse.py entry")
        self.assertIn("uv run --locked --script", docs[0].read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
