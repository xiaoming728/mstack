// 全站动效。系统开了「减少动态效果」时，只画出联动图的连线，其余保持静态排版。
const calm = matchMedia("(prefers-reduced-motion: reduce)");

/** 首屏卡片：跟着鼠标错位，能抓起来甩，松手弹回原位。 */
function heroCards() {
  const hero = document.querySelector(".hero");
  const items = [...hero.querySelectorAll(".stage > li")].map((el, i) => ({ el, depth: [14, 30, 20, 26, 44, 38, 52][i], x: 0, y: 0, vx: 0, vy: 0 }));
  const mouse = { x: 0, y: 0 };
  let held = null;
  let frame = 0;

  const step = () => {
    let moving = false;
    for (const it of items) {
      if (it === held) { it.vx *= 0.8; it.vy *= 0.8; moving = true; }
      else {
        it.vx = (it.vx + (mouse.x * it.depth - it.x) * 0.06) * 0.86;
        it.vy = (it.vy + (mouse.y * it.depth - it.y) * 0.06) * 0.86;
        it.x += it.vx;
        it.y += it.vy;
        if (Math.abs(it.vx) + Math.abs(it.vy) > 0.02) moving = true;
      }
      const lean = Math.max(-18, Math.min(18, it.vx * 0.5));
      it.el.style.transform = `translate3d(${it.x.toFixed(2)}px, ${it.y.toFixed(2)}px, 0) rotate(${lean.toFixed(2)}deg)`;
    }
    frame = moving ? requestAnimationFrame(step) : 0;
  };
  const wake = () => { frame ||= requestAnimationFrame(step); };

  // 触屏留给滚动，只有鼠标和触控笔能错位、能抓。
  hero.addEventListener("pointermove", (e) => {
    if (e.pointerType === "touch") return;
    if (held) {
      held.vx = e.clientX - held.px;
      held.vy = e.clientY - held.py;
      held.x += held.vx;
      held.y += held.vy;
      held.px = e.clientX;
      held.py = e.clientY;
    } else {
      mouse.x = e.clientX / innerWidth - 0.5;
      mouse.y = e.clientY / innerHeight - 0.5;
    }
    wake();
  });
  hero.addEventListener("pointerleave", () => { mouse.x = mouse.y = 0; wake(); });
  for (const it of items) {
    it.el.addEventListener("pointerdown", (e) => {
      if (e.pointerType === "touch" || e.button !== 0) return;
      e.preventDefault();
      it.el.setPointerCapture(e.pointerId);
      it.el.classList.add("held");
      Object.assign(it, { px: e.clientX, py: e.clientY, vx: 0, vy: 0 });
      held = it;
      wake();
    });
    const drop = () => { if (held === it) held = null; it.el.classList.remove("held"); wake(); };
    it.el.addEventListener("pointerup", drop);
    it.el.addEventListener("pointercancel", drop);
  }
}

