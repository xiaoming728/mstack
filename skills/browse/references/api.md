# browse 本地脚本 API

## 运行脚本

把 `<技能目录>` 换成 [SKILL.md](../SKILL.md) 所在目录的绝对路径。方括号表示可选参数，`--main` 与 `--isolated` 二选一。都省略时用专用无界面 Chrome。

```text
uv run --locked --script "<技能目录>/scripts/browse.py" [--main | --isolated NAME] [--file 操作.py]
```

`--file` 读取 UTF-8 Python 文件，省略时从标准输入读。下列函数可直接调用。用 `print()` 输出需要的结果，诊断和站点提示写入标准错误。每次调用都运行一段新脚本，Python 变量不会跨脚本保留。同一浏览器和任务身份可以继续操作原标签。

入口优先使用 `BH_OWNER`，其次使用宿主会话标识。没有独立会话标识时必须显式传入唯一的 `BH_OWNER`。子任务不能沿用父任务的身份。隔离模式还要在每次调用时传入原来的 `NAME`。名称用小写英文字母、数字和短横线，不能以短横线开头，最长 40 个字符。

管理操作单独运行，参数放在 `browse.py` 后，不传操作脚本。

| 参数 | 作用 |
| --- | --- |
| `--status` | 查源码位置和三种 Chrome 的状态，不启动 Chrome，不执行个人脚本 |
| `--headed URL` | 在专用 Chrome 窗口打开 HTTP 或 HTTPS 登录地址，请用户本人登录。切换模式会重启专用 Chrome，先确认没有未保存的操作 |
| `--headless` | 用户完成登录后让专用 Chrome 回到后台。其他任务占用时等待，不强制切换 |
| `--disconnect` | 升级时断开同一配置的空闲 browse 后台进程，保留浏览器。可配合 `--isolated NAME` 或 `--main`。操作前先释放原任务的标签 |
| `--sync-notes` | 主动更新社区笔记。失败时继续用本地索引，个人笔记不变 |
| `--isolated NAME --close` | 关闭指定的隔离实例，清理其临时配置。先在该实例里释放标签，见文末 |

## 标签与任务

| 函数 | 用法 |
| --- | --- |
| `name_session(name)` | 设置标签标题中的任务名，最多 16 个字。任务身份仍由会话或 `BH_OWNER` 决定 |
| `list_tabs(include_chrome=True)` | 返回标签记录。看 `targetId`、`owner`、`title`、`url` 和可选的 `mark`。传 `False` 可过滤浏览器内部页 |
| `switch_tab(target, activate=False)` | 接手标签并切换当前操作目标。优先传整条标签记录，以便核对网址。默认不切换用户眼前的标签 |
| `current_tab()` | 返回当前标签记录。新任务没有标签时可能新开后台标签。接手本人 Chrome 必须先用 `list_tabs()` |
| `new_tab(url="about:blank")` | 新开后台标签并设为当前目标，返回标签 ID。传网址时可能复用本任务的空白标签 |
| `goto_url(url)` | 在当前标签导航。等目标内容出现后再操作 |
| `activate_tab(target)` | 把标签切到前台。用户要求看页面时才用 |
| `mark_tab(tab, mark)` | 交付给用户用 `"deliverable"`，请用户接着操作用 `"handoff"`，去掉标记用 `None` |
| `close_tab(target=None)` | 只关闭本任务自己开的临时标签。省略参数会关闭当前标签 |
| `release_tabs()` | 整个任务结束后，归还借用的标签，关闭本任务新开且未标记的标签。保留已标记的标签和最后一个真实页面 |

接手本人 Chrome 用 `--main`。先查 `list_tabs()`，只接手用户指明且 `owner is None` 的标签。`"you"` 表示本任务持有，`"taken"` 表示其他任务持有。不要打印整份列表，网址和标题里可能有个人信息。下面用示例网址演示如何核对唯一目标，使用时换成用户指定的网址。

```python
matches = [tab for tab in list_tabs() if tab["owner"] is None and tab["url"] == "https://example.com/"]
if len(matches) != 1:
    raise RuntimeError("没有找到唯一可接手的目标标签")
switch_tab(matches[0])
say("核对页面标题")
print(js("document.title"))
release_tabs()
```

## 页面、输入与等待

