// unslop 检查脚本的回归用例。
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const script = fileURLToPath(new URL("../skills/unslop/scripts/check.py", import.meta.url));
const [cmd, ...args] = process.platform === "win32" ? ["py", "-3"] : ["python3"];
const run = (input, ...files) => {
  const r = spawnSync(cmd, [...args, script, ...files], { input, encoding: "utf8" });
  return { status: r.status, out: `${r.stdout}${r.stderr}` };
};

test("unslop：每条必改规则都能报出来，并指对行号", () => {
  const cases = [
    ["这个功能很快——真的", 16],
    ["综上所述，可以上线", 14],
    ["随着业务的不断发展，要改", 14],
    ["希望以上内容对你有所帮助", 15],
    ["如果您有任何问题，请联系", 15],
    ["它不仅支持导出，更是一次升级", 8],
    ["为团队赋能", 13],
    ["We leverage the cache", 13],
    ["**性能**：性能提升了", 17],
  ];
  for (const [text, rule] of cases) {
    const r = run(`第一行没问题\n${text}\n`);
    assert.equal(r.status, 1, `${text}\n${r.out}`);
    assert.match(r.out, new RegExp(`:2 \\[必改\\] 规则 ${rule}：`), `${text}\n${r.out}`);
  }
});

test("unslop：代码、链接、原话、数字区间和空单元格不报", () => {
  const text = [
    "---", "name: a—b", "---",
    "```sh", "echo 赋能——抓手", "```",
    "命令 `leverage --all`，见 [文档](https://a.com/leverage—x)，耗时 3–5 秒。",
    "用户说“综上所述”，任务进行中的不算。",
    "> 原文：为团队赋能",
    "| 甲 | — |",
  ].join("\n");
  const r = run(text);
  assert.equal(r.status, 0, r.out);
  assert.doesNotMatch(r.out, /\[/, r.out);
});

test("unslop：拿不准的只提示，不算失败", () => {
  const r = run("效率显著提升，我们对数据进行了清洗。");
  assert.equal(r.status, 0, r.out);
  assert.match(r.out, /规则 2：/);
  assert.match(r.out, /规则 9：/);
});

test("unslop：空内容和读不了的文件不能算通过", () => {
  assert.equal(run(" \n").status, 2);
  assert.equal(run("", "不存在.md").status, 2);
});
