"""内置浏览器脚本接口回归。仅替代浏览器进程和下载，不连接 Chrome。"""
import base64
import contextlib
import io
import importlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

BROWSE = Path(__file__).resolve().parents[1] / "skills/browse"
sys.path.insert(0, str(BROWSE / "scripts"))
sys.dont_write_bytecode = True


class BrowserPeer:
    """Respond on the far side of the real IPC client, recording calls in wire order."""

    def __init__(self):
        self.calls = []
        self.steps = []
        self.timeouts = []
        self.fail = {}
        self.dialog = None
        self.agent = "Chrome/159"
        self.tabs = []
        self.extension = None
        self.evaluations = []

    def settimeout(self, timeout):
        self.timeouts.append(timeout)

    def sendall(self, data):
        self.calls.append(json.loads(data))

    def close(self):
        pass

    def recv(self, size):
        call = self.calls[-1]
        method = call.get("meta") or call["method"]
        params = call.get("params", {})
        if error := self.fail.get(method):
            if isinstance(error, TimeoutError):
                raise error
            return json.dumps({"error": error}).encode() + b"\n"
        if "meta" in call:
            reply = {
                "pending_dialog": {"dialog": self.dialog},
                "new_tab": {"target_id": "a"},
                "current_tab": {"targetId": "a", "url": "https://shop.com", "title": "Shop"},
                "switch_tab": {"session_id": "sid"},
                "tabs": {"tabs": self.tabs},
                "mark_tab": {"mark": call.get("mark")},
                "close_tab": {"closed": "a"},
                "release_tabs": {"released": True},
            }[method]
            return json.dumps(reply).encode() + b"\n"
        return json.dumps({"result": self.cdp(method, params)}).encode() + b"\n"

    def cdp(self, method, params):
        if method == "Runtime.evaluate":
            expression = params["expression"]
            if self.evaluations:
                return self.evaluations.pop(0)
            if "__bhVisual." in expression:
                step = expression.rsplit("__bhVisual.", 1)[1]
                self.steps.append(step)
                value = [5, 6] if step.startswith("spot(") else step.startswith("shot(")
                return {"result": {"value": value}}
            if "chrome.runtime.getManifest()" in expression:
                return {"result": {"value": self.extension}}
            return {"result": {"value": "complete" if expression == "document.readyState" else True}}
        return {
            "Browser.getVersion": {"userAgent": self.agent},
            "Page.getFrameTree": {"frameTree": {"frame": {"id": "f"}}},
            "Page.createIsolatedWorld": {"executionContextId": 1},
            "Target.getTargets": {"targetInfos": [
                {"targetId": "worker", "type": "service_worker", "url": "chrome-extension://ext/background.js"}
            ] if self.extension else []},
            "Target.attachToTarget": {"sessionId": "worker-sid"},
            "Page.captureScreenshot": {"data": base64.b64encode(b"test-image").decode()},
            "DOM.getDocument": {"root": {"nodeId": 3}},
            "DOM.querySelector": {"nodeId": 4},
            "DOM.setFileInputFiles": {"ok": True},
        }.get(method, {})

    def methods(self):
        return [call.get("meta") or call["method"] for call in self.calls]

    def events(self, method):
        return [call["params"] for call in self.calls if call.get("method") == method]


