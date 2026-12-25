import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { FLOW } from "../site/src/lib/flow.mjs";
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

for (const file of ["README.md", "README.zh-CN.md", "README.zh-TW.md"]) {
  test(`官网联动图和 ${file} 的调用关系一致`, () => {
    const text = readFileSync(new URL(file, root), "utf8").replace(/\r\n/g, "\n");
    for (const { name } of FLOW) {
      if (name === "ship") continue;
      const lines = [...text.matchAll(new RegExp(`^- \\*\\*\`${name}\`\\*\\*(.*)$`, "gm"))];
      assert.equal(lines.length, 1, `${file} 里应当只有一行写 ${name} 的调用关系`);
      const said = new Set([...lines[0][1].matchAll(/`([a-z-]+)`/g)].map((m) => m[1]).filter((s) => !FLOW.some((f) => f.name === s)));
      // spec 只读取 map 维护的功能地图，不调用它，图上不画。
      if (name === "spec") said.delete("map");
      const drawn = FLOW.flatMap((f) => f.groups).filter((g) => g.by.includes(name)).flatMap((g) => g.skills);
      assert.deepEqual(drawn.sort(), [...said].sort(), `改 site/src/lib/flow.mjs，让 ${name} 和 ${file} 一致`);
    }
  });
}
