// 运行 spec 技能核对脚本的回归用例（用例在 spec_check.py）。
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

test("spec 核对脚本：模板示例通过，改坏后能报出来", () => {
  const script = fileURLToPath(new URL("./spec_check.py", import.meta.url));
  const [cmd, ...args] = process.platform === "win32" ? ["py", "-3"] : ["python3"];
  const r = spawnSync(cmd, [...args, script], { encoding: "utf8", env: { ...process.env, PYTHONUTF8: "1" } });
  assert.equal(r.status, 0, `${r.error ?? ""}${r.stdout}${r.stderr}`);
});
