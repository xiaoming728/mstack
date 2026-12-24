// 在页面里运行，找出肉眼容易漏掉的排版问题，返回问题列表，空数组是没找到。
// 用浏览器工具执行整个文件，或粘进控制台。桌面和手机宽度各跑一次。
(() => {
  const found = [], say = (kind, el) => found.push(`${kind}：${(el.textContent || el.tagName).trim().replace(/\s+/g, ' ').slice(0, 40)}`);
  const visible = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const hits = (a, b, gap = 1) => a.left < b.right - gap && b.left < a.right - gap && a.top < b.bottom - gap && b.top < a.bottom - gap;
  const root = document.documentElement, width = root.clientWidth; // 手机模式下 innerWidth 会被撑宽，不能用来比
  if (root.scrollWidth > width) found.push('整页可以左右滚动');

  for (const el of document.querySelectorAll('body *')) {
    if (!visible(el) || el.closest('svg, script')) continue;
    const s = getComputedStyle(el), own = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.data).join('');
    if (s.overflowX !== 'visible' && el.scrollWidth > el.clientWidth + 1 && width >= 768) say('内容被裁掉或要横向滚动', el);
    if (own.trim().length > 6 && el.clientWidth && el.clientWidth < parseFloat(s.fontSize) * 5 && el.clientHeight > parseFloat(s.fontSize) * 6) say('文字被挤成细条', el);
    if (own.trim() && s.fontFamily === 'monospace') say('代码没设字体，用了浏览器默认的', el);
    if (/[\u4e00-\u9fff]/.test(own) && /mono/i.test(s.fontFamily) && !/PingFang|YaHei|Noto Sans|Hiragino|Heiti/i.test(s.fontFamily)) say('等宽字体没写中文字体', el);
  }

  for (const svg of document.querySelectorAll('svg')) {
    if (!visible(svg)) continue;
    const all = [...svg.querySelectorAll('*')], texts = all.filter(e => e.tagName === 'text' && visible(e));
    const box = new Map(texts.map(t => [t, t.getBoundingClientRect()]));
    texts.forEach((t, i) => {
      if (/[\u4e00-\u9fff]/.test(t.textContent) && /mono/i.test(getComputedStyle(t).fontFamily) && !/PingFang|YaHei|Noto Sans|Hiragino|Heiti/i.test(getComputedStyle(t).fontFamily)) say('等宽字体没写中文字体', t);
      texts.slice(i + 1).forEach(o => { if (hits(box.get(t), box.get(o), 2)) say('两段字重叠', t); });
    });
    // 字的中点落在哪个最小的框里，就不该超出那个框的左右边
    const rects = all.filter(e => e.tagName === 'rect' && !e.closest('defs')).map(e => e.getBoundingClientRect());
    // 一个框完整套在另一个里是正常的，只压住一部分才是重叠
    const holds = (a, b) => a.left <= b.left + 2 && a.right >= b.right - 2 && a.top <= b.top + 2 && a.bottom >= b.bottom - 2;
    rects.forEach((a, i) => rects.slice(i + 1).forEach(b => {
      if (!hits(a, b, 5) || holds(a, b) || holds(b, a)) return;
      const name = q => (texts.find(t => holds(q, box.get(t)))?.textContent || '没有字的框').trim().slice(0, 20);
      found.push(`两个框重叠：${name(a)} / ${name(b)}`);
    }));
    for (const t of texts) {
      const b = box.get(t), x = (b.left + b.right) / 2, y = (b.top + b.bottom) / 2;
      const home = rects.filter(q => x > q.left && x < q.right && y > q.top && y < q.bottom).sort((a, b) => a.width * a.height - b.width * b.height)[0];
      if (home && (b.left < home.left - 1 || b.right > home.right + 1)) say('字超出边框', t);
    }
    for (const line of all) {
      if (!/^(path|line|polyline)$/.test(line.tagName) || line.closest('defs') || getComputedStyle(line).stroke === 'none') continue;
      const m = line.getScreenCTM(), length = line.getTotalLength(), order = all.indexOf(line);
      const points = Array.from({ length: Math.ceil(length / 3) + 1 }, (_, k) => line.getPointAtLength(k * 3).matrixTransform(m));
      const inside = (r, p) => p.x > r.left + 1 && p.x < r.right - 1 && p.y > r.top + 2 && p.y < r.bottom - 2;
      for (const t of texts) {
        // 线先画、字下面垫了底框的不算压字
        const p = points.find(p => inside(box.get(t), p));
        const covered = p && all.some((e, k) => e.tagName === 'rect' && k > order && k < all.indexOf(t) && getComputedStyle(e).fill !== 'none' && inside(e.getBoundingClientRect(), p));
        if (p && !covered) say('线穿过文字', t);
      }
    }
  }
  // 正文只算看得见的字：一个汉字、一个英文词或一个数字算一个；代码块、按钮和折叠起来的不算
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let words = 0;
  while (walker.nextNode()) {
    const el = walker.currentNode.parentElement;
    if (!el.closest('pre, script, style, details, button') && visible(el)) words += (walker.currentNode.data.match(/[\u4e00-\u9fff]|[\w./<>*-]+/g) || []).length;
  }
  if (words > 800) found.push(`正文 ${words} 字，超过 800，删掉重复的和没人问的`);
  return [...new Set(found)];
})();
