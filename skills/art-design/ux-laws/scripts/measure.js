// Measures objective UX-law signals on the page it runs in, at the current viewport.
//
// This file is one expression. Evaluate its contents in the page and it returns a plain,
// JSON-serializable object. For example:
//   Playwright:  JSON.stringify(await page.evaluate(fs.readFileSync(path, 'utf8')), null, 2)
//   Chrome:      paste into the DevTools console, or use an extension's JavaScript tool
// Run it once per viewport width you care about (resize first). It does not touch the page.
//
// The numbers are leads, not verdicts. See references/review.md.
(() => {
  const LIMIT = 12;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const round = (n) => Math.round(n * 10) / 10;
  const clip = (text, n) => (text || '').replace(/\s+/g, ' ').trim().slice(0, n);

  const isShown = (el) => {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility !== 'visible' || +s.opacity === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };

  // A short, human-readable name that never includes what the person typed into a field.
  const describe = (el, withText = true) => {
    const type = (el.getAttribute('type') || '').toLowerCase();
    const buttonValue = ['button', 'submit', 'reset'].includes(type) ? el.value : '';
    const own = el.matches('input, textarea, select') ? el.placeholder || el.name : withText ? el.textContent : el.getAttribute('name');
    const text = clip(el.getAttribute('aria-label') || buttonValue || own || el.title, 30);
    return el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (text ? ` "${text}"` : '');
  };

  const parseColor = (raw) => {
    const m = /^rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)/.exec(raw);
    return m ? { r: +m[1], g: +m[2], b: +m[3], a: m[4] === undefined ? 1 : +m[4] } : null;
  };
  const hex = (raw) => {
    const c = parseColor(raw);
    return c ? '#' + [c.r, c.g, c.b].map((v) => v.toString(16).padStart(2, '0')).join('') : raw;
  };
  const backdrop = (el) => {
    for (let e = el; e; e = e.parentElement) {
      const c = parseColor(getComputedStyle(e).backgroundColor);
      if (c && c.a >= 0.9) return c;
    }
    return { r: 255, g: 255, b: 255, a: 1 };
  };
  const isFilled = (el) => {
    const s = getComputedStyle(el);
    const own = parseColor(s.backgroundColor);
    if (s.backgroundImage !== 'none') return true;
    if (!own || own.a < 0.9) return false;
    const back = backdrop(el.parentElement || el);
    return Math.abs(own.r - back.r) + Math.abs(own.g - back.g) + Math.abs(own.b - back.b) >= 100;
  };

  const top = (counts, total, n = 6) =>
    Object.entries(counts)
      .sort((a, b) => b[1] - a[1])
      .slice(0, n)
      .map(([value, chars]) => ({ value, share: Math.round((chars / total) * 100) }));

  const inViewport = (r) => r.bottom > 0 && r.top < vh && r.right > 0 && r.left < vw;

  // ---- Targets (Fitts) ------------------------------------------------------
  const SELECTOR =
    'a[href], button, input:not([type=hidden]), select, textarea, summary, [role=button], [role=link], [role=tab], [role=menuitem], [role=checkbox], [role=radio], [role=switch], [tabindex]:not([tabindex="-1"])';
  const found = [...document.querySelectorAll(SELECTOR)].filter((el) => !el.disabled);
  const targets = [];
  for (const el of found) {
    let box = el;
    const labels = el.labels ? [...el.labels].filter(isShown) : [];
    if (!isShown(el)) {
      if (!labels.length) continue;
      box = labels[0]; // a visually hidden native control: its label is the target
    }
    if (found.some((other) => other !== el && el.contains(other))) continue; // a container, not a target
    if (el.tagName === 'A' && getComputedStyle(el).display === 'inline') {
      const parentText = clip(el.parentElement && el.parentElement.textContent, 1000).length;
      if (parentText > clip(el.textContent, 1000).length + 20) continue; // inline link inside a sentence
    }
    let r = box.getBoundingClientRect();
    let left = r.left, topEdge = r.top, right = r.right, bottom = r.bottom;
    for (const label of labels) {
      const lr = label.getBoundingClientRect();
      left = Math.min(left, lr.left);
      topEdge = Math.min(topEdge, lr.top);
      right = Math.max(right, lr.right);
      bottom = Math.max(bottom, lr.bottom);
    }
    targets.push({ el, name: describe(el), left, top: topEdge, right, bottom, w: right - left, h: bottom - topEdge });
  }

  const small = (limit) => targets.filter((t) => Math.min(t.w, t.h) < limit);
  const smallest = (list) =>
    list
      .sort((a, b) => Math.min(a.w, a.h) - Math.min(b.w, b.h))
      .slice(0, LIMIT)
      .map((t) => ({ target: t.name, width: round(t.w), height: round(t.h) }));
  const under24 = small(24);
  const under44 = small(44).filter((t) => Math.min(t.w, t.h) >= 24);

  const gap = (a, b) => Math.hypot(Math.max(0, a.left - b.right, b.left - a.right), Math.max(0, a.top - b.bottom, b.top - a.bottom));
  const contains = (a, b) => a.left <= b.left && a.top <= b.top && a.right >= b.right && a.bottom >= b.bottom;
  const crowded = [];
  const pool = targets.slice(0, 400); // keeps the pairwise check fast on huge pages
  for (const t of small(44)) {
    let nearest = Infinity;
    for (const o of pool) {
      if (o === t || contains(o, t) || contains(t, o)) continue;
      nearest = Math.min(nearest, gap(t, o));
    }
    if (nearest < 8) crowded.push({ target: t.name, gapToNearest: round(nearest) });
  }

  // ---- Choice groups (Hick, Miller) ----------------------------------------
  const groups = new Map();
  const bump = (key, label, region) => {
    const g = groups.get(key) || { group: label, region, items: 0 };
    g.items += 1;
    groups.set(key, g);
  };
  const regionOf = (el) => {
    const landmark = el.closest('nav, header, footer, aside, main, form, dialog, [role=dialog], [role=navigation], [role=contentinfo]');
    return landmark ? landmark.tagName.toLowerCase() : 'page';
  };
  for (const t of targets) {
    const el = t.el;
    if (el.matches('input[type=radio]') && el.name) {
      bump('radio:' + (el.form ? [...document.forms].indexOf(el.form) : -1) + ':' + el.name, 'radio group "' + el.name + '"', regionOf(el));
      continue;
    }
    const holder = el.closest('li') ? el.closest('li').parentElement : el.parentElement;
    if (holder) bump(holder, describe(holder, false), regionOf(holder));
  }
  for (const select of document.querySelectorAll('select')) {
    if (isShown(select) && select.options.length >= 7) groups.set(select, { group: describe(select), region: regionOf(select), items: select.options.length });
  }
  const choiceGroups = [...groups.values()]
    .filter((g) => g.items >= 7)
    .sort((a, b) => b.items - a.items)
    .slice(0, LIMIT);

  // ---- Text, vocabulary and the first view ----------------------------------
  const sizes = {}, families = {}, colors = {};
  const smallText = new Map();
  let chars = 0, words = 0, smallChars = 0;
  const cache = new Map();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const text = node.nodeValue.replace(/\s+/g, ' ').trim();
    const parent = node.parentElement;
    if (!text || !parent || parent.closest('script, style, noscript, template, svg')) continue;
    let info = cache.get(parent);
    if (info === undefined) {
      const r = parent.getBoundingClientRect();
      const s = getComputedStyle(parent);
      info = isShown(parent) && r.width > 2 && r.height > 2
        ? { size: Math.round(parseFloat(s.fontSize)), family: s.fontFamily.split(',')[0].replace(/["']/g, '').trim(), color: hex(s.color), name: describe(parent) }
        : null;
      cache.set(parent, info);
    }
    if (!info) continue;
    chars += text.length;
    sizes[info.size + 'px'] = (sizes[info.size + 'px'] || 0) + text.length;
    families[info.family] = (families[info.family] || 0) + text.length;
    colors[info.color] = (colors[info.color] || 0) + text.length;
    if (info.size < 12) {
      smallChars += text.length;
      smallText.set(info.name, info.size);
    }
    range.selectNodeContents(node);
    if (inViewport(range.getBoundingClientRect())) words += text.split(' ').length;
  }

  const buttons = targets.filter((t) => t.el.matches('button, a, [role=button], input[type=submit], input[type=button]') && isFilled(t.el));
  const firstViewTargets = targets.filter((t) => inViewport(t));
  const firstViewButtons = buttons.filter((t) => inViewport(t));
  const buttonStyles = {};
  for (const b of buttons) {
    const s = getComputedStyle(b.el);
    const key = `${hex(s.backgroundColor)} radius ${Math.round(parseFloat(s.borderTopLeftRadius) || 0)}px`;
    buttonStyles[key] = (buttonStyles[key] || 0) + 1;
  }
  const countOf = (counts) => Object.keys(counts).length;

  // ---- Forms (Miller, Working Memory) ---------------------------------------
  const FIELD = 'input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=reset]):not([type=image]), select, textarea';
  const allFields = [...document.querySelectorAll(FIELD)].filter(isShown);
  const hasLabel = (el) =>
    (el.labels && [...el.labels].some((l) => clip(l.textContent, 5))) || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby');
  const formSummary = (name, fields, scope) => ({
    form: name,
    fields: fields.length,
    groups: scope ? scope.querySelectorAll('fieldset, [role=group], [role=radiogroup]').length : 0,
    placeholderOnly: fields
      .filter((f) => f.placeholder && !hasLabel(f) && !['checkbox', 'radio'].includes(f.type))
      .slice(0, LIMIT)
      .map(describe),
  });
  const forms = [];
  for (const form of document.forms) {
    const fields = allFields.filter((f) => f.form === form);
    if (fields.length) forms.push(formSummary(describe(form, false), fields, form));
  }
  const loose = allFields.filter((f) => !f.form);
  if (loose.length) forms.push(formSummary('(fields outside any <form>)', loose, null));
  forms.sort((a, b) => b.fields - a.fields);

  // ---- Label spacing (Proximity) --------------------------------------------
  const spacing = [];
  const stacked = allFields.filter((f) => !['checkbox', 'radio'].includes(f.type));
  for (const label of document.querySelectorAll('label')) {
    const control = label.control;
    if (!control || !stacked.includes(control) || !isShown(label)) continue;
    const l = label.getBoundingClientRect();
    const c = control.getBoundingClientRect();
    const overlaps = (r) => l.left < r.right && l.right > r.left;
    if (c.top < l.bottom - 2 || !overlaps(c)) continue; // only labels stacked above their field
    let prev = null;
    for (const other of stacked) {
      const o = other.getBoundingClientRect();
      if (other === control || o.bottom > l.top + 2 || !overlaps(o)) continue;
      if (!prev || o.bottom > prev.bottom) prev = o;
    }
    if (!prev) continue;
    const own = c.top - l.bottom;
    const before = l.top - prev.bottom;
    if (before > 0 && own >= before) spacing.push({ label: clip(label.textContent, 30), gapToOwnField: round(own), gapToFieldAbove: round(before) });
  }

  // ---- Line length ----------------------------------------------------------
  const long = [];
  for (const el of document.querySelectorAll('p, li, dd, blockquote, figcaption')) {
    const length = clip(el.textContent, 5000).length;
    if (length < 200 || !isShown(el)) continue;
    range.selectNodeContents(el);
    const tops = [...range.getClientRects()].filter((r) => r.width > 0).map((r) => r.top).sort((a, b) => a - b);
    if (!tops.length) continue;
    const step = parseFloat(getComputedStyle(el).fontSize) * 0.5;
    let lines = 1, start = tops[0];
    for (const t of tops) if (t - start > step) { lines += 1; start = t; }
    const perLine = Math.round(length / lines);
    if (perLine > 90) long.push({ el: describe(el), charsPerLine: perLine });
  }
  long.sort((a, b) => b.charsPerLine - a.charsPerLine);

  return {
    viewport: { width: vw, height: vh },
    targets: {
      total: targets.length,
      under24: { count: under24.length, smallest: smallest(under24) },
      from24to44: { count: under44.length, smallest: smallest(under44) },
      crowded: { count: crowded.length, examples: crowded.sort((a, b) => a.gapToNearest - b.gapToNearest).slice(0, LIMIT) },
    },
    choiceGroups,
    firstView: {
      targets: firstViewTargets.length,
      filledButtons: { count: firstViewButtons.length, labels: firstViewButtons.slice(0, LIMIT).map((t) => t.name) },
      words,
    },
    vocabulary: {
      fontSizes: { distinct: countOf(sizes), top: top(sizes, chars) },
      fontFamilies: { distinct: countOf(families), top: top(families, chars) },
      textColors: { distinct: countOf(colors), top: top(colors, chars) },
      filledButtonStyles: { distinct: countOf(buttonStyles), styles: buttonStyles },
    },
    forms,
    labelSpacing: { count: spacing.length, examples: spacing.slice(0, LIMIT) },
    text: {
      longLines: { count: long.length, worst: long.slice(0, 5) },
      smallText: { share: chars ? Math.round((smallChars / chars) * 100) : 0, examples: [...smallText].slice(0, 5).map(([name, size]) => ({ el: name, px: size })) },
    },
    notes: 'Leads, not verdicts. Under-24 px targets may meet WCAG 2.5.8 through spacing. Does not check contrast, keyboard use, screen readers or response time.',
  };
})()
