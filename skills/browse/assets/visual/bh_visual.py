"""给 browser-harness 加上光边和 AI 鼠标。只在看得见的窗口里显示，画不出来就跳过，不影响真正的操作。

python bh_visual.py --install   装上（重复运行没有副作用）
python bh_visual.py --remove    卸掉

环境变量 BH_VISUAL=0 关闭，BH_VISUAL=1 在无界面浏览器里也显示。
颜色在“AI 标签分组”插件里选；没装插件时，改 agent-workspace 目录下 visual.json 里的 color。"""
import functools
import json
import os
import re
import sys
import time
from pathlib import Path

DEFAULT_COLOR = "#D97757"
EXTENSION = "AI 标签分组"
TIMEOUT = 2  # 网页卡住时最多等这么久，之后本次脚本不再画
BEGIN, END = "# >>> mstack 光边和鼠标 >>>", "# <<< mstack 光边和鼠标 <<<"


def build(h):
    """返回要替换的函数。h 是 browser_harness.helpers。"""
    raw = h.cdp
    source = Path(__file__).with_name("overlay.js").read_text(encoding="utf-8")
    config = Path(h.AGENT_WORKSPACE) / "visual.json"
    state = {"on": None, "color": None, "field": False, "say": None}

    def enabled():
        if state["on"] is None:
            flag = os.environ.get("BH_VISUAL", "")
            state["on"] = flag == "1" or (flag != "0" and "Headless" not in raw("Browser.getVersion").get("userAgent", ""))
        return state["on"]

    def call(expression):
        # 每次都重新取隔离环境：换页或换标签后，旧编号可能指向别的页面
        frame = raw("Page.getFrameTree", _response_timeout=TIMEOUT)["frameTree"]["frame"]["id"]
        world = raw("Page.createIsolatedWorld", _response_timeout=TIMEOUT, frameId=frame, worldName="bh-visual")
        r = raw("Runtime.evaluate", _response_timeout=TIMEOUT, contextId=world["executionContextId"],
                expression=f"{source}\n__bhVisual.{expression}", returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("text"))
        return r["result"].get("value")

    def quiet(fn):
        """光边只是装饰：任何错误都不能打断操作。换页瞬间画不出来就跳过这一次，网页卡住才整轮停用。"""
        @functools.wraps(fn)
        def run(*args, **kwargs):
            try:
                # 网页弹着 alert 时脚本全部停住，这时去画会一直等到超时
                if enabled() and not h._send({"meta": "pending_dialog"}).get("dialog"):
                    return fn(*args, **kwargs)
            except Exception as e:
                if isinstance(e, TimeoutError):
                    state["on"] = False
                if os.environ.get("BH_VISUAL") == "1":
                    print(f"[光边] 已跳过：{e}", file=sys.stderr)
            return None
        return run

    def from_extension():
        """插件的后台脚本醒着时读它的设置；AI 改标签标题时会唤醒它。"""
        for t in raw("Target.getTargets", _response_timeout=TIMEOUT)["targetInfos"]:
            if t["type"] != "service_worker" or not re.fullmatch(r"chrome-extension://\w+/background\.js", t["url"]):
                continue
            sid = raw("Target.attachToTarget", _response_timeout=TIMEOUT, targetId=t["targetId"], flatten=True)["sessionId"]
            try:
                r = raw("Runtime.evaluate", session_id=sid, _response_timeout=TIMEOUT, awaitPromise=True, returnByValue=True,
                        expression=f"chrome.runtime.getManifest().name === {json.dumps(EXTENSION)}"
                                   f" ? chrome.storage.local.get({{color: '{DEFAULT_COLOR}'}}).then(s => s.color) : null")
            finally:
                raw("Target.detachFromTarget", _response_timeout=TIMEOUT, sessionId=sid)
            if value := r.get("result", {}).get("value"):
                return value
        return None

    def color():
        if state["color"] is None:
            try:
                saved = json.loads(config.read_text(encoding="utf-8"))["color"]
            except (OSError, ValueError, KeyError, TypeError):
                saved = None
            try:
                chosen = from_extension()
            except Exception:
                chosen = None
            valid = [c for c in (chosen, saved, DEFAULT_COLOR) if isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c)]
            state["color"] = valid[0]
            if chosen and valid[0] != saved:
                config.write_text(json.dumps({"color": valid[0]}), encoding="utf-8")
        return state["color"]

    @quiet
    def show():
        call(f"show({json.dumps(color())})")

    @quiet
    def act(x, y, kind, selector=None):
        args = ", ".join(json.dumps(a) for a in (float(x), float(y), color(), kind, selector, state["say"]))
        time.sleep((call(f"act({args})") or 0) / 1000)

    @quiet
    def note(step):
        words = state["say"] or step  # AI 写了说明就用它的
        call(f"note({json.dumps(words)}, {json.dumps(color())}, {json.dumps(bool(state['say']))})")

    @quiet
    def settle():
        call("settle()")

    @quiet
    def spot(selector):
        return call(f"spot({json.dumps(selector)})")

    @quiet
    def finish():
        time.sleep((call("done()") or 0) / 1000)

    @quiet
    def clear():
        call("clear()")

    @quiet
    def shot(on):
        return call(f"shot({json.dumps(on)})")

    @quiet
    def finish_all():
        mine = [t for t in h.list_tabs() if t["owner"] == "you"]
        if not mine:
            return
        now = h.current_tab()["targetId"]
        for t in mine:
            if t["targetId"] != now:
                switch(t["targetId"])
                clear()
        if len(mine) > 1:
            switch(now)
        finish()

    click, fill, upload, key_, type_, scroll_, load, switch, release, mark_ = (
        h.click_at_xy, h.fill_input, h.upload_file, h.press_key, h.type_text, h.scroll, h.wait_for_load, h.switch_tab, h.release_tabs, h.mark_tab)

    def on_field(kind, selector, do):
        """填写和上传期间一直框着，做完再收。"""
        at = spot(selector) if isinstance(selector, str) else None
        if at:
            act(*at, kind, selector)
        elif kind == "upload":  # 上传框常被网页藏起来，没有位置可指
            note("上传文件")
        state["field"] = True
        try:
            return do()
        finally:
            state["field"] = False
            if at:
                settle()

    def say(text):
        """由 AI 写下一步要做什么，显示在鼠标旁边，直到写下一句。传空字符串恢复自动说明。"""
        text = " ".join(str(text).split())
        state["say"] = (text if len(text) <= 30 else text[:29] + "…") or None
        if state["say"]:
            note(text)

    @functools.wraps(raw)
    def cdp(method, *args, **kwargs):
        # 截图和录制都走这里：先藏起来，AI 看到的和存下的都是干净页面
        if method != "Page.captureScreenshot" or not shot(True):
            return raw(method, *args, **kwargs)
        try:
            return raw(method, *args, **kwargs)
        finally:
            shot(False)

    @functools.wraps(click)
    def click_at_xy(x, y, *args, **kwargs):
        act(x, y, "click")
        return click(x, y, *args, **kwargs)

    @functools.wraps(fill)
    def fill_input(selector, *args, **kwargs):
        return on_field("fill", selector, lambda: fill(selector, *args, **kwargs))

    @functools.wraps(upload)
    def upload_file(target, *args, **kwargs):
        return on_field("upload", target, lambda: upload(target, *args, **kwargs))

    @functools.wraps(key_)
    def press_key(key, *args, **kwargs):
        # 填表时逐字按键，只提示单独按下的功能键
        if not state["field"] and len(key) > 1:
            note(f"按下 {key}")
        return key_(key, *args, **kwargs)

    @functools.wraps(type_)
    def type_text(text):
        note("输入文字")
        return type_(text)

    @functools.wraps(scroll_)
    def scroll(x, y, *args, **kwargs):
        act(x, y, "scroll")
        return scroll_(x, y, *args, **kwargs)

    @functools.wraps(load)
    def wait_for_load(*args, **kwargs):
        r = load(*args, **kwargs)
        show()
        return r

    @functools.wraps(switch)
    def switch_tab(*args, **kwargs):
        r = switch(*args, **kwargs)
        show()
        return r

    @functools.wraps(mark_)
    def mark_tab(tab, mark):
        r = mark_(tab, mark)
        if mark and h._target_id(tab) == h.current_tab()["targetId"]:
            finish() if mark == "deliverable" else clear()
        return r

    @functools.wraps(release)
    def release_tabs():
        finish_all()
        return release()

    return {f.__name__: f for f in (say, cdp, click_at_xy, fill_input, upload_file, press_key, type_text, scroll, wait_for_load, switch_tab, mark_tab, release_tabs)}


