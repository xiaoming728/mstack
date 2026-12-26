// 在隔离环境里画光边和鼠标，网页脚本读不到这里的变量。重复执行不会重复创建。
(() => {
  if (globalThis.__bhVisual) return;
  const css = `
  :host { all: initial !important; display: block !important; position: fixed !important; inset: 0 !important;
    width: 100vw !important; height: 100vh !important; background: none !important; overflow: hidden !important;
    pointer-events: none !important; z-index: 2147483647 !important; }
  @media print { :host { display: none !important; } }
  .all { --m: var(--c); position: absolute; inset: 0; opacity: 0; transition: opacity .3s; }
  .all.on { opacity: 1; }
  .all.shot, .all.shot * { visibility: hidden !important; }
  .all.done { --m: #059669; }
  .glow { position: absolute; inset: 0; animation: pulse 2s ease-in-out infinite; animation-delay: var(--d, 0ms);
    box-shadow: inset 0 0 15px color-mix(in srgb, var(--m) 70%, transparent),
      inset 0 0 25px color-mix(in srgb, var(--m) 50%, transparent),
      inset 0 0 35px color-mix(in srgb, var(--m) 20%, transparent); }
  .done .glow { animation: none; }
  @keyframes pulse { 0%, 100% { opacity: .6; } 50% { opacity: 1; } }
  .cur { position: absolute; left: 0; top: 0; width: 0; height: 0; visibility: hidden; will-change: transform; }
  .cur.at { visibility: visible; }
  svg { position: absolute; left: -4px; top: -3px; overflow: visible; transform-origin: 4px 3px;
    filter: drop-shadow(0 0 5px color-mix(in srgb, var(--m) 80%, transparent))
      drop-shadow(0 0 13px color-mix(in srgb, var(--m) 45%, transparent)); }
  path { fill: var(--m); stroke: #fff; stroke-width: 2; stroke-linejoin: round; }
  .tag { position: absolute; left: 14px; top: 20px; max-width: 320px; overflow: hidden; text-overflow: ellipsis;
    white-space: nowrap; font: 500 12px/16px system-ui, sans-serif; padding: 3px 8px; border-radius: 4px 9px 9px 9px;
    color: var(--t); background: color-mix(in srgb, var(--m) 80%, #000); box-shadow: 0 1px 3px #0003; }
  .done .tag { color: #fff; }
  .tag.left { left: auto; right: 4px; border-radius: 9px 4px 9px 9px; }
  .tag.up { top: auto; bottom: 8px; }
  .ring { position: absolute; width: 34px; height: 34px; margin: -17px; box-sizing: border-box; border-radius: 50%;
    border: 3px solid var(--m); background: color-mix(in srgb, var(--m) 30%, transparent); animation: ring .65s ease-out forwards; }
  @keyframes ring { from { transform: scale(.22); opacity: .95; } to { transform: scale(1); opacity: 0; } }
  .aim { position: absolute; box-sizing: border-box; border: 2px solid var(--m); border-radius: 6px;
    background: color-mix(in srgb, var(--m) 10%, transparent); transition: opacity .35s; }
  .aim.out { opacity: 0; }
  @keyframes fade { from { opacity: .95; } to { opacity: 0; } }
  @media (prefers-reduced-motion: reduce) { .glow { animation: none; } .ring { animation-name: fade; } }`;
  const el = (cls, parent) => {
    const e = document.createElement("div");
    e.className = cls;
    parent?.append(e);
    return e;
  };
  const host = document.createElement("div");
  host.setAttribute("aria-hidden", "true");
  host.setAttribute("popover", "manual");
  const root = host.attachShadow({ mode: "closed" });
  const sheet = new CSSStyleSheet(); // 网页禁止内联样式时，这种写法仍然有效
  sheet.replaceSync(css);
  root.adoptedStyleSheets = [sheet];
  const all = el("all", root);
  el("glow", all);
  const cur = el("cur", all);
  const svg = cur.appendChild(document.createElementNS("http://www.w3.org/2000/svg", "svg"));
  svg.setAttribute("width", "25");
  svg.setAttribute("height", "26");
  svg.appendChild(document.createElementNS("http://www.w3.org/2000/svg", "path")).setAttribute("d",
    "M5 3.6 19.6 8.7c1.8.6 1.8 2.6.1 3.1l-4.3 1.3c-.7.2-1.1.6-1.3 1.3l-1.2 4.4c-.5 1.8-2.6 1.8-3.2.1L3.3 5.4C2.9 4.2 3.8 3.2 5 3.6z");
  const tag = el("tag", cur);

  const IDLE = 60000; // AI 中途退出时，光边不会一直亮着
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let pos = null, timer = 0;
  const later = (fn, ms) => { clearTimeout(timer); timer = setTimeout(fn, ms); };
  const clear = () => { clearTimeout(timer); clearTimeout(rest); unframe(); told = ""; all.classList.remove("on", "done"); host.remove(); pos = null; cur.classList.remove("at"); };

  function show(color) {
    if (!document.documentElement || location.href === "about:blank") return false;
    const [r, g, b] = [1, 3, 5].map(i => parseInt(color.slice(i, i + 2), 16));
    all.style.setProperty("--c", color);
    all.style.setProperty("--t", (r * 299 + g * 587 + b * 114) / 1000 > 175 ? "#141413" : "#fff");
    if (!told) say();
    if (!host.isConnected) document.documentElement.append(host);
    try {
      // 网页的对话框会盖住光边，这时重新置顶
      const covered = [...document.querySelectorAll(":modal, :popover-open")].some(e => e !== host);
      const open = host.matches(":popover-open");
      if (!open || covered) {
        all.style.setProperty("--d", `${-(performance.now() % 2000)}ms`);
        if (open) host.hidePopover();
        host.showPopover();
      }
    } catch {}
    void all.offsetWidth;
    all.classList.remove("done", "shot");
    all.classList.add("on");
    later(clear, IDLE);
    return true;
  }

  const task = () => document.title.match(/^🐴([^\s📌✋]+)/u)?.[1] || "AI";
  let rest = 0, told = ""; // told 是 AI 自己写的说明，一直留到它换下一句
  function say(step, byAI) {
    clearTimeout(rest);
    told = byAI ? step : "";
    tag.textContent = step ? `${task()} · ${step}` : task();
    // 这一步早就做完了还写着它，会让人以为 AI 卡在这里
    if (step && !byAI) rest = setTimeout(say, 4000);
  }

  const ACTIVE = "a,button,input,select,textarea,label,summary,[contenteditable],[role=button],[role=link],[role=tab],[role=menuitem],[role=option],[role=checkbox],[role=radio],[role=switch],[role=combobox],[role=textbox]";
  function at(x, y) {
    let hit = document.elementFromPoint(x, y);
    for (let inner; (inner = hit?.shadowRoot?.elementFromPoint(x, y)) && inner !== hit;) hit = inner;
    return hit?.closest(ACTIVE) ?? hit;
  }
  // 元素叫什么。输入框只取栏目名，不取里面填的内容，免得露出密码
  function named(e) {
    if (!e?.matches(ACTIVE)) return "";
    const field = e.matches("input:not([type=button],[type=submit],[type=reset]),select,textarea,[contenteditable],[role=textbox],[role=combobox]");
    const by = e.getAttribute("aria-labelledby")?.split(/\s+/).map(id => e.getRootNode().getElementById?.(id)?.textContent).join(" ");
    const name = [by, e.getAttribute("aria-label"), e.labels?.[0] && [...e.labels[0].childNodes].filter(n => !n.matches?.("select,textarea")).map(n => n.textContent).join(" "),
      e.getAttribute("placeholder"), !field && (e.innerText || e.value), e.getAttribute("title"), e.querySelector("img[alt]")?.alt]
      .map(t => (typeof t === "string" ? t : "").replace(/\s+/g, " ").trim()).find(Boolean) ?? "";
    const chars = [...name];
    return chars.length > 16 ? `${chars.slice(0, 15).join("")}…` : name;
  }

  let frame = null; // 当前的框；元素移动时跟着走，元素没了就消失
  function unframe(ms = 0) {
    const old = frame;
    frame = null;
    if (!old) return;
    old.classList.add("out");
    setTimeout(() => old.remove(), ms || 400);
  }
  function outline(target) {
    unframe();
    const box = target?.getBoundingClientRect();
    if (!box?.width || box.width * box.height > innerWidth * innerHeight * .3) return;
    const mine = frame = el("aim", all);
    const follow = () => {
      const b = target.getBoundingClientRect();
      if (!mine.isConnected) return;
      if (!target.isConnected || !b.width) return mine.remove();
      mine.style.cssText = `left:${b.left - 3}px;top:${b.top - 3}px;width:${b.width + 6}px;height:${b.height + 6}px`;
      requestAnimationFrame(follow);
    };
    follow();
  }

  function press(x, y) {
    const ring = el("ring", all);
    ring.style.left = `${x}px`;
    ring.style.top = `${y}px`;
    setTimeout(() => ring.remove(), 700);
    if (!still.matches) svg.animate([{ scale: 1 }, { scale: .84 }, { scale: 1 }], 240);
  }

  const VERB = { click: "点击", fill: "填写", upload: "上传文件", scroll: "滚动页面" };
  // 返回操作前要等多少毫秒；没人看得见时返回 0，不拖慢操作
  function act(x, y, color, kind, selector, words) {
    if (!show(color)) return 0;
    const target = kind === "scroll" ? null : selector ? document.querySelector(selector) : at(x, y);
    const name = named(target);
    say(words || VERB[kind] + (name && `「${name}」`), !!words);
    outline(target);
    const held = frame;
    const from = pos ?? { x: Math.min(x + 130, innerWidth - 20), y: Math.min(y + 100, innerHeight - 20) };
    const dx = x - from.x, dy = y - from.y, far = Math.hypot(dx, dy);
    pos = { x, y };
    cur.getAnimations().forEach(a => a.cancel());
    cur.style.transform = `translate(${x}px, ${y}px)`;
    cur.classList.add("at");
    tag.classList.toggle("left", x + 22 + tag.offsetWidth > innerWidth);
    tag.classList.toggle("up", y + 44 > innerHeight);
    if (document.hidden) { unframe(); return 0; }
    let ms = 0;
    if (far > 2 && !still.matches) {
      ms = Math.min(400, 120 + far * .4);
      const side = dx > 0 ? 1 : -1, arc = Math.min(far * .24, 90) * -side;
      cur.animate(Array.from({ length: 25 }, (_, i) => {
        const u = i / 24, p = u * u * (3 - 2 * u), bend = Math.sin(Math.PI * p), off = arc * bend / far;
        return { transform: `translate(${from.x + dx * p - dy * off}px, ${from.y + dy * p + dx * off}px) rotate(${22 * side * bend}deg)` };
      }), ms);
    }
    if (kind === "scroll") return 0;
    setTimeout(press, ms, x, y);
    // 填写和上传由 settle 收框；中途出错也不会一直框着
    setTimeout(() => frame === held && unframe(), ms + (kind === "click" ? 1000 : 30000));
    return ms + 80;
  }

  function note(step, color, byAI) {
    if (show(color)) say(step, byAI);
  }

  // 返回要等多少毫秒，用户才来得及看到变绿
  function done() {
    if (!host.isConnected || !all.classList.contains("on")) return 0;
    all.classList.add("done");
    unframe();
    say();
    tag.textContent = "已完成";
    later(() => { all.classList.remove("on"); later(clear, 300); }, 1300);
    return document.hidden ? 0 : 1200;
  }

  function shot(on) {
    all.classList.toggle("shot", on);
    return host.isConnected;
  }

  function spot(selector) {
    const box = document.querySelector(selector)?.getBoundingClientRect();
    if (!box?.width || !box.height) return null;
    const x = box.left + Math.min(box.width / 2, 150), y = box.top + box.height / 2;
    return x < 0 || y < 0 || x > innerWidth || y > innerHeight ? null : [x, y];
  }

  globalThis.__bhVisual = { show, act, note, settle: () => unframe(), done, clear, shot, spot };
})();
