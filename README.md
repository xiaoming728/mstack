# mstack

个人的 agent skills 集合，用来沉淀自己的开发工作流，计划兼容 Claude Code、Codex 等支持 Agent Skills 的工具。

## Skills

三个入口：想法没定用 `think`，定了要写清楚用 `spec`，写清楚了要做出来用 `build`。其余的由入口按需调用，也都能单独点名用。

### 理清需求

| 名称 | 做什么 |
| --- | --- |
| [think](skills/think/SKILL.md) | 入口：想法还没定方向时，查清现状、补齐缺口，给出一个能拍板的方案 |
| [grill](skills/grill/SKILL.md) | 先复述目标，再分轮追问，产出决策表 |
| [reframe](skills/reframe/SKILL.md) | 说不清要什么时，找到专业术语和成熟做法，改写需求 |
| [research](skills/research/SKILL.md) | 查一手来源，写一页带出处的结论 |
| [define](skills/define/SKILL.md) | 定义业务概念、数字口径、规则和状态，写进项目词汇表 |
| [demo](skills/demo/SKILL.md) | 做能点能试的原型：比界面、试逻辑，或交接给开发 |
| [spec](skills/spec/SKILL.md) | 入口：把需求写成一份可直接开发的 `spec.md`：目标、功能地图、需求与验收、决策、技术设计、任务表。自带核对脚本 |
| [unslop](skills/unslop/SKILL.md) | 去掉文字里的 AI 腔，其他技能交付文档前都可以调用。自带检查脚本 |

`think` 按缺口调用 `reframe`、`research`、`grill`、`define`、`demo`，方案拍板后接 `spec`。

### 开发到验收

| 名称 | 做什么 |
| --- | --- |
| [build](skills/build/SKILL.md) | 入口：按 `spec.md` 的任务表逐项开发、测试、更新进度，再交审查和验收 |
| [design](skills/design/SKILL.md) | 写代码前定模块边界、接口和数据结构，至少比较两种结构 |
| [tdd](skills/tdd/SKILL.md) | 先写会失败的测试，再写代码让它通过 |
| [debug](skills/debug/SKILL.md) | 先稳定复现，再找根因，最后修 |
| [impact](skills/impact/SKILL.md) | 查改动会不会弄坏别处，关键判断跑代码证明 |
| [review](skills/review/SKILL.md) | 对照需求和规范审查，只留有证据的问题，最多两轮 |
| [verify](skills/verify/SKILL.md) | 按需求逐条在真实程序里验收，只检查不修改 |
| [map](skills/map/SKILL.md) | 建立和更新功能地图，`spec` 和 `verify` 都靠它 |

`build` 开发时按需调用 `design`、`tdd`、`debug`，做完依次交给 `review` 和 `verify`；改了公共接口或数据格式时加 `impact`，功能地图缺失或过时时用 `map`。

检查脚本需要 Python 3.9 或更高版本。

## 参考来源

都是读过原文后重新写的，没有整段照搬：

| 技能 | 参考 |
| --- | --- |
| think | [Waza](https://github.com/tw93/Waza) think、[superpowers](https://github.com/obra/superpowers) brainstorming |
| grill | [mattpocock/skills](https://github.com/mattpocock/skills) grilling、to-questionnaire，pstack in-your-own-words |
| reframe | pstack reframe、sharpen |
| research | mattpocock/skills research，pstack how、why，Waza learn |
| define | mattpocock/skills domain-modeling |
| demo | mattpocock/skills prototype，[anthropics/skills](https://github.com/anthropics/skills) frontend-design（Apache-2.0） |
| spec | mattpocock/skills to-spec、to-tickets、grilling，pstack architect、figure-it-out、create-verification-skill |
| unslop | pstack unslop，Waza write |
| build | mattpocock/skills implement |
| design | pstack architect，mattpocock/skills codebase-design |
| tdd | mattpocock/skills tdd，pstack tdd |
| debug | mattpocock/skills diagnosing-bugs |
| impact | pstack blast-radius |
| review | mattpocock/skills code-review，pstack interrogate |
| verify | 作者原有的 verify |
| map | pstack create-verification-skill、maintain-verification-skill |

pstack 在 [cursor/plugins](https://github.com/cursor/plugins)。除注明的以外都是 MIT 许可证。

## 目录

```text
mstack/
├── skills/                        # 唯一的 skill 源目录，每个 skill 一个子目录：skills/<name>/SKILL.md
├── plugin.json                    # 插件清单（agent-plugins.org 1.0.0 格式）
├── .claude-plugin/
│   ├── plugin.json                # Claude Code 插件清单，内容必须与根目录 plugin.json 一致
│   └── marketplace.json           # Claude Code 插件市场清单，指向仓库根目录这个插件
├── scripts/check.mjs              # 本地结构检查
├── tests/                         # 结构检查和各 skill 脚本的回归测试
└── package.json                   # 只定义 npm 脚本，没有依赖
```

## 本地验证

需要 Node.js 22 和 Python 3.9 或更高版本，不需要安装任何依赖。

```bash
npm run verify     # 结构检查 + 回归测试
npm run check      # 只做结构检查
npm test           # 只跑回归测试
```

`npm run check` 检查必需的目录和清单是否齐全（包括 `package.json` 里的 `check`、`test`、`verify` 三个脚本）、各清单顶层是否为 JSON 对象、两份 `plugin.json` 是否一致，以及 `skills/` 下每个 skill 的 `name`、`description` 是否符合 Agent Skills 规范（`name` 必须与目录名相同）。`SKILL.md` 和 README 里的相对链接也必须指向存在的文件。没有 skill 时会输出"0 个 skill（合法空集，未加载任何 skill）"；目录或清单缺失、格式错误时退出码为 1。

装有 Claude Code 时，还可以运行 `claude plugin validate .` 校验清单格式。

## 新增 skill

在 `skills/<name>/SKILL.md` 中写好 frontmatter（`name` 与目录同名，`description` 不超过 1024 个字符），然后运行 `npm run verify`。
