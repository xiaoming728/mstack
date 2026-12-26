"""给 browser-harness 装上站点记忆、光边和 AI 鼠标。

python install.py            装上，并同步官方站点笔记（重复运行就是更新）
python install.py --remove   卸掉，不动站点笔记和流程脚本"""
import os
import re
import sys
from pathlib import Path

BEGIN, END = "# >>> mstack browse >>>", "# <<< mstack browse <<<"


def workspace():
    raw = os.environ.get("BH_AGENT_WORKSPACE")
    return Path(raw).expanduser() if raw else Path.home() / ".config/browser-harness/agent-workspace"


def install(remove=False):
    target = workspace() / "agent_helpers.py"
    old = target.read_text(encoding="utf-8") if target.exists() else ""
    rest = re.sub(rf"\n*{re.escape(BEGIN)}.*?{re.escape(END)}\n?", "\n", old, flags=re.S).strip("\n")
    block = "" if remove else f'''{BEGIN}
# 由 install.py 写入，用 install.py --remove 去掉。技能目录挪走后这段自动失效。
def _mstack_browse(folder={str(Path(__file__).absolute().parent)!r}):
    import importlib.util, os, sys
    from browser_harness import helpers
    before = dict(vars(helpers))
    for name in ("visual", "memory"):
        path = os.path.join(folder, name + ".py")
        if not os.path.exists(path):
            continue
        try:
            spec = importlib.util.spec_from_file_location("mstack_browse_" + name, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            vars(helpers).update(module.build(helpers))
        except Exception as e:
            print(f"[browse] {{name}} 没有加载：{{e}}", file=sys.stderr)
    # 这个文件开头导入的原版函数会被写回 browser-harness，盖掉上面装好的，所以一起换掉；自己写的不动
    for name, value in list(globals().items()):
        for key, old in before.items():
            if callable(value) and value is old and vars(helpers)[key] is not old:
                globals()[name] = vars(helpers)[key]
_mstack_browse()
{END}'''
    new = "\n\n\n".join(p for p in (rest, block) if p)
    if new:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(new + "\n", encoding="utf-8")
    elif target.exists():
        target.unlink()
    print(f"{'已去掉' if remove else '已装上'}：{target}")


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--remove"]):
        sys.exit(__doc__)
    install(remove=bool(sys.argv[1:]))
    if not sys.argv[1:]:
        import official
        try:
            print(f"已同步官方站点笔记 {official.sync(workspace())} 份")
        except Exception as e:  # 没网也能装，以后重跑就补上
            print(f"官方站点笔记没有同步，其他功能不受影响：{e}", file=sys.stderr)