/** 联动图：主线随滚动往下走，走到哪一步就点亮那一步调用的技能，遇到要你拍板的地方停一下。 */
function skillMap(map) {
  const NS = "http://www.w3.org/2000/svg";
  const HOLD = 70;
  const make = (tag, cls, parent) => { const el = document.createElementNS(NS, tag); el.setAttribute("class", cls); parent.append(el); return el; };
  const svg = make("svg", "", map);
  svg.setAttribute("aria-hidden", "true");
  const base = make("g", "", svg);
  const top = make("g", "", svg);
  const rail = make("line", "", base);
  const spine = make("line", "lit", top);

  const nodes = [...map.querySelectorAll("[data-node]")].map((el) => ({ el, gate: el.classList.contains("gate"), y: 0 }));
  const hubs = Object.fromEntries([...map.querySelectorAll(".hub .tile")].map((el) => [el.dataset.name, el]));
  const skills = [...map.querySelectorAll("[data-by]")];
  const edges = Object.keys(hubs).flatMap((from) => skills.filter((el) => el.dataset.by.split(" ").includes(from)).map((el, i) => {
    const lit = make("path", "lit", top);
    lit.setAttribute("pathLength", "1");
    lit.style.setProperty("--d", `${i * 0.09}s`);
    return { from, el, i, base: make("path", "", base), lit };
  }));

  // 倾斜和弹跳都不影响 offset 系列的值，连线不会跟着抖。
  const box = (el) => {
    let x = 0, y = 0;
    for (let n = el; n !== map; n = n.offsetParent) { x += n.offsetLeft; y += n.offsetTop; }
    return { x, y, w: el.offsetWidth, h: el.offsetHeight, cx: x + el.offsetWidth / 2, cy: y + el.offsetHeight / 2 };
  };
  const place = () => {
    for (const n of nodes) n.y = box(n.gate ? n.el.firstElementChild : n.el).cy;
    const cx = box(hubs.think).cx;
    for (const line of [rail, spine]) { line.setAttribute("x1", cx); line.setAttribute("x2", cx); line.setAttribute("y1", nodes[0].y); }
    rail.setAttribute("y2", nodes.at(-1).y);
    const narrow = matchMedia("(max-width: 900px)").matches;
    for (const e of edges) {
      const h = box(hubs[e.from]);
      const s = box(e.el);
      const down = s.cy > h.cy ? 1 : -1;
      const end = s.cy - down * (s.h / 2 - 6);
      const r = 10;
      let d;
      if (narrow) {
        const x = h.x + h.w - 12;
        const y = s.cy - down * (s.h / 2 + 14);
        d = `M${x} ${h.cy}V${y - down * r}Q${x} ${y} ${x + r} ${y}H${s.cx - r}Q${s.cx} ${y} ${s.cx} ${y + down * r}V${end}`;
      } else d = `M${h.cx} ${h.cy}H${s.cx - r}Q${s.cx} ${h.cy} ${s.cx} ${h.cy + down * r}V${end}`;
      e.base.setAttribute("d", d);
      e.lit.setAttribute("d", d);
    }
  };
  place();

  const pick = (name) => {
    map.classList.toggle("pick", Boolean(name));
    for (const el of map.querySelectorAll(".hot")) el.classList.remove("hot");
    if (!name) return;
    map.querySelector(`[data-name="${name}"]`).classList.add("hot");
    for (const e of edges) if (e.from === name || e.el.dataset.name === name) for (const el of [e.lit, e.el, hubs[e.from]]) el.classList.add("hot");
  };
  for (const el of [...Object.values(hubs), ...skills]) {
    el.addEventListener("pointerenter", (e) => { if (e.pointerType !== "touch") pick(el.dataset.name); });
    el.addEventListener("pointerleave", () => pick());
    el.addEventListener("focus", () => { if (el.matches(":focus-visible")) pick(el.dataset.name); });
    el.addEventListener("blur", () => pick());
  }

  if (calm.matches) {
    spine.setAttribute("y2", nodes.at(-1).y);
    new ResizeObserver(() => { place(); spine.setAttribute("y2", nodes.at(-1).y); }).observe(map);
    return;
  }

  map.classList.add("play");
  const dot = make("circle", "", svg);
  dot.setAttribute("r", 5);
  let head = nodes[0].y;
  let goal = head;
  let frame = 0;
  const light = (n) => {
    n.el.classList.add("on");
    if (n.gate) return;
    const hub = n.el.firstElementChild;
    hub.classList.add("on");
    for (const e of edges) {
      if (e.from !== hub.dataset.name) continue;
      e.lit.classList.add("on");
      e.el.style.setProperty("--d", `${0.35 + e.i * 0.09}s`);
      e.el.classList.add(e.el.classList.contains("on") ? "again" : "on");
    }
  };
  // 过了拍板点先停 HOLD 像素，再用同样的距离追上来。
  const aim = () => {
    const raw = innerHeight * 0.62 - map.getBoundingClientRect().top;
    let y = raw;
    for (const n of nodes) {
      if (!n.gate || raw < n.y || raw > n.y + HOLD * 2) continue;
      y = n.y + Math.max(0, raw - n.y - HOLD) * 2;
    }
    goal = Math.max(goal, Math.min(nodes.at(-1).y, y));
    return raw;
  };
  const step = () => {
    const raw = aim();
    head += (goal - head) * 0.16;
    if (goal - head < 0.5) head = goal;
    for (const n of nodes) {
      if (raw > n.y - 1 && head >= n.y - 1 && !n.el.classList.contains("on")) light(n);
      if (n.gate) n.el.classList.toggle("wait", Math.abs(head - n.y) < 1);
    }
    spine.setAttribute("y2", head);
    dot.setAttribute("cx", spine.getAttribute("x1"));
    dot.setAttribute("cy", head);
    frame = head < goal ? requestAnimationFrame(step) : 0;
  };
  const run = () => { frame ||= requestAnimationFrame(step); };
  addEventListener("scroll", run, { passive: true });
  // 换屏宽后各步的位置全变了：按已点亮的最后一步重新定位主线。
  new ResizeObserver(() => {
    place();
    const last = nodes.filter((n) => n.el.classList.contains("on")).at(-1) ?? nodes[0];
    head = goal = last.y;
    run();
  }).observe(map);
}

