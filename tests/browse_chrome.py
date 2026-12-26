"""真实 Chrome 集成测试。只用具名隔离实例和临时目录中的 file: 页面。"""
import json
import os
import shutil
import socket
import subprocess
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from textwrap import dedent


ROOT = Path(__file__).resolve().parents[1]
PAGE = """<!doctype html>
<meta charset="utf-8">
<title>本地保存测试</title>
<input id="text" autocomplete="off"><button>保存</button><output></output>
<script>
const saved = document.querySelector("output");
saved.textContent = localStorage.value || "";
saved.dataset.writes = localStorage.writes || "0";
document.querySelector("button").onclick = () => {
  localStorage.value = document.querySelector("input").value;
  localStorage.writes = Number(localStorage.writes || 0) + 1;
};
</script>
"""
CUSTOM = """from browser_harness.helpers import cdp as old_cdp, new_tab as open_tab

def open_form(url):
    return open_tab(url)

# >>> mstack browse >>>
raise AssertionError("不应执行旧安装段")
# <<< mstack browse <<<

def old_screenshot():
    return old_cdp("Page.captureScreenshot", format="png")["data"]
"""


class BrowseChrome(unittest.TestCase):
    def setUp(self):
        runs = ROOT / ".worktrees/runs"
        runs.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=runs, prefix="chrome-")
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        skill = shutil.copytree(
            ROOT / "skills/browse", self.work / "独立 技能/browse",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        self.entry = skill / "scripts/browse.py"
        self.home = self.work / "home"
        self.workspace = self.work / "workspace"
        page = self.work / "本地 表单.html"
        page.write_text(PAGE, encoding="utf-8")
        self.url = page.as_uri()
        self.env = {
            key: value for key, value in os.environ.items()
            if not key.startswith(("BH_", "BU_", "BROWSER_HARNESS_", "BROWSER_USE_", "MSTACK_BROWSE_"))
            and key not in ("PYTHONPATH", "PYTHONHOME", "PYTHONOPTIMIZE", "VIRTUAL_ENV",
                            "CHROME_USER_DATA_DIR", "CLAUDE_CODE_CHILD_SESSION")
        }
        self.env.update(BH_HOME=str(self.home), BH_AGENT_WORKSPACE=str(self.workspace),
                        BH_DEDICATED_PROFILE=str(self.work / "unused"), PYTHONUTF8="1", PYTHONNOUSERSITE="1")

    def cli(self, *args, code="", owner="alice", visual="0", expected=0):
        result = subprocess.run(
            ["uv", "run", "--locked", "--script", self.entry, *args], cwd=self.work,
            env={**self.env, "BH_OWNER": owner, "BH_VISUAL": visual}, input=dedent(code),
            encoding="utf-8", capture_output=True, timeout=120,
        )
        self.assertEqual(result.returncode, expected, f"{owner} {args}\n{code}\n{result.stdout}\n{result.stderr}")
        return result

    def status(self):
        return json.loads(self.cli("--status").stdout)["isolated"]

    @contextmanager
    def isolated(self, name, *owners):
        def execute(code, **options):
            return self.cli("--isolated", name, code=code, **options)

        # Chrome 为动态调试端口写入这个文件。关闭后检查实际目录和端口，避免只删状态就通过。
        before = set(self.home.rglob("DevToolsActivePort"))
        try:
            yield execute
            markers = set(self.home.rglob("DevToolsActivePort")) - before
            self.assertEqual(len(markers), 1, f"{name} 应只启动一个隔离 Chrome，实际找到 {markers}")
            marker, = markers
            port = int(marker.read_text(encoding="utf-8").splitlines()[0])
        finally:
            try:
                if name in self.status():
                    for owner in owners:
                        execute("release_tabs()", owner=owner)
            finally:
                self.cli("--isolated", name, "--close")
        self.assertFalse(marker.parent.exists(), marker.parent)
        with socket.socket() as probe:
            probe.settimeout(2)
            self.assertNotEqual(probe.connect_ex(("127.0.0.1", port)), 0, f"{name} 仍在监听 {port}")

    def test_R001_R004_R005_copy_save_reload_screenshots(self):
        self.assertEqual(self.status(), [])
        self.assertFalse(self.workspace.exists())
        self.workspace.mkdir()
        custom = self.workspace / "agent_helpers.py"
        custom.write_bytes(CUSTOM.encode())
        with self.isolated("form", "alice") as run:
            save = self.work / "填写 中文.py"
            save.write_text(dedent(f"""
                from pathlib import Path
                from browser_harness import helpers
                assert Path(helpers.__file__).samefile({str(self.entry.parent / "browser_harness/helpers.py")!r})
                open_form({self.url!r})
                assert wait_for_element("button", visible=True)
                fill_input("#text", "新加坡测试")
                button = js("document.querySelector('button').getBoundingClientRect().toJSON()")
                click_at_xy(button["x"] + button["width"] / 2, button["y"] + button["height"] / 2)
                raise RuntimeError("保存后中断")
            """), encoding="utf-8")
            result = self.cli("--isolated", "form", "--file", save, expected=1)
            self.assertIn("保存后中断", result.stderr)
            self.assertEqual(self.status(), ["form"])
            run('cdp("Page.reload")')
            # 页面只在加载时回显。重放点击或根本没刷新都不会得到这个结果。
            run("""
                assert wait_for_element("output[data-writes='1']"), js("document.querySelector('output').dataset.writes")
                assert js("document.querySelector('output').textContent") == "新加坡测试"
                click_at_xy(*js("[innerWidth / 2, innerHeight / 2]"))
                assert not js("!!document.querySelector('[popover]:popover-open')")
                capture_screenshot("基准.png")
            """)
            run("""
                import base64
                from io import BytesIO
                from PIL import Image

                def pixels(path):
                    with Image.open(path) as image:
                        return image.size, image.convert("RGB").tobytes()

                def show_overlay():
                    say("核对保存结果")
                    click_at_xy(*js("[innerWidth / 2, innerHeight / 2]"))
                    assert wait_for_element("[popover]:popover-open", visible=True), "光边未显示"

                def direct():
                    return cdp("Page.captureScreenshot", format="png")["data"]

                baseline = pixels("基准.png")
                assert len(set(baseline[1])) > 1, "基准截图为空白"
                for name, capture in (("直接 CDP", direct), ("旧导入", old_screenshot)):
                    show_overlay()
                    assert pixels(BytesIO(base64.b64decode(capture()))) == baseline, name
                show_overlay()
                assert pixels(capture_screenshot("普通.png")) == baseline, "普通截图"
            """, visual="1")
        self.assertEqual(custom.read_bytes(), CUSTOM.encode())
        self.assertEqual(self.status(), [])

    def test_R002_R003_owners_release_and_close_by_name(self):
        with self.isolated("other", "alice") as other:
            other(f"""
                new_tab({self.url!r} + "#other")
                assert wait_for_element("button")
                js("localStorage.value = '独立实例'")
            """)
            with self.isolated("shared", "alice", "bob") as shared:
                shared(f"""
                    new_tab({self.url!r} + "#temporary")
                    assert wait_for_element("button")
                    assert not js("localStorage.value")
                    for mark in ("deliverable", "handoff"):
                        tab = new_tab({self.url!r} + "#" + mark)
                        assert wait_for_element("button")
                        mark_tab(tab, mark)
                """)
                self.assertCountEqual(self.status(), ["shared", "other"])
                shared(f"""
                    import unittest
                    mine = new_tab({self.url!r} + "#bob")
                    taken = [t for t in list_tabs() if t["owner"] == "taken"]
                    assert len(taken) == 3
                    for tab in taken:
                        assert not tab["title"] and not tab["url"]
                        for action in (switch_tab, close_tab):
                            with unittest.TestCase().assertRaisesRegex(RuntimeError, "tab-taken"):
                                action(tab)
                    assert current_tab()["targetId"] == mine
                """, owner="bob")
                shared("""
                    assert js("location.hash") == "#handoff"
                    release_tabs()
                """)
                self.cli("--isolated", "shared", "--close", expected=1)
                shared("""
                    assert js("location.hash") == "#bob"
                    tabs = list_tabs()
                    assert not any(t["owner"] == "taken" for t in tabs)
                    pages = {t["url"].split("#")[-1]: t for t in tabs}
                    assert "temporary" not in pages
                    assert pages["deliverable"]["owner"] is None
                    assert pages["handoff"]["owner"] is None
                    switch_tab(pages["handoff"])
                    release_tabs()
                """, owner="bob")
                shared("""
                    tabs = list_tabs()
                    assert not any(t["owner"] == "taken" for t in tabs)
                    pages = {t["url"].split("#")[-1]: t for t in tabs}
                    assert pages["deliverable"]["owner"] is None
                    assert pages["handoff"]["owner"] is None
                    assert "bob" not in pages
                """)
            self.assertEqual(self.status(), ["other"])
            other("""
                assert js("location.hash") == "#other"
                assert js("localStorage.value") == "独立实例"
                last = current_tab()["targetId"]
                assert [t["targetId"] for t in list_tabs(include_chrome=False)] == [last]
                release_tabs()
                assert next(t for t in list_tabs() if t["targetId"] == last)["owner"] is None
            """)
        self.assertEqual(self.status(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
