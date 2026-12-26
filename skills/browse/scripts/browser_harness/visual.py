"""光边与 AI 鼠标。默认仅在有界面的 Chrome 中显示，绘制失败时照常操作页面。"""
from contextlib import contextmanager
import functools
import json
import os
import re
import sys
import time
from pathlib import Path

DEFAULT_COLOR = "#D97757"
EXTENSION = "AI 标签分组"
TIMEOUT = 2
_OVERLAY = Path(__file__).resolve().parents[2] / "assets/helpers/overlay.js"


@functools.cache
def _source():
    return _OVERLAY.read_text(encoding="utf-8")


def quiet(fn):
    """换页时绘制失败只跳过一次。网页卡住时本次脚本不再尝试绘制。"""
    @functools.wraps(fn)
    def run(self, *args, **kwargs):
        try:
            if self.enabled() and not self.send({"meta": "pending_dialog"}).get("dialog"):
                return fn(self, *args, **kwargs)
        except Exception as error:
            # 守护进程只报告一次当前标签失效。不能让绘制吃掉这条通知，随后在别处输入。
            if str(error).startswith(("tab-closed:", "tab-released:", "tab-crashed:", "permission-blocked:")):
                raise
            if isinstance(error, TimeoutError):
                self.on = False
            if os.environ.get("BH_VISUAL") == "1":
                print(f"[光边] 已跳过：{error}", file=sys.stderr)
        return None
    return run


class Overlay:
    def __init__(self, cdp, send, workspace):
        self.cdp = cdp
        self.send = send
        self.config = workspace / "visual.json"
        self.on = None
        self.color = None
        self.words = None

    def enabled(self):
        if self.on is None:
            flag = os.environ.get("BH_VISUAL")
            self.on = flag == "1" or (
                flag != "0" and os.environ.get("BH_HEADLESS") != "1"
                and "Headless" not in self.cdp("Browser.getVersion", _response_timeout=TIMEOUT).get("userAgent", "")
            )
        return self.on

    def call(self, expression, session_id=None):
        # 换页或切换标签后，旧的隔离环境编号可能已指向别的页面。
        frame = self.cdp("Page.getFrameTree", session_id=session_id, _response_timeout=TIMEOUT)
        world = self.cdp("Page.createIsolatedWorld", session_id=session_id, _response_timeout=TIMEOUT,
                         frameId=frame["frameTree"]["frame"]["id"], worldName="bh-visual")
        result = self.cdp("Runtime.evaluate", session_id=session_id, _response_timeout=TIMEOUT,
                          contextId=world["executionContextId"], returnByValue=True,
                          expression=f"{_source()}\n__bhVisual.{expression}")
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"].get("text"))
        return result["result"].get("value")

    def from_extension(self):
        """插件的后台脚本醒着时读它的设置；AI 改标签标题时会唤醒它。"""
        for t in self.cdp("Target.getTargets", _response_timeout=TIMEOUT)["targetInfos"]:
            if t["type"] != "service_worker" or not re.fullmatch(r"chrome-extension://\w+/background\.js", t["url"]):
                continue
            sid = self.cdp("Target.attachToTarget", _response_timeout=TIMEOUT, targetId=t["targetId"], flatten=True)["sessionId"]
            try:
                r = self.cdp("Runtime.evaluate", session_id=sid, _response_timeout=TIMEOUT, awaitPromise=True, returnByValue=True,
                        expression=f"chrome.runtime.getManifest().name === {json.dumps(EXTENSION)}"
                                   f" ? chrome.storage.local.get({{color: '{DEFAULT_COLOR}'}}).then(s => s.color) : null")
            finally:
                self.cdp("Target.detachFromTarget", _response_timeout=TIMEOUT, sessionId=sid)
            if value := r.get("result", {}).get("value"):
                return value
        return None

    def get_color(self):
        if self.color:
            return self.color
        try:
            saved = json.loads(self.config.read_text(encoding="utf-8"))["color"]
        except (OSError, ValueError, KeyError, TypeError):
            saved = None
        try:
            chosen = self.from_extension()
        except (RuntimeError, OSError):
            chosen = None
        self.color = next(c for c in (chosen, saved, DEFAULT_COLOR)
                          if isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c))
        return self.color

    @quiet
    def show(self):
        self.call(f"show({json.dumps(self.get_color())})")

    @quiet
    def mark(self, target_id, mark):
        if target_id is not None and target_id != self.send({"meta": "current_tab"})["targetId"]:
            return
        if mark == "deliverable":
            self._finish()
            return
        self.call("clear()")

    def _finish(self):
        time.sleep((self.call("done()") or 0) / 1000)

    @quiet
    def finish_all(self):
        mine = [t["targetId"] for t in self.send({"meta": "tabs"})["tabs"] if t["owner"] == "you"]
        if not mine:
            return
        current = self.send({"meta": "current_tab"})["targetId"]
        # 清理期间不显示新光边，也不改变可见标签。
        try:
            for target in mine:
                if target != current:
                    self.send({"meta": "switch_tab", "target_id": target, "activate": False})
                    self.call("clear()")
        finally:
            if len(mine) > 1:
                self.send({"meta": "switch_tab", "target_id": current, "activate": False})
        self._finish()

    @quiet
    def act(self, x, y, kind, selector=None):
        values = (float(x), float(y), self.get_color(), kind, selector, self.words)
        args = ", ".join(map(json.dumps, values))
        time.sleep((self.call(f"act({args})") or 0) / 1000)

    @quiet
    def shot(self, on, session_id):
        return self.call(f"shot({json.dumps(on)})", session_id)

    @quiet
    def note(self, step):
        text = json.dumps(self.words or step)
        self.call(f"note({text}, {json.dumps(self.get_color())}, {json.dumps(bool(self.words))})")

    @quiet
    def _spot(self, selector):
        return self.call(f"spot({json.dumps(selector)})")

    @quiet
    def _settle(self):
        self.call("settle()")

    @contextmanager
    def field(self, kind, selector):
        """填写和上传期间只框一次，即使操作失败也收框。"""
        position = self._spot(selector) if isinstance(selector, str) else None
        if position:
            self.act(*position, kind, selector)
        elif kind == "upload":
            self.note("上传文件")
        try:
            yield
        finally:
            if position:
                self._settle()
