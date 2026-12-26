// 真实 Chrome 跨进程用例单独由 tests/browse_chrome.py 运行。
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

for (const [title, command] of [
  ["R-001 R-002 R-005 独立安装、启动与通道选择", ["browse_runtime.py"]],
  ["R-003 标签归属、事件与权限", ["-m", "unittest", "discover", "-s", "browse_engine"]],
  ["R-004 光边、站点记忆、流程和旧脚本", ["browse_helpers.py"]],
]) {
  test(title, () => {
    const cwd = fileURLToPath(new URL(".", import.meta.url));
    const [cmd, ...args] = process.platform === "win32" ? ["py", "-3"] : ["python3"];
    const result = spawnSync(cmd, [...args, "-B", ...command], {
      cwd,
      encoding: "utf8",
      env: { ...process.env, PYTHONUTF8: "1", PYTHONOPTIMIZE: "0" },
    });
    assert.equal(result.status, 0, `${result.error ?? ""}${result.stdout}${result.stderr}`);
  });
}
