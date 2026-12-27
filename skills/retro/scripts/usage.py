#!/usr/bin/env python3
"""按统一口径统计技能使用。用法：usage.py [事件.jsonl] --since 起点 --until 终点，不带文件时读标准输入。
事件格式和口径见 references/usage.md。只读输入、只写标准输出。成功退出 0，输入有错退出 2。"""
import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

KINDS = ("load", "action", "claim", "mention", "result")
TIERS = ("used", "loaded_only", "claim_only", "failed_only", "mentioned_only")


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(2)


def moment(text):
    """带时区的时刻；缺失或没写时区返回 None，写错则抛 ValueError。"""
    if text is None:
        return None
    if not isinstance(text, str):
        raise ValueError(text)
    value = datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text)
    return value if value.utcoffset() is not None else None


def read(text):
    sessions, events = {}, []
    for no, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError:
            fail(f"第 {no} 行不是合法 JSON")
        if not isinstance(item, dict):
            fail(f"第 {no} 行要是一个 JSON 对象")
        kind = item.get("kind")
        if kind != "session" and kind not in KINDS:
            fail(f"第 {no} 行的 kind 不认识：{kind}，只能是 session、{'、'.join(KINDS)}")
        for key in ("session", "source") if kind == "session" else ("session", "id", "skill"):
            if not isinstance(item.get(key), str) or not item[key].strip():
                fail(f"第 {no} 行缺少 {key}")
        for key in ("root", "parent") if kind == "session" else ("turn", "version"):
            if item.get(key) is not None and (not isinstance(item[key], str) or not item[key].strip()):
                fail(f"第 {no} 行的 {key} 要写成非空字符串")
        if kind == "session":
            if sessions.setdefault(item["session"], item) != item:
                fail(f"第 {no} 行的会话 {item['session']} 和前面写的不一致，核对来源和父会话")
            continue
        try:
            when = moment(item.get("time"))
        except ValueError:
            fail(f"第 {no} 行的 time 不是 ISO 8601 时间：{item.get('time')}")
        events.append({**item, "no": no, "when": when})
    return sessions, events


def lineage(sessions, name):
    """返回（主会话 / 子会话 / 不明，根任务，层数）。根任务查不到时为 None。"""
    first = sessions.get(name, {})
    relation = "unknown" if "parent" not in first else "main" if first["parent"] is None else "child"
    seen = {}
    root = first.get("root")
    while True:
        if name in seen:
            fail(f"会话的父子关系成了循环：{' → '.join([*seen, name])}")
        seen[name] = None
        item = sessions.get(name, {})
        root = root or item.get("root")
        if "parent" not in item:
            return relation, root, len(seen)
        if item["parent"] is None:
            return relation, root or name, len(seen)
        name = item["parent"]


def latest(events):
    """时刻最晚的那些记录。同刻的都留下，不替它们排先后。"""
    when = max((e["when"] for e in events), default=None)
    return [e for e in events if e["when"] == when]


def use_by_turn(cell):
    """每轮的（首次使用时刻，作准的使用记录）。有操作以最后的操作为准；只有说明以首次说明为准，收尾复述不算又用了一次。"""
    turns = {}
    for kind in ("action", "claim"):
        for e in cell[kind]:
            if kind == "action" or e["body"]:
                turns.setdefault(e.get("turn"), {"action": [], "claim": []})[kind].append(e)
    used = {}
    for turn, found in turns.items():
        first = min(e["when"] for e in found["action"] + found["claim"])
        used[turn] = (first, latest(found["action"]) or [e for e in found["claim"] if e["when"] == first])
    return used


