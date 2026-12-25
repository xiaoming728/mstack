import test from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";

const root = new URL("../", import.meta.url);
const skills = readdirSync(new URL("skills/", root), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name).sort();

test("README 的工作流图：三种语言都画全了技能，只能输入命令的标注和 frontmatter 一致", () => {
  const manual = skills.filter((s) => /^disable-model-invocation: true$/m.test(readFileSync(new URL(`skills/${s}/SKILL.md`, root), "utf8")));
  for (const f of ["workflow.svg", "workflow.zh-CN.svg", "workflow.zh-TW.svg"]) {
    const svg = readFileSync(new URL(`docs/${f}`, root), "utf8");
    const hint = `${f} 过期：改 scripts/workflow-svg.mjs 后运行 node scripts/workflow-svg.mjs`;
    assert.deepEqual([...svg.matchAll(/data-skill="([^"]+)"/g)].map((m) => m[1]).sort(), skills, hint);
    assert.deepEqual([...svg.matchAll(/\/mstack:([a-z]+)</g)].map((m) => m[1]).sort(), manual, hint);
  }
});
