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
  // style pack config, written by `ev.py build` into index.html as window.EV_STYLE (name, reveal, per-scene transitions)
  const S = () => window.EV_STYLE || {};
  // theme colour as a concrete value: tone("primary") / tone("accent", 0.5); "var(--x)" strings resolve the same way,
  // so SVG attributes and tweened box-shadows get a real colour from whichever style pack is active
  function cssVar(name) {
    const v = getComputedStyle(document.documentElement).getPropertyValue("--" + name).trim();
    return v || ({ primary: "#4f8cff", accent: "#ff7a45", good: "#3ddc97", bad: "#ff5d6c", warn: "#ffc94d", ink: "#eef2ff", muted: "#8e97b8" })[name] || "#888";
  }
  function tone(name, alpha) {
    const c = cssVar(name);
    if (alpha == null || alpha >= 1) return c;
    const m = /^#([0-9a-f]{6})$/i.exec(c);
    if (m) { const n = parseInt(m[1], 16); return "rgba(" + (n >> 16) + "," + ((n >> 8) & 255) + "," + (n & 255) + "," + alpha + ")"; }
    return c;
  }
  function col(c) { // "var(--primary)" -> its value; anything else unchanged
    const m = /^var\(--([\w-]+)\)$/.exec(String(c || "").trim());
    return m ? cssVar(m[1]) : c;
  }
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

  // ------------------------------------------------------------------ hand-drawn strokes (whiteboard: EV_STYLE.sketch)
  // Seeded (no Math.random): the same scene always draws the same wobble. Lines bow a little, start early or late,
  // overshoot or stop short at corners (shapes are never closed), and every outline is two passes of different weight.
  function rng(seed) {
    let a = seed >>> 0;
    return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  let sketchSeq = 0;
  const f1 = (n) => Math.round(n * 10) / 10;
  function roughLine(R, x1, y1, x2, y2, j) {
    const dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L, nx = -uy, ny = ux;
    const a0 = (R() - 0.3) * j * 1.6, a1 = (R() - 0.4) * j * 1.8;            // early start, overshoot / stop short
    const o0 = (R() - 0.5) * j, o1 = (R() - 0.5) * j, bow = (R() - 0.5) * j * 1.4;
    const sx = x1 - ux * a0 + nx * o0, sy = y1 - uy * a0 + ny * o0, ex = x2 + ux * a1 + nx * o1, ey = y2 + uy * a1 + ny * o1;
    return `M${f1(sx)} ${f1(sy)} C${f1(x1 + dx * 0.35 + nx * bow)} ${f1(y1 + dy * 0.35 + ny * bow)} ${f1(x1 + dx * 0.68 + nx * bow * 0.6)} ${f1(y1 + dy * 0.68 + ny * bow * 0.6)} ${f1(ex)} ${f1(ey)}`;
  }
  function roughRect(R, w, h, j) {
    return [roughLine(R, 0, 0, w, 0, j), roughLine(R, w, 0, w, h, j), roughLine(R, w, h, 0, h, j), roughLine(R, 0, h, 0, 0, j)].join(" ");
  }
  function roughEllipse(R, cx, cy, rx, ry, j) {
    const n = 14, a0 = R() * Math.PI * 2, sweep = Math.PI * 2 + 0.25 + R() * 0.35;   // a little past the start: not closed
    const pts = [];
    for (let i = 0; i <= n; i++) {
      const a = a0 + (sweep * i) / n, k = 1 + (R() - 0.5) * j / Math.max(rx, ry) * 1.6 + (i / n) * 0.05;
      pts.push([cx + Math.cos(a) * rx * k, cy + Math.sin(a) * ry * k]);
    }
    let d = `M${f1(pts[0][0])} ${f1(pts[0][1])}`;
    for (let i = 0; i < pts.length - 1; i++) {   // Catmull-Rom -> cubic
      const p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(pts.length - 1, i + 2)];
      d += ` C${f1(p1[0] + (p2[0] - p0[0]) / 6)} ${f1(p1[1] + (p2[1] - p0[1]) / 6)} ${f1(p2[0] - (p3[0] - p1[0]) / 6)} ${f1(p2[1] - (p3[1] - p1[1]) / 6)} ${f1(p2[0])} ${f1(p2[1])}`;
    }
    return d;
  }
  // a wobbly version of an SVG edge between two points (used for graph edges)
  function roughPath(R, x1, y1, x2, y2, j, curved) {
    if (!curved) return roughLine(R, x1, y1, x2, y2, j);
    const mx = (x1 + x2) / 2, w = () => (R() - 0.5) * j;
    return `M${f1(x1 + w())} ${f1(y1 + w())} C${f1(mx + w())} ${f1(y1 + w())} ${f1(mx + w())} ${f1(y2 + w())} ${f1(x2 + w())} ${f1(y2 + w())}`;
  }
  // outline an element with hand-drawn strokes (an SVG inside it, slightly larger than the box)
  function sketch(e, o = {}) {
    const w = o.w || e.offsetWidth || parseFloat(e.style.width) || 300, hh = o.h || e.offsetHeight || parseFloat(e.style.height) || 100;
    const R = rng(++sketchSeq * 7919 + Math.round(w) * 13 + Math.round(hh));
    const pad = 14, j = o.j || Math.min(9, 3 + Math.min(w, hh) * 0.03);
    const svg = svgEl("svg", { viewBox: `${-pad} ${-pad} ${w + 2 * pad} ${hh + 2 * pad}`, preserveAspectRatio: "none", "aria-hidden": "true", "data-layout-ignore": "" });
    css(svg, { position: "absolute", left: px(-pad), top: px(-pad), width: `calc(100% + ${2 * pad}px)`, height: `calc(100% + ${2 * pad}px)`,
      overflow: "visible", pointerEvents: "none", zIndex: 3 });
    const c = col(o.color) || tone("ink");
    const shape = () => (o.shape === "circle" ? roughEllipse(R, w / 2, hh / 2, w / 2, hh / 2, j) : roughRect(R, w, hh, j));
    const p1 = svgEl("path", { d: shape(), stroke: c, "stroke-width": o.sw || 4.2, fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round" }, svg);
    const p2 = svgEl("path", { d: shape(), stroke: c, "stroke-width": (o.sw || 4.2) * 0.45, fill: "none", "stroke-linecap": "round", opacity: 0.75 }, svg);
    e.appendChild(svg);
    e.classList.add("ev-sketched");
    e._sk = [p1, p2];
    return e;
  }
  // a marker pen that rides the tip of a stroke while it is drawn (only visible while drawing)
  function penFor(host) {
    const pen = h("div", "ev-pen", host,
      '<svg viewBox="0 0 60 120" width="60" height="120"><g transform="rotate(32 30 60)"><rect x="18" y="0" width="24" height="84" rx="6" fill="#2c2f38"/>' +
      '<rect x="18" y="60" width="24" height="12" fill="#c9ccd3"/><path d="M21 84 L39 84 L33 110 L27 110 Z" fill="#2c2f38"/><path d="M27 110 L33 110 L30 118 Z" fill="currentColor"/></g></svg>');
    pen.setAttribute("data-layout-ignore", "");
    css(pen, { position: "absolute", left: 0, top: 0, width: "60px", height: "120px", marginLeft: "-14px", marginTop: "-114px", opacity: 0, zIndex: 60, pointerEvents: "none" });
    return pen;
  }
  function ride(tl, path, t, d, stroke) {
    const host = path.closest(".ev-stage") || path.ownerSVGElement.parentNode;
    const pen = penFor(host);
    pen.style.color = stroke || path.getAttribute("stroke") || "#222";
    const st = { p: 0 };
    tl.set(pen, { opacity: 1 }, t);
    tl.fromTo(st, { p: 0 }, { p: 1, duration: d, ease: "power1.inOut", data: "pen", onUpdate: () => {
      const L = path.getTotalLength(), pt = path.getPointAtLength(st.p * L), m = path.getScreenCTM(), hr = host.getBoundingClientRect();
      if (!m) return;
      const sc = hr.width / (host.offsetWidth || hr.width || 1);
      const x = (m.a * pt.x + m.c * pt.y + m.e - hr.left) / sc, y = (m.b * pt.x + m.d * pt.y + m.f - hr.top) / sc;
      pen.style.transform = `translate(${x}px, ${y}px)`;
    } }, t);
    return tl.set(pen, { opacity: 0 }, t + d + 0.05);
  }
  function strokeIn(tl, path, t, d, ease) {
    path.setAttribute("pathLength", "100");
    path.style.strokeDasharray = "100 120";
    path.style.strokeDashoffset = "101";
    return tl.to(path, { strokeDashoffset: 0, duration: d, ease: ease || "power1.inOut", autoRound: false }, t);
  }
  // paper / sticker look (fresh: EV_STYLE.paper): cards sit a little askew with a strip of tape
  let paperSeq = 0;
  function paper(e, o = {}) {
    const R = rng(++paperSeq * 104729 + 17);
    e.style.rotate = ((paperSeq % 2 ? -1 : 1) * (0.6 + R() * 1.1)).toFixed(2) + "deg";
    if (o.tape !== false) {
      const tp = h("i", "ev-tape", e);
      tp.setAttribute("data-layout-ignore", "");
      css(tp, { left: `calc(${(30 + R() * 40).toFixed(0)}% - 60px)`, rotate: ((R() - 0.5) * 14).toFixed(1) + "deg" });
    }
    e.classList.add("ev-papered");
    return e;
  }
  // every component passes through here: hand-drawn outline (whiteboard) or paper + tape (fresh)
  function dress(e, o = {}) {
    const st = S();
    if (st.sketch && !o.noSketch) sketch(e, o);
    if (st.paper && o.paper !== false) paper(e, o);
    return e;
  }
  // the stage itself in paper mode: two stacked sheets behind the content and a round sticker
  function decorate(stage) {
    if (!S().paper || stage._decor) return;
    stage._decor = true;
    const back = h("div", "ev-sheet back", null), front = h("div", "ev-sheet", null);
    stage.insertBefore(front, stage.firstChild); stage.insertBefore(back, front);
    const tape = h("i", "ev-tape big", front);
    const stk = h("div", "ev-sticker", front, "★");
    [back, front, tape, stk].forEach((x) => x.setAttribute("data-layout-ignore", ""));
  }

  // how parts appear, per style pack (EV_STYLE.reveal): pop (default), float (soft rise), slam (fast, big scale),
  // draw (whiteboard: the part is drawn in left to right like a marker stroke). o.plain keeps the default.
  function drawIn(tl, e, t, o = {}) {
    const d = o.d || Math.min(1.1, Math.max(0.55, ((e.offsetWidth || 400) + (e.offsetHeight || 100)) / 1300));
    tl.set(e, { opacity: 1 }, t);
    if (e._sk) { // the outline is drawn by the pen; the inside follows a beat behind
      strokeIn(tl, e._sk[0], t, d);
      strokeIn(tl, e._sk[1], t + d * 0.35, d * 0.75);
      ride(tl, e._sk[0], t, d);
      e.childNodes.forEach((c) => { if (c.nodeType === 1 && c !== e._sk[0].ownerSVGElement && !c.classList.contains("ev-tape")) tl.fromTo(c, { opacity: 0 }, { opacity: 1, duration: 0.25, ease: "power1.out" }, t + d * 0.45); });
      const bg = getComputedStyle(e).backgroundColor;   // the paper inside the outline arrives with the content
      if (bg && bg !== "rgba(0, 0, 0, 0)" && bg !== "transparent") tl.fromTo(e, { backgroundColor: "rgba(255,255,255,0)" }, { backgroundColor: bg, duration: 0.25 }, t + d * 0.45);
      if ([...e.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim())) { // bare text (commit labels)
        tl.fromTo(e, { color: "rgba(0,0,0,0)" }, { color: getComputedStyle(e).color || tone("ink"), duration: 0.25 }, t + d * 0.45);
      }
      return tl;
    }
    tl.fromTo(e, { clipPath: "inset(-4% 100% -4% -4%)" }, { clipPath: "inset(-4% -4% -4% -4%)", duration: d, ease: "power1.inOut" }, t);
    return tl.set(e, { clipPath: "none" }, t + d);
  }
  function appear(tl, e, t, o, base) {
    const r = S().reveal;
    if (r === "draw" && !o.plain) return drawIn(tl, e, t, o);
    if (r === "slam" && !o.plain) return tl.fromTo(e, { opacity: 0, scale: 1.35 }, { opacity: 1, scale: 1, duration: 0.24, ease: "back.out(1.6)" }, t);
    if (r === "float" && !o.plain) return tl.fromTo(e, { opacity: 0, y: 36, scale: 0.97 }, { opacity: 1, y: 0, scale: 1, duration: 0.7, ease: "power3.out" }, t);
    if (r === "drop" && !o.plain) return tl.fromTo(e, { opacity: 0, y: -90, rotation: -7 }, { opacity: 1, y: 0, rotation: 0, duration: 0.6, ease: "back.out(1.3)" }, t);
    return base();
  }
  const T = {
    pop(tl, e, t, o = {}) { return appear(tl, e, t, o, () => tl.fromTo(e, { opacity: 0, scale: o.from || 0.6 }, { opacity: 1, scale: 1, duration: o.d || 0.5, ease: "expo.out" }, t)); },
    fade(tl, e, t, o = {}) { return tl.fromTo(e, { opacity: 0, filter: "blur(8px)" }, { opacity: 1, filter: "blur(0px)", duration: o.d || 0.25, ease: "power4.out" }, t); },
    rise(tl, e, t, o = {}) { return appear(tl, e, t, o, () => tl.fromTo(e, { opacity: 0, y: o.y || 40 }, { opacity: 1, y: 0, duration: o.d || 0.55, ease: "expo.out" }, t)); },
    slide(tl, e, t, o = {}) { return appear(tl, e, t, o, () => tl.fromTo(e, { opacity: 0, x: o.x || -80 }, { opacity: 1, x: 0, duration: o.d || 0.55, ease: "expo.out" }, t)); },
    drawIn,
    out(tl, e, t, o = {}) { return tl.to(e, { opacity: 0, filter: "blur(8px)", duration: o.d || 0.2, ease: "power2.in" }, t); },
    dim(tl, e, t, v = 0.3) { return tl.to(e, { opacity: v, duration: 0.3, ease: "power2.out" }, t); },
    draw(tl, path, t, o = {}) {
      const d = o.d || 0.5;
      const r = strokeIn(tl, path, t, d, o.ease || "power2.inOut");
      if (path._twin) strokeIn(tl, path._twin, t + d * 0.3, d * 0.8);
      if (S().sketch && o.pen !== false) ride(tl, path, t, d);
      return r;
    },
    ring(tl, e, t, color) { // one highlight ring, no loop
      const c = col(color) || tone("warn", 0.55);
      tl.fromTo(e, { boxShadow: "0 0 0 0px " + c }, { boxShadow: "0 0 0 14px " + c, duration: 0.3, ease: "power2.out" }, t);
      return tl.to(e, { boxShadow: "0 0 0 6px " + c, duration: 0.4, ease: "power2.inOut" }, t + 0.3);
    },
  };

  // ------------------------------------------------------------------ scene transitions
  // enter/exit the whole stage (or any element). Use in every scene: EVKit.enter(tl, stage);
  // EVKit.exit(tl, stage, null, sceneDuration). No kind (or "auto") = the style pack's rotation for this scene.
  // kinds: zoom | push | left | iris | rise (tech) · float | bloom | slide (fresh) · wipe | page | fade (whiteboard)
  //        slam | whip | drop (bold)
  function sceneOf(e) {
    const host = e.closest ? e.closest("[data-composition-id]") : null;
    return (host && host.getAttribute("data-composition-id")) || String(e.id || "").replace(/-stage$/, "");
  }
  function autoKind(e) {
    const st = S();
    return (st.scenes || {})[sceneOf(e)] || (st.transitions || ["zoom"])[0];
  }

  // ------------------------------------------------------------------ cover frame: frame 0 is the thumbnail
  // Xiaohongshu / Douyin use the film's first frame as the cover (the 小红书 feed crops its middle 3:4, y 240..1680).
  // The scene that opens the film (EV_STYLE.cover, from ev.py build) must show its main visual COMPLETE at frame 0,
  // never an empty stage. EVKit.enter() on that scene does it by default: the stage is on screen at 0 and, once the
  // scene script has run, coverFrame() puts every part that the timeline reveals on a cue in its final state from
  // frame 0 and turns each reveal into a short highlight at the same cue, so the narration still points at it.
  // Parts that appear and go again (a packet, the pen, a replaced item, a close-up that is hidden later) keep their
  // animation. Opt out per scene: EVKit.enter(tl, stage, kind, 0, { cover: false }); call EVKit.cover(tl) yourself
  // in a scene that does not use EVKit.enter. o.until: reveals after this scene time keep animating (default DUR - 0.6);
  // o.pulse: false = no highlight at the old reveal cues.
  function coverFrame(tl, o = {}) {
    if (tl._evCover) return tl;
    tl._evCover = true;
    const until = o.until != null ? o.until : tl.duration() - 0.6;
    const at = (tw) => { let t = tw.startTime(), p = tw.parent; while (p && p !== tl) { t += p.startTime(); p = p.parent; } return t; };
    const isEl = (x) => x && x.nodeType === 1;
    const clear = (c) => typeof c === "string" && (/rgba\([^)]*,\s*0\)$/.test(c) || c === "transparent");
    const hides = new Map(), pre = new Map(), reveals = [];
    const push = (m, k, v) => { if (!m.has(k)) m.set(k, []); m.get(k).push(v); };
    tl.getChildren(true, true, false).forEach((tw) => {
      const v = tw.vars || {}, f = v.startAt || {}, t = at(tw), tg = tw.targets();
      if (v.data === "pen") return;
      const hide = v.opacity === 0 || v.autoAlpha === 0 || v.visibility === "hidden";
      if (hide) tg.forEach((x) => push(t <= 0.001 ? pre : hides, x, t <= 0.001 ? tw : t));
      if (hide || t <= 0.001 || t > until) return;
      const rev = f.opacity === 0 || f.autoAlpha === 0
        || (tw.duration() === 0 && (v.opacity === 1 || v.autoAlpha === 1 || v.visibility === "visible"))
        || v.strokeDashoffset === 0
        || (typeof f.clipPath === "string" && /100%|circle\(0%/.test(f.clipPath))
        || f.scaleX === 0 || f.scaleY === 0 || clear(f.backgroundColor) || clear(f.color)
        || (tg.length > 0 && !isEl(tg[0]) && typeof v.onUpdate === "function");   // counters (EVKit.stat)
      if (rev) reveals.push({ tw, t, tg });
    });
    const done = reveals.filter((r) => !r.tg.some((x) => (hides.get(x) || []).some((h) => h > r.t)));
    done.forEach((r) => r.tg.forEach((x) => (pre.get(x) || []).forEach((p) => p.kill())));
    done.sort((a, b) => a.t - b.t).forEach((r) => { r.tw.progress(1); r.tw.kill(); });
    if (o.pulse !== false) {
      const seen = [];
      done.forEach((r) => r.tg.forEach((x) => {
        if (!isEl(x) || x instanceof SVGElement || (x.offsetWidth || 0) < 120) return;
        if (seen.some((s) => Math.abs(s.t - r.t) < 0.3 && (s.x.contains(x) || x.contains(s.x)))) return;
        seen.push({ x, t: r.t });
        tl.fromTo(x, { filter: "brightness(1)" }, { filter: "brightness(1.45)", duration: 0.18, ease: "power2.out", yoyo: true, repeat: 1, immediateRender: false }, r.t);
        tl.set(x, { filter: "none" }, r.t + 0.38);
      }));
    }
    return tl;
  }

  function enter(tl, e, kind, t = 0, o = {}) {
    if (!kind || kind === "auto") kind = autoKind(e);
    if (e.classList && e.classList.contains("ev-stage")) decorate(e);
    if (S().cover && sceneOf(e) === S().cover && t <= 0.05 && o.cover !== false) {
      queueMicrotask(() => coverFrame(tl, o));   // after the scene script has added all its tweens
      return tl.set(e, { opacity: 1 }, t);       // frame 0 is the cover: no entrance from an empty stage
    }
    if (kind === "fall") return tl.fromTo(e, { opacity: 0, y: -180, rotation: -4 }, { opacity: 1, y: 0, rotation: 0, duration: 0.7, ease: "back.out(1.2)" }, t);
    if (kind === "flip") return tl.fromTo(e, { opacity: 0, rotationX: -70, transformPerspective: 1400, transformOrigin: "50% 0%" }, { opacity: 1, rotationX: 0, duration: 0.7, ease: "power3.out" }, t);
    const d = 0.55;
    if (kind === "float") return tl.fromTo(e, { opacity: 0, y: 70, scale: 0.97 }, { opacity: 1, y: 0, scale: 1, duration: 0.7, ease: "power3.out" }, t);
    if (kind === "bloom") return tl.fromTo(e, { opacity: 0, scale: 1.06, filter: "blur(10px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.65, ease: "power2.out" }, t);
    if (kind === "slide") return tl.fromTo(e, { opacity: 0, x: 140 }, { opacity: 1, x: 0, duration: 0.65, ease: "power3.out" }, t);
    if (kind === "wipe") return tl.fromTo(e, { clipPath: "inset(-10% 110% -10% -10%)" }, { clipPath: "inset(-10% -10% -10% -10%)", duration: 0.6, ease: "power1.inOut" }, t);
    if (kind === "page") return tl.fromTo(e, { opacity: 0, y: -50, rotation: -1.5 }, { opacity: 1, y: 0, rotation: 0, duration: 0.55, ease: "power2.out" }, t);
    if (kind === "fade") return tl.fromTo(e, { opacity: 0 }, { opacity: 1, duration: 0.45, ease: "power1.out" }, t);
    if (kind === "slam") return tl.fromTo(e, { opacity: 0, scale: 1.3, filter: "blur(6px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.24, ease: "power4.out" }, t);
    if (kind === "whip") return tl.fromTo(e, { opacity: 0, x: 620, filter: "blur(16px)" }, { opacity: 1, x: 0, filter: "blur(0px)", duration: 0.26, ease: "power4.out" }, t);
    if (kind === "drop") return tl.fromTo(e, { opacity: 0, y: -260 }, { opacity: 1, y: 0, duration: 0.3, ease: "back.out(1.5)" }, t);
    if (kind === "cut") return tl.fromTo(e, { opacity: 0 }, { opacity: 1, duration: 0.01 }, t);
    if (kind === "push") return tl.fromTo(e, { opacity: 0, y: 140 }, { opacity: 1, y: 0, duration: d, ease: "expo.out" }, t);
    if (kind === "left") return tl.fromTo(e, { opacity: 0, x: 220, filter: "blur(10px)" }, { opacity: 1, x: 0, filter: "blur(0px)", duration: d, ease: "expo.out" }, t);
    if (kind === "iris") return tl.fromTo(e, { clipPath: "circle(0% at 50% 50%)" }, { clipPath: "circle(75% at 50% 50%)", duration: 0.6, ease: "power3.inOut" }, t);
    if (kind === "rise") return tl.fromTo(e, { opacity: 0, y: 60, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: d, ease: "expo.out" }, t);
    return tl.fromTo(e, { opacity: 0, scale: 0.86, filter: "blur(14px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: d, ease: "expo.out" }, t);
  }
  function exit(tl, e, kind, end) {
    if (!kind || kind === "auto") kind = autoKind(e);
    if (["slam", "whip", "drop", "cut"].includes(kind)) { // bold: short, hard cuts
      if (kind === "cut") return tl.set(e, { opacity: 0 }, end - 0.02);
      const q = 0.16, tq = end - q - 0.02;
      if (kind === "whip") return tl.to(e, { opacity: 0, x: -620, filter: "blur(16px)", duration: q, ease: "power3.in" }, tq);
      if (kind === "drop") return tl.to(e, { opacity: 0, y: 260, duration: q, ease: "power3.in" }, tq);
      return tl.to(e, { opacity: 0, scale: 0.86, duration: q, ease: "power3.in" }, tq);
    }
    const d = 0.3, t = end - d - 0.02;
    if (kind === "float" || kind === "page") return tl.to(e, { opacity: 0, y: -40, duration: d, ease: "power2.in" }, t);
    if (kind === "flip") return tl.to(e, { opacity: 0, rotationX: 60, transformPerspective: 1400, transformOrigin: "50% 100%", duration: d, ease: "power2.in" }, t);
    if (kind === "fall") return tl.to(e, { opacity: 0, y: 160, rotation: 3, duration: d, ease: "power2.in" }, t);
    if (kind === "bloom" || kind === "fade") return tl.to(e, { opacity: 0, duration: d, ease: "power2.in" }, t);
    if (kind === "slide") return tl.to(e, { opacity: 0, x: -140, duration: d, ease: "power2.in" }, t);
    if (kind === "wipe") return tl.to(e, { clipPath: "inset(-10% -10% -10% 110%)", duration: 0.34, ease: "power1.in" }, end - 0.36);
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
    dress(box);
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
      h("div", "n", e, it.icon ? icon(it.icon, "var(--on-fill)") : String(i + 1));
      const tx = h("div", "", e);
      h("div", "t", tx, em(it.title));
      if (it.desc) h("div", "d", tx, em(it.desc));
      dress(e);
      return hidden(e);
    });
    return {
      items,
      reveal(tl, i, t) { return T.slide(tl, items[i], t, { x: -60 }); },
      focus(tl, i, t) { items.forEach((e, j) => tl.to(e, { opacity: j === i ? 1 : 0.35, duration: 0.3 }, t)); T.ring(tl, items[i], t, tone("primary", 0.5)); },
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
      dress(c);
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
        tl.to(s.c, { borderColor: good ? tone("good", 0.8) : tone("bad", 0.7), duration: 0.3 }, t);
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
      const nc = col(n.color);
      const e = css(h("div", "ev-node", el, (n.icon ? icon(n.icon, nc) : "") + "<span>" + em(n.label) + "</span>"),
        { left: px(n.x - w / 2), top: px(n.y - hh / 2), width: px(w), height: px(hh), borderColor: nc || "" });
      N[n.id] = { ...n, w, h: hh, e: hidden(probe(dress(e, { color: nc || tone("primary"), paper: false }))) };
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
      const a = N[ed.from], b = N[ed.to], ec = col(ed.color) || tone("muted");
      const m = svgEl("marker", { id: "evarrow" + i + Math.round(a.x) + Math.round(b.y), viewBox: "0 0 10 10", refX: 8, refY: 5, markerWidth: 6, markerHeight: 6, orient: "auto-start-reverse" }, defs);
      svgEl("path", { d: "M0 0 L10 5 L0 10 z", fill: ec }, m);
      const [x1, y1] = edgePt(a, b), [x2, y2] = edgePt(b, a);
      const p = svgEl("path", { d: `M${x1} ${y1} L${x2} ${y2}`, stroke: ec, "stroke-width": 5, fill: "none", "stroke-linecap": "round", "marker-end": `url(#${m.id})` }, svg);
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
        if (o2.color) dot.style.background = col(o2.color);
        tl.set(dot, { opacity: 1, left: ed.x1, top: ed.y1 }, t);
        tl.to(dot, { left: ed.x2, top: ed.y2, duration: o2.d || 0.8, ease: "power1.inOut" }, t);
        tl.to(dot, { opacity: 0, duration: 0.12 }, t + (o2.d || 0.8));
      },
      focus(tl, id, t) { T.ring(tl, N[id].e, t, tone("accent", 0.5)); },
    };
  }

  // ------------------------------------------------------------------ git graph
  // EVKit.gitGraph(el, { x0, y0, colW, laneH, r, lanes: { main: 0, feature: -1 }, colors: { main: "#4f8cff" },
  //                      commits: [{ id, label, col, lane, parent }] })
  // lane is a row index (0 = baseline, -1 = above). Refs (branch labels) stack above their commit.
  function gitGraph(el, o) {
    const C = Object.assign({ x0: 70, y0: 650, colW: 220, laneH: 220, r: 70 }, o);
    const svg = overlay(el);
    const colors = {};
    Object.entries(C.colors || {}).forEach(([k, v]) => { colors[k] = col(v); });
    const pos = {}, nodes = {}, edges = {};
    C.commits.forEach((c) => {
      const lane = C.lanes ? (C.lanes[c.lane] || 0) : 0;
      const x = C.x0 + c.col * C.colW, y = C.y0 + lane * C.laneH;
      pos[c.id] = { x, y, lane: c.lane };
      const d = 2 * C.r;
      const n = css(h("div", "ev-commit", el, c.label || ""), { left: px(x - C.r), top: px(y - C.r), width: px(d), height: px(d),
        fontSize: px(Math.round(C.r * 0.7)), borderColor: colors[c.lane] || "" });
      if (S().sketch) { n.style.background = "#ffffff"; dress(n, { shape: "circle", color: colors[c.lane] || tone("primary"), sw: 5 }); }
      nodes[c.id] = hidden(n);
      if (c.parent) {
        const p = pos[c.parent];
        const mx = (p.x + x) / 2;
        const dPath = p.y === y ? `M${p.x} ${p.y} L${x} ${y}` : `M${p.x} ${p.y} C${mx} ${p.y} ${mx} ${y} ${x} ${y}`;
        const ec = colors[c.lane] || tone("primary");
        const sk = S().sketch, Rg = rng(++sketchSeq * 31 + 7);
        const e = svgEl("path", { d: sk ? roughPath(Rg, p.x, p.y, x, y, 7, p.y !== y) : dPath, stroke: ec, "stroke-width": sk ? 6 : 8, fill: "none", "stroke-linecap": "round" }, svg);
        e.style.opacity = 0;
        if (sk) { e._twin = svgEl("path", { d: roughPath(Rg, p.x, p.y, x, y, 7, p.y !== y), stroke: ec, "stroke-width": 2.6, fill: "none", "stroke-linecap": "round", opacity: 0.7 }, svg);
          e._twin.style.opacity = 0; }
        edges[c.id] = e;
      }
    });
    // size the edge overlay to the graph itself (not the whole stage) so layout checks measure the graph
    // (its box starts at the leftmost commit, so the centre check sees where the graph really is)
    const xs = Object.values(pos).map((q) => q.x), ys = Object.values(pos).map((q) => q.y);
    const gx = Math.min(...xs) - C.r, gw = Math.max(...xs) + C.r - gx, gh = Math.max(...ys) + C.r;
    svg.setAttribute("viewBox", gx + " 0 " + gw + " " + gh);
    svg.setAttribute("width", gw); svg.setAttribute("height", gh);
    css(svg, { left: px(gx), width: px(gw), height: px(gh) });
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
        if (edges[id]) { tl.set(edges[id], { opacity: 1 }, t); if (edges[id]._twin) tl.set(edges[id]._twin, { opacity: 0.7 }, t);
          T.draw(tl, edges[id], t, { d: 0.4, ease: "power2.out" }); t += S().sketch ? 0.4 : 0.25; }
        return T.pop(tl, nodes[id], t);
      },
      // show instantly at time 0 (state carried over from a previous scene)
      show(ids) { ids.forEach((id) => { nodes[id].style.opacity = 1; if (edges[id]) { edges[id].style.opacity = 1; if (edges[id]._twin) edges[id]._twin.style.opacity = 0.7; } }); },
      ref(name, commit, o2 = {}) { // declare a branch label (hidden unless o2.visible)
        const color = col(o2.color) || colors[name] || tone("ink");
        const e = css(h("div", "ev-ref", el, name), { background: color, color: "var(--on-fill)" });
        if (S().sketch) css(e, { background: tone("bg"), color: color });   // marker outline, coloured ink
        const stem = h("div", "stem", e);
        stem.style.color = color;
        const w = Math.max(150, 40 + name.length * 25) + 20;
        e.style.width = px(w);
        dress(e, { color, w, h: 80, paper: false });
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
      branch(tl, name, t) { const r = refs[name]; if (S().sketch) return drawIn(tl, r.e, t, { d: 0.6 });
        return tl.fromTo(r.e, { opacity: 0, y: -50 }, { opacity: 1, y: 0, duration: 0.55, ease: "expo.out" }, t); },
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
        if (S().sketch) { css(e, { background: tone("bg"), color: tone("ink") }); dress(e, { color: tone("warn"), w, h: 68 }); }
        head = { e, w, x0: x, y0: y };
        headOn = name;
        if (!o2.visible) hidden(e);
        return e;
      },
      showHead(tl, t) { return tl.fromTo(head.e, { opacity: 0, x: -40 }, { opacity: 1, x: 0, duration: 0.5, ease: "expo.out" }, t); },
      checkout(tl, name, t) { headOn = name; moveHead(tl, t); },
      highlight(tl, id, t, color) { T.ring(tl, nodes[id], t, color); },
      highlightRef(tl, name, t) { T.ring(tl, refs[name].e, t, tone("warn", 0.6)); },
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
    dress(e, { color: tone({ good: "good", blue: "primary" }[o.tone] || "accent") });
    return hidden(probe(e));
  }
  function card(el, o) {
    const e = css(h("div", "ev-card", el, (o.title ? "<h3>" + (o.icon ? icon(o.icon) + " " : "") + em(o.title) + "</h3>" : "") + (o.body ? "<p>" + em(o.body) + "</p>" : "") + (o.sub ? '<div class="sub">' + em(o.sub) + "</div>" : "")),
      { left: px(o.x || 0), top: px(o.y || 0), width: px(o.w || 800) });
    if (o.h) e.style.height = px(o.h);
    dress(e);
    return hidden(probe(e));
  }


  // ------------------------------------------------------------------ punch (bold: one big sentence per shot)
  // EVKit.punch(stage, { shots: [{ at, text: "新建分支\n*一秒*都不用", tag: "Git" }], end: DUR, size })
  // Each shot fills about half the screen (auto 140-200 px, lines of 3-5 characters), hard-cuts in at `at`
  // and is cut away by the next shot. *word* sits on a block of the primary colour. At most one small tag.
  function punch(stage, o) {
    const W = o.w || 680, X = o.x == null ? (800 - W) / 2 : o.x, Y = o.y || 0;
    const shots = o.shots.map((sh) => {
      const lines = String(sh.text).split("\n");
      const chars = Math.max(...lines.map((l) => l.replace(/\*/g, "").length));
      const fs = sh.size || o.size || Math.max(120, Math.min(200, Math.floor(W / Math.max(chars, 1) / 1.02)));
      const e = probe(css(h("div", "ev-punch", stage, lines.map((l) => "<div>" + em(l) + "</div>").join("")),
        { left: px(X), top: px(Y), width: px(W), fontSize: px(fs) }));
      if (sh.tag) h("div", "tag", e, em(sh.tag));
      return hidden(e);
    });
    return {
      shots,
      play(tl) {
        o.shots.forEach((sh, i) => {
          const e = shots[i];
          tl.fromTo(e, { opacity: 0, scale: 1.18 }, { opacity: 1, scale: 1, duration: 0.14, ease: "power4.out" }, sh.at);
          const next = o.shots[i + 1];
          if (next) tl.set(e, { opacity: 0 }, next.at);
        });
      },
    };
  }

  // ================================================================== product intro (产品介绍)
  // Screenshots of a real app in a desktop window, a camera that pushes in on a region, a loupe that
  // lifts a region out at reading size, annotation bubbles, before/after wipes and usage meters.
  // Screenshot regions are in the screenshot's own pixels: [x, y, w, h] of the original image.

  // small "示例数据" chip: any screen showing concrete numbers from sample data carries one
  function sampleTag(parent, text, pos) {
    const e = h("div", "ev-sample", parent, text === true || text == null ? "示例数据" : text);
    css(e, pos || { right: "16px", bottom: "16px" });
    return e;
  }

  // text-size probe on a screenshot: `ev.py layout` reads the id (body text px in the original, source
  // width) and the rendered width, and fails when the screenshot's text renders under 28px at a key frame.
  // read: false marks a decorative screenshot (not checked).
  let shotN = 0;
  function textProbe(e, font, srcW, read) {
    const s = svgEl("svg", { id: (read === false ? "ev-deco-" : "ev-shot-f") + font + "-s" + Math.round(srcW) + "-n" + (++shotN), "aria-hidden": "true" });
    css(s, { position: "absolute", left: 0, top: 0, width: "100%", height: "100%", pointerEvents: "none" });
    e.appendChild(s);
    return s;
  }

  // close-up of a screenshot (局部特写): a region cut out and scaled to fill the width, so its text is
  // readable on a phone. The main visual of a product scene; the whole window only flashes first.
  // EVKit.shot(el, { src, iw, ih, r: [x, y, w, h], cols: [[x0, x1], ...], x, y, w: 930, gap: 30, font: 20,
  //                  sample: true, samplePos, label })
  // cols splices several column ranges of the same rows side by side (wide tables: name column + value
  // column), with a dashed cut between them. at(sx, sy) maps a screenshot point to stage px.
  function shot(el, o) {
    const r = o.r, ry = r[1], rh = r[3];
    const cols = o.cols || [[r[0], r[0] + r[2]]];
    const gap = cols.length > 1 ? (o.gap || 30) : 0;
    const srcW = cols.reduce((a, c) => a + c[1] - c[0], 0);
    const W0 = o.w || 950;
    const W = W0, s = (W - gap * (cols.length - 1)) / srcW, H = rh * s;
    const iw = o.iw || 1920, ih = o.ih || 1200, X = o.x != null ? o.x : (800 - W0) / 2, Y = o.y || 0;  // default: centred on x 540
    const box = probe(css(h("div", "ev-shot", el), { left: px(X), top: px(Y), width: px(W), height: px(H), transformOrigin: "0 0" }));
    const starts = [];
    let cx = 0;
    cols.forEach((c, i) => {
      if (i) css(h("div", "cut", box), { left: px(cx - gap / 2) });
      const sw = (c[1] - c[0]) * s;
      const seg = css(h("div", "seg", box), { left: px(cx), width: px(sw), height: px(H) });
      seg.setAttribute("data-layout-allow-overflow", "");   // the image is cropped by this box on purpose
      const im = css(h("img", "", seg), { width: px(iw * s), height: px(ih * s), left: px(-c[0] * s), top: px(-ry * s) });
      im.src = o.src;
      im.alt = "";
      textProbe(seg, o.font || 20, c[1] - c[0], o.read);
      starts.push(cx);
      cx += sw + gap;
    });
    if (o.label) h("div", "lab", box, em(o.label));
    const tag = o.sample ? sampleTag(box, o.sample, o.samplePos || { right: "14px", top: "12px" }) : null;
    hidden(box);
    const at = (sx, sy) => {
      let i = cols.findIndex((c) => sx <= c[1]);
      if (i < 0) i = cols.length - 1;
      const c = cols[i];
      return { x: X + starts[i] + (Math.max(c[0], Math.min(c[1], sx)) - c[0]) * s, y: Y + (sy - ry) * s };
    };
    const api = {
      el: box, tag, scale: s, w: W, h: H, at,
      // appear in place, or fly from a rect { x, y, w, h } (stage px), e.g. the region inside a window
      show(tl, t, from) {
        if (from) return tl.fromTo(box, { opacity: 0, x: from.x - X, y: from.y - Y, scale: from.w / W },
          { opacity: 1, x: 0, y: 0, scale: 1, duration: 0.75, ease: "expo.out" }, t);
        return T.rise(tl, box, t);
      },
      hide(tl, t) { T.out(tl, box, t, { d: 0.25 }); tl.set(box, { visibility: "hidden" }, t + 0.26); },
      // highlight a region of the close-up (screenshot px); spot: true dims the rest of the close-up
      mark(tl, rr, t, o2 = {}) {
        const a = at(rr[0], rr[1]), b = at(rr[0] + rr[2], rr[1] + rr[3]);
        const m = css(h("div", "ev-mark" + (o2.spot ? " spot" : ""), box), { left: px(a.x - X), top: px(a.y - Y), width: px(b.x - a.x), height: px(b.y - a.y) });
        if (o2.color) m.style.borderColor = o2.color;
        hidden(m);
        tl.fromTo(m, { opacity: 0, scale: 1.15 }, { opacity: 1, scale: 1, duration: 0.45, ease: "expo.out" }, t);
        return m;
      },
    };
    return api;
  }

  // EVKit.window(el, { src, iw: 1920, ih: 1200, x, y, w, vh, title, os: "win" | "mac", sample: true })
  function appWindow(el, o) {
    const W = o.w || 800, iw = o.iw || 1920, ih = o.ih || 1200;
    const BAR = o.bar === false ? 0 : 52;
    const k = W / iw, IH = ih * k;                 // screenshot px -> stage px at rest
    const VH = Math.round(o.vh || IH);              // viewport height (default: the whole screenshot)
    const X = o.x != null ? o.x : (800 - W) / 2, Y = o.y || 0;   // default: centred on x 540
    const box = probe(css(h("div", "ev-win", el), { left: px(X), top: px(Y), width: px(W), height: px(BAR + VH) }));
    if (BAR) {
      const ctl = o.os === "mac" ? "" : '<span class="ctl"><s class="min"></s><s class="max"></s><s class="cls"></s></span>';
      const dots = o.os === "mac" ? "<i></i><i></i><i></i>" : '<i class="app"></i>';
      const bar = h("div", "bar" + (o.os === "mac" ? " mac" : ""), box, dots + "<b>" + (o.title || "") + "</b>" + ctl);
      bar.setAttribute("data-layout-ignore", "");
    }
    const vp = css(h("div", "vp", box), { top: px(BAR), height: px(VH) });
    const cam = css(h("div", "cam", vp), { width: px(W), height: px(IH), transformOrigin: "0 0" });
    const img = css(h("img", "", cam), { width: px(W), height: px(IH) });
    textProbe(cam, o.font || 20, iw, o.read);
    img.src = o.src;
    img.alt = "";
    const tag = o.sample ? sampleTag(box, o.sample) : null;
    let z = { s: 1, x: 0, y: 0 };                   // camera as of the last declared move (build order = time order)
    const toStage = (sx, sy) => ({ x: X + z.x + sx * k * z.s, y: Y + BAR + z.y + sy * k * z.s });
    const api = {
      el: box, vp, cam, img, tag, k, bar: BAR, vh: VH,
      // stage coordinates of a screenshot point under the current camera (for notes and loupes)
      at(sx, sy) { return toStage(sx, sy); },
      rect(r) { const a = toStage(r[0], r[1]), b = toStage(r[0] + r[2], r[1] + r[3]); return { x: a.x, y: a.y, w: b.x - a.x, h: b.y - a.y }; },
      // camera push-in: region [x, y, w, h] fills the viewport (pad keeps a margin, max caps the zoom)
      zoom(tl, r, t, o2 = {}) {
        const pad = o2.pad || 1.1;
        const s = Math.min(W / (r[2] * k * pad), VH / (r[3] * k * pad), o2.max || 4);
        const cx = (r[0] + r[2] / 2) * k, cy = (r[1] + r[3] / 2) * k;
        const x = Math.min(0, Math.max(W - W * s, W / 2 - cx * s));
        const y = Math.min(0, Math.max(VH - IH * s, VH / 2 - cy * s));
        z = { s, x, y };
        return tl.to(cam, { scale: s, x, y, duration: o2.d || 0.9, ease: "power3.inOut" }, t);
      },
      reset(tl, t, o2 = {}) { z = { s: 1, x: 0, y: 0 }; return tl.to(cam, { scale: 1, x: 0, y: 0, duration: o2.d || 0.8, ease: "power3.inOut" }, t); },
      // highlight box on a region; it lives in the camera layer so it stays on its region while the camera moves.
      // spot: true also dims everything else in the window.
      mark(tl, r, t, o2 = {}) {
        const m = css(h("div", "ev-mark" + (o2.spot ? " spot" : ""), cam), { left: px(r[0] * k), top: px(r[1] * k),
          width: px(r[2] * k), height: px(r[3] * k), borderWidth: px(4 / z.s), borderRadius: px(10 / z.s) });
        if (o2.color) m.style.borderColor = o2.color;
        hidden(m);
        tl.fromTo(m, { opacity: 0, scale: 1.25 }, { opacity: 1, scale: 1, duration: 0.45, ease: "expo.out" }, t);
        return m;
      },
      // close-up: the region (or spliced columns, o2.cols) flies out of the window to fill the width and the
      // window leaves. Use it ~1 s into a product scene: the window says "this is an app", the close-up is
      // what the viewer reads. Options as EVKit.shot (x, y, w, cols, gap, label, sample); keep: true keeps the window.
      closeup(tl, r, t, o2 = {}) {
        const sh = shot(el, Object.assign({ src: o.src, iw, ih, r, sample: o.sample, font: o.font, w: 950 }, o2));
        const cols = o2.cols || [[r[0], r[0] + r[2]]];
        sh.show(tl, t, api.rect([cols[0][0], r[1], cols[cols.length - 1][1] - cols[0][0], r[3]]));
        if (!o2.keep) { T.out(tl, box, t + 0.15, { d: 0.35 }); tl.set(box, { visibility: "hidden" }, t + 0.5); }
        return sh;
      },
      // loupe: the region lifts out of the window into a card at reading size (default 1.4x the original pixels).
      // { x, y } top-left in stage px (default: centred, just above the window), scale | w, label, sample
      loupe(tl, r, t, o2 = {}) {
        const sc = o2.w ? o2.w / r[2] : (o2.scale || 1.4);
        const lw = r[2] * sc, lh = r[3] * sc;
        const lx = o2.x != null ? o2.x : X + (W - lw) / 2, ly = o2.y != null ? o2.y : Y - lh - 40;
        const lo = probe(css(h("div", "ev-loupe", el), { left: px(lx), top: px(ly), width: px(lw), height: px(lh), transformOrigin: "0 0" }));
        lo.setAttribute("data-layout-allow-overflow", "");
        const li = css(h("img", "", lo), { width: px(iw * sc), height: px(ih * sc), left: px(-r[0] * sc), top: px(-r[1] * sc) });
        textProbe(lo, o.font || 20, r[2], o.read);
        li.src = o.src;
        li.alt = "";
        if (o2.label) css(h("div", "lab", lo, em(o2.label)), {});
        if (o2.sample) sampleTag(lo, o2.sample, { right: "12px", bottom: "10px" });
        hidden(lo);
        const src = api.rect(r);
        if (o2.mark !== false) api.mark(tl, r, t, { color: o2.color });
        tl.fromTo(lo, { opacity: 0, x: src.x - lx, y: src.y - ly, scale: src.w / lw },
          { opacity: 1, x: 0, y: 0, scale: 1, duration: 0.7, ease: "expo.out" }, t + 0.1);
        return lo;
      },
    };
    return api;
  }

  // annotation bubble with a leader line to a point: EVKit.note(el, { x, y, w, text, to: { x, y }, icon, tone })
  // x/y is the bubble's top-left in stage px; `to` is the point it explains (window.at() gives screenshot points).
  function note(el, o) {
    const b = css(h("div", "ev-note " + (o.tone || ""), el, (o.icon ? icon(o.icon) : "") + "<span>" + em(o.text) + "</span>"),
      { left: px(o.x), top: px(o.y) });
    if (o.w) b.style.width = px(o.w);
    hidden(probe(b));
    let line = null, dot = null;
    if (o.to) {
      const bw = b.offsetWidth || o.w || 360, bh = b.offsetHeight || 92;
      const pts = [[o.x + bw / 2, o.y], [o.x + bw / 2, o.y + bh], [o.x, o.y + bh / 2], [o.x + bw, o.y + bh / 2]];
      const d2 = (p) => (p[0] - o.to.x) ** 2 + (p[1] - o.to.y) ** 2;
      const a = pts.reduce((m, p) => (d2(p) < d2(m) ? p : m));
      const svg = overlay(el);
      line = svgEl("path", { d: `M${a[0]} ${a[1]} L${o.to.x} ${o.to.y}`, stroke: "var(--warn)", "stroke-width": 4, fill: "none", "stroke-linecap": "round" }, svg);
      line.style.opacity = 0;
      dot = hidden(css(h("div", "ev-note-dot", el), { left: px(o.to.x), top: px(o.to.y) }));
    }
    return {
      el: b, line, dot,
      show(tl, t) {
        if (line) { T.pop(tl, dot, t, { from: 0.2 }); tl.set(line, { opacity: 1 }, t + 0.05); T.draw(tl, line, t + 0.05, { d: 0.35 }); t += 0.3; }
        return T.pop(tl, b, t, { from: 0.7 });
      },
      hide(tl, t) { [b, line, dot].forEach((e) => e && T.out(tl, e, t)); },
    };
  }

  // before/after wipe: EVKit.beforeAfter(el, { x, y, w, h, before: { label, html | src }, after: {...}, sample })
  // `html` is the panel's inner markup (use .ev-* classes); `src` fills the panel with an image.
  function beforeAfter(el, o) {
    const W = o.w || 800, H = o.h || 420;
    const box = probe(css(h("div", "ev-ba", el), { left: px(o.x || 0), top: px(o.y || 0), width: px(W), height: px(H) }));
    const panel = (side, d) => {
      const p = h("div", "pane " + side, box);
      if (d.src) { const im = h("img", "", p); im.src = d.src; im.alt = ""; }
      if (d.html) h("div", "body", p, d.html);
      h("div", "lab", p, em(d.label || (side === "after" ? "之后" : "之前")));
      return p;
    };
    const A = panel("before", o.before || {}), B = panel("after", o.after || {});
    B.style.clipPath = "inset(0 100% 0 0)";
    B.style.visibility = "hidden";               // hidden until the wipe starts; the before pane hides when it ends
    B.setAttribute("data-layout-allow-occlusion", "");  // mid-wipe the after pane covers the before pane on purpose
    const bar = css(h("div", "div", box), { left: "0px" });
    bar.setAttribute("data-layout-allow-occlusion", "");  // the divider sweeps over the labels on purpose
    hidden(bar);
    if (o.sample) sampleTag(box, o.sample);
    hidden(box);
    return {
      el: box, before: A, after: B, bar,
      show(tl, t) { return T.rise(tl, box, t); },
      wipe(tl, t, d = 1.1) {
        tl.set(bar, { opacity: 1 }, t);
        tl.fromTo(B, { visibility: "hidden" }, { visibility: "visible", duration: 0.01 }, t);
        tl.fromTo(B, { clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0% 0 0)", duration: d, ease: "power2.inOut" }, t);
        tl.fromTo(A, { visibility: "visible" }, { visibility: "hidden", duration: 0.01 }, t + d);
        tl.fromTo(bar, { left: 0 }, { left: W, duration: d, ease: "power2.inOut" }, t);
        tl.to(bar, { opacity: 0, duration: 0.2 }, t + d);
        return t + d;
      },
    };
  }

  // usage meter (disk, quota, memory): EVKit.meter(el, { x, y, w, label, value, max, text, tone })
  // fill(tl, t, value) animates the bar to `value`; tone bad/warn/good colours the fill.
  function meter(el, o) {
    const W = o.w || 800;
    const e = probe(css(h("div", "ev-meter", el), { left: px(o.x || 0), top: px(o.y || 0), width: px(W) }));
    const head = h("div", "head", e, "<span>" + em(o.label || "") + "</span>");
    const vals = h("div", "vals", head);
    let cur = h("b", "", vals, em(o.text || ""));
    const track = h("div", "track", e);
    const TONE = { bad: tone("bad"), warn: tone("warn"), good: tone("good"), "": tone("primary") };
    const f = css(h("div", "fill", track), { width: (100 * (o.value || 0) / (o.max || 100)) + "%", background: TONE[o.tone || ""] });
    hidden(e);
    return {
      el: e, head, fill: f,
      show(tl, t) { return T.rise(tl, e, t); },
      // animate the fill to `value`; tone ("bad" | "warn" | "good" | "") switches the colour halfway
      to(tl, t, value, tone, d = 0.9) {
        tl.to(f, { width: (100 * value / (o.max || 100)) + "%", duration: d, ease: "power3.inOut" }, t);
        if (tone != null) tl.to(f, { backgroundColor: TONE[tone] || tone, duration: 0.35, ease: "power2.out" }, t + d * 0.4);
      },
      // replace the value text on the right (old one fades out, new one fades in; seek-safe)
      text(tl, t, s) {
        const nb = hidden(h("b", "", vals, em(s)));
        T.out(tl, cur, t);
        T.fade(tl, nb, t + 0.15);
        cur = nb;
      },
    };
  }

  window.EVKit = { h, css, em, icon, ICONS, T, enter, exit, cover: coverFrame, tone, col, style: S, sketch, paper, dress, punch, rng, code, steps, compare, flow, gitGraph, stat, callout, card,
    window: appWindow, shot, note, beforeAfter, meter, sampleTag };
})();
