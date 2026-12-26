"""browse 助手（光边、站点记忆、安装）的回归用例：用假的 browser-harness，不开浏览器。"""
import json, os, subprocess, sys, tempfile, types
from pathlib import Path

HELPERS = Path(__file__).parent.parent / "skills/browse/assets/helpers"
sys.path.insert(0, str(HELPERS))
sys.dont_write_bytecode = True
import install, memory, official, visual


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
assert visual.build(h)["click_at_xy"](3, 4) == "click_at_xy"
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
    made = visual.build(h)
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
assert visual.build(h)["upload_file"](42, "a.png") == "upload_file"  # 目标可以是节点编号
assert log[-1] == "upload_file" and log[-2].startswith("note("), log

# AI 写的说明优先，换行压成空格、过长截断；写空的恢复自动说明；画不出来也不报错
q = json.dumps
h, log = harness()
made = visual.build(h)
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
visual.build(h)["say"]("随便")

# 画不出来也照样点；换页瞬间的错误只跳过一次，超时才整轮停用
for error, draws in ((RuntimeError("换页中"), 2), (TimeoutError("卡住"), 1)):
    h, log = harness(fail=error)
    f = visual.build(h)
    f["click_at_xy"](1, 1), f["click_at_xy"](1, 1)
    assert log.count("click_at_xy") == 2 and log.count("draw") == draws, (error, log)

# 无界面浏览器、网页弹着 alert、手动关闭时都不画
for kwargs, flag in (({"agent": "HeadlessChrome/159"}, None), ({"dialog": {"type": "alert"}}, None), ({}, "0")):
    if flag:
        os.environ["BH_VISUAL"] = flag
    h, log = harness(**kwargs)
    visual.build(h)["click_at_xy"](1, 1)
    assert log == ["click_at_xy"], (kwargs, flag, log)
os.environ.pop("BH_VISUAL")

# 截图前藏、截图后显示，截图失败也要显示回来
for boom in (False, True):
    h, log = harness()
    try:
        visual.build(h)["cdp"]("Page.captureScreenshot", boom=boom)
    except RuntimeError:
        assert boom
    assert [x for x in log if x != "draw"] == ["shot(true)", "Page.captureScreenshot", "shot(false)"], log

# 颜色文件写错时用默认色，写对时用它
for text, want in (("{坏的", "#D97757"), ('{"color": "red;}"}', "#D97757"), ('{"color": "#2563EB"}', "#2563EB")):
    h, log = harness()
    Path(h.AGENT_WORKSPACE, "visual.json").write_text(text, encoding="utf-8")
    visual.build(h)["wait_for_load"]()
    assert log[-1] == f'show("{want}")', log

# 站点记忆：先取域名第一段，再取主域名；奇怪的网址不报错也不跑出目录
import contextlib, io
for url, want in (("https://www.github.com/a", ["github"]), ("https://zhuanlan.zhihu.com/p", ["zhuanlan", "zhihu"]), ("https://a.shop.com.sg", ["a", "shop"]),
                  ("http://127.0.0.1:80/", ["127"]), ("http://[::1]/", []), ("http://[坏", []), ("about:blank", []), (None, []), ("https://../x", [])):
    assert memory.sites(memory.host(url)) == want, (url, memory.sites(memory.host(url)))


def recorded():
    h, log = harness()
    h.new_tab = lambda url="about:blank": log.append(("new", url)) or "tid"
    h.goto_url = lambda url: log.append(("goto", url))
    h.new_tab.__name__, h.goto_url.__name__ = "new_tab", "goto_url"
    folder = Path(h.AGENT_WORKSPACE, "domain-skills", "shop")
    (folder / "flows").mkdir(parents=True)
    (folder / "a.md").write_text("短笔记", encoding="utf-8")
    (folder / "b.md").write_text("长" * (memory.SHOW + 1), encoding="utf-8")
    (folder / "flows/查单.py").write_text('"""查订单状态。\n第二行"""\ndef run(order, *, deep=False):\n    click_at_xy(1, 2)\n    if order == "坏":\n        raise RuntimeError("没等到")\n    return order + "已发货"\n', encoding="utf-8")
    (folder / "flows/坏的.py").write_text("def run(:", encoding="utf-8")
    return h, log, memory.build(h)


def heard(fn):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        fn()
    assert out.getvalue() == ""  # 提示不混进脚本自己的输出
    return err.getvalue()


h, log, made = recorded()
text = heard(lambda: made["new_tab"]("https://www.shop.com/x"))
assert "短笔记" in text and "长长" not in text and "b.md" in text and "坏的.py" in text, text
assert 'flow("shop/查单", …)  参数：order, *, deep=False  查订单状态。' in text and "第二行" not in text, text
assert heard(lambda: made["goto_url"]("https://shop.com/y")) == "", "同一个站只提示一次"
assert log == [("new", "https://www.shop.com/x"), ("goto", "https://shop.com/y")], log
assert heard(lambda: made["new_tab"]("https://nothing.com")) == ""

# 流程脚本自己打开网站时不打印笔记，失败了才打印；之后照常提示
h, log, made = recorded()
h.new_tab = made["new_tab"]
Path(h.AGENT_WORKSPACE, "domain-skills/shop/flows/开.py").write_text('def run(ok):\n    new_tab("https://shop.com")\n    if not ok:\n        raise RuntimeError("断了")\n', encoding="utf-8")
assert "短笔记" not in heard(lambda: made["flow"]("shop/开", ok=True))
with contextlib.suppress(RuntimeError):
    failed = io.StringIO()
    with contextlib.redirect_stderr(failed):
        made["flow"]("shop/开", ok=False)
