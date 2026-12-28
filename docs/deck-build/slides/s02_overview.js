// s02_overview.js — 第 2 頁：項目總覽（五階段閉環）
// Five stage cards (發現→載入→執行→復盤→演進) with MCP-interface chips, a dashed
// return-loop band, and three feature panels. All copy is verbatim from the spec.

const STAGES = [
  { ch: "找", title: "階段 1 · 發現", desc: "任務開始先翻輕量目錄索引", chip: "skills://index", mono: true },
  { ch: "取", title: "階段 2 · 載入", desc: "對照描述與標籤，\n抽出對應工法全文", chip: "skill 全文＋變更史", mono: false },
  { ch: "做", title: "階段 3 · 執行", desc: "班組嚴格按工法步驟動工，\n偏離全部記低", chip: "Agent · 按步驟施工", mono: false },
  { ch: "記", title: "階段 4 · 復盤", desc: "完工必打卡：\n成敗與偏離筆記，實時統計", chip: "record_skill_run", mono: true },
  { ch: "變", title: "階段 5 · 演進", desc: "重複問題修舊圖，\n新流程立新工法", chip: "propose → apply", mono: true },
];

const FEATURES = [
  { title: "純文字 Markdown 儲存", sub: "可比對、可審計、人類讀得明" },
  { title: "本地 · 中央雙後端", sub: "stdio 本地、HTTP 中央部署" },
  { title: "容器化交付驗收", sub: "make test 全綠先至算完成" },
];

const CARD_Y = 2.05;
const CARD_W = 2.2;
const CARD_H = 2.7;
const CHIP_SZ = 10;

function build({ pres, kit }) {
  const s = kit.newSlide(pres, "content");
  const P = kit.P;
  const F = kit.F;

  // accent colors per stage: seal 找BLUE 取CYAN 做GREEN 記AMBER 變PURPLE; chip CYAN→PURPLE
  const SEAL_COLORS = [P.BLUE, P.CYAN, P.GREEN, P.AMBER, P.PURPLE];
  const CHIP_COLORS = [P.CYAN, P.BLUE, P.GREEN, P.AMBER, P.PURPLE];
  const DOT_COLORS = [P.CYAN, P.BLUE, P.GREEN];

  // ---- placeholders (frame comes from the 'content' master) ----
  s.addText("OVERVIEW · 項目定位", { placeholder: "kicker" });
  s.addText("一座會自己成長的圖紙檔案館", { placeholder: "title" });
  s.addText("把班組每一次開工的經驗，沉澱成下一次照得住的標準工法——五個階段，自成閉環。", { placeholder: "lead" });

  // ---- A. five stage cards + inter-card arrows ----
  STAGES.forEach((st, i) => {
    const x = 0.6 + i * 2.48;
    kit.panel(s, { x, y: CARD_Y, w: CARD_W, h: CARD_H });

    // seal at top center of the card
    kit.seal(s, { cx: x + 1.1, cy: CARD_Y + 0.58, d: 0.6, ch: st.ch, color: SEAL_COLORS[i] });

    // stage title
    s.addText([{ text: st.title, options: { fontSize: 13, bold: true, color: P.INK, fontFace: F.head } }], {
      x, y: CARD_Y + 1.02, w: CARD_W, h: 0.3, align: "center", valign: "ctr", margin: 0, isTextBox: true,
    });

    // description — explicit line breaks at semantic points (no mid-word CJK wraps)
    const descRuns = st.desc.split("\n").map((t, k, arr) => ({
      text: t, options: { fontSize: 11.5, color: P.SUB, fontFace: F.body, breakLine: k < arr.length - 1 },
    }));
    s.addText(descRuns, {
      x: x + 0.07, y: CARD_Y + 1.38, w: 2.06, h: 0.62, align: "center", valign: "t",
      margin: 0, isTextBox: true, lineSpacingMultiple: 1.2,
    });

    // interface chip at card bottom, horizontally centered (width precomputed like kit.chip)
    const cw = Math.max(kit.textW(st.chip, CHIP_SZ, { mono: st.mono }) + 0.34, 0.5);
    kit.chip(s, {
      x: x + (CARD_W - cw) / 2, y: CARD_Y + 2.24, text: st.chip,
      color: CHIP_COLORS[i], sz: CHIP_SZ, h: 0.3, mono: st.mono, bold: false,
    });

    // arrow to the next card (between cards only)
    if (i < STAGES.length - 1) {
      kit.arrow(s, { x: x + 2.22, y: 3.25, w: 0.24, h: 0.2 });
    }
  });

  // ---- B. return-loop band ----
  kit.panel(s, { x: 0.6, y: 5.0, w: 12.13, h: 0.62, fill: P.PANEL_2, line: P.TEAL, dash: true, r: 0.14 });
  s.addShape("leftArrow", { x: 0.88, y: 5.19, w: 0.3, h: 0.24, fill: { color: P.CYAN }, line: { type: "none" } });
  s.addText([{ text: "成功寫入後，目錄自動重建、通知班組「圖紙變了」——閉環回到第一步，檔案館由使用過程自己養大。",
    options: { fontSize: 14, color: P.INK, fontFace: F.body } }], {
    x: 1.35, y: 5.0, w: 11.2, h: 0.62, align: "left", valign: "ctr", margin: 0, isTextBox: true,
  });

  // ---- C. three feature panels ----
  FEATURES.forEach((f, i) => {
    const x = 0.6 + i * 4.12;
    const y = 5.9;
    kit.panel(s, { x, y, w: 3.9, h: 0.95 });

    // color dot, vertically centered on the panel's left edge area
    kit.rect(s, { x: x + 0.28, y: y + (0.95 - 0.14) / 2, w: 0.14, h: 0.14, fill: DOT_COLORS[i] });

    // title (single line)
    s.addText([{ text: f.title, options: { fontSize: 13.5, bold: true, color: P.INK, fontFace: F.head } }], {
      x: x + 0.58, y: y + 0.13, w: 3.1, h: 0.3, align: "left", valign: "ctr", margin: 0, isTextBox: true,
    });

    // sub line
    s.addText([{ text: f.sub, options: { fontSize: 10, color: P.MUTED, fontFace: F.body } }], {
      x: x + 0.58, y: y + 0.5, w: 3.2, h: 0.3, align: "left", valign: "t", margin: 0, isTextBox: true,
    });
  });

  // ---- speaker notes ----
  s.addNotes("主流程圖：發現→載入→執行→復盤→演進，各自對應 MCP 介面。強調虛線迴流：apply 成功後目錄自動重建，形成閉環——檔案館是由使用過程養大的。");
}

module.exports = { build };