#!/usr/bin/env python3
"""把页面里用 https 引入的脚本嵌进 HTML，得到断网也能打开的单个文件。用法：pack.py 页面.html [更多.html]"""
import re
import sys
import urllib.request

TAG = re.compile(r'<script\b[^>]*?\bsrc="(https://[^"]+)"[^>]*>\s*</script>')


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8")


def pack(html, fetch=fetch):
    def embed(match):
        code = fetch(match[1])
        # 库代码里的 </script 和 <!-- 会让浏览器提前结束或错认脚本
        code = re.sub(r"<(?=/script|!--)", r"\\x3c", code, flags=re.I)
        return f"<script>/* {match[1]} */\n{code}\n</script>"

    return TAG.sub(embed, html)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8") as f:
            html = f.read()
        packed = pack(html)  # 下载失败会在写文件前报错，原文件不受影响
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(packed)
        print(f"{path}：嵌入 {len(TAG.findall(html))} 个库，{len(packed.encode()) // 1024} KB")
