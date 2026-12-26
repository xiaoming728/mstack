"""打开网站时告诉 AI 这个站以前记过什么，并能直接运行存好的流程脚本。

自己的记录放在 agent-workspace/domain-skills/<域名第一段>/ 下：*.md 是笔记，flows/*.py 是流程脚本。
官方仓库的笔记在 domain-skills-official/，由 official.py 同步，只提示标题和路径。
环境变量 BH_DOMAIN_SKILLS=0 关闭提示。"""
import ast
import json
import os
import re
import sys
import time
import traceback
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
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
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
            continue
        lines.append(f"--- {note.name} 较长，动手前先读：{note}")
    for path in sorted(folder.glob("flows/*.py")):
        if about := describe(path):
            lines.append(f'--- 可直接运行：flow("{folder.name}/{path.stem}", …)  参数：{about[0] or "无"}  {about[1]}')
            continue
        lines.append(f"--- 流程脚本读不懂，需要修：{path}")
    return lines


def official(folder, name):
    try:
        index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [f"--- {note['title']}：{folder / path}" for path, note in sorted(index.items()) if name in note["hosts"]][:8]


class SiteMemory:
    """一次脚本执行中，同一主机只提示一次。"""

    def __init__(self, workspace):
        self.root = workspace / "domain-skills"
        self.seen = set()
        self.waiting = None

    def remind(self, url):
        if self.waiting is not None:
            self.waiting.append(url)
            return
        name = host(url)
        if not name or name in self.seen or os.environ.get("BH_DOMAIN_SKILLS") == "0":
            return
        self.seen.add(name)
        try:
            if lines := [line for site in sites(name) for line in recall(self.root / site)]:
                print(f"[站点经验] {name}，先参考已有记录，和页面不符时以页面为准。", *lines, sep="\n", file=sys.stderr)
            if lines := official(self.root.with_name("domain-skills-official"), name):
                print(f"[官方笔记] {name}，社区笔记未经本机核实。", *lines, sep="\n", file=sys.stderr)
        except (OSError, TypeError, ValueError, KeyError, AttributeError) as error:
            print(f"[站点经验] 读取失败，{error}", file=sys.stderr)

    def run_flow(self, name, params, actions):
        site, _, stem = str(name).partition("/")
        if not (re.fullmatch(r"[\w-]+", site) and re.fullmatch(r"[\w-]+", stem)):
            raise ValueError(f"流程名应为 站点/名称，只用文字、数字、- 和 _：{name!r}")
        path = self.root / site / "flows" / f"{stem}.py"
        if not path.is_file():
            raise FileNotFoundError(f"没有这个流程脚本：{path}")
        space = dict(actions, __name__="bh_flow", __file__=str(path))
        started = time.monotonic()
        previous = self.waiting
        self.waiting = []
        try:
            exec(compile(path.read_text(encoding="utf-8-sig"), str(path), "exec"), space)
            result = space["run"](**params)
        except Exception as error:
            frames = traceback.extract_tb(error.__traceback__)
            line = next((frame.lineno for frame in reversed(frames) if frame.filename == str(path)), None)
            if isinstance(error, SyntaxError):
                line = error.lineno
            where = f"{path}:{line}" if line else str(path)
            print(f"[流程] {name} 中途失败，位置 {where}。先核对页面，从停下的步骤继续，不要整段重跑。", file=sys.stderr)
            pending = self.waiting
            self.waiting = previous
            for url in pending:
                self.remind(url)
            raise
        finally:
            self.waiting = previous
        print(f"[流程] {name} 完成，用时 {time.monotonic() - started:.1f} 秒", file=sys.stderr)
        return result