def body_for(known, event):
    """返回（版本，使用时是否有正文，和加载的先后是否分不清）。known 是本轮的（原件时刻，进入本会话的时刻，版本）。"""
    when, version = event["when"], event.get("version")
    # 说明和拒读可以出现在本轮首次成功读取之前。不能用后来的安装版本倒推较早的操作。
    early = event["kind"] in ("claim", "load")
    before = [b for b in known if b[1] < when]
    tied = [b for b in known if b[1] == when]
    if version or (event["kind"] == "load" and event["ok"]):
        version = version or "unknown"
        has = version in {b[2] for b in (known if early else before)}
        return version, has, event["kind"] == "action" and not has and version in {b[2] for b in tied}
    # 最近一次读到的可能是哪些版本；None 表示可能还没读到。
    newest = max(before)[0] if before else None
    possible = {b[2] for b in before + tied if newest is None or b[0] >= newest}
    if not before and not early:
        possible.add(None)
    if not possible and known:
        first_time = min(known)[:2]
        possible = {b[2] for b in known if b[:2] == first_time}
    if len(possible) > 1:
        return "unknown", None not in possible, True
    version = next(iter(possible), None)
    return version or "unknown", version is not None, False


def tier_for(cell, used):
    if used:
        return "used"
    if any(e["ok"] for e in cell["load"]):
        return "loaded_only"
    if cell["claim"]:
        return "claim_only"
    if cell["load"]:
        return "failed_only"
    if cell["mention"]:
        return "mentioned_only"
    return None


