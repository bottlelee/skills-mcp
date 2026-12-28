// kit.js — shared drawing primitives for the deck. Every slide module builds on
// these so the whole deck stays visually consistent (same seals, chips, panels,
// geometry constants). Coordinates are INCHES on a 13.33 × 7.5 canvas (LAYOUT_WIDE).
//
// HARD RULES (from the pptx skill — violating them corrupts the file or looks AI-generated):
//   * hex colors: no "#", never 8 digits. transparency 0-100 on fills; opacity only on shadows.
//   * every addText without a placeholder needs isTextBox:true and margin:0 when aligning to shapes.
//   * valign codes are 't' | 'ctr' | 'b'; align is 'left' | 'center' | 'right'.
//   * rectRadius only on 'roundRect'. No gradient fills. Never share mutable option objects.
//   * body text >= 14pt is the deck floor for prose; card micro-copy may use the sizes given in
//     each slide's spec (never below 10pt captions). Single-line strings must fit their box:
//     budget with textW() — do not eyeball.

const F = { head: "Microsoft JhengHei", body: "Microsoft JhengHei", mono: "Consolas" };

// ---------------------------------------------------------------- palette --
const P = {
  BG: "0B1226",        // deep navy black (dominant, ~70% visual weight)
  PANEL: "131F38",     // card surface
  PANEL_2: "0D1730",   // deeper inset (code chips)
  LINE: "253553",      // hairline border
  INK: "EEF4FF",       // primary text
  SUB: "AAB9D6",       // secondary text
  MUTED: "7186A8",     // muted / captions

  CYAN: "38BDF8",
  BLUE: "60A5FA",
  TEAL: "2DD4BF",
  GREEN: "34D399",
  AMBER: "FBBF24",
  ORANGE: "FB923C",
  ROSE: "FB7185",
  PURPLE: "A78BFA",
  MONO_BLUE: "7DD3FC",
  ARROW: "3E537A",

  SW: 13.333, SH: 7.5, // slide size (inches)
  M: 0.6,              // side margin -> content width 12.133
};
P.CW = P.SW - 2 * P.M; // 12.133 content width

// ------------------------------------------------------------ primitives --
/** Blend two hex colors: mix(c1, c2, t) returns c1 at t=0 → c2 at t=1 (t = share of c2). */
function mix(c1, c2, t) {
  const a = [0, 2, 4].map((i) => parseInt(c1.substr(i, 2), 16));
  const b = [0, 2, 4].map((i) => parseInt(c2.substr(i, 2), 16));
  return a.map((x, i) => Math.round(x * (1 - t) + b[i] * t).toString(16).padStart(2, "0")).join("");
}
/** Subtle panel wash: mostly PANEL with `t` share of the accent (e.g. tint(AMBER, 0.08)). */
const tint = (color, t = 0.12) => mix(P.PANEL, color, t);

/** Estimated rendered width in inches. CJK ≈ 1.02em; latin mono ≈ 0.62em, prop ≈ 0.55em. */
function textW(txt, sz, { mono = false } = {}) {
  let u = 0;
  for (const ch of String(txt)) {
    if (ch.codePointAt(0) < 0x2e80) u += (mono ? 0.62 : 0.55) * sz / 72;
    else u += 1.02 * sz / 72;
  }
  return u;
}

/** Create a slide on the named master ('content' | 'dark'). */
function newSlide(pres, master = "content") {
  return pres.addSlide({ masterName: master });
}

/** Rounded panel (card). Flat design: hairline border, no shadow. r is a 0..1 fraction. */
function panel(slide, o) {
  const { x, y, w, h, fill = P.PANEL, line = P.LINE, lw = 1, r = 0.08, dash } = o;
  return slide.addShape("roundRect", {
    x, y, w, h, rectRadius: r,
    fill: { color: fill },
    line: dash ? { color: line, width: lw, dashType: "dash" } : { color: line, width: lw },
  });
}

/** Plain rectangle (bars, dividers). */
function rect(slide, o) {
  const { x, y, w, h, fill = P.PANEL, line = null, lw = 1 } = o;
  return slide.addShape("rect", {
    x, y, w, h, fill: fill ? { color: fill } : { type: "none" },
    line: line ? { color: line, width: lw } : { type: "none" },
  });
}

/** Outline-only ellipse (rings / decorative circles). */
function ring(slide, o) {
  const { cx, cy, d, color = P.TEAL, lw = 1.5 } = o;
  return slide.addShape("ellipse", {
    x: cx - d / 2, y: cy - d / 2, w: d, h: d,
    fill: { type: "none" }, line: { color, width: lw },
  });
}

/** Soft glow disc (background ellipse with `t` share of the accent over BG). Keep t ≤ 0.14 and
 *  push most of the disc off-canvas — these are ambience, not features. */
