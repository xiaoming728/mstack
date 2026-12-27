// retro 跨会话统计脚本的回归用例。样本全是编的，预期数按 skills/retro/references/usage.md 的口径手算。
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const path = (rel) => fileURLToPath(new URL(`../skills/retro/${rel}`, import.meta.url));
const [cmd, ...args] = process.platform === "win32" ? ["py", "-3"] : ["python3"];
const SINCE = "2026-01-10T00:00:00+08:00";
const UNTIL = "2026-01-13T00:00:00+08:00";

const run = (input, since = SINCE, until = UNTIL) =>
  spawnSync(cmd, [...args, path("scripts/usage.py"), "--since", since, "--until", until], { input, encoding: "utf8" });
const count = (...records) => {
  const r = run(records.map((x) => JSON.stringify(x)).join("\n"));
  assert.equal(r.status, 0, `${r.error ?? ""}${r.stderr}`);
  return JSON.parse(r.stdout);
};
const at = (hour) => `2026-01-11T${String(hour).padStart(2, "0")}:00:00+08:00`;
const main = (session, extra) => ({ kind: "session", source: "a", session, parent: null, ...extra });
const child = (session, parent, extra) => ({ kind: "session", source: "a", session, parent, ...extra });
let n = 0;
const event = (kind, session, skill, hour, extra) => ({ kind, session, skill, id: `e${++n}`, time: at(hour), ...extra });
const load = (session, skill, hour, extra) => event("load", session, skill, hour, { ok: true, version: "p@1", ...extra });
const seen = (kind, session, skill, hour, extra) => event(kind, session, skill, hour, { evidence: "记录里的\u2028那一步", ...extra });
const row = (out, skill, version = "p@1", source = "a") => out.rows.find((r) => r.skill === skill && r.version === version && r.source === source);
const by = (main = 0, child = 0, unknown = 0) => ({ main, child, unknown });
const gaps = (out) => Object.fromEntries(out.gaps.map((g) => [g.reason, g.count]));

test("R-001 引用带出 ship 正文但没有执行：只算加载，不算使用，也没有通过率", () => {
  const ship = row(count(main("s1"), child("s2", "s1"), load("s2", "ship", 1)), "ship");
  assert.deepEqual(ship.sessions.loaded_only, by(0, 1));
  assert.deepEqual(ship.sessions.used, by());
  assert.equal(ship.tasks_used, 0);
  assert.equal(ship.results.pass_rate, null);
});

test("R-001 推荐和提到：不算加载，也不算使用", () => {
  const r = row(count(main("s1"), event("mention", "s1", "guard", 1), event("mention", "s1", "guard", 2)), "guard", "unknown");
  assert.deepEqual(r.sessions.mentioned_only, by(1));
  assert.deepEqual(r.sessions.used, by());
  assert.equal(r.loaded, 0);
});

test("R-001 拒读后换入口读成功：只计一次加载和一次使用，失败次数单列", () => {
  const out = count(main("s1"), load("s1", "debug", 1, { ok: false, version: undefined }), load("s1", "debug", 2), load("s1", "debug", 3), seen("action", "s1", "debug", 4), seen("action", "s1", "debug", 5));
  assert.equal(out.rows.length, 1);
  const r = row(out, "debug");
  assert.equal(r.loaded, 1);
  assert.equal(r.failed_reads, 1);
  assert.deepEqual(r.sessions.used, by(1));
});

test("R-001 一直读不到正文：不算加载", () => {
  const r = row(count(main("s1"), load("s1", "debug", 1, { ok: false, version: undefined })), "debug", "unknown");
  assert.equal(r.loaded, 0);
  assert.deepEqual(r.sessions.failed_only, by(1));
});

test("R-001 impact 没有注入记录，但有说明并读到了正文：算使用；只有说明的不算", () => {
  const out = count(main("s1"), main("s2"), seen("claim", "s1", "impact", 1), load("s1", "impact", 2), seen("claim", "s2", "impact", 1));
  assert.deepEqual(row(out, "impact").sessions.used, by(1));
  assert.deepEqual(row(out, "impact").results, { pass: 0, fail: 0, unverified: 1, pass_rate: null });
  assert.deepEqual(row(out, "impact", "unknown").sessions.claim_only, by(1));
});

test("R-001 有实际操作但没找到加载记录：算使用，并标出缺加载", () => {
  const r = row(count(main("s1"), seen("action", "s1", "map", 1)), "map", "unknown");
  assert.deepEqual(r.sessions.used, by(1));
  assert.equal(r.used_without_body, 1);
  assert.equal(r.loaded, 0);
});