| 函数 | 用法 |
| --- | --- |
| `page_info()` | 返回网址、标题、视口大小、滚动位置和页面大小。遇到原生对话框时先看返回值里的 `dialog` |
| `js(expression, target_id=None)` | 在当前页面计算 JavaScript 表达式，等待 Promise 并返回结果。用来读取状态，不修改页面来绕过限制 |
| `iframe_target(url_substr)` | 找到当前标签下网址包含指定文字的首个跨域框架。先确认返回了目标 ID，再用 `js(expression, target_id=frame_id)`，避免误读主页面 |
| `say(text)` | 用用户的语言说明下一步目的，不写个人信息或输入值 |
| `flow(name, **params)` | 例如 `flow("github/查发布", repo="a/b")` 调用个人工作区中 `domain-skills/github/flows/查发布.py` 的 `run(repo="a/b")`，返回其结果 |
| `click_at_xy(x, y, button="left", clicks=1)` | 按视口内的 CSS 像素坐标点击。滚动或重绘后重新定位 |
| `fill_input(selector, text, clear_first=True, timeout=0.0)` | 按 CSS 选择器聚焦、清空并输入。异步表单可传 `timeout=10` 等待输入框，找不到会报错 |
| `type_text(text)` | 在焦点处插入文字。框架管理的输入框优先用 `fill_input` |
| `press_key(key, modifiers=0)` | 如 `press_key("Enter")`。修饰键可相加，Alt 为 1，Ctrl 为 2，Cmd 为 4，Shift 为 8 |
| `scroll(x, y, dy=-300, dx=0)` | 在给定位置滚动。正的 `dy` 向下 |
| `upload_file(target, path)` | 传入文件输入框的 CSS 选择器或 `backendNodeId`，文件用绝对路径字符串或路径列表 |
| `wait_for_load(timeout=15.0)` | 等到文档加载完成。异步页面还要等目标内容 |
| `wait_for_element(selector, timeout=10.0, visible=False)` | 等元素出现。需要看得到时传 `visible=True` |
| `wait_for_network_idle(timeout=10.0, idle_ms=500)` | 开启网络事件后等待请求结束并持续空闲。该函数会读取并清空事件队列 |
| `capture_screenshot(path=None, full=False, max_dim=None)` | 保存 PNG，返回路径。可选择截取视口外内容、限制最长边。截图时隐藏光边，无界面 Chrome 会自动激活目标标签 |

三个 `wait_for_*` 函数的超时单位是秒，成功返回 `True`，超时返回 `False`。检查返回值，再核对页面上的业务结果。写入后没等到结果，先回读，禁止重放。

## CDP 和事件

`cdp(method, session_id=None, **params)` 返回 Chrome DevTools Protocol 的结果字段。例如从无障碍树里只取按钮节点，按名称和角色核对唯一目标，再用 `cdp("DOM.getBoxModel", backendNodeId=n)` 取坐标。这里的 `n` 是节点的 `backendDOMNodeId`。

排查请求或脚本错误时，在操作前开启事件。操作后用 `drain_events()` 取走当前任务积累的事件，下一次只能读到新事件。需要保留事件时，用页面元素判断操作进度，避免提前调用 `wait_for_network_idle()`。下面只统计事件类型，不输出请求头、响应内容或凭据。

```python
from collections import Counter

cdp("Runtime.enable")
cdp("Network.enable")
# 在这里执行已获授权的操作，并等待页面出现预期结果。
print(Counter(event["method"] for event in drain_events()))
```

拖拽用 `cdp("Input.dispatchMouseEvent", ...)` 按顺序发送 `mousePressed`、按住左键的 `mouseMoved`、`mouseReleased`。下载后核对实际文件和内容，不能只看点击是否成功。遇到 `BH_CDP_DENY` 限制时停止，不改权限或换接口绕过。

## 出错与清理

- 入口成功退出码为 0，参数冲突或空脚本为 2，连接或脚本失败为 1。uv 准备环境失败时先看它自己的错误。
- `permission-blocked` 时停止，请用户点一次 Allow。不代点、不自动重连、不换浏览器。
- `tab-taken` 或 `tab-changed` 时重新列出标签，核实归属和网址。不改投其他标签。
- 脚本异常、超时或流程中断时，先查当前页面和写入结果，找到停下的位置。不要重跑整段脚本。同一业务对象的写入串行执行。

下面的 Bash 示例在技能目录运行。两次调用使用同一任务身份和隔离名称，输出的标签 ID 应当相同。第二次调用释放标签，成功后才关闭实例。正式测试只打开已确认不连生产后端的本机页面，收尾前将证据保存到临时配置目录之外。

```bash
(
  set -e
  export BH_OWNER="demo-$$"
  uv run --locked --script "scripts/browse.py" --isolated "$BH_OWNER" <<'PY'
name_session("检查隔离实例")
new_tab()
print(current_tab()["targetId"])
PY
  uv run --locked --script "scripts/browse.py" --isolated "$BH_OWNER" <<'PY'
print(current_tab()["targetId"])
release_tabs()
PY
  uv run --locked --script "scripts/browse.py" --isolated "$BH_OWNER" --close
)
```