assert "中途失败" in failed.getvalue() and "短笔记" in failed.getvalue(), failed.getvalue()

# 流程脚本：带参数、有返回值；失败要抛出来，不能当成做成了；名字不能跑出目录
heard(lambda: log.append(made["flow"]("shop/查单", order="1号")))
assert log[-2:] == ["click_at_xy", "1号已发货"], log
for name, params, error in (("shop/查单", {"order": "坏"}, RuntimeError), ("shop/查单", {}, TypeError), ("shop/没有", {}, FileNotFoundError), ("../x", {}, ValueError), ("shop/../../x", {}, ValueError)):
    def call():
        try:
            made["flow"](name, **params)
        except error:
            return
        raise AssertionError(f"{name} 应该报 {error}")
    heard(call)

# 官方笔记：只收 .md，按笔记里的网址匹配，不看目录名；下载坏了不动原来的
import zipfile
def pack(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        for name, text in files.items():
            z.writestr("repo-main/agent-workspace/domain-skills/" + name, text)
    return data.getvalue()
h, log, made = recorded()
own = sorted(p.name for p in Path(h.AGENT_WORKSPACE, "domain-skills").rglob("*"))
assert official.unpack(pack({"archive-org/a.md": "# 存档站\nhttps://archive.org/x https://web.archive.org/y https://github.com/z", "x/run.py": "print(1)", "../../逃.md": "x", "x/../../y.md": "x"}), h.AGENT_WORKSPACE) == 1
text = heard(lambda: made["new_tab"]("https://web.archive.org/"))
assert "[官方笔记]" in text and "存档站" in text, text
assert heard(lambda: made["new_tab"]("https://github.com/")) == ""
try:
    official.unpack(pack({"x/run.py": ""}), h.AGENT_WORKSPACE)
    raise AssertionError("空包应该报错")
except RuntimeError:
    assert Path(h.AGENT_WORKSPACE, official.FOLDER, "archive-org/a.md").exists()
assert own == sorted(p.name for p in Path(h.AGENT_WORKSPACE, "domain-skills").rglob("*"))

os.environ["BH_DOMAIN_SKILLS"] = "0"
h, log, made = recorded()
assert heard(lambda: made["new_tab"]("https://shop.com")) == ""
os.environ.pop("BH_DOMAIN_SKILLS")

# 安装不动用户自己写的函数，重复安装只有一段，卸载后还原
with tempfile.TemporaryDirectory() as d:
    target = Path(d, "agent_helpers.py")
    run = lambda flag: subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", f"import sys; sys.path.insert(0, {str(HELPERS)!r}); import install; install.install(remove={bool(flag)})"], check=True, capture_output=True, env={**os.environ, "BH_AGENT_WORKSPACE": d})
    own = "def mine():\n    return 1\n"
    target.write_text(own, encoding="utf-8")
    run([]), run([])
    text = target.read_text(encoding="utf-8")
    assert text.startswith(own) and text.count(install.BEGIN) == 1
    compile(text, "agent_helpers.py", "exec")
    run(["--remove"])
    assert target.read_text(encoding="utf-8") == own
    target.unlink()
    run([]), run(["--remove"])
    assert not target.exists()

# 用户自己的函数文件常在开头导入原版函数；browser-harness 会把那些名字再写回去，不能盖掉装好的版本
with tempfile.TemporaryDirectory() as d:
    package = Path(d, "browser_harness")
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    names = ("click_at_xy", "fill_input", "upload_file", "press_key", "type_text", "scroll", "wait_for_load", "switch_tab", "release_tabs", "mark_tab", "new_tab", "goto_url")
    (package / "helpers.py").write_text("import importlib.util\ndef cdp(method, **k): return {}\n" + "".join(f"def {n}(*a, **k): pass\n" for n in names) + f"""
AGENT_WORKSPACE = {d!r}
def _load():
    spec = importlib.util.spec_from_file_location("own", {str(Path(d, "agent_helpers.py"))!r})
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name, value in vars(module).items():
        if not name.startswith("_"):
            globals()[name] = value
_load()
""", encoding="utf-8")
    Path(d, "agent_helpers.py").write_text("from browser_harness.helpers import cdp, new_tab as open_tab\ndef scroll(*a): return '我自己的'\n", encoding="utf-8")
    env = {**os.environ, "BH_AGENT_WORKSPACE": d, "PYTHONPATH": d, "PYTHONUTF8": "1"}
    subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(HELPERS)!r}); import install; install.install()"], check=True, capture_output=True, env=env)
    out = subprocess.run([sys.executable, "-c", "from browser_harness import helpers as h; print(h.cdp.__code__.co_filename.endswith('visual.py'), h.open_tab.__code__.co_filename.endswith('memory.py'), h.scroll())"], capture_output=True, text=True, encoding="utf-8", env=env)
    assert out.stdout.strip() == "True True 我自己的", out.stdout + out.stderr

# 插件名和默认色在几个文件里各写了一份，改一处要一起改
ext = HELPERS.parent / "tab-groups"
assert json.loads((ext / "manifest.json").read_text(encoding="utf-8"))["name"] == visual.EXTENSION
assert f'DEFAULT = "{visual.DEFAULT_COLOR}"' in (ext / "popup.js").read_text(encoding="utf-8")
print("ok")
