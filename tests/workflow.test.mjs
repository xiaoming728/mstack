import test from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { FLOW } from "../site/src/lib/flow.mjs";

const root = new URL("../", import.meta.url);
const skills = readdirSync(new URL("skills/", root), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name).sort();

test("build 只在开发测试通过的独立分支或 worktree 直接写本次功能地图", () => {
  const build = readFileSync(new URL("skills/build/SKILL.md", root), "utf8");
  const checks = build.split("### 3. 整体检查")[1]?.split("### 4.")[0] ?? "";
  const hint = "在 build 整体检查中，开发测试通过后允许独立开发分支或独立 worktree 在当前分支直接创建或更新本次功能地图，其他分支先问用户";
  assert.match(checks, /^若用户可感知的功能有变动，列出受影响的功能地图文件。/m, "build 应对用户可感知的功能变动列出受影响的地图");
  assert.ok(checks.includes("开发测试通过后，在本次任务的独立开发分支或独立 worktree 中，可在当前分支直接用 `map` 创建或更新本次涉及的功能地图，无需再问。"), hint);
  assert.ok(checks.includes("其他分支或无法确认是否独立时，先问用户，获准再写。"), hint);
  assert.match(checks, /测试未通过或没跑时不自动写/, "在 build 写明测试未通过或没跑时不自动写地图");
  const map = readFileSync(new URL("skills/map/SKILL.md", root), "utf8");
  assert.ok(map.includes("只在当前工作目录同步本次涉及的功能和索引，首次建图也按这个范围写。"), "map 首次建图也只写当前工作目录中本次涉及的功能");
  assert.doesNotMatch(map, /(?:^|。)小项目写全/m, "仅用户要求全项目建图时才写全小项目");
  assert.match(checks, /check\.py impl [^\n]*--code [^\n]*--map /, "写完地图后用 check.py impl --code … --map … 核对");
  assert.ok(checks.includes("把已改的地图一起交给审查和验收。"), "build 交审时应包含已改的功能地图");
});

test("三语 README 和 show 的手机、桌面说明分别写明其他分支先问", () => {
  const rules = [
    ["README.md", "Once tests pass on a dedicated development branch or in a dedicated worktree, `map` can create or update the affected entries on the current branch without asking. On other branches, `build` asks first."],
    ["README.zh-CN.md", "开发测试通过后，独立开发分支或独立 worktree 可直接用 `map` 在当前分支创建或更新本次涉及的功能地图。其他分支先问你。"],
    ["README.zh-TW.md", "開發測試通過後，獨立開發分支或獨立 worktree 可直接用 `map` 在目前分支建立或更新這次涉及的功能地圖。其他分支先問你。"],
  ];
  for (const [file, rule] of rules) {
    const line = readFileSync(new URL(file, root), "utf8").split("\n").find(line => line.startsWith("- **`build`**"));
    assert.ok(line?.includes(rule), `${file} 的 build 调用关系应写明：${rule}`);
  }
  const flow = readFileSync(new URL("skills/show/assets/flow.html", root), "utf8");
  assert.match(flow, /class="m-step-desc">开发测试通过后，独立开发分支或独立 worktree 可直接写，其他分支先问你。<\/p>/, "show 手机步骤应写明其他分支先问");
  assert.match(flow, /<p>开发测试通过后，独立开发分支或独立 worktree 可在当前分支直接创建或更新本次涉及的功能地图。其他分支先问你。<\/p>/, "show 规则卡应写明其他分支先问");
});

