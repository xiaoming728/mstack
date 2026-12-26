"""打开网站时告诉 AI 这个站以前记过什么，并能直接运行存好的流程脚本。

自己的记录放在 agent-workspace/domain-skills/<域名第一段>/ 下：*.md 是笔记，flows/*.py 是流程脚本。
官方仓库的笔记在 domain-skills-official/，由 official.py 同步，只提示标题和路径。
环境变量 BH_DOMAIN_SKILLS=0 关闭提示。"""
import ast
import functools
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

SHOW = 3000  # 笔记加起来不超过这么多字就直接打印，省去再读一次文件


def host(url):
    try:
        return (urlparse(str(url)).hostname or "").removeprefix("www.")
    except ValueError:
        return ""


def sites(name):
    """可能的目录名：先按 browser-harness 的规则取域名第一段，再取主域名，如 zhuanlan.zhihu.com 是 zhuanlan 和 zhihu。"""
    parts = name.split(".")
    found = parts[:1]
    if len(parts) > 2 and not parts[-1].isdigit():
        found.append(parts[-3] if len(parts[-1]) == 2 and parts[-2] in ("com", "co", "org", "gov", "edu", "net", "ac") else parts[-2])
    return [p for p in dict.fromkeys(found) if re.fullmatch(r"[\w-]+", p)]


def describe(path):
    """不运行脚本，只读出参数和第一行说明。读不懂的返回 None。"""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        run = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run")
        return ast.unparse(run.args), ((ast.get_docstring(tree) or "").strip().splitlines() or [""])[0]
    except (OSError, ValueError, SyntaxError, StopIteration):
        return None


def recall(folder):
    lines, left = [], SHOW
    for note in sorted(folder.glob("*.md")):
        try:
            text = note.read_text(encoding="utf-8").strip()
        except (OSError, ValueError):
            continue
        if len(text) <= left:
            left -= len(text)
            lines.append(f"--- {note.name}\n{text}")
        else:
            lines.append(f"--- {note.name} 较长，动手前先读：{note}")
    for path in sorted(folder.glob("flows/*.py")):
        if about := describe(path):
            lines.append(f'--- 可直接运行：flow("{folder.name}/{path.stem}", …)  参数：{about[0] or "无"}  {about[1]}')
        else:
            lines.append(f"--- 流程脚本读不懂，需要修：{path}")
    return lines


def official(folder, name):
    try:
        index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [f"--- {note['title']}：{folder / path}" for path, note in sorted(index.items()) if name in note["hosts"]][:8]


def build(h):
    """返回要替换和新增的函数。h 是 browser_harness.helpers。"""
    os.environ.setdefault("BH_DOMAIN_SKILLS", "1")
    root = Path(h.AGENT_WORKSPACE) / "domain-skills"
    seen = set()
    waiting = []  # 流程脚本运行时先不提示，失败了才需要看笔记
    running = [False]

    def remind(url):
        if running[0]:
            waiting.append(url)
            return
        try:
            name = host(url)
            if not name or name in seen or os.environ.get("BH_DOMAIN_SKILLS") == "0":
                return
            seen.add(name)
            if lines := [line for s in sites(name) for line in recall(root / s)]:
                # 走标准错误，不混进脚本自己的输出
                print(f"[站点经验] {name}：以前记下的，先照着做；和页面不符时以页面为准，做完更新。", *lines, sep="\n", file=sys.stderr)
            if lines := official(root.with_name("domain-skills-official"), name):
                print(f"[官方笔记] {name}：browser-harness 社区写的，没在本机核实过。上面没有能用的，再挑相关的读。", *lines, sep="\n", file=sys.stderr)
        except Exception as e:
            print(f"[站点经验] 没读出来：{e}", file=sys.stderr)

    new, goto, switch = h.new_tab, h.goto_url, h.switch_tab

    @functools.wraps(new)
    def new_tab(url="about:blank"):
        remind(url)
        return new(url)

    @functools.wraps(goto)
    def goto_url(url):
        remind(url)
        return goto(url)

    @functools.wraps(switch)
    def switch_tab(target, *args, **kwargs):
        r = switch(target, *args, **kwargs)
        if isinstance(target, dict):
            remind(target.get("url"))
        return r

    def flow(name, **params):
        """运行存好的流程脚本：flow("github/查发布", repo="a/b")。返回脚本 run() 的返回值。"""
        where, _, stem = str(name).partition("/")
        if not (re.fullmatch(r"[\w-]+", where) and re.fullmatch(r"[\w-]+", stem)):
            raise ValueError(f"流程名应为 站点/名称，只用文字、数字、- 和 _：{name!r}")
        path = root / where / "flows" / f"{stem}.py"
        if not path.is_file():
            raise FileNotFoundError(f"没有这个流程脚本：{path}")
        space = {k: v for k, v in vars(h).items() if not k.startswith("_")}
        space.update(__name__="bh_flow", __file__=str(path))
        started = time.monotonic()
        running[0] = True
        try:
            exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), space)
            result = space["run"](**params)
        except Exception:
            print(f"[流程] {name} 中途失败。先看页面停在哪一步，从那里接着手动做，不要整段重跑；做完改好 {path}", file=sys.stderr)
            running[0] = False
            for url in waiting:
                remind(url)
            raise
        finally:
            running[0] = False
            waiting.clear()
        print(f"[流程] {name} 完成，用时 {time.monotonic() - started:.1f} 秒", file=sys.stderr)
        return result

    return {f.__name__: f for f in (new_tab, goto_url, switch_tab, flow)}
