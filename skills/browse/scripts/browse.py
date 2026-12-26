# /// script
# requires-python = ">=3.11"
# dependencies = ["cdp-use==1.4.5", "websockets==15.0.1", "Pillow==13.0.0"]
# ///
"""Run a UTF-8 automation script against the Chrome selected by this skill."""

import argparse
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import re
import sys


def load_runtime():
    # Never substitute site-packages for a damaged or incomplete skill.
    package = Path(__file__).resolve().parent / "browser_harness"
    init = package / "__init__.py"
    files = ("__init__", "_ipc", "paths", "chrome", "cdp_urls", "daemon", "helpers", "visual", "memory", "official")
    for name in files:
        module = package / f"{name}.py"
        if not module.is_file() or module.resolve().parent != package:
            sys.exit(f"browse 安装不完整，缺少本地 {module.name}。请重新安装整个技能目录。")
    for path in [package.parent / "browse.py.lock", package.parents[1] / "assets/helpers/overlay.js"]:
        if not path.is_file():
            sys.exit(f"browse 安装不完整，缺少 {path.name}。请重新安装整个技能目录。")
    spec = importlib.util.spec_from_file_location("browser_harness", init)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)


def arguments():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--status", action="store_true")
    modes.add_argument("--sync-notes", action="store_true")
    modes.add_argument("--main", action="store_true")
    modes.add_argument("--isolated", metavar="NAME")
    modes.add_argument("--headed", metavar="URL")
    modes.add_argument("--headless", action="store_true")
    parser.add_argument("--close", action="store_true")
    parser.add_argument("--disconnect", action="store_true")
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()
    if args.isolated is not None and not re.fullmatch("[a-z0-9][a-z0-9-]{0,39}", args.isolated):
        parser.error("隔离名称需用小写字母、数字和短横线，最多 40 字符，不能以短横线开头")
    if args.close and not args.isolated:
        parser.error("--close 只用于 --isolated NAME")
    if args.disconnect and (args.close or args.file or args.status or args.sync_notes or args.headless or args.headed is not None):
        parser.error("--disconnect 只能与 --main 或 --isolated NAME 一起选择连接")
    if args.file and (args.close or args.status or args.sync_notes or args.headless or args.headed is not None):
        parser.error("管理命令不能同时执行脚本")
    if os.environ.get("BH_TARGET") == "main" and not (args.status or args.sync_notes):
        if args.isolated or args.headless or args.headed is not None:
            parser.error("浏览器选择冲突，请先取消 BH_TARGET=main")
        args.main = True
    if args.headed is not None and not args.headed.startswith(("https://", "http://")):
        parser.error("--headed 需要 http 或 https 网址")
    return parser, args


def run():
    load_runtime()
    from browser_harness import chrome, paths

    if sys.argv[1:] == ["--worker"] and "MSTACK_BROWSE_WS" in os.environ:
        from browser_harness import daemon

        asyncio.run(daemon.main(os.environ["MSTACK_BROWSE_WS"], os.environ["MSTACK_BROWSE_PROFILE"]))
        return
    parser, args = arguments()
    if args.status:
        print(json.dumps(chrome.status(), ensure_ascii=False))
        return
    if args.sync_notes:
        from browser_harness import official

        print(f"已同步 {official.sync(paths.workspace_dir())} 份社区笔记")
        return
    name = "iso-" + args.isolated if args.isolated else "main" if args.main else "dedicated"
    if args.disconnect:
        chrome.disconnect(name)
        return
    if args.close or args.headed or args.headless:
        key = chrome.owner()
        os.environ["BU_NAME"] = name
        paths.load_preferences()
        chrome.manage(name, key, args)
        return
    if not args.file and sys.stdin.isatty():
        parser.error("请从标准输入或 --file 传入脚本")
    source = args.file.read_bytes() if args.file else sys.stdin.buffer.read()
    code = source.decode("utf-8-sig")
    if not code.strip():
        parser.error("脚本为空")
    filename = str(args.file or "<stdin>")
    compiled = compile(code, filename, "exec")
    owner = chrome.owner()
    os.environ.update(BU_NAME=name, MSTACK_BROWSE_OWNER=owner)
    paths.load_preferences()
    with chrome.session(name, owner) as info:
        os.environ["BH_HEADLESS"] = "1" if info["headless"] else "0"
        from browser_harness import helpers

        scope = helpers.script_globals()
        scope.update(__name__="__main__", __file__=filename)
        try:
            exec(compiled, scope)
        except Exception as exc:
            import traceback
            frame = next((frame for frame in reversed(traceback.extract_tb(exc.__traceback__)) if frame.filename == filename), None)
            if frame:
                sys.exit(f"{filename}:{frame.lineno}: {type(exc).__name__}: {exc}")
            raise


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        run()
    except (OSError, RuntimeError, ValueError, ImportError) as exc:
        sys.exit(f"browse: {exc}")