test("R-001 副本去重：重复导出和分支会话带来的旧记录只算原会话，分支自己的使用照算", () => {
  const first = load("s1", "spec", 1);
  const copy = { ...first, session: "s0", time: at(3) }; // 分支时改写了时间，会话名排在前面也不能抢走归属
  const own = seen("claim", "s0", "spec", 4);
  const records = [main("s1"), child("s0", "s1"), first, copy, own];
  const out = count(...records, ...records);
  const r = row(out, "spec");
  assert.equal(out.events.duplicates_removed, 4);
  assert.equal(r.loaded, 1);
  assert.deepEqual(r.sessions.loaded_only, by(1));
  assert.deepEqual(r.sessions.used, by(0, 1));
  assert.deepEqual(count(...[...records].reverse()), count(...records));
});

test("R-001 时间窗按带时区的时刻比较，含起点不含终点；窗口前读过的正文能证明窗口内的使用", () => {
  const out = count(
    main("s1"), main("s2"), main("s3"), main("s4"),
    load("s1", "think", 0, { time: "2026-01-09T16:00:00Z" }),
    load("s2", "think", 0, { time: "2026-01-13T00:00:00+08:00" }),
    load("s3", "think", 0, { time: "2026-01-11T09:00:00" }),
    load("s4", "think", 0, { time: "2026-01-09T10:00:00+08:00" }),
    seen("claim", "s4", "think", 1),
  );
  const r = row(out, "think");
  assert.equal(r.loaded, 1);
  assert.deepEqual(r.sessions.loaded_only, by(1));
  assert.deepEqual(r.sessions.used, by(1));
  assert.equal(out.events.outside_window, 2);
  assert.deepEqual(gaps(out), { time_unknown: 1 });
});

test("R-001 主会话、子会话分开计，同一根任务只算一个任务，关系不明的单列", () => {
  const use = (s) => seen("action", s, "review", 1);
  const out = count(
    main("s1"), child("s2", "s1"), child("s3", "s2"), main("s4", { root: "s1" }), main("s5"), { kind: "session", source: "a", session: "s6" },
    ...["s1", "s2", "s3", "s4", "s5", "s6"].map(use),
  );
  const r = row(out, "review", "unknown");
  assert.deepEqual(r.sessions.used, by(3, 2, 1));
  assert.equal(r.tasks_used, 2);
  assert.equal(r.task_unknown, 1);
});

test("R-001 同名技能按来源和版本分行，会话中途换版后旧版的使用不算到新版", () => {
  const out = count(
    main("s1"), main("s2", { source: "b" }),
    load("s1", "browse", 1, { version: "p@1" }), seen("action", "s1", "browse", 2),
    load("s1", "browse", 3, { version: "p@2" }),
    load("s2", "browse", 1, { version: "p@2" }), seen("action", "s2", "browse", 2),
  );
  assert.equal(out.rows.length, 3);
  assert.deepEqual(row(out, "browse", "p@1").sessions.used, by(1));
  assert.deepEqual(row(out, "browse", "p@2").sessions, { ...row(out, "browse", "p@2").sessions, used: by(), loaded_only: by(1) });
  assert.deepEqual(row(out, "browse", "p@2", "b").sessions.used, by(1));
});

test("R-001 结果看最后一次核对，没核对过的算未验证，不进通过率", () => {
  const out = count(
    main("s1"), main("s2"), main("s3"), main("s4"),
    ...["s1", "s2", "s3"].flatMap((s) => [load(s, "build", 1), seen("action", s, "build", 2)]),
    seen("result", "s1", "build", 3, { ok: false }), seen("result", "s1", "build", 4, { ok: true }),
    seen("result", "s2", "build", 3, { ok: false }),
    load("s4", "build", 1), seen("result", "s4", "build", 3, { ok: true }),
  );
  assert.deepEqual(row(out, "build").results, { pass: 1, fail: 1, unverified: 1, pass_rate: "1/2" });
  assert.deepEqual(gaps(out), { result_without_use: 1 });
});

test("R-001 说不出依据的操作和没确认读到正文的加载：列为缺口，不计数", () => {
  const out = count(main("s1"), event("action", "s1", "demo", 1), load("s1", "demo", 2, { ok: undefined }), seen("claim", "s1", "demo", 3, { evidence: " " }));
  assert.deepEqual(out.rows, []);
  assert.deepEqual(gaps(out), { evidence_missing: 2, load_unconfirmed: 1 });
});

