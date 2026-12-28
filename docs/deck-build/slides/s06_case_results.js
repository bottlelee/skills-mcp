// s06_case_results.js — 第 6 頁：實戰案例戰報（大數字＋原生圖表）
// Left: 2×2 big-number grid + summary panel. Right: chart panel with a native
// column chart of re-verification item counts across project milestones.

function build({ pres, kit }) {
  const { P, F } = kit;
  const s = kit.newSlide(pres, "content");

  // ---------------------------------------------------- title block (placeholders) --
  s.addText("CASE FILE 003 · 戰報", { placeholder: "kicker" });
  s.addText("數字不講大話", { placeholder: "title" });
  s.addText("每一張工單都要在「樣板房」容器裡重新跑過復驗，先至算數。", { placeholder: "lead" });

  // ------------------------------------------ A. left column — 2×2 big-number grid --
  const CW = 2.85;
  const cells = [
    { x: 0.6, y: 2.3, num: "62", unit: "/ 62", label: "工單全數完成（T001–T062）", color: P.AMBER },
    { x: 3.65, y: 2.3, num: "137", unit: "", label: "次代碼提交（git）", color: P.CYAN },
    { x: 0.6, y: 4.05, num: "640", unit: "項全綠", label: "終驗復驗項目 · 零失敗", color: P.GREEN },
    { x: 3.65, y: 4.05, num: "9 / 9", unit: "", label: "漏洞全數封閉（F1–F9）", color: P.TEAL, numSz: 38 },
  ];
  for (const c of cells) {
    kit.statBig(s, {
      x: c.x, y: c.y, w: CW,
      num: c.num, unit: c.unit, label: c.label,
      color: c.color, numSz: c.numSz || 44, labelSz: 11,
    });
  }

  // --------------------------------------------- B. bottom-left summary panel --------
  kit.panel(s, { x: 0.6, y: 5.8, w: 5.9, h: 1.0, fill: P.PANEL_2, line: P.LINE, r: 0.1 });
  s.addText([
    { text: "終局驗收 boxer-accept：", options: { fontSize: 12, bold: true, color: P.INK, fontFace: F.body } },
    { text: "零阻斷問題。", options: { fontSize: 12, color: P.SUB, fontFace: F.body } },
  ], { x: 0.88, y: 5.94, w: 5.4, h: 0.32, align: "left", valign: "t", margin: 0, isTextBox: true });
  s.addText([
    { text: "F1–F9 逐項以實跑證據閉環，新容器再抽查全綠。", options: { fontSize: 12, color: P.SUB, fontFace: F.body } },
  ], { x: 0.88, y: 6.3, w: 5.4, h: 0.32, align: "left", valign: "t", margin: 0, isTextBox: true });

  // --------------------------------------------- C. right column — chart panel -------
  kit.panel(s, { x: 6.75, y: 2.3, w: 5.98, h: 4.35, fill: P.PANEL, r: 0.06 });
  s.addText([
    { text: "容器內復驗項目規模 · 關鍵節點（數據：hyperdrive-state.md）", options: { fontSize: 10, color: P.MUTED, fontFace: F.body } },
  ], { x: 7.0, y: 2.44, w: 5.5, h: 0.3, align: "left", valign: "t", margin: 0, isTextBox: true });

  s.addChart(pres.ChartType.bar, [
    { name: "復驗項目", labels: ["開工", "施工中", "階段檢查點", "終局驗收"], values: [249, 385, 577, 640] },
  ], {
    x: 6.95, y: 2.82, w: 5.6, h: 3.65,
    barDir: "col",
    chartColors: [P.CYAN], // hex string — P values are already bare hex
    showValue: true, dataLabelPosition: "outEnd",
    dataLabelColor: P.INK, dataLabelFontFace: "+mn-lt", dataLabelFontSize: 10,
    valAxisHidden: true,
    valGridLine: { style: "none" }, catGridLine: { style: "none" },
    showLegend: false, showTitle: false,
    catAxisLabelColor: P.SUB, catAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 10,
    chartArea: { fill: { color: P.PANEL } }, // same color as panel → seamless
    plotArea: { fill: { color: P.PANEL } },
  });

  // ------------------------------------------------------------------------ notes ----
  s.addNotes("戰報四個數字：62/62 工單、137 次提交、終驗 640 項全綠零失敗、九漏洞全數封閉。右圖係容器內復驗項目規模由開工到終驗點樣養大——takeaway：越落手，網越密。");
}

module.exports = { build };