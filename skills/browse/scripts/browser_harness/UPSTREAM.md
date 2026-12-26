# 浏览器核心来源

基于 Browser Use 的 [browser-harness v0.1.16](https://github.com/browser-use/browser-harness/tree/7080b112d508459236a4124d874637f980b44ba3) 修改，提交 `7080b112d508459236a4124d874637f980b44ba3`。版权和授权见 [LICENSE](LICENSE)。

安装时直接交付这里的源码。mstack 维护者按需对比上游的 Chrome 兼容和安全修复，不从网络自动更新代码。

| 原始路径 | 原文件 SHA-256 | 本地用途 |
| --- | --- | --- |
| `LICENSE` | `5afa3d97bf1e6f998d587fa101e3fe0d0c416840b7fe77bcd6ae97690a334631` | 保留原文 |
| `src/browser_harness/_ipc.py` | `25ce721c030bdd14216fc8c920934bc1ec351825b6e525c03d5ecd1a75f154b6` | 本地套接字、认证和消息限制。移除远程状态和上游进程管理 |
| `src/browser_harness/paths.py` | `ba3c6e4c91a8e5f8add837eedd51a1aa391f47a7d11c79db47ac8b8146267ad7` | 沿用个人工作区，隔离运行时目录 |
| `src/browser_harness/cdp_urls.py` | `5d552d3d382301ee7423ec2e519e3c362a8b3bcd0c75f5e5bc841e10f6550e21` | 拼接调试端点 |
| `src/browser_harness/daemon.py` | `29736703cfe6539a1f7f1ff3bbee776e01fe0a9ca3cae2ef044c9566be9bc9be` | 保留标签、事件、权限及会话逻辑。加入进程来源检查、脚本占用状态和关闭规则 |
| `src/browser_harness/admin.py` | `6c201283322a8b826a9975b629a1d7a90bc99cd587fe7e60377d284069438e28` | chrome.py 中的启动互斥和进程探活依据 |
| `src/browser_harness/run.py` | `ab352886742639d954c2c09c99d18372ff34a73926c4e87a2c37e9da2a647eb4` | browse.py 的标准输入脚本执行语义，另支持 UTF-8 文件 |
| `src/browser_harness/helpers.py` | `e56866f5a47df819a41cc459f72e525ac57ef5d8434d9a8bef77dfcf5ae530f9` | 本地页面操作、截图和用户函数。直接接入 visual.py、memory.py |
| `tests/unit/test_daemon.py` | `0c663b3ec2706cd03963f8cf73e563a27084dc54b0562c878d800b4c5f96f119` | 测试目录 browse_engine 中的标签、框架、事件和对话框用例。适配 unittest 和隔离工作区 |

未迁入云浏览器、代理、验证码服务、遥测、反馈、自动更新、录制、视频、MCP 和系统授权自动化。上游测试中针对这些功能、旧命令行和旧的守护进程生命周期的用例不适用。新入口另测启动、归属、旧脚本加载、隔离清理和真实 Chrome 操作。

维护时从同一提交取原文件，对照表中散列再核对差异。更新脚本声明的依赖后，在仓库根目录运行 `uv lock --script skills/browse/scripts/browse.py`。核对 `npm run verify` 和 `python tests/browse_chrome.py` 的实际执行结果。
