"""browse 光边脚本的回归用例：用假的 browser-harness，不开浏览器。"""
import json, os, subprocess, sys, tempfile, types
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "skills/browse/assets/visual/bh_visual.py"
sys.path.insert(0, str(SCRIPT.parent))
sys.dont_write_bytecode = True
import bh_visual


def harness(agent="Chrome/159", fail=None, dialog=None, evaluate=0):
    """log 记下真正发给浏览器的动作；fail 让画光边的那一步出错。"""
    h, log = types.SimpleNamespace(), []

    def cdp(method, session_id=None, _response_timeout=None, **params):
        if method == "Browser.getVersion":
            return {"userAgent": agent}
        if method == "Page.getFrameTree":
            log.append("draw")
            if fail:
                raise fail
            return {"frameTree": {"frame": {"id": "f"}}}
        if method == "Page.createIsolatedWorld":
            return {"executionContextId": 1}
        if method == "Target.getTargets":
            return {"targetInfos": []}
        if method == "Runtime.evaluate":
            log.append(params["expression"].rsplit("__bhVisual.", 1)[1])
            return {"result": {"value": True if "shot" in log[-1] else [5, 6] if "spot" in log[-1] else evaluate}}
        log.append(method)
        if params.get("boom"):
            raise RuntimeError("截图失败")
        return {"data": ""}

    h.cdp = cdp
    h._send = lambda req: {"dialog": dialog}
    h._target_id = lambda t: t["targetId"]
    h.list_tabs = lambda: []
    h.current_tab = lambda: {"targetId": "a"}
    for name in ("click_at_xy", "fill_input", "upload_file", "press_key", "type_text", "scroll", "wait_for_load", "switch_tab", "release_tabs", "mark_tab"):
        def fn(*a, _n=name, **k):
            log.append(_n)
            return _n
        fn.__name__ = name
        setattr(h, name, fn)
    h.AGENT_WORKSPACE = tempfile.mkdtemp()
    return h, log


os.environ.pop("BH_VISUAL", None)

# 正常：先画再点，返回值不变
h, log = harness()
assert bh_visual.build(h)["click_at_xy"](3, 4) == "click_at_xy"
assert log == ["draw", 'act(3.0, 4.0, "#D97757", "click", null, null)', "click_at_xy"], log

# 填写：先框住、再填、最后收框；填写出错也要收框。逐字按键不逐个提示，单独按功能键才提示
for fails in (False, True):
    h, log = harness()
    def fill(selector, text, clear_first=True, timeout=0.0):
        made["press_key"]("Backspace")
        log.append(("fill", selector, text, timeout))
        if fails:
            raise RuntimeError("填写失败")
    fill.__name__ = "fill_input"
    h.fill_input = fill
    made = bh_visual.build(h)
    try:
        made["fill_input"]("#q", "密码123", timeout=2)
    except RuntimeError:
        assert fails
    steps = [x for x in log if x != "draw"]
    assert steps == ['spot("#q")', 'act(5.0, 6.0, "#D97757", "fill", "#q", null)', "press_key", ("fill", "#q", "密码123", 2), "settle()"], steps
    del log[:]
    made["press_key"]("Enter"), made["press_key"]("a")
    assert [x for x in log if x != "draw"] == ['note("\\u6309\\u4e0b Enter", "#D97757", false)', "press_key", "press_key"], log
h, log = harness()
assert bh_visual.build(h)["upload_file"](42, "a.png") == "upload_file"  # 目标可以是节点编号
assert log[-1] == "upload_file" and log[-2].startswith("note("), log

# AI 写的说明优先，换行压成空格、过长截断；写空的恢复自动说明；画不出来也不报错
q = json.dumps
h, log = harness()
made = bh_visual.build(h)
made["say"]("查这笔单\n发货没有"), made["click_at_xy"](1, 1), made["press_key"]("Enter")
words = q("查这笔单 发货没有")
assert [x for x in log if x != "draw"] == [
    f'note({words}, "#D97757", true)', f'act(1.0, 1.0, "#D97757", "click", null, {words})', "click_at_xy",
    f'note({words}, "#D97757", true)', "press_key"], log
made["say"]("长" * 31)
assert log[-1] == "note(" + q("长" * 29 + "…") + ', "#D97757", true)', log[-1]
made["say"](""), made["click_at_xy"](1, 1)
assert log[-2].endswith('"click", null, null)'), log
h, log = harness(fail=RuntimeError("换页中"))
bh_visual.build(h)["say"]("随便")

# 画不出来也照样点；换页瞬间的错误只跳过一次，超时才整轮停用
for error, draws in ((RuntimeError("换页中"), 2), (TimeoutError("卡住"), 1)):
    h, log = harness(fail=error)
    f = bh_visual.build(h)
    f["click_at_xy"](1, 1), f["click_at_xy"](1, 1)
    assert log.count("click_at_xy") == 2 and log.count("draw") == draws, (error, log)

# 无界面浏览器、网页弹着 alert、手动关闭时都不画
for kwargs, flag in (({"agent": "HeadlessChrome/159"}, None), ({"dialog": {"type": "alert"}}, None), ({}, "0")):
    if flag:
        os.environ["BH_VISUAL"] = flag
    h, log = harness(**kwargs)
    bh_visual.build(h)["click_at_xy"](1, 1)
    assert log == ["click_at_xy"], (kwargs, flag, log)
os.environ.pop("BH_VISUAL")

# 截图前藏、截图后显示，截图失败也要显示回来
for boom in (False, True):
    h, log = harness()
    try:
        bh_visual.build(h)["cdp"]("Page.captureScreenshot", boom=boom)
    except RuntimeError:
        assert boom
    assert [x for x in log if x != "draw"] == ["shot(true)", "Page.captureScreenshot", "shot(false)"], log

# 颜色文件写错时用默认色，写对时用它
for text, want in (("{坏的", "#D97757"), ('{"color": "red;}"}', "#D97757"), ('{"color": "#2563EB"}', "#2563EB")):
    h, log = harness()
    Path(h.AGENT_WORKSPACE, "visual.json").write_text(text, encoding="utf-8")
    bh_visual.build(h)["wait_for_load"]()
    assert log[-1] == f'show("{want}")', log

# 安装不动用户自己写的函数，重复安装只有一段，卸载后还原
with tempfile.TemporaryDirectory() as d:
    target = Path(d, "agent_helpers.py")
    run = lambda flag: subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), flag], check=True, capture_output=True, env={**os.environ, "BH_AGENT_WORKSPACE": d})
    own = "def mine():\n    return 1\n"
    target.write_text(own, encoding="utf-8")
    run("--install"), run("--install")
    text = target.read_text(encoding="utf-8")
    assert text.startswith(own) and text.count(bh_visual.BEGIN) == 1
    compile(text, "agent_helpers.py", "exec")
    run("--remove")
    assert target.read_text(encoding="utf-8") == own
    target.unlink()
    run("--install"), run("--remove")
    assert not target.exists()

# 插件名和默认色在几个文件里各写了一份，改一处要一起改
ext = SCRIPT.parent.parent / "tab-groups"
assert json.loads((ext / "manifest.json").read_text(encoding="utf-8"))["name"] == bh_visual.EXTENSION
assert f'DEFAULT = "{bh_visual.DEFAULT_COLOR}"' in (ext / "popup.js").read_text(encoding="utf-8")
print("ok")
