// s07_governance.js — 第 7 頁：四條工地規矩（治理制度，2×2 規則卡）

function build({ pres, kit }) {
  const { P, F } = kit;
  const s = kit.newSlide(pres, "content");

  // ---- placeholder block ----------------------------------------------------
  s.addText("GOVERNANCE · 工地規則", { placeholder: "kicker" });
  s.addText("四條工地規矩，先至敢放手", { placeholder: "title" });
  s.addText("粗活可以自動化，規則不能妥協——四條規矩，由第一天管到最後一日。", { placeholder: "lead" });

  // ---- rule cards (copy is verbatim; do not "fix") ---------------------------
  const CARDS = [
    // card 1: explicit break after the first sentence so 「二十四」 can never be split across lines (QA fix)
    { ch: "簽", color: P.AMBER, title: "變更必須業主簽收",     body: "所有修改一律兩段式：先提案、出比對圖，業主點頭先動工。\n提案二十四小時過期；圖紙一經改動，舊提案作廢、重新簽核。" },
    { ch: "柱", color: P.TEAL,  title: "承重牆不能亂拆",       body: "被其他技能倚賴的圖紙，刪除前必先重新點名倚靠者；即使業主堅持拆除，亦會逐項生成「拆撐提案」供簽收。" },
    { ch: "倉", color: P.BLUE,  title: "工具房有上限",         body: "每區最多五十套工法。逼滿時只列證據——邊啲從沒用過、邊啲過期、邊啲經常失敗——去留由業主決定，清走皆可還原。" },
    { ch: "驗", color: P.GREEN, title: "交樓前，樣板房復驗",   body: "任何改動都要在與交付環境完全相同的容器「樣板房」內重新跑過全部復驗；全綠先至算完成，本機話事不算數。" },
  ];

  // ---- 2×2 card grid ---------------------------------------------------------
  const CW = 5.95, CH = 2.12;
  CARDS.forEach((c, i) => {
    const x = i % 2 === 0 ? 0.6 : 6.78;
    const y = i < 2 ? 2.1 : 4.42;

    kit.panel(s, { x, y, w: CW, h: CH, fill: P.PANEL, line: P.LINE, r: 0.07 });
    kit.seal(s, { cx: x + 0.55, cy: y + 0.55, d: 0.6, ch: c.ch, color: c.color });

    // card title — single line beside the seal (centred on the seal's midline)
    s.addText([{ text: c.title, options: { fontSize: 15, bold: true, color: P.INK, fontFace: F.head } }], {
      x: x + 1.0, y: y + 0.3, w: 4.6, h: 0.5, align: "left", valign: "ctr", margin: 0, isTextBox: true,
    });

    // body — narrative copy; "\n" forces an explicit line break at semantic points (s02 pattern)
    const bodyRuns = c.body.split("\n").map((t, k, arr) => ({
      text: t, options: { fontSize: 12.5, color: P.SUB, fontFace: F.body, lineSpacingMultiple: 1.3, breakLine: k < arr.length - 1 },
    }));
    s.addText(bodyRuns, {
      x: x + 0.3, y: y + 1.0, w: 5.35, h: 0.95, align: "left", valign: "t", margin: 0, isTextBox: true,
    });
  });

  s.addNotes("四條規矩：兩段式簽收——變更唔可以偷步；承重牆保護——刪除有依賴嘅技能會被攔；工具房上限——列證據而非判決；樣板房驗收——容器門全綠先至算完成。呢頁係信任嘅來源。");
}

module.exports = { build };