def workspace():
    raw = os.environ.get("BH_AGENT_WORKSPACE")
    return Path(raw).expanduser() if raw else Path.home() / ".config/browser-harness/agent-workspace"


def install(remove=False):
    target = workspace() / "agent_helpers.py"
    old = target.read_text(encoding="utf-8") if target.exists() else ""
    rest = re.sub(rf"\n*{re.escape(BEGIN)}.*?{re.escape(END)}\n?", "\n", old, flags=re.S).strip("\n")
    block = "" if remove else f'''{BEGIN}
# 由 bh_visual.py --install 写入，用 --remove 去掉。技能目录挪走后这段自动失效。
def _mstack_visual(path={str(Path(__file__).absolute())!r}):
    import importlib.util, os, sys
    from browser_harness import helpers
    if not os.path.exists(path):
        return {{}}
    try:
        spec = importlib.util.spec_from_file_location("bh_visual", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.build(helpers)
    except Exception as e:
        print(f"[光边] 没有加载：{{e}}", file=sys.stderr)
        return {{}}
globals().update(_mstack_visual())
{END}'''
    new = "\n\n\n".join(p for p in (rest, block) if p)
    if new:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(new + "\n", encoding="utf-8")
    elif target.exists():
        target.unlink()
    print(f"{'已去掉' if remove else '已装上'}：{target}")


if __name__ == "__main__":
    if sys.argv[1:] not in (["--install"], ["--remove"]):
        sys.exit(__doc__)
    install(remove=sys.argv[1] == "--remove")
