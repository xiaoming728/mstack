// mstack 结构检查的回归测试：零依赖，用 node --test 运行。
// 每个用例把仓库骨架复制到系统临时目录再改动，不改动仓库本身，也不在仓库里留下任何 skill。
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { cpSync, mkdtempSync, mkdirSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { check, checkDescription, checkName, parseFrontmatter } from "../scripts/check.mjs";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");

function copyRepo() {
  const dir = mkdtempSync(join(tmpdir(), "mstack-check-"));
  for (const p of ["skills", "plugin.json", ".claude-plugin", "package.json", "CHANGELOG.md"]) cpSync(join(ROOT, p), join(dir, p), { recursive: true });
  return dir;
}

function withCopy(fn) {
  const dir = copyRepo();
  try {
    return fn(dir);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

test("当前仓库：结构和清单有效", () => {
  const r = check(ROOT);
  assert.deepEqual(r.errors, []);
  assert.equal(r.ok, true);
});

test("skills/ 为空目录时通过，skill 数为 0（合法空集）", () =>
  withCopy((dir) => {
    rmSync(join(dir, "skills"), { recursive: true });
    mkdirSync(join(dir, "skills"));
    const r = check(dir);
    assert.deepEqual(r.errors, []);
    assert.deepEqual(r.skills, []);
  }));

test("SKILL.md 或 README 的链接断了时失败", () =>
  withCopy((dir) => {
    rmSync(join(dir, "skills/spec/references/feature-map.md"));
    writeFileSync(join(dir, "README.md"), "[旧名](skills/old/SKILL.md) [外部](https://a.com/x) [段落](#快速-start) [旧段落](#没有)\n\n## 快速 Start！\n");
    const { errors } = check(dir);
    assert.ok(errors.includes("skills/map/SKILL.md 的链接指向不存在的文件：../spec/references/feature-map.md"), errors.join("\n"));
    assert.ok(errors.includes("skills/spec/SKILL.md 的链接指向不存在的文件：references/feature-map.md"));
    assert.deepEqual(errors.filter((e) => e.startsWith("README.md ")), ["README.md 的页内链接找不到对应标题：#没有", "README.md 的链接指向不存在的文件：skills/old/SKILL.md"]);
  }));

for (const file of ["plugin.json", ".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", "package.json"]) {
  for (const literal of ["null", "false", "[]", "1"]) {
    test(`${file} 是 JSON 字面量 ${literal} 时失败`, () =>
      withCopy((dir) => {
        writeFileSync(join(dir, file), literal);
        const r = check(dir);
        assert.equal(r.ok, false);
        assert.ok(r.errors.some((e) => e.includes(`${file} 的顶层必须是 JSON 对象`)));
      }));
  }
}

test("缺少 package.json 或其中的 verify 脚本时失败", () =>
  withCopy((dir) => {
    writeFileSync(join(dir, "package.json"), JSON.stringify({ scripts: { check: "x", test: "x" } }));
    assert.ok(check(dir).errors.some((e) => e.includes("scripts.verify")));
    rmSync(join(dir, "package.json"));
    assert.ok(check(dir).errors.some((e) => e.includes("缺少 package.json")));
  }));

test("缺少 skills/ 目录时失败", () =>
  withCopy((dir) => {
    rmSync(join(dir, "skills"), { recursive: true });
    const r = check(dir);
    assert.equal(r.ok, false);
    assert.ok(r.errors.some((e) => e.includes("skills/")));
  }));

test("缺少根目录 plugin.json 时失败", () =>
  withCopy((dir) => {
    rmSync(join(dir, "plugin.json"));
    assert.ok(check(dir).errors.some((e) => e.includes("缺少 plugin.json")));
  }));

test("清单不是合法 JSON 时失败", () =>
  withCopy((dir) => {
    writeFileSync(join(dir, ".claude-plugin", "marketplace.json"), "{");
    assert.ok(check(dir).errors.some((e) => e.includes("不是合法 JSON")));
  }));

test("两份 plugin.json 不一致时失败", () =>
  withCopy((dir) => {
    writeFileSync(join(dir, ".claude-plugin", "plugin.json"), JSON.stringify({ name: "other", version: "0.0.0" }));
    assert.ok(check(dir).errors.some((e) => e.includes("不一致")));
  }));

test("skills/ 下的目录缺少 SKILL.md 时失败，且不计入 skill 数", () =>
  withCopy((dir) => {
    mkdirSync(join(dir, "skills", "broken"));
    const r = check(dir);
    assert.equal(r.ok, false);
    assert.deepEqual(r.skills, check(ROOT).skills);
    assert.ok(r.errors.some((e) => e.includes("skills/broken/SKILL.md 不存在")));
  }));

test("SKILL.md 没有 frontmatter 时失败", () =>
  withCopy((dir) => {
    mkdirSync(join(dir, "skills", "broken"));
    writeFileSync(join(dir, "skills", "broken", "SKILL.md"), "# no frontmatter\n");
    assert.ok(check(dir).errors.some((e) => e.includes("缺少 YAML frontmatter")));
  }));

test("只能手动启动的设置在 Claude Code 和 Codex 两端不一致时失败", () =>
  withCopy((dir) => {
    rmSync(join(dir, "skills/ship/agents/openai.yaml"));
    cpSync(join(dir, "skills/arena/agents"), join(dir, "skills/verify/agents"), { recursive: true });
    const { errors } = check(dir);
    assert.equal(errors.length, 2, errors.join("\n"));
    assert.ok(errors.some((e) => e.startsWith("skills/ship/SKILL.md 设了")));
    assert.ok(errors.some((e) => e.startsWith("skills/verify/agents/openai.yaml 设了")));
  }));

test("SKILL.md 提到不存在的技能命令时失败", () =>
  withCopy((dir) => {
    const path = join(dir, "skills/spec/SKILL.md");
    writeFileSync(path, readFileSync(path, "utf8") + "\n先跑 `/wayfinder` 或 `/mstack:old`，再跑 `/mstack:ship`。\n");
    const errors = check(dir).errors.filter((e) => e.includes("提到的命令"));
    assert.deepEqual(errors.map((e) => e.match(/\/([a-z]+) 不是/)[1]), ["wayfinder", "old"]);
  }));

test("版本号不同步或更新日志缺当前版本时失败", () =>
  withCopy((dir) => {
    writeFileSync(join(dir, "package.json"), readFileSync(join(dir, "package.json"), "utf8").replace(/"version": "[^"]+"/, '"version": "9.9.9"'));
    writeFileSync(join(dir, "CHANGELOG.md"), "# 更新日志\n");
    const { errors } = check(dir);
    assert.equal(errors.length, 2, errors.join("\n"));
    assert.ok(errors.some((e) => e.startsWith("package.json 的 version 9.9.9")));
    assert.ok(errors.some((e) => e.startsWith("CHANGELOG.md 缺少当前版本")));
  }));

test("从软链接路径运行时也会真正检查", () =>
  withCopy((dir) => {
    symlinkSync(ROOT, join(dir, "link"), "junction");
    const r = spawnSync(process.execPath, [join(dir, "link", "scripts", "check.mjs")], { encoding: "utf8" });
    assert.equal(r.status, 0);
    assert.match(r.stdout, /检查通过/);
  }));

test("name 规则", () => {
  assert.equal(checkName("a-b1"), null);
  for (const bad of ["", "A", "-a", "a-", "a--b", "a_b", "x".repeat(65)]) assert.notEqual(checkName(bad), null, bad);
});

test("description 规则", () => {
  assert.equal(checkDescription("x"), null);
  assert.notEqual(checkDescription(""), null);
  assert.notEqual(checkDescription("x".repeat(1025)), null);
});

test("frontmatter 解析支持单行值、引号和 >- 多行块", () => {
  const fm = parseFrontmatter('---\nname: "a-b"\ndescription: >-\n  first line\n  second line\n---\nbody\n');
  assert.equal(fm.name, "a-b");
  assert.equal(fm.description, "first line second line");
  assert.equal(parseFrontmatter("no frontmatter"), null);
});
