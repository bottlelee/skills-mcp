// s10_closing.js — S10「總結（與封面呼应的 dark hero）」
// 左欄：RECAP chips → 主句金句 → 副句 → 三枚 recap seal＋標籤 → 来源行；
// 右側與封面 bookend：同位置 ring + 「匠」seal。裝飾含蓄（右下角微 glow）。

function build({ pres, kit }) {
  const { F, P } = kit;
  const s = kit.newSlide(pres, "dark");

  // ---------------------------------------------------------- A. 装饰层（最底层） --
  kit.glow(s, { cx: 12.6, cy: 7.2, d: 5.2, color: P.BLUE, t: 0.09 });
  kit.gridDots(s, { x0: 0.75, y0: 0.6, cols: 7, rows: 4 });

  // --------------------------------------- B. 右側 bookend（與封面同位置 ring＋匠） --
  kit.ring(s, { cx: 11.2, cy: 3.85, d: 3.2, color: P.TEAL, lw: 1.6 });
  kit.seal(s, { cx: 11.2, cy: 3.85, d: 1.5, ch: "匠", color: P.TEAL });

  // ------------------------------------------------- C. 左欄：chipRow（y1.35） --
  kit.chipRow(s, {
    x: 0.9, y: 1.35, gap: 0.22, items: [
      { text: "RECAP", color: P.CYAN, mono: true, sz: 10, h: 0.36 },
      { text: "項目總結", color: P.PURPLE, mono: false, sz: 10, h: 0.36 },
    ],
  });

  // --------------------------------------------------- D. 主句（y2.15 h1.0 w9） --
  s.addText([{ text: "每一次開工，都是下一次的藍本", options: { fontSize: 38, bold: true, color: P.INK, fontFace: F.head } }], {
    x: 0.9, y: 2.15, w: 9, h: 1.0, align: "left", valign: "ctr", margin: 0, isTextBox: true, wrap: false,
  });

  // --------------------------------------------------- E. 副句（y3.3 h0.5） --
  s.addText([{ text: "照圖施工 · 業主簽收 · 愈做愈好", options: { fontSize: 16, bold: true, color: P.TEAL, fontFace: F.head } }], {
    x: 0.9, y: 3.3, w: 9, h: 0.5, align: "left", valign: "t", margin: 0, isTextBox: true, wrap: false,
  });

  // --------------------------------------------- F. recap seal 橫排（y4.75）＋標籤 --
  const recaps = [
    { cx: 1.5, ch: "築", color: P.BLUE, label: "建築師繪圖則" },
    { cx: 3.5, ch: "簽", color: P.AMBER, label: "業主先簽收" },
    { cx: 5.5, ch: "進", color: P.PURPLE, label: "工法愈用愈精" },
  ];
  for (const r of recaps) {
    kit.seal(s, { cx: r.cx, cy: 4.75, d: 0.8, ch: r.ch, color: r.color });
    s.addText([{ text: r.label, options: { fontSize: 11, color: P.SUB, fontFace: F.body } }], {
      x: r.cx - 0.95, y: 5.3, w: 1.9, h: 0.3, align: "center", valign: "t", margin: 0, isTextBox: true,
    });
  }

  // ------------------------------------------------------ G. 来源行（y6.3） --
  s.addText([{ text: "完整戰報 · specs/003-boxer-hardening/ · 技術細節 · README.md", options: { fontSize: 10, color: P.MUTED, fontFace: F.body } }], {
    x: 0.9, y: 6.3, w: 8, h: 0.3, align: "left", valign: "t", margin: 0, isTextBox: true, wrap: false,
  });

  s.addNotes("收結：三件事——照圖施工、業主簽收、愈做愈好。邀請睇全個項目 log 同 README，然後開始用。多謝。");
}

module.exports = { build };