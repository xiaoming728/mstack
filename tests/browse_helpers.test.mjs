// 运行 browse 助手的回归用例（用例在 browse_helpers.py）。
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

test("browse 助手：光边不影响操作，站点记忆和流程脚本能用，安装可还原", () => {
  const script = fileURLToPath(new URL("./browse_helpers.py", import.meta.url));
  const [cmd, ...args] = process.platform === "win32" ? ["py", "-3"] : ["python3"];
  const r = spawnSync(cmd, [...args, script], { encoding: "utf8", env: { ...process.env, PYTHONUTF8: "1" } });
  assert.equal(r.status, 0, `${r.error ?? ""}${r.stdout}${r.stderr}`);
});
