import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { inline, parseReadme } from "../site/src/lib/readme.mjs";

const root = new URL("../", import.meta.url);
const skills = readdirSync(new URL("skills/", root)).sort();

for (const file of ["README.md", "README.zh-CN.md", "README.zh-TW.md"]) {
  const text = readFileSync(new URL(file, root), "utf8");
  test(`官网能从 ${file} 读全技能、安装命令和入口`, () => {
    const r = parseReadme(text);
    assert.deepEqual(r.groups.flatMap((g) => g.skills.map((s) => s.name)).sort(), skills);
    assert.ok(r.install.every((i) => i.command.includes("mstack")));
  });
}

test("README 缺一节时构建报错", () => assert.throws(() => parseReadme("# mstack"), /README 结构变了/));
test("行内内容先转义再加标签", () => assert.equal(inline("<b> `a` **c**"), "&lt;b&gt; <code>a</code> <strong>c</strong>"));
