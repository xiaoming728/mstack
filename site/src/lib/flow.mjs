// 联动图里每个入口调用哪些技能。共用的技能只画一份，写在先用到它的入口下。tests/site.test.mjs 会拿它和三份 README 的「调用关系」对照。
export const AFTER_BUILD = ["map", "review", "verify"];
export const FLOW = [
  { name: "think", groups: [
    { id: "gaps", by: ["think"], skills: ["reframe", "research"] },
    { id: "shared", by: ["think", "spec"], skills: ["grill", "define", "demo"] },
  ] },
  { name: "spec", groups: [{ id: "write", by: ["spec"], skills: ["unslop"] }] },
  { name: "build", groups: [
    { id: "dev", by: ["build"], skills: ["design", "tdd", "debug", "impact"] },
    { id: "after", by: ["build"], skills: AFTER_BUILD },
  ] },
  { name: "ship", groups: [] },
];