function glow(slide, o) {
  const { cx, cy, d, color = P.BLUE, t = 0.12 } = o;
  return slide.addShape("ellipse", {
    x: cx - d / 2, y: cy - d / 2, w: d, h: d,
    fill: { color: mix(P.BG, color, t) }, line: { type: "none" },
  });
}

/** Dot-grid decoration (cover/hero slides). */
function gridDots(slide, o) {
  const { x0, y0, cols = 7, rows = 4, gap = 0.21, d = 0.035, color } = o;
  const c = color || mix(P.BG, P.CYAN, 0.38);
  for (let i = 0; i < cols; i++)
    for (let j = 0; j < rows; j++)
      slide.addShape("ellipse", { x: x0 + i * gap, y: y0 + j * gap, w: d, h: d, fill: { color: c }, line: { type: "none" } });
}

/**
 * Seal-style character badge — THE deck motif. Colored disc with ring and one bold CJK char.
 * (cx,cy) is the center; d is the disc diameter in inches.
 */
function seal(slide, o) {
  const { cx, cy, d, ch, color, tcolor = P.BG } = o;
  slide.addShape("ellipse", {
    x: cx - d / 2 - 0.05, y: cy - d / 2 - 0.05, w: d + 0.1, h: d + 0.1,
    fill: { type: "none" }, line: { color: mix(P.BG, color, 0.55), width: 1.2 },
  });
  slide.addShape("ellipse", { x: cx - d / 2, y: cy - d / 2, w: d, h: d, fill: { color }, line: { type: "none" } });
  slide.addText([{ text: ch, options: { fontSize: Math.round(d * 34), bold: true, color: tcolor, fontFace: F.head } }], {
    x: cx - d / 2 - 0.15, y: cy - d / 2 - 0.06, w: d + 0.3, h: d + 0.12,
    align: "center", valign: "ctr", margin: 0, isTextBox: true,
  });
}

/** Pill chip with auto width. Returns its width so callers can lay out a row manually. */
function chip(slide, o) {
  const { x, y, text, color = P.CYAN, sz = 10, h = 0.32, fill = P.PANEL_2, bold = false, mono = true, lineColor } = o;
  const w = Math.max(textW(text, sz, { mono }) + 0.34, 0.5);
  slide.addShape("roundRect", {
    x, y, w, h, rectRadius: 0.5,
    fill: { color: fill }, line: { color: lineColor || mix(P.LINE, color, 0.6), width: 1 },
  });
  slide.addText([{ text, options: { fontSize: sz, bold, color: o.textColor || (mono ? P.MONO_BLUE : color), fontFace: mono ? F.mono : F.head } }], {
    x, y: y - 0.015, w, h, align: "center", valign: "ctr", margin: 0, isTextBox: true,
  });
  return w;
}

/** Lay chips out left→right from (x,y); returns final x cursor. */
function chipRow(slide, o) {
  const { x, y, gap = 0.22, items } = o; // items: [{text,color?,sz?,mono?,bold?}]
  let cx = x;
  for (const it of items) {
    cx += chip(slide, { ...it, x: cx, y }) + gap;
  }
  return cx - gap;
}

/** Standard lead-in line under a content-slide title (call only when the spec says so). */
function lead(slide, txt, o = {}) {
  const { y = 1.56, sz = 13.5, color = P.SUB } = o;
  return slide.addText([{ text: txt, options: { fontSize: sz, color, fontFace: F.body } }], {
    x: P.M, y, w: P.CW, h: 0.4, align: "left", valign: "t", margin: 0, isTextBox: true,
  });
}

/** Arrow (flow connectors). dir: 'r' | 'd'. */
function arrow(slide, o) {
  const { x, y, color = P.ARROW, w = 0.3, h = 0.24, dir = "r" } = o;
  return slide.addShape(dir === "r" ? "rightArrow" : "downArrow", {
    x, y, w, h, fill: { color }, line: { type: "none" },
  });
}

/** Big stat number + label (data callouts). num box is `w` wide at (x,y); label below. */
function statBig(slide, o) {
  const { x, y, w, num, unit = "", label, color = P.CYAN, numSz = 54, labelSz = 12 } = o;
  slide.addText([
    { text: num, options: { fontSize: numSz, bold: true, color, fontFace: F.head } },
    ...(unit ? [{ text: " " + unit, options: { fontSize: Math.round(numSz * 0.45), bold: true, color, fontFace: F.head } }] : []),
  ], { x, y, w, h: numSz / 60, align: "left", valign: "b", margin: 0, isTextBox: true });
  slide.addText([{ text: label, options: { fontSize: labelSz, color: P.SUB, fontFace: F.body } }], {
    x, y: y + numSz / 60 + 0.02, w, h: 0.55, align: "left", valign: "t", margin: 0, isTextBox: true,
  });
}

module.exports = { F, P, mix, tint, textW, newSlide, panel, rect, ring, glow, gridDots, seal, chip, chipRow, lead, arrow, statBig };