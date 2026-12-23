#!/usr/bin/env python3
"""核对 spec.md：编号、功能地图、漏项、任务依赖，以及需求有没有落到原型和代码里。"""
import argparse
import re
import sys
from pathlib import Path

REQ = r"(?![DT]-)[A-Z][A-Z0-9]*-\d+"
REQ_TOKEN = re.compile(rf"(?<![A-Za-z0-9-]){REQ}(?![A-Za-z0-9-])")
DATA_REQ = re.compile(r"""data-req\s*=\s*\\?["']([^"'\\]+)""")
TREE_LINE = re.compile(r"^[\s│|]*[├└]─+\s*(.+)$")
TREE_TAG = re.compile(r"\[(新增|修改|删除|参考)[^\]]*\]")
SKIP_DIRS = {".git", "node_modules", "dist", "build", "target", ".next", "coverage", "__pycache__", "vendor"}
COLUMNS = {
    "需求表": ("编号", "类型", "处理", "需求", "验收"),
    "决策表": ("编号", "状态", "决策或问题", "依据"),
    "任务表": ("编号", "覆盖", "前置", "任务与产物", "可写范围", "验收命令与预期", "状态"),
}
ID_PATTERN = {"需求表": REQ, "决策表": r"D-\d+", "任务表": r"T-\d+"}
ALLOWED = {
    ("需求表", "类型"): {"界面", "非界面"},
    ("需求表", "处理"): {"新增", "修改", "沿用", "延期"},
    ("决策表", "状态"): {"已定", "待定", "阻塞"},
    ("任务表", "状态"): {"待做", "进行中", "完成"},
}
EMPTY = {"", "-", "—", "待定", "待补", "TBD", "TODO"}


def read_sections(path):
    """按二级标题切开，忽略代码块里的标题。"""
    result, title, fence = {}, None, None
    text = re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8-sig"), flags=re.S)
    for line in text.splitlines():
        mark = re.match(r"\s*(`{3,}|~{3,})", line)
        if mark:
            token = mark.group(1)
            if fence is None:
                fence = token
            elif token.startswith(fence) and line.strip() == token:
                fence = None
        elif fence is None and (heading := re.match(r"##\s+(.+?)\s*$", line)):
            title = re.sub(r"（按需）$", "", heading.group(1))
            if title in result:
                raise ValueError(f"「{title}」章节重复")
            result[title] = []
            continue
        if title:
            result[title].append(line)
    return result


def read_table(sections, title, errors):
    columns, rows = COLUMNS[title], {}
    lines = [line.strip() for line in sections.get(title, []) if line.strip().startswith("|")]
    parsed = [[c.strip() for c in re.split(r"(?<!\\)\|", re.sub(r"^\||(?<!\\)\|$", "", line))] for line in lines]
    if not parsed or tuple(parsed[0]) != columns:
        errors.append(f"「{title}」缺失或表头不对，应为：{' | '.join(columns)}")
        return rows
    for cells in parsed[1:]:
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        row_id = cells[0].strip("`")
        if len(cells) != len(columns) or not re.fullmatch(ID_PATTERN[title], row_id):
            errors.append(f"「{title}」这一行编号或列数不对（单元格里的竖线写成 \\|）：{' | '.join(cells)}")
            continue
        if row_id in rows:
            errors.append(f"「{title}」编号重复：{row_id}")
        row = rows[row_id] = dict(zip(columns, cells))
        for name, value in row.items():
            allowed = ALLOWED.get((title, name))
            if allowed and value not in allowed:
                errors.append(f"{row_id} 的「{name}」应为 {'、'.join(sorted(allowed))}，现在是「{value}」")
            elif value in EMPTY and not allowed:
                errors.append(f"{row_id} 的「{name}」没有填")
    return rows


def ids_in(cell):
    return [] if cell == "无" else [t.strip("`") for t in re.split(r"[\s,，、]+", cell) if t]


def report(errors, label, ids):
    if ids:
        errors.append(f"{label}：{', '.join(sorted(ids))}")


def check_map(sections, title, reqs, errors, tasks=None):
    # 去掉文件名，免得 audit_R-001.test.ts 这类路径冒充编号。
    text = re.sub(r"[\w.-]+\.[A-Za-z]\w*", " ", "\n".join(sections.get(title, [])))
    if not text.strip():
        errors.append(f"缺少「{title}」")
        return
    ids = set(REQ_TOKEN.findall(text))
    # 每行只有第一个编号算登记，后面的是联动引用，否则「触发 R-002」会掩盖 R-002 自己漏写。
    listed = {m.group() for line in text.splitlines() if (m := REQ_TOKEN.search(line))}
    report(errors, f"「{title}」漏了需求（每条需求单独一行，编号写在行首）", reqs.keys() - listed)
    report(errors, f"「{title}」有需求表没有的编号", ids - reqs.keys())
    if tasks is not None:
        report(errors, f"「{title}」有任务表没有的任务", set(re.findall(r"(?<![\w-])T-\d+(?![\w-])", text)) - tasks.keys())


