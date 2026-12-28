// smoke.js — validates the scaffold itself before any slide work starts:
// masters + fill-by-name placeholders, sections, kit primitives (seal/chip/panel),
// a native chart with skill-compliant styling, applyTheme, then renders to JPGs.

const fs = require("fs");
const path = require("path");
const PptxGenJS = require("pptxgenjs");

const { THEME } = require("../lib/theme");
const kit = require("../lib/kit");
const { registerMasters } = require("../lib/masters");
const { applyTheme, toJpegs } = require("../lib/post");

async function main() {
  const pres = new PptxGenJS();
  pres.layout = "LAYOUT_WIDE";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  registerMasters(pres);

  // --- slide A: content master + placeholders by name + kit primitives ---
  pres.addSection({ title: "Smoke" });
  const a = kit.newSlide(pres, "content");
  a.addText("SMOKE · TEST", { placeholder: "kicker" });
  a.addText("佔用名稱測試：標題不折行", { placeholder: "title" });
  a.addText("這是一行 lead 說明文字，測試佔用符樣式继承。", { placeholder: "lead" });

  kit.panel(a, { x: 0.6, y: 2.2, w: 5.9, h: 3.4 });
  kit.seal(a, { cx: 1.35, cy: 2.95, d: 0.74, ch: "築", color: kit.P.BLUE });
  a.addText([{ text: "圖紙建築師", options: { fontSize: 16, bold: true, color: kit.P.INK, fontFace: kit.F.head } }],
    { x: 1.95, y: 2.62, w: 4.3, h: 0.4, margin: 0, isTextBox: true });
  a.addText([{ text: "speckit-specify", options: { fontSize: 10, color: kit.P.MONO_BLUE, fontFace: kit.F.mono } }],
    { x: 1.95, y: 3.02, w: 4.3, h: 0.3, margin: 0, isTextBox: true });
  a.addText([{ text: "把业主的 mơ幻想化成可施工的規格——圖不清，不開工。", options: { fontSize: 14, color: kit.P.SUB, fontFace: kit.F.body } }],
    { x: 0.9, y: 3.6, w: 5.3, h: 1.6, margin: 0, isTextBox: true, valign: "t", lineSpacingMultiple: 1.25 });

  kit.chipRow(a, {
    x: 6.9, y: 2.2, items: [
      { text: "兩段式審批", color: kit.P.AMBER, mono: false },
      { text: "propose → apply", color: kit.P.CYAN },
      { text: "永久留痕", color: kit.P.TEAL, mono: false },
    ],
  });

  // chart (skill-compliant: hex colors, quiet frame, data labels, +mn-lt fonts)
  a.addChart(pres.ChartType.bar, [{ name: "復核項", labels: ["開工", "中途", "Checkpoint", "終驗"], values: [249, 385, 577, 640] }], {
    x: 6.9, y: 2.8, w: 5.8, h: 3.6,
    barDir: "col", chartColors: [kit.P.CYAN],
    showValue: true, dataLabelPosition: "outEnd", dataLabelColor: kit.P.INK, dataLabelFontFace: "+mn-lt", dataLabelFontSize: 10,
    catAxisLabelColor: kit.P.SUB, catAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 10,
    valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
    showLegend: false, showTitle: false, border: { pt: 0, color: kit.P.LINE }, fill: kit.P.PANEL,
    plotArea: { fill: { color: kit.P.PANEL } }, chartArea: { fill: { color: kit.P.PANEL } },
  });

  // --- slide B: dark hero with decorations ---
  const b = kit.newSlide(pres, "dark");
  kit.glow(b, { cx: 12.4, cy: 0.6, d: 5.2, color: kit.P.BLUE, t: 0.16 });
  kit.gridDots(b, { x0: 10.8, y0: 0.6 });
  kit.ring(b, { cx: 11.2, cy: 3.9, d: 3.1, color: kit.P.TEAL, lw: 1.6 });
  kit.seal(b, { cx: 11.2, cy: 3.9, d: 1.5, ch: "匠", color: kit.P.TEAL });
  b.addText([{ text: "mcp-skills", options: { fontSize: 60, bold: true, color: kit.P.INK, fontFace: kit.F.mono } }],
    { x: 0.9, y: 2.4, w: 8.5, h: 1.3, margin: 0, isTextBox: true });
  b.addText([{ text: "給 AI 裝修班組的「會自己成長的圖紙檔案館」", options: { fontSize: 20, bold: true, color: kit.P.TEAL, fontFace: kit.F.head } }],
    { x: 0.9, y: 3.8, w: 8.5, h: 0.6, margin: 0, isTextBox: true });

  const out = path.join(__dirname, "..", "render", "smoke.pptx");
  fs.mkdirSync(path.dirname(out), { recursive: true });
  if (fs.existsSync(out)) fs.rmSync(out);
  await pres.writeFile({ fileName: out });
  applyTheme(out, THEME);

  for (const f of fs.readdirSync(path.dirname(out))) {
    if (f.startsWith("smoke-") && f.endsWith(".jpg")) fs.rmSync(path.join(path.dirname(out), f));
  }
  console.log(toJpegs(out, path.dirname(out), 100).join("\n"));
}

main().catch((e) => { console.error(e); process.exit(1); });