// s08_evolve.js — S8「愈做愈好（進化閉環＋真實案例卡）」
// 左欄：四步垂直證據鏈（記→照→證→簽）；右欄：003 工程真實案例卡；底部金句帶。

function build({ pres, kit }) {
  const { F, P } = kit;
  const s = kit.newSlide(pres, "content");

  // -------------------------------------------------- 標題區（master placeholder） --
  s.addText("EVOLVE · 與時並進", { placeholder: "kicker" });
  s.addText("愈做愈好的檔案館", { placeholder: "title" });
  s.addText("工法不是一次寫成的，而是班組在使用中一起長大。", { placeholder: "lead" });

  // ------------------------------------------- A. 左欄：垂直證據鏈（x0.6 w6.1） --
  const steps = [
    { ch: "記", color: P.AMBER, title: "完工打卡", desc: "成敗與偏離筆記，逐筆記入施工日誌" },
    { ch: "照", color: P.CYAN, title: "健康報告", desc: "目錄自動統計每套工法的成功率與新舊" },
    { ch: "證", color: P.ORANGE, title: "證據淘汰", desc: "逼滿時只列候選證據，去留由業主決定" },
    { ch: "簽", color: P.BLUE, title: "修訂重簽", desc: "變更照樣兩段式簽收，新版本隨即上場" },
  ];
  const Y0 = 2.15; // 首塊頂 y
  const PITCH = 1.0; // 節距
  steps.forEach((st, i) => {
    const yb = Y0 + i * PITCH;
    kit.seal(s, { cx: 0.95, cy: yb + 0.3, d: 0.46, ch: st.ch, color: st.color });
    s.addText([{ text: st.title, options: { fontSize: 14, bold: true, color: P.INK, fontFace: F.head } }], {
      x: 1.45, y: yb, w: 4.9, h: 0.32, align: "left", valign: "t", margin: 0, isTextBox: true,
    });
    s.addText([{ text: st.desc, options: { fontSize: 12, color: P.SUB, fontFace: F.body } }], {
      x: 1.45, y: yb + 0.38, w: 4.9, h: 0.34, align: "left", valign: "t", margin: 0, isTextBox: true,
    });
    if (i < steps.length - 1) {
      s.addShape("downArrow", { x: 0.87, y: yb + 0.62, w: 0.16, h: 0.3, fill: { color: P.ARROW }, line: { type: "none" } });
    }
  });

  // ------------------------------------------- B. 右欄：真實案例卡（x6.95 y2.15 w5.78 h3.75） --
  kit.panel(s, { x: 6.95, y: 2.15, w: 5.78, h: 3.75, r: 0.07, line: P.PURPLE, lw: 1.2 });
  kit.seal(s, { cx: 7.55, cy: 2.75, d: 0.6, ch: "進", color: P.PURPLE });
  s.addText([{ text: "工法自身的進化日誌", options: { fontSize: 15, bold: true, color: P.INK, fontFace: F.head } }], {
    x: 8.0, y: 2.5, w: 4.5, h: 0.5, align: "left", valign: "ctr", margin: 0, isTextBox: true,
  });
  s.addText([{ text: "003 工程進行間，總管發現「自報完成、復驗失敗」的縫隙。業主中途改寫規則文風（工法 v10）；數日後再為這套工法加上「規則十二：完成判定契約」（v11）——報告須附命令原文與關鍵輸出、由機械逐項核驗、每批獨立複跑，綠了才 commit。一次學到的教訓，成為此後所有工程的標準。", options: { fontSize: 13, color: P.SUB, fontFace: F.body, lineSpacingMultiple: 1.3 } }], {
    x: 7.25, y: 3.2, w: 5.2, h: 1.9, align: "left", valign: "t", margin: 0, isTextBox: true,
  });
  kit.chipRow(s, {
    x: 7.25, y: 5.35, gap: 0.18, items: [
      { text: "v10 · 文風修訂", color: P.AMBER, sz: 10, h: 0.3, mono: false },
      { text: "v11 · 完成判定契約", color: P.PURPLE, sz: 10, h: 0.3, mono: false },
      { text: "跑完即復盤", color: P.TEAL, sz: 10, h: 0.3, mono: false },
    ],
  });

  // -------------------------------------------------- C. 底部金句帶（y6.25 h0.55） --
  kit.panel(s, { x: 0.6, y: 6.25, w: 12.13, h: 0.55, fill: P.PANEL_2, line: P.LINE, dash: true, r: 0.16 });
  s.addText([{ text: "工法庫不是寫出來的，是用出來、簽收出來的。", options: { fontSize: 15, bold: true, italic: true, color: P.TEAL, fontFace: F.head } }], {
    x: 0.6, y: 6.25, w: 12.13, h: 0.55, align: "center", valign: "ctr", margin: 0, isTextBox: true,
  });

  s.addNotes("閉環點樣運作：打卡→健康報告→證據淘汰→修訂重簽。右卡係真實案例：003 工程嘅教訓（自報完成、複驗失敗）點樣沉澱落工法 v11 嘅規則十二——一次開工，此後所有工程受益。");
}

module.exports = { build };