class HelpersTest(unittest.TestCase):
    def setUp(self):
        runs = BROWSE.parents[1] / ".worktrees/runs"
        runs.mkdir(parents=True, exist_ok=True)
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=runs, prefix="helpers-")))
        self.workspace = self.root / "agent-workspace"
        self.workspace.mkdir()
        self.personal = self.workspace / "agent_helpers.py"
        self.enterContext(patch.dict(os.environ, {
            "BH_HOME": str(self.root),
            "BH_RUNTIME_DIR": str(self.root / "runtime"),
            "BH_TMP_DIR": str(self.root / "tmp"),
            "BH_AGENT_WORKSPACE": str(self.workspace),
            "BH_OWNER": "tester",
            "MSTACK_BROWSE_OWNER": "tester",
            "BU_NAME": "isolated-test",
            "BH_HEADLESS": "0",
        }))
        for key in ("BH_VISUAL", "BH_DOMAIN_SKILLS", "BH_IPC_TIMEOUT", "BH_DEBUG_CLICKS", "CLAUDE_CODE_CHILD_SESSION"):
            os.environ.pop(key, None)
        self.reset_modules()

    def reset_modules(self):
        for name in list(sys.modules):
            if name == "browser_harness" or name.startswith("browser_harness."):
                del sys.modules[name]

    def helpers(self):
        self.peer = BrowserPeer()
        ipc = importlib.import_module("browser_harness._ipc")
        self.enterContext(patch.object(ipc, "connect", return_value=(self.peer, "test-token")))
        module = importlib.import_module("browser_harness.helpers")
        self.assertEqual(Path(module.__file__).resolve(), BROWSE / "scripts/browser_harness/helpers.py")
        return module

    def test_r004_import_does_not_execute_personal_helpers(self):
        self.personal.write_text(
            'from pathlib import Path\nPath(__file__).with_name("executed").touch()\n',
            encoding="utf-8",
        )
        h = self.helpers()
        marker = self.workspace / "executed"
        self.assertFalse(marker.exists(), "导入内置模块不应执行个人脚本")
        h.script_globals()
        self.assertTrue(marker.exists())


    def test_r004_legacy_block_is_ignored_without_rewriting_user_code(self):
        source = (
            "from browser_harness.helpers import cdp, new_tab as open_tab\r\n"
            "def scroll(*args): return '我自己的'\r\n"
            "# >>> mstack browse >>>\r\n"
            "raise AssertionError('旧安装段不应执行')\r\n"
            "# <<< mstack browse <<<\r\n"
            "def mine(): return scroll(), open_tab\r\n"
        ).encode("utf-8-sig")
        self.personal.write_bytes(source)
        h = self.helpers()
        scope = h.script_globals()
        self.assertIs(scope["cdp"], h.cdp)
        self.assertEqual(scope["mine"](), ("我自己的", h.new_tab))
        self.assertIsNot(h.scroll, scope["scroll"])
        self.assertFalse(hasattr(h, "open_tab"))
        scope["new_tab"] = None
        self.assertIs(h.script_globals()["new_tab"], h.new_tab)
        self.assertEqual(self.personal.read_bytes(), source)


    def test_r004_unpaired_markers_report_path_and_line_before_running_any_user_code(self):
        h = self.helpers()
        begin = "# >>> mstack browse >>>\n"
        end = "# <<< mstack browse <<<\n"
        for block, line in [(begin, 2), (end, 2), (begin + begin + end, 3), (begin + end + end, 4)]:
            with self.subTest(block=block):
                data = ("raise AssertionError('不能运行残缺脚本')\n" + block).encode()
                self.personal.write_bytes(data)
                with self.assertRaisesRegex(ValueError, f"agent_helpers.py:{line}"):
                    h.script_globals()
                self.assertEqual(self.personal.read_bytes(), data)
        self.personal.write_text(f"note = '''\n{begin}用户笔记\n{end}'''", encoding="utf-8")
        self.assertIn("用户笔记", h.script_globals()["note"])


    def test_r004_click_moves_pointer_once_before_real_mouse_events(self):
        h = self.helpers()
        self.assertIsNone(h.click_at_xy(3, 4, button="right", clicks=2))
        self.assertEqual(self.peer.steps, ['act(3.0, 4.0, "#D97757", "click", null, null)'])
        self.assertEqual(self.peer.methods()[-3:], ["Runtime.evaluate", "Input.dispatchMouseEvent", "Input.dispatchMouseEvent"])
        self.assertEqual(self.peer.events("Input.dispatchMouseEvent"), [
            {"type": event, "x": 3, "y": 4, "button": "right", "clickCount": 2}
            for event in ("mousePressed", "mouseReleased")
        ])


    def test_r004_shot_hides_and_restores_overlay_for_alias_and_file_even_on_error(self):
        self.personal.write_text("from browser_harness.helpers import cdp as raw", encoding="utf-8")
        h = self.helpers()
        raw = h.script_globals()["raw"]
        destination = self.root / "image.png"
        h.capture_screenshot(destination, full=True)
        self.assertEqual(self.peer.steps, ["shot(true)", "shot(false)"])
        self.assertEqual(destination.read_bytes(), b"test-image")
        self.assertEqual(self.peer.events("Page.captureScreenshot"), [{"format": "png", "captureBeyondViewport": True}])
        self.peer.fail["Page.captureScreenshot"] = "截图失败"
        with self.assertRaisesRegex(RuntimeError, "截图失败"):
            raw("Page.captureScreenshot", session_id="s")
        self.assertEqual(self.peer.steps, ["shot(true)", "shot(false)"] * 2)
        self.assertEqual(self.peer.methods().count("Page.captureScreenshot"), 2)
        self.assertNotIn("Target.activateTarget", self.peer.methods())
        self.assertEqual([c["session_id"] for c in self.peer.calls if c.get("method") == "Runtime.evaluate"],
                         [None, None, "s", "s"])


    def test_r004_headless_activates_current_tab_on_raw_and_file_capture(self):
        os.environ["BH_HEADLESS"] = "1"
        h = self.helpers()
        h.cdp("Page.captureScreenshot")
        h.capture_screenshot(self.root / "shot.png")
        self.assertEqual(self.peer.methods(), ["current_tab", "Target.activateTarget", "Page.captureScreenshot"] * 2)
        self.assertEqual(self.peer.events("Target.activateTarget"), [{"targetId": "a"}] * 2)
        self.assertEqual(self.peer.timeouts, [5, 5, 60] * 2)


    def test_r004_fill_frames_once_sends_real_keys_and_settles_after_failure(self):
        h = self.helpers()
        steps = ['spot("#q")', 'act(5.0, 6.0, "#D97757", "fill", "#q", null)', "settle()"]
        h.fill_input("#q", "密码123", timeout=2)
        self.assertEqual(self.peer.steps, steps)
        typed = [event["text"] for event in self.peer.events("Input.dispatchKeyEvent") if event["type"] == "char"]
        self.assertEqual("".join(typed), "密码123")
        self.peer.fail["Input.dispatchKeyEvent"] = "填写失败"
        with self.assertRaisesRegex(RuntimeError, "填写失败"):
            h.fill_input("#q", "secret")
        self.assertEqual(self.peer.steps, steps * 2)
        self.peer.fail.clear()
        h.press_key("Enter")
        h.press_key("a")
        self.assertEqual(self.peer.steps, steps * 2 + [f'note({json.dumps("按下 Enter")}, "#D97757", false)'])


    def test_r004_upload_by_backend_or_selector_never_replays_a_rejected_write(self):
        h = self.helpers()
        self.assertEqual(h.upload_file(42, "a.png"), {"ok": True})
        self.assertEqual(self.peer.steps, [f'note({json.dumps("上传文件")}, "#D97757", false)'])
        self.peer.fail["DOM.setFileInputFiles"] = "downloads directory"
        with self.assertRaisesRegex(RuntimeError, "downloads directory"):
            h.upload_file("#file", ["a.png", "b.png"])
        self.assertEqual(self.peer.steps[1:], [
            'spot("#file")', 'act(5.0, 6.0, "#D97757", "upload", "#file", null)', "settle()"
        ])
        self.assertEqual(self.peer.events("DOM.setFileInputFiles"), [
            {"files": ["a.png"], "backendNodeId": 42}, {"files": ["a.png", "b.png"], "nodeId": 4},
        ])
        self.assertNotIn("Runtime.callFunctionOn", self.peer.methods())


    def test_r004_say_overrides_auto_labels_until_cleared_without_showing_input(self):
        h = self.helpers()
        scope = h.script_globals()
        self.assertTrue(callable(scope.get("say")), "应提供内置 say()")
        scope["say"]("查这笔单\n发货没有")
        h.click_at_xy(1, 1)
        h.press_key("Enter")
        h.say("长" * 31)
        h.say("")
        h.scroll(1, 2)
        h.type_text("secret")
        words = json.dumps("查这笔单 发货没有")
        self.assertEqual(self.peer.steps, [
            f'note({words}, "#D97757", true)',
            f'act(1.0, 1.0, "#D97757", "click", null, {words})',
            f'note({words}, "#D97757", true)',
            f'note({json.dumps("长" * 29 + "…")}, "#D97757", true)',
            'act(1.0, 2.0, "#D97757", "scroll", null, null)',
            f'note({json.dumps("输入文字")}, "#D97757", false)',
        ])
        self.assertEqual(self.peer.events("Input.insertText"), [{"text": "secret"}])


    def test_r004_page_load_shows_user_or_extension_color_and_preserves_defaults(self):
        config = self.workspace / "visual.json"
        for data, want in (("{坏的", "#D97757"), ('{"color": "red;}"}', "#D97757"),
                           ('{"color": "#2563EB"}', "#2563EB")):
            with self.subTest(data=data):
                config.write_text(data, encoding="utf-8")
                h = self.helpers()
                self.assertTrue(h.wait_for_load())
                self.assertEqual(self.peer.steps, [f'show("{want}")'])
                self.reset_modules()
        h = self.helpers()
        config.write_bytes(b'{"color":"#2563EB","comment":"keep me"}')
        original = config.read_bytes()
        self.peer.extension = "#118877"
        self.assertTrue(h.wait_for_load())
        self.assertEqual(self.peer.steps, ['show("#118877")'])
        self.assertEqual(config.read_bytes(), original)
        self.assertEqual(self.peer.events("Target.detachFromTarget"), [{"sessionId": "worker-sid"}])
        from browser_harness import visual
        ext = BROWSE / "assets/tab-groups"
        self.assertEqual(json.loads((ext / "manifest.json").read_text(encoding="utf-8"))["name"], visual.EXTENSION)
        self.assertIn(f'DEFAULT = "{visual.DEFAULT_COLOR}"', (ext / "popup.js").read_text(encoding="utf-8"))


    def test_r004_show_on_switch_finish_or_clear_only_owned_tabs_before_release(self):
        h = self.helpers()
        self.peer.tabs = [
            {"targetId": "a", "owner": "you"}, {"targetId": "b", "owner": "you"},
            {"targetId": "c", "owner": None}, {"targetId": "d", "owner": "taken"},
        ]
        self.assertEqual(h.switch_tab(self.peer.tabs[0]), "sid")
        self.assertEqual(h.mark_tab("a", "deliverable"), "deliverable")
        self.assertEqual(h.mark_tab("a", "handoff"), "handoff")
        h.release_tabs()
        self.assertEqual(self.peer.steps, ['show("#D97757")', "done()", "clear()", "clear()", "done()"])
        self.assertEqual([c["target_id"] for c in self.peer.calls if c.get("meta") == "switch_tab"], ["a", "b", "a"])
        self.assertEqual(self.peer.methods()[-1], "release_tabs")


    def test_r003_child_without_owner_cannot_take_or_change_parent_tabs(self):
        h = self.helpers()
        os.environ.pop("BH_OWNER")
        os.environ["CLAUDE_CODE_CHILD_SESSION"] = "1"
        for action in (h.close_tab, h.release_tabs, lambda: h.switch_tab("a"),
                       lambda: h.mark_tab("a", "handoff"), lambda: h.cdp("Target.closeTarget", targetId="a")):
            with self.assertRaisesRegex(RuntimeError, "owner-shared"):
                action()
        self.assertEqual(self.peer.calls, [])


    def test_r004_old_import_redirection_and_domain_notes_reach_navigation_once(self):
        self.personal.write_text("from browser_harness.helpers import new_tab as open_tab", encoding="utf-8")
        h = self.helpers()
        self.seed_shop()
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(h.script_globals()["open_tab"]("https://www.shop.com/x"), "a")
            h.goto_url("https://shop.com/y")
            h.switch_tab({"targetId": "a", "url": "https://shop.com/y"})
            h.new_tab("https://nothing.com")
        notes = err.getvalue()
        self.assertEqual(notes.count("短笔记"), 1)
        self.assertNotIn("长长", notes)
        self.assertIn("b.md", notes)
        self.assertIn("坏的.py", notes)
        self.assertIn('flow("shop/查单", …)  参数：order, *, deep=False  查订单状态。', notes)
        self.assertNotIn("第二行", notes)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(self.peer.events("Page.navigate"), [
            {"url": "https://www.shop.com/x"}, {"url": "https://shop.com/y"}, {"url": "https://nothing.com"},
        ])

    def seed_shop(self):
        folder = self.workspace / "domain-skills/shop"
        flows = folder / "flows"
        flows.mkdir(parents=True)
        (folder / "a.md").write_text("短笔记", encoding="utf-8")
        (folder / "b.md").write_text("长" * 3001, encoding="utf-8")
        (flows / "查单.py").write_text(
            '"""查订单状态。\n第二行"""\n'
            'def run(order, *, deep=False):\n'
            '    click_at_xy(1, 2)\n'
            '    if order == "坏":\n'
            '        raise RuntimeError("没等到")\n'
            '    return order + "已发货"\n', encoding="utf-8",
        )
        (flows / "坏的.py").write_text("def run(:", encoding="utf-8")
        return flows


    def test_r004_flow_runs_real_helpers_and_personal_functions_and_reports_exact_failure(self):
        self.personal.write_text("def reference(): return '123'", encoding="utf-8")
        flows = self.seed_shop()
        (flows / "核对.py").write_text(
            'def run():\n    new_tab("https://shop.com")\n    return reference()\n', encoding="utf-8",
        )
        scope = self.helpers().script_globals()
        self.assertTrue(callable(scope.get("flow")), "脚本应能直接调用 flow()")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(scope["flow"]("shop/核对"), "123")
            self.assertEqual(scope["flow"]("shop/查单", order="1号"), "1号已发货")
        self.assertNotIn("短笔记", err.getvalue())
        self.assertEqual(len(self.peer.events("Input.dispatchMouseEvent")), 2)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            with self.assertRaisesRegex(RuntimeError, "没等到"):
                scope["flow"]("shop/查单", order="坏")
        self.assertIn("中途失败", err.getvalue())
        self.assertIn("查单.py:6", err.getvalue())
        self.assertEqual(len(self.peer.events("Input.dispatchMouseEvent")), 4)
        for name, error in (("shop/查单", TypeError), ("shop/没有", FileNotFoundError),
                            ("../x", ValueError), ("shop/../../x", ValueError)):
            with self.subTest(name=name), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(error):
                    scope["flow"](name)


    def test_r004_only_explicit_sync_fetches_notes_and_no_python_installer_is_needed(self):
        with patch("urllib.request.urlopen", return_value=io.BytesIO(self.pack({"archive/a.md": "# 存档站"}))) as get:
            h = self.helpers()
            h.script_globals()
            h.goto_url("https://example.org")
            get.assert_not_called()
            self.assertEqual(list((BROWSE / "assets/helpers").glob("*.py")), [],
                             "旧助手需要移入内置包，删除安装器")
            from browser_harness import official
            self.assertEqual(official.sync(self.workspace), 1)
            get.assert_called_once_with(official.SOURCE, timeout=60)
            self.assertFalse(self.personal.exists())

    @staticmethod
    def pack(files):
        import zipfile
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            for name, contents in files.items():
                archive.writestr("repo-main/agent-workspace/domain-skills/" + name, contents)
        return data.getvalue()


    def test_r004_failed_index_replacement_keeps_previous_notes(self):
        self.helpers()
        from browser_harness import official
        target = self.workspace / official.FOLDER
        official.unpack(self.pack({"a/site.md": "# 原笔记"}), self.workspace)
        rename = os.replace

        def fail_once(source, destination):
            if destination == target and (source / "b/next.md").exists():
                raise PermissionError("替换被拒绝")
            return rename(source, destination)

        with patch.object(os, "replace", fail_once), self.assertRaises(PermissionError):
            official.unpack(self.pack({"b/next.md": "# 新笔记"}), self.workspace)
        self.assertTrue((target / "index.json").is_file())
        self.assertEqual((target / "a/site.md").read_text(encoding="utf-8"), "# 原笔记")


    def test_r004_skip_drawing_on_dialog_disabled_visual_or_headless_user_agent(self):
        for reason in ("dialog", "disabled", "headless"):
            with self.subTest(reason=reason), patch.dict(os.environ):
                h = self.helpers()
                if reason == "disabled":
                    os.environ["BH_VISUAL"] = "0"
                if reason == "dialog":
                    self.peer.dialog = {"type": "alert"}
                if reason == "headless":
                    self.peer.agent = "HeadlessChrome/159"
                h.click_at_xy(1, 2)
                self.assertNotIn("Page.getFrameTree", self.peer.methods())
                self.assertEqual(len(self.peer.events("Input.dispatchMouseEvent")), 2)
                self.reset_modules()

    def test_r004_drawing_errors_never_cancel_actions_only_timeout_disables_next_draw(self):
        for error, draws in [("换页中", 2), (TimeoutError("卡住"), 1)]:
            with self.subTest(error=error):
                h = self.helpers()
                self.peer.fail["Page.getFrameTree"] = error
                h.click_at_xy(1, 1)
                h.click_at_xy(1, 1)
                self.assertEqual(self.peer.methods().count("Page.getFrameTree"), draws)
                self.assertEqual(len(self.peer.events("Input.dispatchMouseEvent")), 4)
                h.say("继续")
                self.reset_modules()

    def test_r004_sites_ignore_invalid_hosts_and_match_subdomains(self):
        self.helpers()
        from browser_harness import memory
        for url, expected in [
            ("https://www.github.com/a", ["github"]), ("https://zhuanlan.zhihu.com/p", ["zhuanlan", "zhihu"]),
            ("https://a.shop.com.sg", ["a", "shop"]), ("http://127.0.0.1:80/", ["127"]),
            ("http://[::1]/", []), ("http://[坏", []), ("about:blank", []), (None, []), ("https://../x", []),
        ]:
            with self.subTest(url=url):
                self.assertEqual(memory.sites(memory.host(url)), expected)

    def test_r004_switch_reports_local_notes_once_unless_disabled(self):
        h = self.helpers()
        self.seed_shop()
        with contextlib.redirect_stderr(io.StringIO()) as err:
            with patch.dict(os.environ, BH_DOMAIN_SKILLS="0"):
                h.new_tab("https://shop.com")
            self.assertEqual(err.getvalue(), "")
            h.switch_tab({"targetId": "a", "url": "https://shop.com"})
            h.goto_url("https://shop.com")
            self.assertEqual(err.getvalue().count("短笔记"), 1)

    def test_r004_failed_flow_surfaces_deferred_notes_once_without_replaying(self):
        h = self.helpers()
        flows = self.seed_shop()
        (flows / "开.py").write_text(
            'def run(ok):\n    new_tab("https://shop.com")\n    if not ok:\n        raise RuntimeError("断了")\n',
            encoding="utf-8",
        )
        with contextlib.redirect_stderr(io.StringIO()) as err:
            h.flow("shop/开", ok=True)
            self.assertNotIn("短笔记", err.getvalue())
            with self.assertRaisesRegex(RuntimeError, "断了"):
                h.flow("shop/开", ok=False)
            self.assertIn("中途失败", err.getvalue())
            self.assertEqual(err.getvalue().count("短笔记"), 1)
        self.assertEqual(self.peer.methods().count("Page.navigate"), 2)

    def test_r004_sync_indexes_only_markdown_matches_hosts_and_keeps_local_notes(self):
        import zipfile
        h = self.helpers()
        from browser_harness import official
        self.seed_shop()
        target = self.workspace / official.FOLDER
        local = self.workspace / "domain-skills"
        original = {p: p.read_bytes() for p in local.rglob("*") if p.is_file()}
        data = self.pack({
            "archive-org/a.md": "# 存档站\nhttps://archive.org/x https://web.archive.org/y https://github.com/z",
            "x/run.py": "print(1)", "../../逃.md": "x", "x/../../y.md": "x",
        })
        self.assertEqual(official.unpack(data, self.workspace), 1)
        self.assertFalse(list(target.rglob("*.py")))
        with contextlib.redirect_stderr(io.StringIO()) as err:
            h.new_tab("https://web.archive.org/")
            self.assertIn("[官方笔记]", err.getvalue())
            self.assertIn("存档站", err.getvalue())
            before = err.getvalue()
            h.new_tab("https://github.com")
            self.assertEqual(err.getvalue(), before)
        for invalid, error in ((self.pack({"x/run.py": ""}), RuntimeError), (b"broken", zipfile.BadZipFile)):
            with self.assertRaises(error):
                official.unpack(invalid, self.workspace)
            self.assertTrue((target / "archive-org/a.md").is_file())
        self.assertEqual(original, {p: p.read_bytes() for p in local.rglob("*") if p.is_file()})


    def test_r003_overlay_cannot_consume_lost_tab_error_and_send_input_to_another_tab(self):
        h = self.helpers()
        self.peer.fail["Page.getFrameTree"] = "tab-released: your tab was given back while idle"
        with self.assertRaisesRegex(RuntimeError, "tab-released"):
            h.click_at_xy(8, 9)
        self.assertFalse(self.peer.events("Input.dispatchMouseEvent"))


    def test_r003_javascript_timeout_never_replays_writes_or_leaks_iframe_session(self):
        h = self.helpers()
        self.peer.fail["Runtime.evaluate"] = TimeoutError("未收到回执")
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            h.js('submit("Illegal return statement")', target_id="frame")
        self.assertEqual(self.peer.methods(), [
            "Target.attachToTarget", "Runtime.evaluate", "Target.detachFromTarget",
        ])


    def test_r003_wrap_return_only_for_compile_error_not_returned_error_object(self):
        h = self.helpers()
        error = {"subtype": "error", "description": "SyntaxError: Illegal return statement"}
        self.peer.evaluations = [{"result": error, "exceptionDetails": {"text": "Uncaught"}},
                                 {"result": {"value": 1}}]
        self.assertEqual(h.js("return 1", target_id="frame"), 1)
        self.assertEqual([c["expression"] for c in self.peer.events("Runtime.evaluate")],
                         ["return 1", "(function(){return 1})()"])
        self.assertEqual(self.peer.methods().count("Target.detachFromTarget"), 1)
        self.peer.evaluations = [{"result": error}]
        with self.assertRaisesRegex(RuntimeError, "Illegal return"):
            h.js("writeAndReturnError()")
        self.assertEqual(self.peer.methods().count("Runtime.evaluate"), 3)


    def test_r004_truncated_installer_reports_opening_marker_despite_unfinished_python(self):
        h = self.helpers()
        self.personal.write_text("a = 1\n# >>> mstack browse >>>\ndef old_install(\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "agent_helpers.py:2"):
            h.script_globals()


    def test_r001_ipc_uses_selected_owner_short_and_slow_budgets_and_surfaces_denial(self):
        os.environ.update(BH_IPC_TIMEOUT="42", BH_VISUAL="0", MSTACK_BROWSE_OWNER="selected")
        h = self.helpers()
        h.goto_url("https://shop.com")
        h.cdp("DOM.getDocument")
        h.cdp("Runtime.evaluate", expression="1" * (1 << 20))
        self.peer.fail["Network.getCookies"] = "BH_CDP_DENY"
        with self.assertRaisesRegex(RuntimeError, "BH_CDP_DENY"):
            h.cdp("Network.getCookies")
        self.assertEqual(self.peer.timeouts, [42, 5, 43, 5])
        self.assertEqual({call["owner"] for call in self.peer.calls}, {"selected"})
        self.assertEqual({call["token"] for call in self.peer.calls}, {"test-token"})

    def test_r001_direct_http_and_local_api_surface(self):
        h = self.helpers()
        scope = h.script_globals()
        for name in ("cdp", "js", "iframe_target", "wait_for_element", "wait_for_network_idle",
                     "name_session", "list_tabs", "drain_events", "ensure_real_tab", "http_get"):
            self.assertIs(scope[name], getattr(h, name))
        for name in ("use_browser", "list_browsers", "report_run", "report_issue", "solve_captcha",
                     "start_recording", "stop_recording", "recording_dir"):
            self.assertNotIn(name, scope)
        self.assertEqual(h.http_get("data:text/plain,%E4%BD%A0%E5%A5%BD"), "你好")
        self.assertEqual(h.http_get("data:application/octet-stream,%FF%FE"), b"\xff\xfe")
        self.assertFalse(self.peer.calls)


if __name__ == "__main__":
    unittest.main()
