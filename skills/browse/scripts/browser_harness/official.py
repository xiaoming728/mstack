"""仅在主动同步时读取 browser-harness 社区笔记（MIT 许可）。只取 .md，不取脚本。

单独放在 agent-workspace/domain-skills-official/，每次同步整个替换，不碰自己的 domain-skills/。"""
import collections
import io
import json
import re
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from . import paths

SOURCE = "https://codeload.github.com/browser-use/browser-harness/zip/refs/heads/main"
FOLDER = "domain-skills-official"
INSIDE = re.compile(r"[^/]+/agent-workspace/domain-skills/([\w.-]+/[\w./-]+\.md)")


def owner(host):
    """www.a.com.sg 和 b.a.com.sg 都归到 a.com.sg。"""
    parts = host.split(".")
    return ".".join(parts[-3:] if len(parts) > 2 and len(parts[-1]) == 2 and parts[-2] in ("com", "co", "org", "gov", "edu", "net", "ac") else parts[-2:])


def about(text):
    """笔记讲的是哪些网址：取出现最多的那个网站。目录名和域名常对不上，不能靠它。"""
    hosts = [h.lower().removeprefix("www.") for h in re.findall(r"https?://([\w-]+(?:\.[\w-]+)+)", text)]
    if not hosts:  # 有些笔记只写 app.example.com 这样的裸域名
        hosts = [h.lower().removeprefix("www.") for h in re.findall(r"(?<![\w@.-])((?:[\w-]+\.)+(?:com|cn|io|ai|app|net|org|dev|dk|co))(?![\w.-]*\w)", text)]
    if not hosts:
        return []
    top = collections.Counter(map(owner, hosts)).most_common(1)[0][0]
    return sorted({h for h in hosts if owner(h) == top})


def _extract(data, fresh):
    index = {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            if not (m := INSIDE.fullmatch(name)) or ".." in name:
                continue
            text = z.read(name).decode("utf-8", "replace")
            path = fresh / m[1]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            title = next((line.lstrip("# ").strip() for line in text.splitlines() if line.startswith("#")), path.stem)
            index[m[1]] = {"title": title[:100], "hosts": about(text)}
    if not index:
        raise RuntimeError("下载的内容里没有站点笔记，原来的没有动")
    (fresh / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(index)


def unpack(data, workspace):
    target = Path(workspace) / FOLDER
    with tempfile.TemporaryDirectory(dir=workspace, prefix=f".{FOLDER}-") as temp:
        fresh = Path(temp) / "notes"
        count = _extract(data, fresh)
        # 先建好完整索引。旧目录留在临时目录之外，替换失败时仍能恢复。
        previous = Path(temp + ".previous")
        if target.exists():
            paths.replace(target, previous)
        try:
            paths.replace(fresh, target)
        except OSError:
            if previous.exists():
                paths.replace(previous, target)
            raise
        if previous.exists():
            shutil.rmtree(previous)
        return count


def sync(workspace):
    with urllib.request.urlopen(SOURCE, timeout=60) as r:
        return unpack(r.read(), workspace)