test("R-001 空样本：明说没有记录，不给通过率", () => {
  for (const out of [count(), count(main("s1")), count(main("s1"), load("s1", "spec", 1, { time: "2025-12-01T00:00:00Z" }))]) {
    assert.equal(out.empty, true);
    assert.deepEqual(out.rows, []);
    assert.doesNotMatch(JSON.stringify(out), /pass_rate/);
  }
});

test("R-001 输入有问题时报错退出，不给出错的数", () => {
  const lines = (...xs) => xs.map((x) => (typeof x === "string" ? x : JSON.stringify(x))).join("\n");
  const same = load("s1", "spec", 1);
  const cases = [
    [lines(main("s1"), "{坏"), /第 2 行/],
    [lines(event("used", "s1", "spec", 1)), /第 1 行.*kind/],
    [lines({ ...same, id: undefined }), /第 1 行.*id/],
    [lines(same, { ...same, version: "p@2" }), /第 2 行.*编号/],
    [lines(main("s1"), child("s1", "s2")), /第 2 行.*s1/],
    [lines(child("s1", "s2"), child("s2", "s1"), same), /循环/],
  ];
  for (const [input, message] of cases) {
    const r = run(input);
    assert.equal(r.status, 2, `${input}\n${r.stdout}`);
    assert.match(r.stderr, message);
    assert.equal(r.stdout, "");
  }
  assert.match(run("", "2026-01-10", UNTIL).stderr, /时区/);
  assert.match(run("", UNTIL, SINCE).stderr, /早于/);
});

test("R-001 说明文档里的示例能直接跑，得到文档写的结果", () => {
  const doc = readFileSync(path("references/usage.md"), "utf8");
  const r = run(doc.match(/```jsonl\r?\n([\s\S]*?)```/)[1]);
  assert.equal(r.status, 0, r.stderr);
  const out = JSON.parse(r.stdout);
  assert.deepEqual(row(out, "impact", "mstack@0.6.1", "claude-code").sessions.used, by(1));
  assert.deepEqual(row(out, "ship", "mstack@0.6.1", "claude-code").sessions.loaded_only, by(0, 1));
  assert.deepEqual(gaps(out), {});
});

test("R-001 retro 在两端都只能手动启动", () => {
  assert.match(readFileSync(path("SKILL.md"), "utf8"), /^disable-model-invocation: true$/m);
  assert.match(readFileSync(path("agents/openai.yaml"), "utf8"), /^\s+allow_implicit_invocation: false$/m);
});

test("R-001 分日统计正文进入次数，与覆盖会话、任务组数分开，跨来源同编号不互相吞掉", () => {
  const first = load("root", "verify", 1, { id: "r", time: "2026-01-10T16:00:00Z" });
  const out = count(
    main("root"), child("side", "root"), main("other", { source: "b" }),
    first, { ...first, session: "side" }, { ...first, session: "other" },
    load("root", "verify", 2), load("side", "verify", 4),
    load("side", "verify", 5, { ok: false }),
    seen("action", "root", "verify", 6),
    load("root", "verify", 1, { time: "2026-01-11T16:01:00Z" }),
  );
  assert.equal(out.events.duplicates_removed, 1);
  assert.deepEqual(out.daily, [
    { date: "2026-01-11", loads: 4, sessions: 3, tasks: 2, by_session: by(3, 1) },
    { date: "2026-01-12", loads: 1, sessions: 1, tasks: 1, by_session: by(1) },
  ]);
  assert.equal(row(out, "verify").loads, 4);
  assert.equal(row(out, "verify").loaded, 2);
});

test("R-001 引用和说明不跨轮拼成使用记录，更早的核对不能替后来动作验收", () => {
  const out = count(
    main("task"),
    load("task", "ship", 1, { turn: "reference" }),
    seen("claim", "task", "ship", 2, { turn: "later" }),
    seen("result", "task", "spec", 3, { ok: true }),
    seen("action", "task", "spec", 4),
    seen("action", "task", "review", 5, { evidence: {} }),
  );
  assert.deepEqual(row(out, "ship").sessions.used, by());
  assert.deepEqual(row(out, "spec", "unknown").results, { pass: 0, fail: 0, unverified: 1, pass_rate: null });
  assert.equal(out.rows.some(r => r.skill === "review"), false);
  assert.equal(gaps(out).evidence_missing, 1);
});

test("R-001 关系和版本类型错误时指出行号，不抛内部异常", () => {
  for (const item of [main("a", { parent: {} }), main("a", { root: [] }), load("a", "spec", 2, { version: [] })]) {
    const r = run(JSON.stringify(item));
    assert.equal(r.status, 2);
    assert.match(r.stderr, /第 1 行/);
    assert.doesNotMatch(r.stderr, /Traceback/);
  }
});