function findMapConflict(text) {
  const oldGates = [
    /地图留到交付时确认|用户同意用map更新地图|功能地图要你同意|征得同意后用\/?map更新/,
    /(?:询问用户|询问是否|詢問|问你要不要)[^。]{0,30}(?:功能地[图圖]|map同步更新)/,
    /你同意[后後](?:才写|更新功能地[图圖])|verify→问你→map/,
    /asks(?:beforeupdating|whethertoupdate)thefeaturemap|updatesmapifyouagree/i,
  ];
  for (const sentence of text.split(/[。；.!?！？]/)) {
    const compact = sentence.replace(/[`\s]/g, "");
    const branch = compact.search(/其他分支|其余分支|其餘分支|默认分支|共享分支|onotherbranches/i);
    if (branch >= 0) {
      if (/无需先问|不用问|也可以直接写|也直接写|可直接写/.test(compact.slice(branch))) return compact.slice(branch);
      continue;
    }
    for (const pattern of oldGates) {
      const match = compact.match(pattern);
      if (match) return match[0];
    }
  }
}

test("只拦无条件确认，保留其他分支的确认提示", () => {
  assert.ok(findMapConflict("交付时询问用户\n是否调用 `map` 同步更新。"));
  assert.ok(findMapConflict("征得同意后用 `/map` 更新。"));
  assert.ok(findMapConflict("其他分支无需先问用户，直接写。"));
  assert.ok(findMapConflict("默认分支上也可以直接写，不用问。"));
  assert.equal(findMapConflict("其他分支先询问用户是否更新功能地图。"), undefined);
  assert.equal(findMapConflict("在默认分支上，先询问用户是否更新功能地图。"), undefined);
  assert.equal(findMapConflict("独立 worktree 可直接写，其他分支先问你。"), undefined);
});

test("技能、说明和流程图不能恢复所有分支都要先问的旧流程", () => {
  const files = [
    "skills/build/SKILL.md", "skills/map/SKILL.md", "skills/spec/SKILL.md",
    "skills/spec/references/feature-map.md", "skills/show/assets/flow.html",
    "README.md", "README.zh-CN.md", "README.zh-TW.md", "scripts/workflow-svg.mjs",
    "docs/workflow.svg", "docs/workflow.zh-CN.svg", "docs/workflow.zh-TW.svg",
  ];
  for (const file of files) {
    const prompt = findMapConflict(readFileSync(new URL(file, root), "utf8"));
    assert.ok(!prompt, `${file} 中的「${prompt}」与 build 冲突，请区分独立开发和其他分支`);
  }
});

const afterBuild = ["map", "review", "verify"];
test("官网和 show 的桌面、手机流程图都在审查和验收前处理地图", () => {
  const group = FLOW.find((step) => step.name === "build").groups.find((group) => group.id === "after");
  assert.deepEqual(group.skills, afterBuild, "请在 site/src/lib/flow.mjs 中把 map 放到 review 前");
  const flow = readFileSync(new URL("skills/show/assets/flow.html", root), "utf8");
  const order = ["build", ...afterBuild];
  for (const [i, name] of afterBuild.entries()) {
    assert.ok(flow.includes(`data-nodes="${order[i]},${name}"`), `请在 show 流程图中连接 ${order[i]} → ${name}`);
  }
  assert.deepEqual([...flow.matchAll(/class="m-step-name">\d+ · (\w+)/g)].map(m => m[1]).slice(2), order);
});

test("README 的工作流图：三种语言都画全了技能，只能输入命令的标注和 frontmatter 一致", () => {
  const manual = skills.filter((s) => /^disable-model-invocation: true$/m.test(readFileSync(new URL(`skills/${s}/SKILL.md`, root), "utf8")));
  for (const f of ["workflow.svg", "workflow.zh-CN.svg", "workflow.zh-TW.svg"]) {
    const svg = readFileSync(new URL(`docs/${f}`, root), "utf8");
    const hint = `${f} 过期：改 scripts/workflow-svg.mjs 后运行 node scripts/workflow-svg.mjs`;
    assert.deepEqual([...svg.matchAll(/data-skill="(map|review|verify)"/g)].map(m => m[1]), afterBuild, hint);
    assert.deepEqual([...svg.matchAll(/data-skill="([^"]+)"/g)].map((m) => m[1]).sort(), skills, hint);
    assert.deepEqual([...svg.matchAll(/\/mstack:([a-z]+)</g)].map((m) => m[1]).sort(), manual, hint);
  }
});
