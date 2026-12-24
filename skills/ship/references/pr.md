# 提 PR

## 说明怎么写

项目有 PR 模板就用模板。没有的写四段，每段几行：

1. **解决什么**：用户遇到的问题，现在变成什么样。不从"改了哪些文件"讲起。
2. **怎么验证的**：改之前和改之后的实际输出或截图，测试命令和通过条数。
3. **合并的风险**：能不能轻松退回，影响哪些人和功能，部署有没有先后。
4. **发版清单**：链接，以及还待确认的项。

提交前查一遍标题、说明和截图，没有密钥、内部地址和个人信息。

## 用命令行提

按远端地址选平台，不开浏览器。先查重，再创建，最后回读。

**GitHub**（装了 `gh`）：

```bash
gh pr list --head <head> --base <base> --state open
gh pr create --head <head> --base <base> --title "<标题>" --body-file <文件>
gh pr view <编号> --json state,isDraft,headRefName,baseRefName,headRefOid,mergeable,statusCheckRollup
```

**CNB**：接口在 `https://api.<实例域名>`，不是网页域名。例如仓库在 `cnb.cool`，接口就在 `api.cnb.cool`。

| 做什么 | 请求 |
| --- | --- |
| 查重 | `GET /<仓库>/-/pulls?state=open&base_ref=<base>`，再自己按 `head.ref` 筛 |
| 创建 | `POST /<仓库>/-/pulls`，JSON 字段 `base`、`head`、`title`、`body` |
| 更新说明 | `PATCH /<仓库>/-/pulls/<编号>` |
| 回读 | `GET /<仓库>/-/pulls/<编号>` |
| 自动检查 | `GET /<仓库>/-/git/commit-statuses/<提交号>` |

请求头是 `Authorization: Bearer <令牌>` 和 `Accept: application/vnd.cnb.api+json`。令牌从仓库已有的凭据里取，只留在脚本进程里：

```python
import os, subprocess
ask = "protocol=https\nhost=<实例域名>\npath=<仓库>.git\n\n"
env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
out = subprocess.run(["git", "credential", "fill"], input=ask, env=env,
                     capture_output=True, text=True, timeout=20).stdout
token = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)["password"]
```

**其他平台**：有官方命令行就用，没有就查官方接口文档，用同样的办法取凭据。

令牌不打印、不写进文件、不放进命令行参数。没有凭据或没有权限时，说明卡在哪一步，把写好的标题和说明交给用户，不去找别的凭据。

创建请求超时或报错时，先查重再决定要不要重发，免得建出两个。
