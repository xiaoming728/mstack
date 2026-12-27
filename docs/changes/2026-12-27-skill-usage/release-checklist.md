# retro 0.8.0 发布核对

本次从 `release/retro-usage-0.8.0` 向 `main` 提交。基线为 [184e285](https://github.com/xiaoming728/mstack/commit/184e285993d5559f4998ec64abd3a172df9f772f)，对应 [v0.7.0](https://github.com/xiaoming728/mstack/releases/tag/v0.7.0)。

| 项目 | 状态 | 核对结果 |
| --- | --- | --- |
| 分支 | 已核实 | 远端默认分支是 `main`，没有 `master`。合并使用 squash。 |
| 范围 | 已核实 | `retro` 的手动入口、[统计用法](../../../skills/retro/references/usage.md)、[计数脚本](../../../skills/retro/scripts/usage.py)、回归用例、三语 README 和发布清单。保留全部 23 个技能。 |
| 版本 | 已核实 | 根目录和 Claude 插件清单、package.json 均为 0.8.0。[更新日志](../../../CHANGELOG.md) 有对应条目。 |
| 数据库和 DDL | 无改动 | 无数据库脚本、迁移或数据回填。 |
| 权限、凭据和配置 | 无改动 | 保留手动启用限制。脚本读取使用者提供的匿名事件文件或标准输入，不连接平台、不采集会话，不需要新增密钥或服务。 |
| 本地验证 | 已核实 | Windows 执行 `npm run verify`，82 项通过，0 跳过，其中复盘测试 31 项。用文档中的示例运行计数脚本，使用和只加载分别计数。 |
| 官网 | 已核实 | `site` 目录执行 `npm ci` 和 `npm run build`，生成三种语言及 404 共 4 页。隔离 Chrome 实测 1280 和 390 宽度，检查技能说明、切换语言、安装按钮及刷新，未发现横向溢出、脚本错误或资源请求失败。 |
| PR 与上线 | 待确认 | 合并前核实 PR 的 head、base 和 Ubuntu、Windows、官网检查。合并后核对发布页和正式域名。 |

## 发布与核验

1. 核对 PR 文件清单和最终提交。按[仓库发布约定](../../../CONTRIBUTING.md)合入 `main` 后，GitHub Actions 验证通过再创建标签与发布页，Cloudflare 从 README 更新官网。无需另推标签或手动部署。
2. 核对 GitHub Release 的 `v0.8.0` 标签与合并提交一致，说明页中的事件格式链接可用。用同一安装渠道更新整个插件，运行手动复盘示例。缺少核验依据时应单列为未验证。
3. 在[英文](https://mstack.xiaoming728.com/#retro)、[简体中文](https://mstack.xiaoming728.com/zh-cn#retro)、[繁體中文](https://mstack.xiaoming728.com/zh-tw#retro)检查最近 3 天的示例。确认三页各有 23 个技能，安装命令未变。

## 回滚

若新版无法运行或计数错误，先保留输入样本，使用上一版安装包恢复旧功能。通过单独的纠正 PR 恢复上一版技能和三语文案，按仓库约定发布修订版本，核对官网和安装结果。保留已有标签和发布记录。无需回滚数据库或更改权限。
