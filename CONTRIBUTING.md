# 参与贡献

English issues and PRs are welcome.

## 提 issue

用表单提，一个 issue 只写一个问题。要有真实发生过的例子，先写怎么复现，再写分析。

## 提 PR

- 从 `main` 开分支，合并时压成一个提交。PR 标题就是最后的提交标题。
- 标题写 `技能名: 用户能看到的变化`，如 `browse: 截图不再超时`。不针对某个技能的，用 `ci:`、`docs:` 或 `repo:`。
- 正文写三段：为什么改、改了什么、怎么验证的。先说问题，不罗列改动。
- 提交前跑 `npm run verify`，PR 上会在 Linux 和 Windows 各跑一遍。

## 只能手动启动的技能

影响范围大或花费高的技能，要在两个地方同时设置，缺一个检查就不通过：

- `SKILL.md` 开头：`disable-model-invocation: true`（Claude Code）
- `agents/openai.yaml`：`policy.allow_implicit_invocation: false`（Codex）

别的技能调不动它们，正文里要写成“提示用户输入命令”。改完后更新 `scripts/workflow-svg.mjs` 并重新生成图。

## 官网

[mstack.xiaoming728.com](https://mstack.xiaoming728.com) 的代码在 `site/`，技能说明和安装命令构建时从三份 README 读取。

- 本地预览：在 `site/` 里跑 `npm ci`，再跑 `npm run dev`。
- 发布：合入 `main` 后，只要改到 `site/` 或 `README*.md`，Cloudflare 就自动构建并发布，不用手动部署。

## 发版

用户装到的内容有变化才升版本，只改仓库自身的不用升。已安装的用户只有在版本号变了之后才会收到更新。

1. 把 `plugin.json`、`.claude-plugin/plugin.json`、`package.json` 改成同一个新版本号：修正和措辞升最后一位，新增技能或改变用法升中间一位。
2. 在 `CHANGELOG.md` 最上面加一节 `## 版本号 - 日期`，写用户能看到的变化。
3. 合入 `main` 后，CI 自动打 `v版本号` 标签，并用这一节建发布页。不手动打标签。
