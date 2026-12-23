"""python3 tests/spec_check.py：模板示例必须通过，逐项改坏后必须报出对应问题。"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills/spec"
TEMPLATE = (SKILL / "references/template.md").read_text(encoding="utf-8")
GOOD = re.search(r"`{5}markdown\n(.*?)\n`{5}", TEMPLATE, re.S).group(1)
TASK = next(line for line in GOOD.splitlines() if line.startswith("| T-001"))
REQ = next(line for line in GOOD.splitlines() if line.startswith("| R-001"))


def run(stage, text, *extra, files=None):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "spec.md").write_text(text, encoding="utf-8")
        for name, body in (files or {}).items():
            (root / name).write_text(body, encoding="utf-8")
        cmd = [sys.executable, str(SKILL / "scripts/check.py"), stage, "spec.md", *extra]
        p = subprocess.run(cmd, cwd=root, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout + p.stderr


def swap(old, new):
    assert old in GOOD, old
    return GOOD.replace(old, new)


T2 = TASK.replace("T-001", "T-002").replace("| 无 |", "| T-001 |")
MAP = next(line for line in GOOD.splitlines() if "└── R-002（沿用）" in line)
IMPL = next(line for line in GOOD.splitlines() if line.startswith("- R-002 →"))
CASES = [
    ("need", GOOD, [], {}, None),
    ("full", GOOD, [], {}, None),
    ("full", swap(TASK, TASK + "\n" + T2), [], {}, None),
    ("need", GOOD, ["--prototype", "p.html"], {"p.html": '<b data-req="R-001">'}, None),
    ("impl", GOOD, ["--code", "a.ts"], {"a.ts": "test('R-001 清空')"}, None),
    ("need", swap("## 需求表", "## 需求"), [], {}, "「需求表」缺失"),
    ("need", swap(REQ, REQ + "\n" + REQ), [], {}, "编号重复"),
    ("need", swap("| 界面 | 新增 |", "| 界面 | 新建 |"), [], {}, "应为"),
    ("need", swap(REQ, "| R-001 | 界面 | 新增 | 清空 | 待补 |"), [], {}, "没有填"),
    ("need", GOOD, ["--prototype", "p.html"], {"p.html": '<b data-req="R-009">'}, "原型里没有标"),
    ("need", swap("## 规则与权限", "## 规则"), [], {}, "缺少「规则与权限」"),
    ("need", swap("## 功能地图", "## 地图"), [], {}, "缺少「功能地图」"),
    ("need", swap(MAP, ""), [], {}, "「功能地图」漏了需求"),
    ("need", swap(MAP, MAP.replace("R-002", "R-009")), [], {}, "「功能地图」有需求表没有的编号：R-009"),
    ("need", swap(MAP, MAP.replace("R-002", "audit_R-002.py")), [], {}, "「功能地图」漏了需求"),
    ("full", swap("## 实现地图", "## 实现"), [], {}, "缺少「实现地图」"),
    ("full", swap(IMPL, ""), [], {}, "「实现地图」漏了需求"),
    ("full", swap("不受影响 → T-001", "不受影响 → T-009"), [], {}, "「实现地图」有任务表没有的任务：T-009"),
    ("need", swap("| 非界面 | 沿用 |", "| 界面 | 沿用 |"), ["--prototype", "p.html"], {"p.html": '<b data-req="R-001">'}, "原型里没有标"),
    ("full", swap("| 已定 |", "| 阻塞 |"), [], {}, "阻塞的决策"),
    ("full", swap("| T-001 | R-001 |", "| T-001 | R-002 |"), [], {}, "没有任务覆盖"),
    ("full", swap("| R-001 | 无 |", "| R-001 | T-001 |"), [], {}, "循环"),
    ("full", swap("| R-001 | 无 |", "| R-001 | T-009 |"), [], {}, "前置任务不存在"),
    ("full", swap(TASK, TASK + "\n" + T2.replace("| R-001 |", "| 无 |")), [], {}, "也没有任务依赖它"),
    ("full", swap("[修改] 新增", "新增"), [], {}, "文件树每行"),
    ("full", swap(TASK, ""), [], {}, "没有任务"),
    ("impl", GOOD, ["--code", "a.md"], {"a.md": "R-001"}, "没有可扫描的文件"),
    ("impl", GOOD, ["--code", "a.ts"], {"a.ts": "R-0011"}, "找不到的需求"),
]
for number, (stage, text, extra, files, expected) in enumerate(CASES, 1):
    code, output = run(stage, text, *extra, files=files)
    ok = code == 0 if expected is None else code == 1 and expected in output
    assert ok, f"用例 {number}（{stage}，期望 {expected or '通过'}）\n{output}"
print(f"{len(CASES)} 个用例全部通过")