def count(sessions, events, since, until):
    gaps = {}

    def gap(reason, event):
        gaps.setdefault(reason, set()).add(event["id"])

    kin = {name: lineage(sessions, name) for name in {*sessions, *(e["session"] for e in events)}}

    def rank(event):
        return (event["when"] is None, event["when"] or since, kin[event["session"]][2], event["session"])

    def same(event):
        return (sessions.get(event["session"], {}).get("source"), event["id"], event["kind"], event["skill"])

    # 编号只在同一来源中有意义。副本归最早的那份，时间相同时归更靠近根的会话。
    kept = {}
    for e in events:
        key = same(e)
        old = kept.setdefault(key, e)
        if any(old.get(k) != e.get(k) for k in ("version", "ok")):
            fail(f"第 {e['no']} 行和第 {old['no']} 行编号相同（{e['id']}）但内容不同，编号在会话内才唯一的要加上会话编号")
        if rank(e) < rank(old):
            kept[key] = e
    for e in events:
        origin = kept[same(e)]
        if e["when"] and since <= e["when"] < until and rank(e)[:3] == rank(origin)[:3] and (
            (e["session"], e.get("turn")) != (origin["session"], origin.get("turn"))
        ):
            gap("copy_origin_unknown", e)

    # 分支会话里的副本能证明它继承了正文，但先后按原件的时间排。原会话里的副本不是又读了一次。
    bodies = defaultdict(set)
    for e in events:
        if e["kind"] != "load" or e.get("ok") is not True or not e["when"] or e["when"] >= until:
            continue
        origin = kept[same(e)]
        if e is not origin and e["session"] == origin["session"]:
            continue
        scope = (e["session"], e["skill"], e.get("turn"))
        bodies[scope].add((origin["when"], e["when"], e.get("version") or "unknown"))

    cells = defaultdict(lambda: {k: [] for k in KINDS})
    days = defaultdict(lambda: {"sessions": set(), "tasks": set(), "by_session": {"main": 0, "child": 0, "unknown": 0}})
    outside = 0
    for e in kept.values():
        if not e["when"]:
            gap("time_unknown", e)
            continue
        if not since <= e["when"] < until:
            outside += 1
            continue
        if e["kind"] in ("action", "claim", "result") and (
            not isinstance(e.get("evidence"), str) or not e["evidence"].strip()
        ):
            gap("evidence_missing", e)
            continue
        if e["kind"] == "load" and not isinstance(e.get("ok"), bool):
            gap("load_unconfirmed", e)
            continue
        version, body, unclear = body_for(bodies.get((e["session"], e["skill"], e.get("turn")), []), e)
        if unclear:
            gap("load_order_unknown", e)
        cells[e["session"], e["skill"], version][e["kind"]].append({**e, "body": body})
        if e["kind"] == "load" and e["ok"]:
            day = e["when"].astimezone(since.tzinfo).date().isoformat()
            bucket = days[day]
            relation, root, _ = kin[e["session"]]
            bucket["by_session"][relation] += 1
            bucket["sessions"].add(e["session"])
            if root is not None:
                bucket["tasks"].add(root)

    rows, tasks = {}, {}
    for (session, skill, version), cell in sorted(cells.items()):
        relation, root, _ = kin[session]
        loads = sum(e["ok"] for e in cell["load"])
        used = use_by_turn(cell)
        tier = tier_for(cell, used)
        if tier != "used":
            for e in cell["result"]:
                gap("result_without_use", e)
        if tier is None:
            continue
        key = (sessions.get(session, {}).get("source", "unknown"), skill, version)
        row = rows.setdefault(key, {
            "source": key[0], "skill": skill, "version": version,
            "sessions": {t: {"main": 0, "child": 0, "unknown": 0} for t in TIERS},
            "loads": 0, "loaded": 0, "failed_reads": 0, "tasks_used": 0, "task_unknown": 0, "used_without_body": 0,
            "results": {"pass": 0, "fail": 0, "unverified": 0, "pass_rate": None},
            "used_evidence": [],
        })
        row["sessions"][tier][relation] += 1
        row["loads"] += loads
        row["loaded"] += bool(loads)
        row["failed_reads"] += sum(not e["ok"] for e in cell["load"])
        if tier != "used":
            continue
        row["task_unknown"] += root is None
        if root is not None:
            tasks.setdefault(key, set()).add(root)
            row["tasks_used"] = len(tasks[key])
        proofs = latest([e for _, found in used.values() for e in found])
        checks = {e.get("turn"): [] for e in proofs}
        for e in cell["result"]:
            turn = e.get("turn")
            first, found = used.get(turn, (None, None))
            if first is None or e["when"] < first:
                gap("result_without_use", e)
                continue
            if turn not in checks or e["when"] < found[0]["when"]:
                continue
            if e["when"] == found[0]["when"]:
                gap("result_order_unknown", e)
                continue
            if not isinstance(e.get("ok"), bool):
                gap("result_unconfirmed", e)
            checks[turn].append(e)
        outcomes = set()
        for found in map(latest, checks.values()):
            oks = {e["ok"] if isinstance(e.get("ok"), bool) else None for e in found}
            if {True, False} <= oks:
                for e in found:
                    gap("result_order_unknown", e)
            outcomes.add(oks.pop() if len(oks) == 1 else None)
        # 几轮使用同刻、分不清哪轮在后时，结论一致才算数。
        if len(outcomes) > 1 or len({e["body"] for e in proofs}) > 1:
            for e in proofs:
                gap("use_order_unknown", e)
        last = outcomes.pop() if len(outcomes) == 1 else None
        row["used_without_body"] += not all(e["body"] for e in proofs)
        results = row["results"]
        results["pass" if last is True else "fail" if last is False else "unverified"] += 1
        checked = results["pass"] + results["fail"]
        results["pass_rate"] = f"{results['pass']}/{checked}" if checked else None
        row["used_evidence"] += [{"session": session, "id": i} for i in sorted(e["id"] for e in proofs)]

    return {
        "window": {"since": since.isoformat(), "until": until.isoformat()},
        "empty": not rows,
        "events": {"duplicates_removed": len(events) - len(kept), "outside_window": outside},
        "daily": [
            {"date": day, "loads": sum(b["by_session"].values()), "sessions": len(b["sessions"]),
             "tasks": len(b["tasks"]), "by_session": b["by_session"]}
            for day, b in sorted(days.items())
        ],
        "rows": [rows[k] for k in sorted(rows)],
        "gaps": [{"reason": r, "count": len(ids), "ids": sorted(ids)} for r, ids in sorted(gaps.items())],
    }


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?")
    parser.add_argument("--since", required=True)
    parser.add_argument("--until", required=True)
    args = parser.parse_args()
    try:
        since, until = moment(args.since), moment(args.until)
    except ValueError:
        fail("--since 和 --until 要写成 ISO 8601 时间，如 2026-01-10T00:00:00+08:00")
    if since is None or until is None:
        fail("--since 和 --until 要带时区，如 2026-01-10T00:00:00+08:00")
    if since >= until:
        fail("--since 要早于 --until")
    try:
        text = (Path(args.file).read_bytes() if args.file else sys.stdin.buffer.read()).decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        fail(f"读不了输入：{e}")
    print(json.dumps(count(*read(text), since, until), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
