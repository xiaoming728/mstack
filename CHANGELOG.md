# 更新日志

## 0.5.3 - 2026-12-25

- `spec` 遇到一个会话装不下的需求时，会先列决策清单再拆成几份 spec，不再让你去跑 mstack 里没有的 `/wayfinder`。

## 0.5.2 - 2026-12-25

- `ship`、`arena`、`swarm`、`retro` 在 Codex 里也只能由你手动启动，不会再被自动触发。
- 每个版本开始有标签、更新日志和发布页。

## 0.5.1 - 2026-12-25

- `ship`、`arena`、`swarm`、`retro` 在 Claude Code 里只能输入命令启动。
- `browse` 测自己开发的页面时，先用项目自带的测试工具，测不到的再补；修正无界面 Chrome 截图超时。
- `verify` 验网页时用 `browse` 操作真实浏览器。
- README 换成会动的工作流图，三种语言各一张。

## 0.5.0 - 2026-12-25

- 新增 `arena`、`swarm`、`guard`、`retro`、`browse`、`ship`。
- 按实测改进 11 个老技能，其中 `verify` 会把出错的输入送到每个入口再查一遍。

## 0.4.0 - 2026-12-24

- 新增 `show`：把代码、流程、改动或数据画出来讲清楚。

## 0.3.0 - 2026-12-24

- 新增从开发到验收的 8 个技能。`prototype` 改名为 `demo`，`architect` 改名为 `design`。
- 以 MIT 许可证开源。

## 0.2.0 - 2026-12-24

- 新增 `think`、`grill`、`reframe`、`research`、`define`、`prototype`、`unslop`。

## 0.1.0 - 2026-12-23

- 新增 `spec`：把需求写成一份可直接开发的 `spec.md`。
