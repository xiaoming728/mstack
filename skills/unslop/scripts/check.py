#!/usr/bin/env python3
"""找出固定写法的 AI 腔。用法：check.py [文件...]，不带文件时读标准输入。
有"必改"项退出 1，只有"看一下"或没有问题退出 0，文件读不了或内容为空退出 2。规则编号对应 SKILL.md。"""
import re
import sys
from pathlib import Path

MUST = [
    (16, r"—+|(?<!\d)–|–(?!\d)", "破折号改成逗号、句号或冒号"),
    (14, r"值得(?:注意|一提|强调)的是|需要(?:指出|注意|强调)的是|综上所述|总而言之|众所周知|毋庸置疑|不难(?:发现|看出)|在当今|随着[^，。\n]{1,20}的(?:不断|快速|持续|飞速|蓬勃)?发展", "过渡空话，删掉直接说"),
    (15, r"希望[^，。\n]{0,12}对(?:你|您|大家)[^，。\n]{0,4}帮助|如(?:果您?|果你|)有(?:任何|其他)[^，。\n]{0,6}(?:问题|疑问)|(?i:hope this helps|let me know if|great question)", "客套话，删掉"),
    (8, r"不(?:仅仅|仅|只|单)是?[^。；\n]{1,40}?[，,]\s*(?:更是|更|而且|还是)", "直接说重点，别先垫一句"),
    (13, r"赋能|抓手|颗粒度|组合拳|保驾护航|添砖加瓦|(?i:\bdelv(?:e|es|ing)\b|\bleverag(?:e|es|ing)\b|\bshowcas(?:e|es|ing)\b|\bseamless(?:ly)?\b|\butiliz(?:e|es|ing)\b)", "换成实际做的事"),
]
MAYBE = [
    (8, r"(?:不是|并非)[^。；\n]{1,30}?而是", "读者真会误解时才保留"),
    (2, r"显著|大幅|极大|极其|全方位|多维度|全面提升|至关重要|(?i:\bcrucial\b|\bpivotal\b)", "给出数字或具体变化"),
    (4, r"专家(?:普遍)?(?:认为|指出)|业内(?:人士)?(?:普遍)?认为|(?:研究|数据)(?:表明|显示)|(?i:experts (?:say|believe)|studies show)", "写出是谁、哪份资料"),
    (9, r"(?:对[^，。\n]{1,20})?进行(?!中)了?[\u4e00-\u9fff]{2}", "直接用动词"),
    (13, r"底座|闭环|打通|沉淀|心智|链路|生态位|无缝|深度融合", "能换成普通词就换"),
    (18, r"[\U0001F300-\U0001FAFF\u2728\u2705\u2B50\u26A1]", "装饰用的删掉"),
]


def blank(m):
    """用空格占位，保住行号和列位置。"""
    return re.sub(r"[^\n]", " ", m.group())


def prose(text):
    """去掉不该检查的部分：frontmatter、代码、链接地址、引用的原话。"""
    text = re.sub(r"\A---\n.*?\n---(?=\n|\Z)", blank, text, flags=re.S)
    text = re.sub(r"^( {0,3})(`{3,}|~{3,}).*?(?:^ {0,3}\2[`~]*[ \t]*$|\Z)", blank, text, flags=re.S | re.M)
    text = re.sub(r"(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)", blank, text)
    text = re.sub(r"<!--.*?-->", blank, text, flags=re.S)
    text = re.sub(r"(?<=\]\()[^)\n]*|https?://[^\s)>\]，。；]+", blank, text)
    text = re.sub(r"“[^”\n]*”|「[^」\n]*」|\"[^\"\n]*\"", blank, text)
    text = re.sub(r"^ {0,3}>.*$", blank, text, flags=re.M)
    return re.sub(r"(?<=\|)[ \t]*[—–]+[ \t]*(?=\|)", blank, text)  # 表格里表示"无"的单元格


def scan(text):
    body = prose(text.replace("\r\n", "\n"))
    found = []
    for level, rules in (("必改", MUST), ("看一下", MAYBE)):
        for number, pattern, hint in rules:
            for m in re.finditer(pattern, body):
                found.append((body.count("\n", 0, m.start()) + 1, level, number, m.group().strip(), hint))
    for m in re.finditer(r"\*\*([^*\n]{2,12}?)[：:]?\*\*[：:]?\s*\1", body):
        found.append((body.count("\n", 0, m.start()) + 1, "必改", 17, m.group(), "标签和正文重复"))
    return sorted(found)


def main(argv):
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    try:
        sources = [(p, Path(p).read_text(encoding="utf-8-sig")) for p in argv] or [("标准输入", sys.stdin.read())]
    except (OSError, UnicodeDecodeError) as e:
        print(f"读不了：{e}", file=sys.stderr)
        return 2
    must = 0
    for name, text in sources:
        if not text.strip():
            print(f"{name} 是空的，没有检查任何内容", file=sys.stderr)
            return 2
        found = scan(text)
        must += sum(f[1] == "必改" for f in found)
        for line, level, number, hit, hint in found:
            print(f"{name}:{line} [{level}] 规则 {number}：{hit[:40]}（{hint}）")
    print(f"必改 {must} 处" if must else "没有必改项。脚本只认得固定写法，仍要通读一遍")
    return 1 if must else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
