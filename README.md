# mstack

个人的 agent skills 集合，用来沉淀自己的开发工作流，计划兼容 Claude Code、Codex 等支持 Agent Skills 的工具。

## Skills

| 名称 | 做什么 |
| --- | --- |
| [spec](skills/spec/SKILL.md) | 把需求写成一份可直接开发的 `spec.md`：目标、功能地图、需求与验收、决策、技术设计、任务表。自带核对脚本，需要 Python 3.9 或更高版本 |

做法参考了 [mattpocock/skills](https://github.com/mattpocock/skills) 的 to-spec、to-tickets、grilling 和 [cursor/plugins](https://github.com/cursor/plugins) 里 pstack 的 architect、figure-it-out、create-verification-skill。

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

`npm run check` 检查必需的目录和清单是否齐全（包括 `package.json` 里的 `check`、`test`、`verify` 三个脚本）、各清单顶层是否为 JSON 对象、两份 `plugin.json` 是否一致，以及 `skills/` 下每个 skill 的 `name`、`description` 是否符合 Agent Skills 规范（`name` 必须与目录名相同）。没有 skill 时会输出"0 个 skill（合法空集，未加载任何 skill）"；目录或清单缺失、格式错误时退出码为 1。

装有 Claude Code 时，还可以运行 `claude plugin validate .` 校验清单格式。

## 新增 skill

在 `skills/<name>/SKILL.md` 中写好 frontmatter（`name` 与目录同名，`description` 不超过 1024 个字符），然后运行 `npm run verify`。
