// 官网的技能、安装命令和三种翻车都从 README 读，README 改了官网跟着改。结构对不上就让构建失败，不输出缺内容的页面。
const REPO = "https://github.com/xiaoming728/mstack";

const escape = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** 只支持 README 用到的行内写法：代码、加粗、链接。 */
export function inline(md) {
  return escape(md)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\[([^\]]+)\]\((https:[^)\s]+)\)/g, '<a href="$2">$1</a>');
}

export function parseReadme(text) {
  const md = text.replace(/\r\n/g, "\n");

  const groups = md.split(/^### /m).slice(1).map((part) => ({
    title: part.split("\n")[0].replace(/\s*[（(]\d+.*$/, ""),
    skills: [...part.matchAll(/^\| \[([a-z-]+)\]\((skills\/[^)]+)\) \| (.+?) \| (.+) \|$/gm)].map(([, name, path, say, does]) => ({
      name,
      href: `${REPO}/blob/main/${path}`,
      say: inline(say),
      does: inline(does),
    })),
  })).filter((g) => g.skills.length > 0);

  const install = [...md.matchAll(/<summary><strong>(.+?)<\/strong><\/summary>[\s\S]*?```bash\n([\s\S]*?)\n```/g)].map(([, name, command]) => ({
    name: name.replace(/<\/?code>/g, ""),
    command,
  }));

  const steps = [...md.matchAll(/^- (.*\*\*`(?:\/mstack:)?(think|spec|build|ship)`\*\*.*)$/gm)].slice(0, 4).map(([, body, name]) => ({ name, body: inline(body) }));
  const failures = [...md.matchAll(/^\d\. \*\*(.+?)\*\*[。.]?\s*(.+)$/gm)].map(([, title, body]) => ({ title: title.replace(/[.。]$/, ""), body: inline(body) }));

  if (groups.length !== 4 || install.length !== 4 || failures.length !== 3 || steps.map((s) => s.name).join() !== "think,spec,build,ship")
    throw new Error(`README 结构变了，官网读不全：技能分组 ${groups.length}/4，安装方式 ${install.length}/4，翻车 ${failures.length}/3，入口 ${steps.map((s) => s.name).join()}。改 README 或 site/src/lib/readme.mjs。`);
  return { groups, install, steps, failures };
}
