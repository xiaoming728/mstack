#!/usr/bin/env node
// mstack 本地结构检查：零依赖，只用 Node 内置模块。
// 用法：node scripts/check.mjs [仓库根目录]，默认是本脚本上一级目录。
// 退出码：0 通过，1 有错误。零个 skill 是合法状态，但会明确报告"未加载任何 skill"。
import { existsSync, readdirSync, readFileSync, realpathSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

// Agent Skills 规范（agentskills.io/specification）：name 1–64 位小写字母、数字、单个连字符，不以连字符开头或结尾，且等于目录名。
const NAME = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const PLUGIN_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json";

export function checkName(name) {
  if (typeof name !== "string" || name.length === 0) return "name 为空";
  if (name.length > 64) return "name 超过 64 个字符";
  if (!NAME.test(name)) return "name 只能用小写字母、数字和单个连字符，且不能以连字符开头或结尾";
  return null;
}

export function checkDescription(description) {
  if (typeof description !== "string" || description.trim().length === 0) return "description 为空";
  if (description.length > 1024) return "description 超过 1024 个字符";
  return null;
}

// 只解析 SKILL.md 开头的 frontmatter 里 name 和 description 两个字段（支持单行值和 >- / | 多行块）。
export function parseFrontmatter(text) {
  const m = text.replace(/^\uFEFF/, "").match(/^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/);
  if (!m) return null;
  const lines = m[1].split(/\r?\n/);
  const out = {};
  for (let i = 0; i < lines.length; i++) {
    const kv = lines[i].match(/^([A-Za-z][\w-]*):\s*(.*)$/);
    if (!kv) continue;
    let value = kv[2].trim();
    if (/^[>|][-+]?$/.test(value)) {
      const block = [];
      while (i + 1 < lines.length && (/^\s+\S/.test(lines[i + 1]) || lines[i + 1].trim() === "")) block.push(lines[++i].trim());
      value = block.join(value.startsWith(">") ? " " : "\n").trim();
    } else {
      value = value.replace(/^(["'])(.*)\1$/, "$2");
    }
    out[kv[1]] = value;
  }
  return out;
}

// 技能改名后最容易漏改的是链接：SKILL.md 和 README 里的相对链接必须指向存在的文件。
function checkLinks(root, rel, errors) {
  const path = join(root, rel);
  if (!existsSync(path)) return;
  const text = readFileSync(path, "utf8");
  // 页内锚点按 GitHub 的规则由标题生成：转小写、去标点、空格换连字符。
  const anchors = new Set([...text.matchAll(/^#+ (.+)$/gm)].map((m) => m[1].trim().toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu, "").replace(/\s/g, "-")));
  for (const [, anchor] of text.matchAll(/\]\(#([^)\s]+)\)/g)) {
    if (!anchors.has(decodeURIComponent(anchor))) errors.push(`${rel} 的页内链接找不到对应标题：#${anchor}`);
  }
  for (const [, target] of text.matchAll(/\]\((?![a-z]+:|#)([^)#\s]+)[^)]*\)/g)) {
    if (!existsSync(join(dirname(path), target))) errors.push(`${rel} 的链接指向不存在的文件：${target}`);
  }
}

function readJson(root, rel, errors) {
  const path = join(root, rel);
  if (!existsSync(path)) {
    errors.push(`缺少 ${rel}`);
    return null;
  }
  let value;
  try {
    value = JSON.parse(readFileSync(path, "utf8").replace(/^\uFEFF/, ""));
  } catch (e) {
    errors.push(`${rel} 不是合法 JSON：${e.message}`);
    return null;
  }
  // null、false、数组等合法 JSON 也要拦下，否则后面的字段校验会被整体跳过。
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    errors.push(`${rel} 的顶层必须是 JSON 对象`);
    return null;
  }
  return value;
}

export function check(root) {
  const errors = [];
  const skills = [];

  const skillsDir = join(root, "skills");
  if (!existsSync(skillsDir) || !statSync(skillsDir).isDirectory()) errors.push("缺少 skills/ 目录");

  const pkg = readJson(root, "package.json", errors);
  if (pkg) {
    for (const script of ["check", "test", "verify"]) {
      if (typeof pkg.scripts?.[script] !== "string") errors.push(`package.json 缺少 scripts.${script}`);
    }
  }

  const plugin = readJson(root, "plugin.json", errors);
  const claudePlugin = readJson(root, ".claude-plugin/plugin.json", errors);
  const marketplace = readJson(root, ".claude-plugin/marketplace.json", errors);

  if (plugin) {
    if (plugin.$schema !== PLUGIN_SCHEMA) errors.push(`plugin.json 的 $schema 应为 ${PLUGIN_SCHEMA}`);
    const err = checkName(plugin.name);
    if (err) errors.push(`plugin.json：${err}`);
    if (typeof plugin.version !== "string" || plugin.version === "") errors.push("plugin.json 缺少 version");
  }
  if (plugin && pkg && plugin.version !== pkg.version) errors.push(`package.json 的 version ${pkg.version} 与 plugin.json 的 ${plugin.version} 不一致`);
  // 发布页的内容取自这一节，缺了发版会失败。
  const changelog = join(root, "CHANGELOG.md");
  if (!existsSync(changelog)) errors.push("缺少 CHANGELOG.md");
  else if (plugin && !readFileSync(changelog, "utf8").split(/\r?\n/).some((l) => l.startsWith(`## ${plugin.version} - `))) {
    errors.push(`CHANGELOG.md 缺少当前版本的一节：## ${plugin.version} - 日期`);
  }
  if (plugin && claudePlugin && JSON.stringify(plugin) !== JSON.stringify(claudePlugin)) {
    errors.push(".claude-plugin/plugin.json 与根目录 plugin.json 内容不一致");
  }
  if (marketplace) {
    const err = checkName(marketplace.name);
    if (err) errors.push(`marketplace.json：${err}`);
    if (!marketplace.owner || typeof marketplace.owner.name !== "string") errors.push("marketplace.json 缺少 owner.name");
    const entries = Array.isArray(marketplace.plugins) ? marketplace.plugins : [];
    if (entries.length === 0) errors.push("marketplace.json 的 plugins 为空");
    for (const entry of entries) {
      if (plugin && entry.name !== plugin.name) errors.push(`marketplace.json 条目 ${entry.name} 与 plugin.json 的 name ${plugin.name} 不一致`);
      if (typeof entry.source !== "string" || !entry.source.startsWith("./") || entry.source.includes("..")) {
        errors.push(`marketplace.json 条目 ${entry.name} 的 source 应为以 ./ 开头、不含 .. 的相对路径`);
      }
    }
  }

  if (existsSync(skillsDir) && statSync(skillsDir).isDirectory()) {
    for (const entry of readdirSync(skillsDir, { withFileTypes: true })) {
      if (!entry.isDirectory()) continue; // 允许 .gitkeep 之类的占位文件
      const rel = `skills/${entry.name}/SKILL.md`;
      const path = join(skillsDir, entry.name, "SKILL.md");
      if (!existsSync(path)) {
        errors.push(`${rel} 不存在`);
        continue;
      }
      checkLinks(root, rel, errors);
      const text = readFileSync(path, "utf8");
      // 正文里的 `/名字` 会被当成要用户输入的命令，指向没有的技能时用户敲了没反应。
      for (const [, name] of text.matchAll(/`\/(?:mstack:)?([a-z][a-z0-9-]*)`/g)) {
        if (!existsSync(join(skillsDir, name, "SKILL.md"))) errors.push(`${rel} 提到的命令 /${name} 不是 mstack 里的技能，改成现有技能或直接写出做法`);
      }
      const fm = parseFrontmatter(text);
      if (!fm) {
        errors.push(`${rel} 缺少 YAML frontmatter`);
        continue;
      }
      const nameErr = checkName(fm.name);
      if (nameErr) errors.push(`${rel}：${nameErr}`);
      else if (fm.name !== entry.name) errors.push(`${rel}：name "${fm.name}" 与目录名 "${entry.name}" 不一致`);
      const descErr = checkDescription(fm.description);
      if (descErr) errors.push(`${rel}：${descErr}`);
      // 只能手动启动要在两端同时设置：Claude Code 读 frontmatter，Codex 读 agents/openai.yaml。
      const yaml = join(skillsDir, entry.name, "agents", "openai.yaml");
      const manual = fm["disable-model-invocation"] === "true";
      const codexManual = existsSync(yaml) && /^\s+allow_implicit_invocation:\s*false\s*$/m.test(readFileSync(yaml, "utf8"));
      if (manual && !codexManual) errors.push(`${rel} 设了 disable-model-invocation，skills/${entry.name}/agents/openai.yaml 也要设 policy.allow_implicit_invocation: false`);
      if (!manual && codexManual) errors.push(`skills/${entry.name}/agents/openai.yaml 设了只能手动启动，${rel} 也要设 disable-model-invocation: true`);
      if (!nameErr && !descErr && fm.name === entry.name) skills.push(entry.name);
    }
  }

  for (const entry of readdirSync(root, { withFileTypes: true })) {
    if (entry.isFile() && /\.md$/.test(entry.name)) checkLinks(root, entry.name, errors);
  }

  return { ok: errors.length === 0, errors, skills };
}

if (process.argv[1] && realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url))) {
  const root = resolve(process.argv[2] ?? join(dirname(fileURLToPath(import.meta.url)), ".."));
  const { ok, errors, skills } = check(root);
  for (const e of errors) console.error(`FAIL ${e}`);
  if (!ok) {
    console.error(`检查未通过：${errors.length} 个错误`);
    process.exit(1);
  }
  console.log(
    skills.length === 0
      ? "检查通过：结构和清单有效；skills/ 下有 0 个 skill（合法空集，未加载任何 skill）"
      : `检查通过：结构和清单有效；${skills.length} 个 skill 校验通过：${skills.join(", ")}`,
  );
}