/** 页尾：技能方块按重力掉下来，落在页脚线上。 */
async function dropSkills(pile) {
  const { Bodies, Body, Composite, Constraint, Engine } = (await import("matter-js")).default;
  const names = pile.dataset.names.split(" ");
  const engine = Engine.create({ enableSleeping: true });
  const floor = Bodies.rectangle(0, 0, 9000, 200, { isStatic: true });
  const walls = [0, 1].map(() => Bodies.rectangle(0, 0, 200, 9000, { isStatic: true }));
  // 先换成铺满整节的布局再量尺寸，否则地面会放错高度。
  pile.replaceChildren();
  pile.classList.add("live");
  let width = pile.clientWidth;
  const height = pile.clientHeight;
  const place = () => {
    Body.setPosition(floor, { x: 0, y: height + 100 });
    Body.setPosition(walls[0], { x: -100, y: 0 });
    Body.setPosition(walls[1], { x: width + 100, y: 0 });
  };
  place();
  Composite.add(engine.world, [floor, ...walls]);

  const base = Math.max(54, Math.min(104, width / 11));
  const tiles = names.map((name, i) => {
    const size = base * [1, 0.82, 1.12, 0.9][i % 4];
    const el = document.createElement("span");
    el.className = "tile";
    el.textContent = name;
    el.style.setProperty("--s", `${size}px`);
    pile.append(el);
    const body = Bodies.rectangle(
      size + ((i * 0.618) % 1) * (width - size * 2), -size - i * base * 0.75, size, size,
      { chamfer: { radius: size * 0.25 }, restitution: 0.35, friction: 0.5, angle: ((i * 7) % 11) / 11 - 0.5 },
    );
    Composite.add(engine.world, body);
    return { el, body, size };
  });

  const draw = () => {
    for (const { el, body, size } of tiles) el.style.transform = `translate3d(${body.position.x - size / 2}px, ${body.position.y - size / 2}px, 0) rotate(${body.angle}rad)`;
  };
  // 先摆到节的上方，否则第一帧会全堆在左上角。
  draw();

  let grab = null;
  let visible = false;
  let frame = 0;
  let last = 0;
  let debt = 0;
  const tick = (now) => {
    // 固定步长，高刷新率屏幕上下落速度一样；切回标签页时最多补 3 步。
    debt = Math.min(debt + (last ? now - last : 16), 50);
    last = now;
    for (; debt >= 16; debt -= 16) Engine.update(engine, 16);
    draw();
    const awake = grab || tiles.some((t) => !t.body.isSleeping);
    frame = visible && awake ? requestAnimationFrame(tick) : 0;
    if (!frame) last = 0;
  };
  const wake = () => { if (visible) frame ||= requestAnimationFrame(tick); };
  const stir = () => { for (const t of tiles) t.body.isSleeping = false; wake(); };
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; wake(); }).observe(pile);
  new ResizeObserver(() => { if (pile.clientWidth === width) return; width = pile.clientWidth; place(); for (const t of tiles) if (t.body.position.x > width - t.size / 2) Body.setPosition(t.body, { x: width - t.size, y: t.body.position.y }); stir(); }).observe(pile);

  const point = (e) => { const r = pile.getBoundingClientRect(); return { x: Math.max(0, Math.min(width, e.clientX - r.left)), y: Math.min(height - 10, e.clientY - r.top) }; };
  for (const t of tiles) {
    t.el.addEventListener("pointerdown", (e) => {
      if (e.pointerType === "touch" || e.button !== 0) return;
      e.preventDefault();
      t.el.setPointerCapture(e.pointerId);
      const p = point(e);
      const offset = { x: p.x - t.body.position.x, y: p.y - t.body.position.y };
      grab = Constraint.create({ pointA: p, bodyB: t.body, pointB: offset, length: 0, stiffness: 0.12, damping: 0.08 });
      Composite.add(engine.world, grab);
      stir();
    });
    t.el.addEventListener("pointermove", (e) => { if (grab?.bodyB === t.body) grab.pointA = point(e); });
    const release = () => { if (grab?.bodyB !== t.body) return; Composite.remove(engine.world, grab); grab = null; stir(); };
    t.el.addEventListener("pointerup", release);
    t.el.addEventListener("pointercancel", release);
    // 点一下（手机上轻点）就弹飞。
    t.el.addEventListener("click", () => {
      stir();
      Body.setVelocity(t.body, { x: (Math.random() - 0.5) * 12, y: -15 });
      Body.setAngularVelocity(t.body, (Math.random() - 0.5) * 0.5);
    });
  }
}

/** 从按钮里迸出一把星星。 */
export function burst(from) {
  if (calm.matches) return;
  const r = from.getBoundingClientRect();
  for (let i = 0; i < 16; i++) {
    const star = document.createElement("i");
    star.className = "spark";
    star.textContent = "★";
    star.style.left = `${r.left + r.width / 2}px`;
    star.style.top = `${r.top + r.height / 2}px`;
    document.body.append(star);
    const angle = (i / 16) * Math.PI * 2;
    const reach = 60 + Math.random() * 70;
    const x = Math.cos(angle) * reach;
    const y = Math.sin(angle) * reach;
    star.animate(
      [
        { transform: "translate(-50%, -50%) scale(.2)", opacity: 1 },
        { transform: `translate(calc(-50% + ${x}px), calc(-50% + ${y}px)) scale(1.1) rotate(140deg)`, opacity: 1, offset: 0.55 },
        { transform: `translate(calc(-50% + ${x * 1.15}px), calc(-50% + ${y + 70}px)) scale(.5) rotate(260deg)`, opacity: 0 },
      ],
      { duration: 900 + Math.random() * 300, easing: "cubic-bezier(.2, .7, .3, 1)" },
    ).onfinish = () => star.remove();
  }
}

export function start() {
  const map = document.querySelector(".map");
  if (map) skillMap(map);
  const pile = document.querySelector(".pile");
  if (calm.matches || !pile) return;
  heroCards();
  const near = new IntersectionObserver(([e]) => {
    if (!e.isIntersecting) return;
    near.disconnect();
    dropSkills(pile);
  }, { threshold: 0.3 });
  near.observe(pile);
}
