#!/usr/bin/env node
// 生成 README 用的工作流图：docs/workflow{,.zh-CN,.zh-TW}.svg。改了技能的用法或调用关系，改下面的文字再跑 node scripts/workflow-svg.mjs。
import { writeFileSync } from "node:fs";
import { AFTER_BUILD } from "../site/src/lib/flow.mjs";

// 每个技能：[什么时候用、做什么, 平时怎么说]。CMD 里的只能输入命令启动。
const CMD = new Set(["ship", "arena", "swarm", "retro"]);
const CALLS = { debug: "tdd", demo: "browse", show: "browse", verify: "browse", retro: "guard" };
const STEPS = ["think", "spec", "build", "ship"];
const T = {
  "zh-CN": {
    title: "mstack：从一个想法，到等你合并的 PR", sub: "平时记住 think、spec、build 三个入口，其余技能由它们按需调用，也可以单独叫。",
    say: "平常说话就能用", type: "只能输入命令", read: "供 spec 用", calls: "会用", cmd: "输入", ok: ["你拍板", "你确认方案", "你输入命令"], out: "产出：",
    think: ["定方向", "“这个值不值得做？”", "一个能拍板的方案"], spec: ["写清楚", "“写份 spec，拆成任务”", "spec.md"],
    build: ["做出来", "“按 spec 开始做”", "验收过的代码"], ship: ["送到发版前", "", "等你合并的 PR"],
    p1: "缺什么就用什么", p2: "写的时候按需用", p3: "开发中按需用", p4: "做完依次走", p5: "ship 做什么", p6: "随时单独用，不必走流程",
    shared: "和 think 共用，用法同上", shipDo: ["合入集成分支  →  写发版清单  →  提 PR", "停在等你合并这一步：不合并发版分支，也不部署"],
    s: { reframe: ["说得出感觉，说不出要什么", "“我不知道这叫什么”"], research: ["查事实、现状和历史原因", "“当初为什么这么改”"], grill: ["有几个决定只能你做", "“追问我，问清楚”"],
      define: ["概念或数字口径没定", "“这个指标怎么算”"], demo: ["看文字判断不了，要试", "“做几版原型看看”"], unslop: ["交稿前去掉 AI 腔", "“改得像人写的”"],
      design: ["先定接口和数据结构", "“比较两种架构”"], tdd: ["先写会失败的测试，再写代码", "“先写测试再改”"], debug: ["先复现，再找根因、修复", "“查一下为什么报错”"], impact: ["查改动会弄坏哪里", "“这样改安全吗”"],
      review: ["审代码，只留有证据的", "“review 这个分支”"], verify: ["对照需求，真的跑一遍", "“帮我验收”"], map: ["创建或更新功能地图", "“更新功能地图”"],
      show: ["把流程、改动画出来", "“画出来给我看”"], browse: ["操作真实浏览器", "“打开网页点一下”"], guard: ["把反复犯的错做成检查", "“上次说过又犯了”"],
      retro: ["复盘，给规则瘦身", ""], arena: ["几份方案比稿，融成一份", ""], swarm: ["拆成几路同时做", ""] } },
  "zh-TW": {
    title: "mstack：從一個想法，到等你合併的 PR", sub: "平時記住 think、spec、build 三個入口，其餘技能由它們按需呼叫，也可以單獨叫。",
    say: "平常說話就能用", type: "只能輸入指令", read: "供 spec 用", calls: "會用", cmd: "輸入", ok: ["你拍板", "你確認方案", "你輸入指令"], out: "產出：",
    think: ["定方向", "「這個值不值得做？」", "一個能拍板的方案"], spec: ["寫清楚", "「寫份 spec，拆成任務」", "spec.md"],
    build: ["做出來", "「照 spec 開始做」", "驗收過的程式碼"], ship: ["送到發版前", "", "等你合併的 PR"],
    p1: "缺什麼就用什麼", p2: "寫的時候按需用", p3: "開發中按需用", p4: "做完依序走", p5: "ship 做什麼", p6: "隨時單獨用，不必走流程",
    shared: "和 think 共用，用法同上", shipDo: ["合入整合分支  →  寫發版清單  →  提 PR", "停在等你合併這一步：不合併發版分支，也不部署"],
    s: { reframe: ["說得出感覺，說不出要什麼", "「我不知道這叫什麼」"], research: ["查事實、現況和歷史原因", "「當初為什麼這樣做」"], grill: ["有幾個決定只能你做", "「追問我，問清楚」"],
      define: ["概念或數字口徑沒定", "「這個指標怎麼算」"], demo: ["看文字判斷不了，要試", "「做幾版原型看看」"], unslop: ["交稿前去掉 AI 腔", "「改得像人寫的」"],
      design: ["先定介面和資料結構", "「比較兩種架構」"], tdd: ["先寫會失敗的測試，再寫程式", "「先寫測試再改」"], debug: ["先重現，再找根因、修復", "「查一下為什麼報錯」"], impact: ["查改動會弄壞哪裡", "「這樣改安全嗎」"],
      review: ["審程式碼，只留有證據的", "「review 這個分支」"], verify: ["對照需求，真的跑一遍", "「幫我驗收」"], map: ["建立或更新功能地圖", "「更新功能地圖」"],
      show: ["把流程、改動畫出來", "「畫出來給我看」"], browse: ["操作真實瀏覽器", "「打開網頁點一下」"], guard: ["把反覆犯的錯做成檢查", "「上次說過又犯了」"],
      retro: ["回顧，幫規則瘦身", ""], arena: ["幾份方案比稿，融成一份", ""], swarm: ["拆成幾路同時做", ""] } },
  en: {
    title: "mstack: from an idea to a PR ready for you to merge", sub: "Remember think, spec, and build. They call the other skills when needed, or you can use any skill on its own.",
    say: "Just ask", type: "Command only", read: "read by spec", calls: "uses", cmd: "Type", ok: ["You decide", "You approve", "You run it"], out: "Output: ",
    think: ["Decide", "“Is this worth building?”", "a plan to approve"], spec: ["Define", "“Write a spec, split tasks”", "spec.md"],
    build: ["Implement", "“Start building the spec”", "verified code"], ship: ["Prepare release", "", "a PR to merge"],
    p1: "Fills whatever is missing", p2: "While writing, as needed", p3: "While coding, as needed", p4: "Then, in order", p5: "What ship does", p6: "Use on its own, any time",
    shared: "shared with think, used the same way", shipDo: ["Merge to integration branch  →  release checklist  →  open PR", "Stops there: never merges the release branch, never deploys"],
    s: { reframe: ["Names a vague feeling", "“What is this called?”"], research: ["Finds facts and history", "“Why was it built so?”"], grill: ["Asks what only you decide", "“Grill me on this”"],
      define: ["Settles terms and metrics", "“How is this counted?”"], demo: ["Lets you try it first", "“Mock up a few options”"], unslop: ["Removes AI tone", "“Make it sound human”"],
      design: ["Sets interfaces and data first", "“Compare two designs”"], tdd: ["Failing test first, then code", "“Write the test first”"], debug: ["Reproduces, finds cause, fixes", "“Why is this failing?”"], impact: ["Finds what a change breaks", "“Is this change safe?”"],
      review: ["Keeps proven issues only", "“Review this branch”"], verify: ["Runs it against the spec", "“Is it really done?”"], map: ["Creates or updates maps", "“Update the map”"],
      show: ["Draws flows and changes", "“Draw this for me”"], browse: ["Drives a real browser", "“Click through this site”"], guard: ["Turns mistakes into checks", "“You did it again”"],
      retro: ["Reviews work, trims rules", ""], arena: ["Rival drafts, one result", ""], swarm: ["Splits work, runs at once", ""] } },
};

