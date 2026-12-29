[English](README.md) | **简体中文** | [繁體中文](README.zh-TW.md)

# mstack

**官网：[mstack.xiaoming728.com](https://mstack.xiaoming728.com/zh-cn)**

我日常写工程代码用的 agent skills 集合：从把模糊想法理顺，到写出可直接开发的 spec，再到开发、审查和真实路径验收。兼容 Claude Code、Codex、Cursor 及支持 [Agent Skills](https://agentskills.io) 规范的工具。

AI 写代码很快，但同样很快就会做错方向、跳过验证，或者改坏两三个文件之外的老功能。**mstack** 是一套小而可组合的 23 个技能，帮你少返工、写对并真验证，不把你锁死在笨重的框架里。

欢迎 fork、修改，改成顺手的一套。

## 快速上手

平时只需要记住**三个入口技能**。它们会按缺什么去调用其他技能，其余技能也可以直接点名或用平常说话触发；`ship`、`arena`、`swarm`、`retro` 影响范围或花费较大，只能由你输入命令启动。下面的命令以 Claude Code 为例，Codex 里输入 `$` 再选技能：

![mstack 工作流：think、spec、build、ship，以及 23 个技能各在什么时候用](docs/workflow.zh-CN.svg)

- 想法还没定方向、要不要做还不确定：用 **`think`**，先查清现状，给你一个能拍板的方案。
- 方向定了、要对齐需求和任务：用 **`spec`**，产出一份包含目标、功能地图、需求与验收、决策、技术设计和任务表的 `spec.md`。
- `spec.md` 已定稿、准备开干：用 **`build`**，逐项开发、跑测试，再交 `review` 和 `verify`。
- 验收过了、准备发版：输入 **`/mstack:ship`**，合入集成分支、写发版清单、提 PR，停在等你合并那一步。

```text
/mstack:think 订单列表打开要七八秒，要不要上 Redis 缓存，还是直接查根因优化？
/mstack:spec 给订单列表加备注功能，写清需求并拆成可开发的任务。
/mstack:build 按 docs/changes/2026-12-24-order-note/spec.md 完成 T-001 到 T-003。
```

## 安装

每个客户端只选一种方式，避免装出两份同名技能。

<details open>
<summary><strong>Claude Code</strong></summary>

一步安装（Claude Code 2.1.275 及以上）：

```bash
/plugin install mstack --marketplace xiaoming728/mstack
```

或者先添加市场再安装：

```bash
/plugin marketplace add xiaoming728/mstack
/plugin install mstack@xiaoming728-mstack
```

第三方插件市场默认不开启自动更新，手动更新命令：

```bash
claude plugin marketplace update xiaoming728-mstack
claude plugin update mstack@xiaoming728-mstack
```

</details>

<details>
<summary><strong>Codex</strong></summary>

```bash
codex plugin marketplace add xiaoming728/mstack
codex plugin add mstack@xiaoming728-mstack
```

更新到最新版：

```bash
codex plugin marketplace upgrade xiaoming728-mstack
```

</details>

<details>
<summary><strong>其他客户端（<code>npx skills</code>）</strong></summary>

```bash
npx skills@latest add xiaoming728/mstack
```

检查和更新：

```bash
npx skills@latest check
npx skills@latest update
```

</details>

<details>
<summary><strong>手动复制（适合本地自行修改）</strong></summary>

```bash
git clone https://github.com/xiaoming728/mstack.git
```

再按你的客户端选一行执行：

```bash
mkdir -p ~/.claude/skills && cp -R mstack/skills/* ~/.claude/skills/   # Claude Code
mkdir -p ~/.codex/skills && cp -R mstack/skills/* ~/.codex/skills/     # Codex
mkdir -p ~/.agents/skills && cp -R mstack/skills/* ~/.agents/skills/   # 共享技能目录
```

</details>

## 为什么做 mstack

用 coding agent 做实际项目，最常见的三种翻车：

1. **没想清楚就开写**。一句话需求丢过去，agent 自己猜了五条业务规则，写完 600 行 diff 才发现完全不对路。`think`、`grill`、`reframe`、`define`、`demo`、`spec` 把分歧消灭在写代码之前。
2. **只补症状、改一处坏一片**。不复现就猜根因、不看调用链就改公共数据，小改动也能带出线上事故。`design`、`tdd`、`debug`、`impact` 强制先复现、定边界、查波及面。
3. **自报“已修复”却没真跑过**。单测全是 mock 不等于功能能用。`review`、`verify`、`map` 把开发和只读验收拆开，对照长期维护的功能地图在真实程序里逐条核对。

## 技能清单（23 个）

### 理清需求（8 个）

| 技能 | 平时怎么说 | 做什么 |
| --- | --- | --- |
| [think](skills/think/SKILL.md) | “帮我出个方案” / “有没有必要做 X” | **入口**。查清现状和缺口，给出一个能拍板的方案。 |
| [grill](skills/grill/SKILL.md) | “追问我” / “grill 我” | 先复述理解，再分轮追问关键选择并给推荐，产出决策表。 |
| [reframe](skills/reframe/SKILL.md) | “这叫什么行话” / “帮我把需求挖深” | 把模糊感受对应到成熟概念和专业说法，改写成清晰需求。 |
| [research](skills/research/SKILL.md) | “调研一下 X” / “当初为什么这么改” | 查一手来源（代码、提交记录、官方文档），写一页带出处的结论。 |
| [define](skills/define/SKILL.md) | “定一下口径” / “理一下订单状态” | 定义业务术语、数字口径、规则和状态流转，写进词汇表。 |
| [demo](skills/demo/SKILL.md) | “出几版原型看看” / “做个能点的 demo” | 做能点能试的原型，用来比界面、试流程或交给开发对照实现。 |
| [spec](skills/spec/SKILL.md) | “写个 spec” / “拆成任务给开发” | **入口**。把需求写成一份可直接开发的 `spec.md`，自带核对脚本。 |
| [unslop](skills/unslop/SKILL.md) | “去掉 AI 味” / “说人话” | 去掉文档和消息里的 AI 腔和套话，自带中文检查脚本。 |

### 开发到发版（9 个）

| 技能 | 平时怎么说 | 做什么 |
| --- | --- | --- |
| [build](skills/build/SKILL.md) | “按 spec 开始开发” / “把 T-002 做了” | **入口**。按 `spec.md` 任务表逐项开发、测试、更新进度，交审查和验收。 |
| [design](skills/design/SKILL.md) | “先定接口和数据结构” / “比较两种结构” | 写代码前定模块边界、接口和数据结构，非简单改动至少比较两种结构。 |
| [tdd](skills/tdd/SKILL.md) | “用 TDD 做” / “先写测试再改” | 先写会失败的行为测试，再写刚好通过的代码，一次只做一个行为。 |
| [debug](skills/debug/SKILL.md) | “帮我查查报错” / “列表为什么变慢了” | 先做出稳定复现命令，拿证据找根因，再修复并补回归测试。 |
| [impact](skills/impact/SKILL.md) | “改这个会影响哪些地方” / “这样改安全吗” | 追查搜不到的隐藏调用、共享数据和时机隐患，关键判断跑代码证明。 |
| [review](skills/review/SKILL.md) | “review 一下分支” / “看看最近一次提交” | 对照需求、边界和规范做只读审查，只留有证据的问题，最多两轮。 |
| [verify](skills/verify/SKILL.md) | “帮我验收一下” / “确认真的做好了吗” | 对照需求在真实运行的程序里逐条验收，只查不改，给出通过、不通过或待补验。 |
| [map](skills/map/SKILL.md) | “建个功能地图” / “功能地图过时了” | 建立和维护用户视角的功能地图（`features/*.md`）以及启动、操作、清理步骤，供 `spec` 和 `verify` 使用。 |
| [ship](skills/ship/SKILL.md) | 输入 `/mstack:ship` | 把验收过的改动合入集成分支、写发版清单、提 PR。不合并发版分支，也不部署。 |

### 讲清楚（1 个）

| 技能 | 平时怎么说 | 做什么 |
| --- | --- | --- |
| [show](skills/show/SKILL.md) | “画出来给我看” / “做张图给同事看” | 把代码、流程、改动或数据画出来：简单的画在回复里，复杂的做成一页能转发的 HTML。话只说一遍，自带检查脚本，查线压字、文字裁切和篇幅过长。 |

### 并行、复盘和浏览器（5 个）

| 技能 | 平时怎么说 | 做什么 |
| --- | --- | --- |
| [arena](skills/arena/SKILL.md) | 输入 `/mstack:arena` 加题目 | 同一个问题让几个候选各做一份，匿名评审后选一份底稿，再把其他几份的优点融进来。 |
| [swarm](skills/swarm/SKILL.md) | 输入 `/mstack:swarm` 加任务 | 把活拆成互不重叠的几路同时做，最后核对有没有漏、去掉重复，汇总成一份带证据的报告。 |
| [guard](skills/guard/SKILL.md) | “上次说过又犯了” / “加一道防线” | 把反复犯的错做成自动检查，写错就报错，并用真实错例证明拦得住。 |
| [retro](skills/retro/SKILL.md) | 输入 `/mstack:retro`，可加“给 CLAUDE.md 瘦身”或“最近 3 天用了哪些技能” | 把踩过的坑记到对的地方，清掉没用和重复的规则；也能跨会话统计技能，加载、使用和结果分开算。先列给你看，同意后再改。 |
| [browse](skills/browse/SKILL.md) | “看我浏览器里开着的页面” / “打开网页点一下” | 操作 Chrome，每步核实。用光边框出目标，鼠标旁显示 AI 下一步要做什么。能读取站点笔记、运行已保存的流程。测自己的页面时，先跑项目现有的测试，再补测遗漏的部分。自带本地控制核心，需要 Chrome 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)。 |

### 调用关系

全貌见上面的[工作流图](#快速上手)。

- **`think`** 按缺口调用 `reframe`、`research`、`grill`、`define`、`demo`，拍板后接 `spec`。
- **`spec`** 按需调用 `grill`、`define`、`demo`、`unslop`，读取 `map` 维护的功能地图，定稿后接 `build`。
- **`build`** 开发时按需调用 `design`、`tdd`、`debug`，改公共接口或数据格式时用 `impact`，依次交 `review` 和 `verify`。开发测试通过后，独立开发分支或独立 worktree 可直接用 `map` 在当前分支创建或更新本次涉及的功能地图。其他分支先问你。要发版时提示你输入 `/mstack:ship`。
- **`verify`** 用 `browse` 验收网页。`demo`、`show`、`debug` 和 `map` 需要操作本机页面时也用它的隔离模式。
- **`show`** 画完后用 `unslop` 改一遍图里和页面上的文字。
- **`retro`** 发现能自动检查的规则，经你同意后交给 `guard`。

某个被提到的技能没装时，主技能会直接按那一步的目标自己完成，不会报错卡住。

## 会在你的项目里落地哪些文件

下面这些文件都是按需生成的，用到对应技能才会建，不会一上来铺一堆空目录。如果仓库已有自己的文档、词汇表或功能地图（例如 `.agents/skills/verify-*/`），会优先沿用现有约定。

```text
your-project/
├── GLOSSARY.md                                   # define：业务术语、指标口径、规则与状态流转
├── docs/
│   ├── changes/
│   │   └── 2026-12-24-order-note/
│   │       ├── spec.md                           # spec / build：目标、需求与验收、决策、技术设计、任务表与进度
│   │       ├── release-checklist.md              # ship：发布范围、库表和配置改动、上线顺序、回滚
│   │       └── demo/                             # demo：可点原型（目录或文件名带 demo，不混进正式代码）
│   │           └── index.html
│   ├── research/
│   │   └── 2026-12-24-paynow-reconciliation/     # research：按日期和主题分目录（只问口头回答时不建文件）
│   │       └── paynow-reconciliation.md          #   一页带出处的调研结论（补充材料、脚本可同放该目录）
│   ├── adr/
│   │   └── 0001-order-timeout-45m.md             # define：难反悔、有替代方案的关键决定（仅必要时建）
│   └── map/                                      # map / spec / build：长期维护的验收入口与功能地图（不额外建项目 skill）
│       ├── README.md                             #   启动、自检、操作、取证与清理命令
│       └── features/
│           ├── README.md                         #   功能索引与跨功能已知问题
│           └── order-list.md                     #   子功能列表、用户路径、操作步骤与 Gotchas
└── src/ & tests/                                 # build / tdd / debug：正常业务代码与带 R-001 编号的测试
```

偏思考、分析或只读核查的技能（`think`、`grill`、`reframe`、`design`、`impact`、`review`、`verify`、`unslop`）默认直接回复或写回 `spec.md`，不会额外在仓库里乱建文件。

## 按自己的习惯定制

把个人偏好（常用模型、默认分支、发版红线或公司项目约定）写在自己的 `CLAUDE.md` 或 `AGENTS.md` 里，不要改写技能文件本身，这样后面拉取更新时不会覆盖你的配置。

## 环境要求

- **Python 3.9+** 运行 `spec` 和 `unslop` 自带的检查脚本。
- 使用 `browse` 需要 **Chrome 和 [uv](https://docs.astral.sh/uv/getting-started/installation/)**。uv 自动准备 Python 3.11+ 和 `browse.py.lock` 锁定的依赖，首次运行可能需要联网。无需另装全局浏览器命令或助手。
- **Node.js 22+** 用于仓库校验。`npm run verify` 还会用 Python 和 uv 跑回归测试。

## 目录结构

```text
mstack/
├── skills/                        # 唯一的 skill 源目录：skills/<name>/SKILL.md
├── plugin.json                    # 插件清单（agent-plugins.org 1.0.0）
├── .claude-plugin/
│   ├── plugin.json                # Claude Code 插件清单（必须与根目录 plugin.json 一致）
│   └── marketplace.json           # Claude Code 插件市场清单
├── CHANGELOG.md                   # 每个版本改了什么
├── CONTRIBUTING.md                # issue、PR 和发版约定
├── .github/                       # 自动检查、发布流程、issue 和 PR 模板
├── scripts/check.mjs              # 零依赖结构与链接检查
├── scripts/workflow-svg.mjs       # 生成 docs/ 下三种语言的工作流图
├── tests/                         # 结构检查和各 skill 脚本的回归测试
└── package.json                   # 只定义 npm 脚本，没有外部依赖
```

## 本地验证

```bash
npm run verify     # 结构检查 + 全部回归测试
npm run check      # 只做清单、frontmatter 和相对链接检查
npm test           # 只跑回归测试
```

装有 Claude Code 时，还可以运行清单校验：

```bash
claude plugin validate .
```

新增技能只需新建 `skills/<name>/SKILL.md`，写好 frontmatter（`name` 与目录同名，`description` 不超过 1024 字符），再运行 `npm run verify`。提 issue、PR 和发版的约定见 [CONTRIBUTING.md](CONTRIBUTING.md)，各版本改了什么见 [CHANGELOG.md](CHANGELOG.md)。

## 参考来源

各技能参考了下表中的项目。`browse` 自带的本地浏览器控制核心改自 Browser Use 的 [browser-harness 0.1.16](https://github.com/browser-use/browser-harness/tree/7080b112d508459236a4124d874637f980b44ba3/src/browser_harness)。`skills/browse/scripts/browser_harness/` 下保留了来源和改动说明（`UPSTREAM.md`）及原始 MIT 许可证（`LICENSE`）。

| 技能 | 来源与参考 |
| --- | --- |
| think | [Waza](https://github.com/tw93/Waza) `think`、[superpowers](https://github.com/obra/superpowers) `brainstorming` |
| grill | [mattpocock/skills](https://github.com/mattpocock/skills) `grilling`、`to-questionnaire`，pstack `in-your-own-words` |
| reframe | pstack `reframe`、`sharpen` |
| research | mattpocock/skills `research`，pstack `how`、`why`，Waza `learn` |
| define | mattpocock/skills `domain-modeling` |
| demo | mattpocock/skills `prototype`，[anthropics/skills](https://github.com/anthropics/skills) `frontend-design`（Apache-2.0） |
| spec | mattpocock/skills `to-spec`、`to-tickets`、`grilling`，pstack `architect`、`figure-it-out`、`create-verification-skill` |
| unslop | pstack `unslop`，Waza `write` |
| build | mattpocock/skills `implement` |
| design | pstack `architect`，mattpocock/skills `codebase-design` |
| tdd | mattpocock/skills `tdd`，pstack `tdd` |
| debug | mattpocock/skills `diagnosing-bugs` |
| impact | pstack `blast-radius` |
| review | mattpocock/skills `code-review`，pstack `interrogate` |
| verify | 作者原有的 `verify` 流程 |
| map | pstack `create-verification-skill`、`maintain-verification-skill` |
| show | `show-me` |
| ship | mattpocock/skills `pr`，[tstack](https://github.com/t3dotgg/tstack) `full-stop`、`file-pr` |
| arena | pstack `arena` |
| swarm | pstack `swarm` |
| guard | pstack `correct`，[Harness²](https://github.com/google-research/harness2) |
| retro | mattpocock/skills `retro`，pstack `reflect`、`no-prose`，[Harness²](https://github.com/google-research/harness2) |
| browse | browser-harness 的本地控制源码和自带技能，[cursor-team-kit](https://github.com/cursor/plugins/tree/main/cursor-team-kit) `control-ui` |

`pstack` 位于 [cursor/plugins](https://github.com/cursor/plugins)。除注明外，参考项目均为 MIT 许可证。

## 友情链接

- [LINUX DO](https://linux.do)：中文技术社区

## 许可证

[MIT](LICENSE)