test("R-001 新一轮有正文和用途说明时，不沿用上一轮的成功结果", () => {
  const use = (kind, turn, hour, extra) => seen(kind, "s", "spec", hour, { turn, version: "p@1", ...extra });
  const out = count(
    main("s"), use("action", "one", 1), use("result", "one", 2, { ok: true }),
    load("s", "spec", 3, { turn: "two" }), use("claim", "two", 4, { id: "second" }),
    use("claim", "three", 5, { id: "unsupported" }),
  );
  const r = row(out, "spec");
  assert.deepEqual(r.results, { pass: 0, fail: 0, unverified: 1, pass_rate: null });
  assert.deepEqual(r.used_evidence, [{ session: "s", id: "second" }]);
  assert.deepEqual(out.gaps, []);
});

test("R-001 标注根任务后仍检查父子循环，同一时刻的副本归原会话", () => {
  const invalid = child("s", "s", { root: "g" });
  assert.equal(run(JSON.stringify(invalid)).status, 2);
  const original = load("z", "browse", 2);
  const out = count(main("z", { root: "g" }), child("a", "z", { root: "g" }), original, { ...original, session: "a" });
  assert.deepEqual(row(out, "browse").sessions.loaded_only, by(1));
});

test("R-001 换版后又出现旧版加载的副本：操作仍算新版，分支继承的正文也按原件时间排先后", () => {
  const old = load("s", "browse", 1, { id: "a", turn: "t" });
  const renewed = load("s", "browse", 2, { id: "b", turn: "t", version: "p@2" });
  const act = (session) => seen("action", session, "browse", 5, { turn: "t" });
  const same = count(main("s"), old, renewed, { ...old, time: at(3) }, act("s"));
  assert.deepEqual(row(same, "browse", "p@1").sessions.used, by());
  assert.deepEqual(row(same, "browse", "p@2").sessions.used, by(1));
  assert.equal(same.events.duplicates_removed, 1);

  // 分支自己没有读过，只有两份改写了时间且顺序颠倒的副本。
  const fork = count(main("s"), child("f", "s"), old, renewed, { ...renewed, session: "f", time: at(3) }, { ...old, session: "f", time: at(4) }, act("f"));
  assert.deepEqual(row(fork, "browse", "p@2").sessions.used, by(0, 1));
  assert.equal(row(fork, "browse", "p@2").used_without_body, 0);
  assert.deepEqual(row(fork, "browse", "p@1").sessions.used, by());
});

test("R-001 同一会话的副本标成另一轮时，不能给那一轮的说明当正文", () => {
  const first = load("s", "ship", 1, { turn: "one" });
  const out = count(main("s"), first, { ...first, turn: "two", time: at(2) }, seen("claim", "s", "ship", 3, { turn: "two" }));
  assert.deepEqual(row(out, "ship").sessions.used, by());
  assert.deepEqual(row(out, "ship", "unknown").sessions.claim_only, by(1));
});

// 换编号、换行序都不该改变统计。返回每种写法的结果，去掉编号本身。
const anyOrder = (ids, make) => {
  const strip = (out) => ({ ...out, rows: out.rows.map(({ used_evidence, ...r }) => r), gaps: gaps(out) });
  const outs = [ids, [...ids].reverse()].flatMap((order) => {
    const records = make(...order);
    return [count(...records), count(...[...records].reverse())];
  }).map(strip);
  for (const out of outs) assert.deepEqual(out, outs[0]);
  return outs[0];
};
const unverified = { pass: 0, fail: 0, unverified: 1, pass_rate: null };
const passed = { pass: 1, fail: 0, unverified: 0, pass_rate: "1/1" };

test("R-001 同一时刻的核对有过有不过：按未验证并列缺口，编号不能决定胜负", () => {
  const make = (a, b, second) => [main("s"), load("s", "build", 1), seen("action", "s", "build", 2),
    seen("result", "s", "build", 3, { id: a, ok: true }), seen("result", "s", "build", 3, { id: b, ok: second })];
  for (const ids of [["e9", "e10"], ["e09", "e10"]]) {
    const out = anyOrder(ids, (a, b) => make(a, b, false));
    assert.deepEqual(row(out, "build").results, unverified);
    assert.deepEqual(out.gaps, { result_order_unknown: 2 });
  }
  const agreed = anyOrder(["e9", "e10"], (a, b) => make(a, b, true));
  assert.deepEqual(row(agreed, "build").results, passed);
  assert.deepEqual(agreed.gaps, {});
});