const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
const SANS = `system-ui, -apple-system, 'Segoe UI', 'PingFang SC', 'PingFang TC', 'Microsoft YaHei', 'Microsoft JhengHei', sans-serif`;
const MONO = `ui-monospace, SFMono-Regular, Consolas, 'PingFang SC', 'Microsoft YaHei', monospace`;

function draw(lang) {
  const t = T[lang], o = [];
  const text = (x, y, s, c, a = "") => o.push(`<text x="${x}" y="${y}" class="${c}"${a}>${esc(s)}</text>`);
  const rect = (x, y, w, h, c, r = 9) => o.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" class="${c}"/>`);
  const line = (d, c = "main") => o.push(`<path d="${d}" class="line ${c}" marker-end="url(#${c})"/>`);
  // 动画：一轮 12 秒，四步各 3 秒。只叠加高亮框和圆点，文字从不隐藏；关掉动画就是静态图。
  const hl = (x, y, w, h, r, at, c = "") => o.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" class="hl ${c}" style="animation-delay:${at}s"/>`);
  const dot = (x, y, c, at) => o.push(`<circle cx="${x}" cy="${y}" r="4.5" class="dot ${c}" style="animation-delay:${at}s"/>`);
  const card = (id, x, y, w) => {
    const [what, say] = t.s[id], cmd = CMD.has(id);
    o.push(`<g data-skill="${id}">`); rect(x, y, w, 76, cmd ? "card cmd" : "card");
    text(x + 12, y + 23, id, "name");
    const tag = id === "map" ? t.read : CALLS[id] && `${t.calls} ${CALLS[id]}`;
    if (tag) text(x + w - 12, y + 22, tag, "calls", ` text-anchor="end"`);
    text(x + 12, y + 44, what, "what"); text(x + 12, y + 64, cmd ? `${t.cmd} /mstack:${id}` : say, cmd ? "say type" : "say"); o.push("</g>");
  };
  const stage = (id, y, h) => {
    const [role, say, out] = t[id], cmd = CMD.has(id), m = y + h / 2;
    o.push(`<g data-skill="${id}">`); rect(24, y, 224, h, cmd ? "stage cmd" : "stage", 12);
    text(40, m - 26, id, "big"); text(40, m - 4, role, "role"); text(40, m + 18, cmd ? `${t.cmd} /mstack:${id}` : say, cmd ? "say type" : "say");
    text(40, m + 42, t.out + out, "out"); o.push("</g>");
    const at = 3 * STEPS.indexOf(id); hl(24, y, 224, h, 12, at, cmd ? "amber" : ""); hl(272, y, 664, h, 12, at + 0.7, "soft"); dot(250, m, "right", at + 0.3);
  };
  const panel = (y, h, label) => { rect(272, y, 664, h, "panel", 12); text(288, y + 24, label, "label"); line(`M248 ${y + h / 2}H268`, "help"); };
  const next = (y, label, i) => { line(`M136 ${y}V${y + 40}`); rect(150, y + 9, 98, 24, "gate", 12); text(199, y + 25, label, "gateText", ` text-anchor="middle"`); hl(150, y + 9, 98, 24, 12, 3 * i + 2.1, "amber brief"); dot(136, y + 2, "down", 3 * i + 2.4); };
  const X3 = [288, 501, 714], W3 = 206, X2 = [288, 608], W2 = 312;

  text(24, 46, t.title, "h1"); text(24, 72, t.sub, "sub");
  rect(24, 88, 16, 12, "card", 3); text(46, 99, t.say, "sub"); rect(196, 88, 16, 12, "card cmd", 3); text(218, 99, t.type, "sub");

  let y = 118;
  stage("think", y, 208); panel(y, 208, t.p1);
  ["reframe", "research", "grill"].forEach((s, i) => card(s, X3[i], y + 36, W3)); ["define", "demo"].forEach((s, i) => card(s, X3[i], y + 120, W3));
  next(y + 208, t.ok[0], 0); y += 252;
  stage("spec", y, 124); panel(y, 124, t.p2); card("unslop", X3[0], y + 36, W3);
  rect(X3[1], y + 36, 419, 76, "ghost"); text(X3[1] + 12, y + 68, "grill · define · demo", "name"); text(X3[1] + 12, y + 90, t.shared, "what");
  next(y + 124, t.ok[1], 1); y += 168;
  stage("build", y, 322); panel(y, 322, t.p3);
  ["design", "tdd", "debug", "impact"].forEach((s, i) => card(s, X2[i % 2], y + 36 + 84 * (i >> 1), W2));
  text(288, y + 222, t.p4, "label");
  // 三张卡之间留 24 的空隙放箭头
  AFTER_BUILD.forEach((s, i) => { card(s, 288 + 218 * i, y + 234, 196); hl(288 + 218 * i, y + 234, 196, 76, 9, 7 + 0.5 * i, "brief"); if (i) line(`M${266 + 218 * i} ${y + 272}h18`); });
  next(y + 322, t.ok[2], 2); y += 366;
  stage("ship", y, 124); panel(y, 124, t.p5); text(288, y + 62, t.shipDo[0], "step"); text(288, y + 90, t.shipDo[1], "what");
  y += 148;
  rect(24, y, 912, 212, "panel", 12); text(40, y + 24, t.p6, "label");
  ["show", "browse", "guard", "arena", "swarm", "retro"].forEach((s, i) => card(s, 40 + 296 * (i % 3), y + 36 + 84 * (i > 2 ? 1 : 0), 288));
  const H = y + 236;

  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 ${H}" width="960" height="${H}" role="img" aria-labelledby="t d" lang="${lang}">
<title id="t">${esc(t.title)}</title><desc id="d">think → spec → build → ship. ${esc(t.sub)}</desc>
<style>
text{font-family:${SANS};fill:#1e293b}
.h1{font-size:25px;font-weight:700;fill:#0f172a}.sub{font-size:13.5px;fill:#475569}
.big{font:700 23px ${MONO};fill:#1e3a8a}.name{font:700 15px ${MONO};fill:#1e3a8a}
.role{font-size:15px;font-weight:600}.what,.step{font-size:13px;fill:#334155}.step{font-size:14.5px;font-weight:600}
.say{font-size:12.5px;fill:#64748b}.type{font-family:${MONO};fill:#b45309}.out{font-size:12.5px;font-weight:600;fill:#15803d}
.label{font-size:13px;font-weight:600;fill:#475569}.calls{font-size:12px;fill:#475569}.gateText{font-size:12.5px;font-weight:600;fill:#b45309}
.bg{fill:#f8fafc;stroke:#e2e8f0}.panel{fill:#fff;stroke:#e2e8f0}.card{fill:#fff;stroke:#93b4f5;stroke-width:1.3}.stage{fill:#eff6ff;stroke:#2563eb;stroke-width:2}
.cmd{fill:#fffbeb;stroke:#f59e0b}.ghost{fill:#f8fafc;stroke:#94a3b8;stroke-dasharray:5 4}.gate{fill:#fffbeb;stroke:#f59e0b}
.hl{fill:none;stroke:#2563eb;stroke-width:4;opacity:0;animation:glow 12s infinite}.soft{stroke:#93b4f5;stroke-width:3;animation-name:soft}.amber{stroke:#f59e0b}.brief{stroke-width:3;animation-name:brief}
.dot{fill:#2563eb;opacity:0;animation:right 12s infinite}.down{animation-name:down}
@keyframes glow{0%{opacity:0}2%,20%{opacity:1}25%,to{opacity:0}}
@keyframes soft{0%{opacity:0}2%,14%{opacity:1}19%,to{opacity:0}}
@keyframes brief{0%{opacity:0}1.5%,5%{opacity:1}8%,to{opacity:0}}
@keyframes right{0%{opacity:0}1%{opacity:1;transform:none}5%{opacity:1;transform:translateX(18px)}6%,to{opacity:0;transform:translateX(18px)}}
@keyframes down{0%{opacity:0}1%{opacity:1;transform:none}5%{opacity:1;transform:translateY(34px)}6%,to{opacity:0;transform:translateY(34px)}}
@media(prefers-reduced-motion:reduce){.hl,.dot{animation:none}}
.line{fill:none;stroke-width:2}.main{stroke:#2563eb}.help{stroke:#64748b}
</style>
<defs>${[["main", "#2563eb"], ["help", "#64748b"]].map(([i, c]) => `<marker id="${i}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L8 4L0 8Z" fill="${c}"/></marker>`).join("")}</defs>
<rect x=".5" y=".5" width="959" height="${H - 1}" rx="16" class="bg"/>
${o.join("\n")}
</svg>
`;
}

for (const lang of Object.keys(T)) writeFileSync(new URL(`../docs/workflow${lang === "en" ? "" : "." + lang}.svg`, import.meta.url), draw(lang));
