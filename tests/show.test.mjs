// 运行 show 技能打包脚本的回归用例（用例在 show_pack.py）。
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

test("show 打包脚本：外部库嵌进页面，其余内容不动", () => {
  const script = fileURLToPath(new URL("./show_pack.py", import.meta.url));
  const [cmd, ...args] = process.platform === "win32" ? ["py", "-3"] : ["python3"];
  const r = spawnSync(cmd, [...args, script], { encoding: "utf8", env: { ...process.env, PYTHONUTF8: "1" } });
  assert.equal(r.status, 0, `${r.error ?? ""}${r.stdout}${r.stderr}`);
});
