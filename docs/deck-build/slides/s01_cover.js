// s01_cover.js — Slide 1: cover / hero. Dark master, no placeholders; every element composed here.
// Layers (bottom-to-top): glow + dot grid, then ring/seal/caption (right), then left column.

module.exports.build = function ({ pres, kit }) {
  const P = kit.P;
  const s = kit.newSlide(pres, "dark");

  // --- decoration layer (first painted = bottom-most) ---
  kit.glow(s, { cx: 12.5, cy: 0.3, d: 5.4, color: P.BLUE, t: 0.10 });
  kit.gridDots(s, { x0: 10.7, y0: 0.55, cols: 7, rows: 4 });

  // --- right-side main visual: ring + seal + caption under it ---
  kit.ring(s, { cx: 11.2, cy: 3.85, d: 3.2, color: P.TEAL, lw: 1.6 });
  kit.seal(s, { cx: 11.2, cy: 3.85, d: 1.5, ch: "匠", color: P.TEAL });
  s.addText([{ text: "AI 裝修工程 · 施工班組", options: { fontSize: 10.5, color: P.SUB, fontFace: kit.F.body } }],
    { x: 9.55, y: 5.62, w: 3.3, h: 0.3, align: "center", valign: "t", margin: 0, isTextBox: true });

  // --- left column (x0.9) ---
  kit.chipRow(s, {
    x: 0.9, y: 1.35, gap: 0.22, items: [
      { text: "MCP SERVER", color: P.CYAN, mono: true },
      { text: "AI 施工班組的標準工法庫", color: P.PURPLE, mono: false, sz: 10, h: 0.36 },
    ],
  });

  // title — kit.F.head (NOT mono), one line (~4.9in of the 8.6in box)
  s.addText([{ text: "mcp-skills", options: { fontSize: 64, bold: true, color: P.INK, fontFace: kit.F.head } }],
    { x: 0.9, y: 2.05, w: 8.6, h: 1.3, align: "left", valign: "ctr", margin: 0, isTextBox: true });

  // subtitle — must stay single-line (~6.56in < 8.6in)
  s.addText([{ text: "給 AI 施工班組的一座「會自己成長的圖紙檔案館」", options: { fontSize: 20, bold: true, color: P.TEAL, fontFace: kit.F.head } }],
    { x: 0.9, y: 3.42, w: 8.6, h: 0.55, align: "left", valign: "ctr", margin: 0, isTextBox: true });

  // tagline — one line in practice (~5.37in < 8.6in); spacing kept per spec as headroom
  s.addText([{ text: "照圖施工、變更簽收、完工留痕——用得越久，班組手感越好。", options: { fontSize: 14, color: P.SUB, fontFace: kit.F.body } }],
    { x: 0.9, y: 4.02, w: 8.6, h: 0.7, align: "left", valign: "t", margin: 0, isTextBox: true, lineSpacingMultiple: 1.25 });

  // feature chips — right edge lands at ~8.58in, clears the ring (left edge 9.6)
  kit.chipRow(s, {
    x: 0.9, y: 4.95, gap: 0.2, items: [
      { text: "五階段自演化閉環", color: P.CYAN, mono: false, sz: 10, h: 0.36 },
      { text: "兩段式審批先動工", color: P.AMBER, mono: false, sz: 10, h: 0.36 },
      { text: "全程永久留痕", color: P.TEAL, mono: false, sz: 10, h: 0.36 },
      { text: "本地 · 中央雙後端", color: P.BLUE, mono: false, sz: 10, h: 0.36 },
      { text: "容器門驗收全綠", color: P.GREEN, mono: false, sz: 10, h: 0.36 },
    ],
  });

  // source line — mono fits (~5.44in), so keep mono per spec default
  s.addText([{ text: "事實來源：README.md · docs/design.md · specs/003-boxer-hardening/", options: { fontSize: 10, color: P.MUTED, fontFace: kit.F.mono } }],
    { x: 0.9, y: 6.88, w: 8.6, h: 0.28, align: "left", valign: "t", margin: 0, isTextBox: true });

  s.addNotes("開場：這座『工法檔案館』存放 AI 施工班組的標準作業程序——開工前查工法、照圖施工；所有變更都要業主簽收、全程留痕。一句話：用得越久，愈好手法。");
};