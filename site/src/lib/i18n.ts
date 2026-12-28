import en from "../../../README.md?raw";
import zhCN from "../../../README.zh-CN.md?raw";
import zhTW from "../../../README.zh-TW.md?raw";
import { parseReadme } from "./readme.mjs";

export const REPO = "https://github.com/xiaoming728/mstack";
export const BLOG = "https://xiaoming728.com";
export const PROMPT = "https://prompt.xiaoming728.com";

export const LOCALES = {
  en: {
    path: "/", name: "English", readme: parseReadme(en), readmeFile: "README.md",
    title: "mstack: agent skills from idea to mergeable PR",
    description: "Agent skills that take an idea to a PR ready for you to merge. For Claude Code, Codex, Cursor and any agent that supports Agent Skills.",
    nav: { flow: "Workflow", skills: "Skills", install: "Install", blog: "Blog", language: "Language", skip: "Skip to content" },
    hero: ["Agents are", "fast. Make", "them right."],
    sub: (n: number) => `${n} skills that take an idea to a <strong>PR ready for you to merge</strong>. Works in Claude Code, Codex and Cursor.`,
    installCta: "Install mstack", source: "View on GitHub", skillsCta: "Browse skills",
    copy: "Copy", copied: "Copied", copyFailed: "Press Ctrl+C",
    flow: ["Four words", "to a PR."], gates: ["You decide", "You approve", "You type it", "You merge"],
    uses: { gaps: "Fills the gaps", shared: "Shared by think and spec", write: "While writing", dev: "While building", after: "Then, in order" },
    why: ["Three ways", "agents fail."],
    skills: (n: number) => `${n} skills.`, skillsSub: "Say it in plain language, or type the command.",
    install: ["Pick one.", "Paste it."], installSub: "Use one method per client, so you do not get duplicate skills.", more: "Manual copy and updates",
    starTip: "Did mstack save you some rework? A star helps other people find it.", star: "Star on GitHub",
    cta: ["Less rework,", "next PR."],
    made: "MIT licensed", authorBlog: "Author's blog", missing: "This page does not exist.", home: "Go to the homepage",
    ideas: [["Think first.", "Then code."], ["Run it.", "Then call", "it done."], ["Fix the cause,", "not the symptom."], ["You", "merge."]],
  },
  "zh-CN": {
    path: "/zh-cn", name: "简体中文", readme: parseReadme(zhCN), readmeFile: "README.zh-CN.md",
    title: "mstack：从一个想法，到等你合并的 PR",
    description: "一套 agent skills，把想法一路做到等你合并的 PR。支持 Claude Code、Codex、Cursor 和兼容 Agent Skills 的工具。",
    nav: { flow: "工作流", skills: "技能", install: "安装", blog: "博客", language: "语言", skip: "跳到正文" },
    hero: ["AI 写得快，", "也得写对。"],
    sub: (n: number) => `${n} 个技能，把一个想法做到<strong>等你合并的 PR</strong>。Claude Code、Codex、Cursor 都能用。`,
    installCta: "安装 mstack", source: "在 GitHub 查看", skillsCta: "看全部技能",
    copy: "复制", copied: "已复制", copyFailed: "请按 Ctrl+C",
    flow: ["记住四个词，", "做到 PR。"], gates: ["你拍板", "你确认方案", "你输入命令", "等你合并"],
    uses: { gaps: "缺什么用什么", shared: "think 和 spec 共用", write: "写的时候用", dev: "开发中按需用", after: "做完依次走" },
    why: ["AI 写代码，", "常这样翻车。"],
    skills: (n: number) => `${n} 个技能。`, skillsSub: "平常说话就能触发，也可以输入命令。",
    install: ["选一种，", "粘贴就装好。"], installSub: "每个客户端只选一种方式，避免装出两份同名技能。", more: "手动复制和更新方法",
    starTip: "mstack 帮你少返工了？点个 star，让更多人看到它。", star: "去 GitHub 点 star",
    cta: ["下个 PR，", "少返工。"],
    made: "MIT 许可", authorBlog: "作者博客", missing: "没有这个页面。", home: "回到首页",
    ideas: [["先想清楚，", "再写代码。"], ["真跑过，", "才算", "做完。"], ["修根因，", "不补症状。"], ["合并，", "你说了算。"]],
  },
  "zh-TW": {
    path: "/zh-tw", name: "繁體中文", readme: parseReadme(zhTW), readmeFile: "README.zh-TW.md",
    title: "mstack：從一個想法，到等你合併的 PR",
    description: "一套 agent skills，把想法一路做到等你合併的 PR。支援 Claude Code、Codex、Cursor 和相容 Agent Skills 的工具。",
    nav: { flow: "工作流", skills: "技能", install: "安裝", blog: "部落格", language: "語言", skip: "跳到正文" },
    hero: ["AI 寫得快，", "也得寫對。"],
    sub: (n: number) => `${n} 個技能，把一個想法做到<strong>等你合併的 PR</strong>。Claude Code、Codex、Cursor 都能用。`,
    installCta: "安裝 mstack", source: "在 GitHub 查看", skillsCta: "看全部技能",
    copy: "複製", copied: "已複製", copyFailed: "請按 Ctrl+C",
    flow: ["記住四個詞，", "做到 PR。"], gates: ["你拍板", "你確認方案", "你輸入指令", "等你合併"],
    uses: { gaps: "缺什麼用什麼", shared: "think 和 spec 共用", write: "寫的時候用", dev: "開發中按需用", after: "做完依序走" },
    why: ["AI 寫程式，", "常這樣出錯。"],
    skills: (n: number) => `${n} 個技能。`, skillsSub: "平常說話就能觸發，也可以輸入指令。",
    install: ["選一種，", "貼上就裝好。"], installSub: "每個用戶端只選一種方式，避免裝到兩份同名技能。", more: "手動複製和更新方法",
    starTip: "mstack 幫你少重工了？點個 star，讓更多人看到它。", star: "去 GitHub 點 star",
    cta: ["下個 PR，", "少重工。"],
    made: "MIT 授權", authorBlog: "作者部落格", missing: "沒有這個頁面。", home: "回到首頁",
    ideas: [["先想清楚，", "再寫程式。"], ["真跑過，", "才算", "做完。"], ["修根因，", "不補症狀。"], ["合併，", "你說了算。"]],
  },
};
export type Lang = keyof typeof LOCALES;