def check_need(sections, reqs, prototypes, errors):
    if not any(line.strip() for line in sections.get("目标与边界", [])):
        errors.append("缺少「目标与边界」")
    if not any(line.strip() for line in sections.get("规则与权限", [])):
        errors.append("缺少「规则与权限」（没有特殊要求就写「沿用项目现有规则」）")
    if not reqs:
        errors.append("「需求表」没有需求")
    check_map(sections, "功能地图", reqs, errors)
    if prototypes:
        tagged = set()
        for path in prototypes:
            html = re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S)
            tagged.update(i for value in DATA_REQ.findall(html) for i in value.split())
        ui = {i for i, r in reqs.items() if r["类型"] == "界面" and r["处理"] != "延期"}
        report(errors, "原型里没有标 data-req 的界面需求", ui - tagged)
        report(errors, "原型标了、需求表没有的编号", tagged - reqs.keys())


def check_tree(lines, errors):
    entries = [m.group(1).strip() for line in lines if (m := TREE_LINE.match(line))]
    files = [e for e in entries if not e.split()[0].endswith("/")]
    if not files:
        errors.append("「技术设计」缺少文件树（├── / └──，一行一个文件）")
    for entry in files:
        if not TREE_TAG.search(entry) or re.search(r"[、,，{}]", entry.split()[0]):
            errors.append(f"文件树每行写一个文件并标 [新增]/[修改]/[删除]/[参考]：{entry}")


def check_full(sections, reqs, decisions, tasks, errors):
    """返回可并行的执行波次。"""
    report(errors, "还有阻塞的决策，不能定稿", {i for i, d in decisions.items() if d["状态"] == "阻塞"})
    check_tree(sections.get("技术设计", []), errors)
    check_map(sections, "实现地图", reqs, errors, tasks)
    if not tasks:
        errors.append("「任务表」没有任务")
    covers = {t: set(ids_in(r["覆盖"])) for t, r in tasks.items()}
    needs = {t: set(ids_in(r["前置"])) for t, r in tasks.items()}
    covered, needed = set().union(*covers.values()), set().union(*needs.values())
    todo = {i for i, r in reqs.items() if r["处理"] in {"新增", "修改"}}
    report(errors, "没有任务覆盖的需求", todo - covered)
    report(errors, "任务覆盖了需求表没有的编号", covered - reqs.keys())
    report(errors, "前置任务不存在", needed - tasks.keys())
    report(errors, "既不覆盖需求、也没有任务依赖它", {t for t in tasks if not covers[t]} - needed)

    waves, done, left = [], set(), set(tasks)
    while left:
        ready = {t for t in left if needs[t] & tasks.keys() <= done}
        if not ready:
            report(errors, "任务前置关系有循环，涉及", left)
            break
        waves.append(sorted(ready))
        done |= ready
        left -= ready
    return waves


def check_impl(reqs, roots, errors):
    found, scanned = set(), 0
    for root in roots:
        if not root.exists():
            raise ValueError(f"路径不存在：{root}")
        for f in [root] if root.is_file() else root.rglob("*"):
            # shortcut: 跳过 Markdown 和 2MB 以上文件，免得文档里抄的编号冒充实现；有别的文档格式再加。
            if (not f.is_file() or f.suffix.lower() == ".md" or f.stat().st_size > 2_000_000
                    or SKIP_DIRS & set(f.relative_to(root).parts)):
                continue
            scanned += 1
            found.update(REQ_TOKEN.findall(f.read_text(encoding="utf-8", errors="ignore")))
    if not scanned:
        errors.append("--code 里没有可扫描的文件")
    todo = {i for i, r in reqs.items() if r["处理"] in {"新增", "修改"}}
    report(errors, "代码和测试里找不到的需求（界面加 data-req，非界面写进测试名）", todo - found)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("need", "full", "impl"))
    parser.add_argument("spec", type=Path)
    parser.add_argument("--prototype", type=Path, nargs="+", default=[])
    parser.add_argument("--code", type=Path, nargs="+", default=[])
    args = parser.parse_args()
    if args.stage == "impl" and not args.code:
        parser.error("impl 需要 --code（源码和测试目录）")

    errors, waves = [], []
    try:
        sections = read_sections(args.spec)
        reqs = read_table(sections, "需求表", errors)
        decisions = read_table(sections, "决策表", errors)
        check_need(sections, reqs, args.prototype, errors)
        if args.stage == "full":
            waves = check_full(sections, reqs, decisions, read_table(sections, "任务表", errors), errors)
        elif args.stage == "impl":
            check_impl(reqs, args.code, errors)
    except (OSError, ValueError) as error:
        errors.append(str(error))
    if errors:
        print(f"{args.stage} 核对失败", *errors, sep="\n- ", file=sys.stderr)
        return 1
    print(f"{args.stage} 核对通过：{len(reqs)} 条需求")
    for number, wave in enumerate(waves, 1):
        print(f"  第 {number} 波：{' '.join(wave)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
