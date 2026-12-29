import test from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";

const root = new URL("../", import.meta.url);
const skills = readdirSync(new URL("skills/", root), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name).sort();

test("build 只在开发测试通过的独立分支或 worktree 直接写本次功能地图", () => {
  const build = readFileSync(new URL("skills/build/SKILL.md", root), "utf8");
  const checks = build.split("### 3. 整体检查")[1]?.split("### 4.")[0] ?? "";
  const hint = "在 build 整体检查中，开发测试通过后允许独立开发分支或独立 worktree 在当前分支直接创建或更新本次功能地图，其他分支先问用户";
  assert.match(checks, /开发测试通过后[^。]*独立开发分支或独立 worktree[^。]*当前分支[^。]*直接[^。]*`map` 创建或更新本次[^。]*无需再问/, hint);
  assert.match(checks, /其他分支[^。]*先问用户/, hint);
  assert.match(checks, /测试未通过或没跑时不自动写/, "在 build 写明测试未通过或没跑时不自动写地图");
  const map = readFileSync(new URL("skills/map/SKILL.md", root), "utf8");
  assert.match(map, /当前工作目录[^。]*本次[^。]*首次建图/, "map 首次建图也只写当前工作目录中本次涉及的功能");
  assert.match(build, /check\.py impl [^\n]*--code [^\n]*--map /, "写完地图后用 check.py impl --code … --map … 核对");
});

function findUnconditionalMapPrompt(text) {
  const oldGates = [
    /地图留到交付时确认|用户同意用map更新地图|功能地图要你同意|征得同意后用\/?map更新/,
    /(?:询问用户|询问是否|詢問|问你要不要)[^。]{0,30}(?:功能地[图圖]|map同步更新)/,
    /你同意[后後](?:才写|更新功能地[图圖])|verify→问你→map/,
    /asks(?:beforeupdating|whethertoupdate)thefeaturemap|updatesmapifyouagree/i,
  ];
  for (const sentence of text.split(/[。；.!?！？]/)) {
    if (/其他分支|其余分支|其餘分支|on other branches/i.test(sentence)) continue;
    const compact = sentence.replace(/[`\s]/g, "");
    for (const pattern of oldGates) {
      const match = compact.match(pattern);
      if (match) return match[0];
    }
  }
}

test("只拦无条件确认，保留其他分支的确认提示", () => {
  assert.ok(findUnconditionalMapPrompt("交付时询问用户\n是否调用 `map` 同步更新。"));
  assert.ok(findUnconditionalMapPrompt("征得同意后用 `/map` 更新。"));
  assert.equal(findUnconditionalMapPrompt("其他分支先询问用户是否更新功能地图。"), undefined);
});

test("技能、说明和流程图不能恢复所有分支都要先问的旧流程", () => {
  const files = [
    "skills/build/SKILL.md", "skills/map/SKILL.md", "skills/spec/SKILL.md",
    "skills/spec/references/feature-map.md", "skills/show/assets/flow.html",
    "README.md", "README.zh-CN.md", "README.zh-TW.md", "scripts/workflow-svg.mjs",
    "docs/workflow.svg", "docs/workflow.zh-CN.svg", "docs/workflow.zh-TW.svg",
  ];
  for (const file of files) {
    const prompt = findUnconditionalMapPrompt(readFileSync(new URL(file, root), "utf8"));
    assert.ok(!prompt, `${file} 中的「${prompt}」仍要求一律先确认，请按 build 区分独立开发和其他分支`);
  }
});

test("README 的工作流图：三种语言都画全了技能，只能输入命令的标注和 frontmatter 一致", () => {
  const manual = skills.filter((s) => /^disable-model-invocation: true$/m.test(readFileSync(new URL(`skills/${s}/SKILL.md`, root), "utf8")));
  for (const f of ["workflow.svg", "workflow.zh-CN.svg", "workflow.zh-TW.svg"]) {
    const svg = readFileSync(new URL(`docs/${f}`, root), "utf8");
    const hint = `${f} 过期：改 scripts/workflow-svg.mjs 后运行 node scripts/workflow-svg.mjs`;
    assert.deepEqual([...svg.matchAll(/data-skill="([^"]+)"/g)].map((m) => m[1]).sort(), skills, hint);
    assert.deepEqual([...svg.matchAll(/\/mstack:([a-z]+)</g)].map((m) => m[1]).sort(), manual, hint);
  }
});