test("R-001 操作和核对同一时刻：分不清谁先，不算通过", () => {
  const out = count(main("s"), load("s", "build", 1), seen("action", "s", "build", 2), seen("result", "s", "build", 2, { ok: true }));
  assert.deepEqual(row(out, "build").results, unverified);
  assert.deepEqual(gaps(out), { result_order_unknown: 1 });
});

test("R-001 两轮操作同一时刻：结果不一致时按未验证并列缺口，一致时照常算", () => {
  const make = (a, b, ...checked) => [main("s"), ...["one", "two"].map((turn) => load("s", "build", 1, { turn })),
    seen("action", "s", "build", 2, { id: a, turn: "one" }), seen("action", "s", "build", 2, { id: b, turn: "two" }),
    ...checked.map((turn) => seen("result", "s", "build", 3, { turn, ok: true }))];
  const split = anyOrder(["e9", "e10"], (a, b) => make(a, b, "one"));
  assert.deepEqual(row(split, "build").results, unverified);
  assert.deepEqual(split.gaps, { use_order_unknown: 2 });
  const agreed = anyOrder(["e9", "e10"], (a, b) => make(a, b, "one", "two"));
  assert.deepEqual(row(agreed, "build").results, passed);
  assert.deepEqual(agreed.gaps, {});
});

test("R-001 同一时刻读到两个版本：后面的使用算版本不明并列缺口，不挑一个版本", () => {
  for (const kind of ["action", "claim"]) {
    const out = anyOrder(["p@1", "p@2"], (a, b) => [main("s"), load("s", "browse", 1, { version: a }), load("s", "browse", 1, { version: b }), seen(kind, "s", "browse", 2)]);
    assert.deepEqual(row(out, "browse", "unknown").sessions.used, by(1));
    assert.equal(row(out, "browse", "unknown").used_without_body, 0);
    for (const v of ["p@1", "p@2"]) assert.deepEqual(row(out, "browse", v).sessions.loaded_only, by(1));
    assert.deepEqual(out.gaps, { load_order_unknown: 1 });
  }
  const swap = count(main("s"), load("s", "browse", 1), load("s", "browse", 2, { version: "p@2" }), seen("action", "s", "browse", 2));
  assert.deepEqual(row(swap, "browse", "unknown").sessions.used, by(1));
  assert.deepEqual(gaps(swap), { load_order_unknown: 1 });
});

test("R-001 几份副本时间和层级都一样：列出分不清原件的缺口", () => {
  const first = load("a", "spec", 1);
  const out = count(main("root"), child("a", "root"), child("b", "root"), first, { ...first, session: "b" });
  assert.equal(row(out, "spec").loads, 1);
  assert.deepEqual(gaps(out), { copy_origin_unknown: 1 });
});

test("R-001 同一轮核对通过后又复述用了什么技能：仍算通过", () => {
  const out = count(main("s"), seen("claim", "s", "impact", 1), load("s", "impact", 2), seen("result", "s", "impact", 3, { ok: true }), seen("claim", "s", "impact", 4));
  assert.deepEqual(row(out, "impact").results, passed);
  assert.deepEqual(gaps(out), {});
});

test("R-001 核对之后又有操作，或后一次核对没写结论：算未验证，缺口不张冠李戴", () => {
  const start = () => [main("s"), load("s", "build", 1), seen("action", "s", "build", 2), seen("result", "s", "build", 3, { ok: true })];
  const again = count(...start(), seen("action", "s", "build", 4));
  assert.deepEqual(row(again, "build").results, unverified);
  assert.deepEqual(gaps(again), {});
  const vague = count(...start(), seen("result", "s", "build", 4));
  assert.deepEqual(row(vague, "build").results, unverified);
  assert.deepEqual(gaps(vague), { result_unconfirmed: 1 });
});

test("R-001 先操作后读到正文：标出操作时没有正文；先说明后读到的不标", () => {
  for (const version of ["p@1", undefined]) {
    const late = (kind) => row(count(main("s"), seen(kind, "s", "map", 1, { version }), load("s", "map", 2, { version })), "map", version ?? "unknown");
    assert.deepEqual(late("action").sessions.used, by(1));
    assert.equal(late("action").used_without_body, 1);
    assert.deepEqual(late("claim").sessions.used, by(1));
    assert.equal(late("claim").used_without_body, 0);
  }
  const tied = count(main("s"), seen("action", "s", "map", 1, { version: "p@1" }), load("s", "map", 1));
  assert.equal(row(tied, "map").used_without_body, 1);
  assert.deepEqual(gaps(tied), { load_order_unknown: 1 });
});
