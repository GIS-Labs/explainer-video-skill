/* explainer-video kit: reusable animated components for HyperFrames scenes.
   Copied into each project as assets/kit/ev-kit.js by `ev.py build`; loaded once by index.html.
   Every component builds its DOM synchronously when called (before the scene registers its
   timeline) and exposes methods that ADD tweens to the scene's paused timeline at a given time.
   Nothing here uses timers, randomness or wall-clock time. API: references/components.md */
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";

  // ------------------------------------------------------------------ helpers
  function h(tag, cls, parent, html) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html != null) e.innerHTML = html;
    if (parent) parent.appendChild(e);
    return e;
  }
  function svgEl(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function css(e, o) { Object.assign(e.style, o); return e; }
  function px(n) { return n + "px"; }
  function em(text) { return String(text).replace(/\*([^*]+)\*/g, '<em class="ev-em">$1</em>'); }
  function overlay(el) {
    const s = svgEl("svg", { width: el.clientWidth || el.offsetWidth || 800, height: el.clientHeight || 830 });
    css(s, { position: "absolute", left: 0, top: 0, width: "100%", height: "100%", overflow: "visible", pointerEvents: "none" });
    el.appendChild(s);
    return s;
  }
  const hidden = (e) => { e.style.opacity = 0; return e; };
  // transparent full-size SVG inside a container: HyperFrames' element list only has text and media,
  // so this lets `ev.py layout` measure the real outline of cards, code blocks, callouts and nodes
  function probe(e) {
    const s = svgEl("svg", { "data-ev-probe": "", "aria-hidden": "true" });
    css(s, { position: "absolute", left: 0, top: 0, width: "100%", height: "100%", pointerEvents: "none", overflow: "visible" });
    e.appendChild(s);
    return e;
  }

  // ------------------------------------------------------------------ icons (simple 24px stroke set)
  const ICONS = {
    folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    file: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/>',
    copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M4 16V6a2 2 0 0 1 2-2h10"/>',
    branch: '<circle cx="6" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="18" cy="8" r="2"/><path d="M6 7v10M18 10c0 5-12 2-12 7"/>',
    commit: '<circle cx="12" cy="12" r="4"/><path d="M2 12h6M16 12h6"/>',
    pointer: '<path d="M5 12h12M13 6l6 6-6 6"/>',
    check: '<path d="M4 12l5 5L20 6"/>',
    x: '<path d="M6 6l12 12M18 6L6 18"/>',
    terminal: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M12 15h5"/>',
    server: '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><path d="M7 7.5h.01M7 16.5h.01"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
    lock: '<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
    bolt: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    db: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
    bulb: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-4 10.5c.7.7 1 1.5 1 2.5h6c0-1 .3-1.8 1-2.5A6 6 0 0 0 12 3z"/>',
    eye: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  };
  function icon(name, color) {
    const p = ICONS[name] || ICONS.bulb;
    return '<span class="ev-icon"' + (color ? ' style="color:' + color + '"' : "") +
      '><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">' + p + "</svg></span>";
  }

  // ------------------------------------------------------------------ primitive tweens
  const T = {
    pop(tl, e, t, o = {}) { return tl.fromTo(e, { opacity: 0, scale: o.from || 0.6 }, { opacity: 1, scale: 1, duration: o.d || 0.5, ease: "expo.out" }, t); },
    fade(tl, e, t, o = {}) { return tl.fromTo(e, { opacity: 0, filter: "blur(8px)" }, { opacity: 1, filter: "blur(0px)", duration: o.d || 0.25, ease: "power4.out" }, t); },
    rise(tl, e, t, o = {}) { return tl.fromTo(e, { opacity: 0, y: o.y || 40 }, { opacity: 1, y: 0, duration: o.d || 0.55, ease: "expo.out" }, t); },
    slide(tl, e, t, o = {}) { return tl.fromTo(e, { opacity: 0, x: o.x || -80 }, { opacity: 1, x: 0, duration: o.d || 0.55, ease: "expo.out" }, t); },
    out(tl, e, t, o = {}) { return tl.to(e, { opacity: 0, filter: "blur(8px)", duration: o.d || 0.2, ease: "power2.in" }, t); },
    dim(tl, e, t, v = 0.3) { return tl.to(e, { opacity: v, duration: 0.3, ease: "power2.out" }, t); },
    draw(tl, path, t, o = {}) {
      path.setAttribute("pathLength", "100");
      path.style.strokeDasharray = "100 120";
      path.style.strokeDashoffset = "101";
      return tl.to(path, { strokeDashoffset: 0, duration: o.d || 0.5, ease: o.ease || "power2.inOut", autoRound: false }, t);
    },
    ring(tl, e, t, color) { // one highlight ring, no loop
      const c = color || "rgba(255,201,77,0.55)";
      tl.fromTo(e, { boxShadow: "0 0 0 0px " + c }, { boxShadow: "0 0 0 14px " + c, duration: 0.3, ease: "power2.out" }, t);
      return tl.to(e, { boxShadow: "0 0 0 6px " + c, duration: 0.4, ease: "power2.inOut" }, t + 0.3);
    },
  };

  // ------------------------------------------------------------------ scene transitions
  // enter/exit the whole stage (or any element). Use in every scene: EVKit.enter(tl, stage, "zoom");
  // EVKit.exit(tl, stage, "push", sceneDuration). kinds: zoom | push | left | iris | rise
  function enter(tl, e, kind = "zoom", t = 0) {
    const d = 0.55;
    if (kind === "push") return tl.fromTo(e, { opacity: 0, y: 140 }, { opacity: 1, y: 0, duration: d, ease: "expo.out" }, t);
    if (kind === "left") return tl.fromTo(e, { opacity: 0, x: 220, filter: "blur(10px)" }, { opacity: 1, x: 0, filter: "blur(0px)", duration: d, ease: "expo.out" }, t);
    if (kind === "iris") return tl.fromTo(e, { clipPath: "circle(0% at 50% 50%)" }, { clipPath: "circle(75% at 50% 50%)", duration: 0.6, ease: "power3.inOut" }, t);
    if (kind === "rise") return tl.fromTo(e, { opacity: 0, y: 60, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: d, ease: "expo.out" }, t);
    return tl.fromTo(e, { opacity: 0, scale: 0.86, filter: "blur(14px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: d, ease: "expo.out" }, t);
  }
  function exit(tl, e, kind = "zoom", end) {
    const d = 0.3, t = end - d - 0.02;
    if (kind === "push") return tl.to(e, { opacity: 0, y: -140, duration: d, ease: "power3.in" }, t);
    if (kind === "left") return tl.to(e, { opacity: 0, x: -220, filter: "blur(10px)", duration: d, ease: "power3.in" }, t);
    if (kind === "none") return null;
    return tl.to(e, { opacity: 0, scale: 1.12, filter: "blur(14px)", duration: d, ease: "power3.in" }, t);
  }

  // ------------------------------------------------------------------ code block
  // EVKit.code(el, { title: "terminal", lines: ["$ git branch feature", "..."], x, y, w })
  // markup in lines: "$ " prompt is coloured; {k:word} keyword, {s:word} string, {c:word} comment
  function code(el, o) {
    const box = probe(css(h("div", "ev-code", el), { left: px(o.x || 0), top: px(o.y || 0), width: px(o.w || 800) }));
    const bar = h("div", "bar", box, "<i></i><i></i><i></i><b>" + (o.title || "terminal") + "</b>");
    bar.setAttribute("data-layout-ignore", ""); // window chrome, not reading text
    const lines = (o.lines || []).map((src) => {
      const ln = h("div", "ln", box);
      const fmt = (s) => s.replace(/\{(k|s|c):([^}]*)\}/g, '<span class="$1">$2</span>');
      if (src.startsWith("$ ")) { ln.innerHTML = '<span class="p">$</span> '; src = src.slice(2); }
      const body = h("span", "", ln);
      body.dataset.src = src;
      body.innerHTML = fmt(src);
      return { ln, body };
    });
    lines.forEach((l) => hidden(l.ln));
    return {
      el: box, bar, lines,
      show(tl, i, t) { return T.fade(tl, lines[i].ln, t); },
      // typewriter: splits the line into chars at build time, reveals them one by one
      type(tl, i, t, cps = 16) {
        const l = lines[i];
        const text = l.body.textContent;
        l.body.innerHTML = Array.from(text).map((c) => '<span class="ch">' + (c === " " ? "&nbsp;" : c) + "</span>").join("");
        tl.set(l.ln, { opacity: 1 }, t);
        tl.fromTo(l.body.querySelectorAll(".ch"), { opacity: 0 }, { opacity: 1, duration: 0.01, stagger: 1 / cps }, t);
        return t + text.length / cps;
      },
      highlight(tl, i, t) { tl.set(lines[i].ln, { className: "ln hl" }, t); },
    };
  }

  // ------------------------------------------------------------------ steps (numbered cards, vertical)
  // EVKit.steps(el, { items: [{ title, desc, icon }], gap: 22, h: 112 })
  function steps(el, o) {
    const H = o.h || 132, G = o.gap || 26;
    const items = o.items.map((it, i) => {
      const e = probe(css(h("div", "ev-step", el), { top: px(i * (H + G)), width: px(o.w || 800), height: px(H) }));
      h("div", "n", e, it.icon ? icon(it.icon, "#0b1020") : String(i + 1));
      const tx = h("div", "", e);
      h("div", "t", tx, em(it.title));
      if (it.desc) h("div", "d", tx, em(it.desc));
      return hidden(e);
    });
    return {
      items,
      reveal(tl, i, t) { return T.slide(tl, items[i], t, { x: -60 }); },
      focus(tl, i, t) { items.forEach((e, j) => tl.to(e, { opacity: j === i ? 1 : 0.35, duration: 0.3 }, t)); T.ring(tl, items[i], t, "rgba(79,140,255,0.5)"); },
    };
  }

  // ------------------------------------------------------------------ compare (two cards side by side)
  // EVKit.compare(el, { a: { title, icon, rows:[] }, b: {...}, h })
  function compare(el, o) {
    const W = ((o.w || 800) - 24) / 2, H = o.h || 520;
    const mk = (side, data, x) => {
      const c = probe(css(h("div", "ev-card ev-cmp", el), { left: px(x), width: px(W), height: px(H) }));
      h("div", "head", c, (data.icon ? icon(data.icon) : "") + "<span>" + em(data.title) + "</span>");
      const rows = (data.rows || []).map((r) => hidden(h("div", "row", c, em(r))));
      const v = hidden(h("div", "verdict", c));
      return { c: hidden(c), rows, v };
    };
    const A = mk("a", o.a, 0), B = mk("b", o.b, W + 24);
    const S = { a: A, b: B };
    return {
      a: A, b: B,
      reveal(tl, side, t) { const s = S[side]; T.rise(tl, s.c, t); s.rows.forEach((r, i) => T.fade(tl, r, t + 0.25 + i * 0.12)); },
      row(tl, side, i, t) { return T.fade(tl, S[side].rows[i], t); },
      verdict(tl, side, good, t) {
        const s = S[side];
        s.v.innerHTML = good ? "✓" : "✗";
        s.v.style.background = good ? "var(--good)" : "var(--bad)";
        T.pop(tl, s.v, t, { from: 1.8 });
        tl.to(s.c, { borderColor: good ? "rgba(61,220,151,0.8)" : "rgba(255,93,108,0.7)", duration: 0.3 }, t);
        if (!good) tl.to(s.c, { opacity: 0.55, duration: 0.3 }, t + 0.3);
      },
    };
  }

  // ------------------------------------------------------------------ flow (nodes + arrows + packets)
  // EVKit.flow(el, { nodes: [{ id, label, icon, x, y, w, h, color }], edges: [{ from, to, label, color }] })
  // x/y are node CENTRES inside the stage box.
  function flow(el, o) {
    const svg = overlay(el);
    const defs = svgEl("defs", {}, svg);
    const N = {};
    o.nodes.forEach((n) => {
      const w = n.w || 240, hh = n.h || 110;
      const e = css(h("div", "ev-node", el, (n.icon ? icon(n.icon, n.color) : "") + "<span>" + em(n.label) + "</span>"),
        { left: px(n.x - w / 2), top: px(n.y - hh / 2), width: px(w), height: px(hh), borderColor: n.color || "" });
      N[n.id] = { ...n, w, h: hh, e: hidden(probe(e)) };
    });
    const nv = Object.values(N);
    css(svg, { width: px(Math.max(...nv.map((n) => n.x + n.w / 2))), height: px(Math.max(...nv.map((n) => n.y + n.h / 2))) });
    const edgePt = (a, b) => { // point on a's border toward b
      const dx = b.x - a.x, dy = b.y - a.y;
      const sx = Math.abs(dx) / (a.w / 2 + 8), sy = Math.abs(dy) / (a.h / 2 + 8);
      const s = Math.max(sx, sy) || 1;
      return [a.x + dx / s, a.y + dy / s];
    };
    const edges = (o.edges || []).map((ed, i) => {
      const a = N[ed.from], b = N[ed.to], col = ed.color || "#8e97b8";
      const m = svgEl("marker", { id: "evarrow" + i + Math.round(a.x) + Math.round(b.y), viewBox: "0 0 10 10", refX: 8, refY: 5, markerWidth: 6, markerHeight: 6, orient: "auto-start-reverse" }, defs);
      svgEl("path", { d: "M0 0 L10 5 L0 10 z", fill: col }, m);
      const [x1, y1] = edgePt(a, b), [x2, y2] = edgePt(b, a);
      const p = svgEl("path", { d: `M${x1} ${y1} L${x2} ${y2}`, stroke: col, "stroke-width": 5, fill: "none", "stroke-linecap": "round", "marker-end": `url(#${m.id})` }, svg);
      p.style.opacity = 0;
      let lab = null;
      if (ed.label) {
        // beside the line, never on it: above a horizontal edge, right of a vertical one
        const horiz = Math.abs(x2 - x1) >= Math.abs(y2 - y1);
        const lx = horiz ? (x1 + x2) / 2 - 150 : (x1 + x2) / 2 + 18, ly = horiz ? (y1 + y2) / 2 - 58 : (y1 + y2) / 2 - 20;
        lab = css(h("div", "", el, em(ed.label)), { position: "absolute", left: px(lx), width: "300px", top: px(ly),
          textAlign: horiz ? "center" : "left", fontSize: "28px", fontWeight: 700, color: "var(--muted)" });
        hidden(lab);
      }
      return { p, lab, x1, y1, x2, y2 };
    });
    return {
      nodes: N, edges,
      node(tl, id, t) { return T.pop(tl, N[id].e, t, { from: 0.8 }); },
      edge(tl, i, t) { const ed = edges[i]; tl.set(ed.p, { opacity: 1 }, t); T.draw(tl, ed.p, t, { d: 0.45 }); if (ed.lab) T.fade(tl, ed.lab, t + 0.3); },
      packet(tl, i, t, o2 = {}) {
        const ed = edges[i];
        const dot = hidden(h("div", "ev-packet", el));
        if (o2.color) dot.style.background = o2.color;
        tl.set(dot, { opacity: 1, left: ed.x1, top: ed.y1 }, t);
        tl.to(dot, { left: ed.x2, top: ed.y2, duration: o2.d || 0.8, ease: "power1.inOut" }, t);
        tl.to(dot, { opacity: 0, duration: 0.12 }, t + (o2.d || 0.8));
      },
      focus(tl, id, t) { T.ring(tl, N[id].e, t, "rgba(255,122,69,0.5)"); },
    };
  }

  // ------------------------------------------------------------------ git graph
  // EVKit.gitGraph(el, { x0, y0, colW, laneH, r, lanes: { main: 0, feature: -1 }, colors: { main: "#4f8cff" },
  //                      commits: [{ id, label, col, lane, parent }] })
  // lane is a row index (0 = baseline, -1 = above). Refs (branch labels) stack above their commit.
  function gitGraph(el, o) {
    const C = Object.assign({ x0: 70, y0: 650, colW: 220, laneH: 220, r: 70 }, o);
    const svg = overlay(el);
    const colors = Object.assign({}, C.colors || {});
    const pos = {}, nodes = {}, edges = {};
    C.commits.forEach((c) => {
      const lane = C.lanes ? (C.lanes[c.lane] || 0) : 0;
      const x = C.x0 + c.col * C.colW, y = C.y0 + lane * C.laneH;
      pos[c.id] = { x, y, lane: c.lane };
      const d = 2 * C.r;
      const n = css(h("div", "ev-commit", el, c.label || ""), { left: px(x - C.r), top: px(y - C.r), width: px(d), height: px(d),
        fontSize: px(Math.round(C.r * 0.7)), borderColor: colors[c.lane] || "" });
      nodes[c.id] = hidden(n);
      if (c.parent) {
        const p = pos[c.parent];
        const mx = (p.x + x) / 2;
        const dPath = p.y === y ? `M${p.x} ${p.y} L${x} ${y}` : `M${p.x} ${p.y} C${mx} ${p.y} ${mx} ${y} ${x} ${y}`;
        const e = svgEl("path", { d: dPath, stroke: colors[c.lane] || "#4f8cff", "stroke-width": 8, fill: "none", "stroke-linecap": "round" }, svg);
        e.style.opacity = 0;
        edges[c.id] = e;
      }
    });
    // size the edge overlay to the graph itself (not the whole stage) so layout checks measure the graph
    const xs = Object.values(pos).map((q) => q.x), ys = Object.values(pos).map((q) => q.y);
    css(svg, { width: px(Math.max(...xs) + C.r), height: px(Math.max(...ys) + C.r) });
    // refs
    const refs = {}, stack = {}; // stack[commitId] = [refName...]
    let head = null, headOn = null;
    const REF_H = 80, REF_GAP = 16;
    function refXY(name, commit, idx) {
      const p = pos[commit], w = refs[name].w;
      return { x: p.x - w / 2, y: p.y - C.r - 50 - REF_H - idx * (REF_H + REF_GAP) };
    }
    function restack(tl, commit, t) {
      (stack[commit] || []).forEach((nm, i) => {
        const r = refs[nm], xy = refXY(nm, commit, i);
        tl.set(r.e, { zIndex: 50 - i }, t); // the label nearest the commit paints on top of the stems above it
        tl.to(r.e, { x: xy.x - r.x0, y: xy.y - r.y0, duration: 0.55, ease: "power3.inOut" }, t);
        r.stemLen = pos[commit].y - C.r - (xy.y + REF_H);
        tl.to(r.stem, { height: r.stemLen, duration: 0.55, ease: "power3.inOut" }, t);
        r.cur = xy;
        if (headOn === nm) moveHead(tl, t);
      });
    }
    function moveHead(tl, t) {
      const r = refs[headOn];
      const tx = r.cur.x - head.w - 30, ty = r.cur.y + (REF_H - 68) / 2;
      tl.to(head.e, { x: tx - head.x0, y: ty - head.y0, duration: 0.55, ease: "power3.inOut" }, t);
    }
    const api = {
      pos, nodes, edges, refs,
      commit(tl, id, t) {
        if (edges[id]) { tl.set(edges[id], { opacity: 1 }, t); T.draw(tl, edges[id], t, { d: 0.4, ease: "power2.out" }); t += 0.25; }
        return T.pop(tl, nodes[id], t);
      },
      // show instantly at time 0 (state carried over from a previous scene)
      show(ids) { ids.forEach((id) => { nodes[id].style.opacity = 1; if (edges[id]) { edges[id].style.opacity = 1; } }); },
      ref(name, commit, o2 = {}) { // declare a branch label (hidden unless o2.visible)
        const color = o2.color || colors[name] || "#eef2ff";
        const e = css(h("div", "ev-ref", el, name), { background: color, color: "#0b1020" });
        const stem = h("div", "stem", e);
        stem.style.color = color;
        const w = Math.max(150, 40 + name.length * 25) + 20;
        e.style.width = px(w);
        refs[name] = { e, stem, w, x0: 0, y0: 0 };
        stack[commit] = (stack[commit] || []).concat(name);
        const xy = refXY(name, commit, stack[commit].length - 1);
        css(e, { left: px(xy.x), top: px(xy.y), zIndex: 50 - (stack[commit].length - 1) });
        refs[name].x0 = xy.x; refs[name].y0 = xy.y; refs[name].cur = xy; refs[name].at = commit;
        refs[name].stemLen = pos[commit].y - C.r - (xy.y + REF_H);
        stem.style.height = px(refs[name].stemLen);
        if (!o2.visible) hidden(e);
        return e;
      },
      branch(tl, name, t) { const r = refs[name]; return tl.fromTo(r.e, { opacity: 0, y: -50 }, { opacity: 1, y: 0, duration: 0.55, ease: "expo.out" }, t); },
      move(tl, name, commit, t) {
        const r = refs[name], from = r.at;
        stack[from] = stack[from].filter((n) => n !== name);
        stack[commit] = (stack[commit] || []).concat(name);
        r.at = commit;
        restack(tl, commit, t);
        restack(tl, from, t + 0.1);
      },
      head(name, o2 = {}) { // declare HEAD attached to a branch label
        const e = h("div", "ev-head", el, "HEAD");
        const w = 164;
        e.style.width = px(w);
        const r = refs[name];
        const x = r.cur.x - w - 30, y = r.cur.y + (REF_H - 68) / 2;
        css(e, { left: px(x), top: px(y) });
        head = { e, w, x0: x, y0: y };
        headOn = name;
        if (!o2.visible) hidden(e);
        return e;
      },
      showHead(tl, t) { return tl.fromTo(head.e, { opacity: 0, x: -40 }, { opacity: 1, x: 0, duration: 0.5, ease: "expo.out" }, t); },
      checkout(tl, name, t) { headOn = name; moveHead(tl, t); },
      highlight(tl, id, t, color) { T.ring(tl, nodes[id], t, color); },
      highlightRef(tl, name, t) { T.ring(tl, refs[name].e, t, "rgba(255,201,77,0.6)"); },
    };
    return api;
  }

  // ------------------------------------------------------------------ stat (big number)
  // EVKit.stat(el, { value: 41, unit: "字节", label: "...", x, y, w })  -> .count(tl, t, d)
  function stat(el, o) {
    const e = probe(css(h("div", "ev-stat", el), { left: px(o.x || 0), top: px(o.y || 0), width: px(o.w || 800) }));
    const v = h("span", "v", e, String(o.value));
    if (o.unit) h("span", "u", e, o.unit);
    if (o.label) h("div", "l", e, em(o.label));
    hidden(e);
    return {
      el: e,
      count(tl, t, d = 0.9) {
        const obj = { n: 0 };
        tl.set(e, { opacity: 1 }, t);
        tl.fromTo(e, { scale: 0.8 }, { scale: 1, duration: 0.6, ease: "expo.out" }, t);
        tl.fromTo(obj, { n: 0 }, { n: Number(o.value), duration: d, ease: "power2.out", onUpdate: () => { v.textContent = Math.round(obj.n); } }, t);
      },
      show(tl, t) { return T.pop(tl, e, t, { from: 0.8 }); },
    };
  }

  // ------------------------------------------------------------------ callout / card
  function callout(el, o) {
    const e = css(h("div", "ev-callout " + (o.tone || ""), el, (o.icon ? icon(o.icon) : "") + "<span>" + em(o.text) + "</span>"),
      { left: px(o.x || 0), top: px(o.y || 0) });
    if (o.w) e.style.width = px(o.w);
    if (o.center) e.style.justifyContent = "center";
    return hidden(probe(e));
  }
  function card(el, o) {
    const e = css(h("div", "ev-card", el, (o.title ? "<h3>" + (o.icon ? icon(o.icon) + " " : "") + em(o.title) + "</h3>" : "") + (o.body ? "<p>" + em(o.body) + "</p>" : "") + (o.sub ? '<div class="sub">' + em(o.sub) + "</div>" : "")),
      { left: px(o.x || 0), top: px(o.y || 0), width: px(o.w || 800) });
    if (o.h) e.style.height = px(o.h);
    return hidden(probe(e));
  }

  window.EVKit = { h, css, em, icon, ICONS, T, enter, exit, code, steps, compare, flow, gitGraph, stat, callout, card };
})();
