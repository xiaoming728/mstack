"""show 的打包脚本：python tests/show_pack.py"""
import importlib.util
from pathlib import Path

path = Path(__file__).parent.parent / "skills/show/scripts/pack.py"
spec = importlib.util.spec_from_file_location("pack", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

html = '<script src="https://a.test/x.js"></script>\n<script src="local.js"></script><script>let n = 1</script>'
library = r'var s = "</script><!--" + "\\1";'
out = module.pack(html, lambda url: library)
assert "src=\"https://" not in out, "外链脚本应嵌入"
assert '<script src="local.js"></script><script>let n = 1</script>' in out, "本地和内联脚本不动"
assert out.count("</script>") == 3, "库里的 </script 要转义，否则页面提前结束"
assert "<!--" not in out and r'"\\1"' in out, "注释开头要转义，反斜杠不能丢"

print("show_pack 全部通过")
