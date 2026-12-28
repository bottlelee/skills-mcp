// s03_cast.js — 第 3 頁：施工班組點名（六位擬人角色卡，3×2 網格 + 業主橫幅）

function build({ pres, kit }) {
  const { P, F } = kit;
  const s = kit.newSlide(pres, "content");

  // ---- placeholder block ----------------------------------------------------
  s.addText("CREW · 施工班組點名", { placeholder: "kicker" });
  s.addText("六位师傅，各執一職", { placeholder: "title" });
  s.addText("每個技能都是一位师傅——有角色、有手藝、有目的；業主則手握簽收筆。", { placeholder: "lead" });

  // ---- cast data (copy is verbatim; do not "fix") ---------------------------
  const CARDS = [
    { ch: "築", color: P.BLUE,   chipText: "speckit-specify",    mono: true,  name: "圖紙建築師", desc: "把口頭需求寫成白紙黑字、可驗收的規格書",           purpose: "圖不清，不開工" },
    { ch: "破", color: P.ROSE,   chipText: "boxer · 紅隊審查", mono: false, name: "魔鬼檢查員", desc: "用紅隊手法攻擊圖則、方案與成品，專找弱點",          purpose: "在業主發現之前捉緊漏洞" },
    { ch: "畫", color: P.PURPLE, chipText: "speckit-plan",       mono: true,  name: "工法工程師", desc: "把規格書化成施工方案、物料清單與時序",             purpose: "方案行得通，先至開工" },
    { ch: "單", color: P.AMBER,  chipText: "speckit-tasks",      mono: true,  name: "工序掌盤",   desc: "把工作拆成一張張工單，排好次序與依賴",             purpose: "無工單，不動工" },
    { ch: "作", color: P.GREEN,  chipText: "speckit-implement",  mono: true,  name: "裝修班組",   desc: "照圖施工；每張工單另有獨立複檢班容器復驗",         purpose: "復驗全綠，先至完成" },
    { ch: "統", color: P.TEAL,   chipText: "speckit-hyperdrive", mono: true,  name: "地盤總管",   desc: "逐棒派工、守關卡、記帳本，停點請示業主",           purpose: "統籌全局，關鍵停點必問業主" },
  ];

  // ---- 3×2 card grid ---------------------------------------------------------
  const CW = 3.9, CH = 2.0;
  CARDS.forEach((c, i) => {
    const x = 0.6 + (i % 3) * 4.12;
    const y = i < 3 ? 2.05 : 4.23;

    kit.panel(s, { x, y, w: CW, h: CH, fill: P.PANEL, line: P.LINE, r: 0.07 });
    kit.seal(s, { cx: x + 0.52, cy: y + 0.5, d: 0.56, ch: c.ch, color: c.color });

    // name — single line beside the seal
    s.addText([{ text: c.name, options: { fontSize: 15, bold: true, color: P.INK, fontFace: F.head } }], {
      x: x + 0.95, y: y + 0.18, w: 2.8, h: 0.34, align: "left", valign: "ctr", margin: 0, isTextBox: true,
    });

    // id chip under the name (clear of the seal disc)
    kit.chip(s, { x: x + 0.95, y: y + 0.62, text: c.chipText, sz: 10, h: 0.28, color: c.color, mono: c.mono });

    // description — at most two lines
    s.addText([{ text: c.desc, options: { fontSize: 12, color: P.SUB, fontFace: F.body, lineSpacingMultiple: 1.2 } }], {
      x: x + 0.25, y: y + 1.02, w: 3.4, h: 0.6, align: "left", valign: "t", margin: 0, isTextBox: true,
    });

    // purpose — single line, tinted label in the card colour
    s.addText([
      { text: "目的：", options: { fontSize: 12, bold: true, color: c.color, fontFace: F.body } },
      { text: c.purpose, options: { fontSize: 12, color: P.INK, fontFace: F.body } },
    ], { x: x + 0.25, y: y + 1.64, w: 3.45, h: 0.3, align: "left", valign: "t", margin: 0, isTextBox: true });
  });

  // ---- owner banner ----------------------------------------------------------
  // NOTE: kit.tint(c,t) = PANEL*t + c*(1-t), so a *subtle* warm wash over the panel is t=0.92
  // (t=0.08 would render solid amber and drown the AMBER label). See QA round 1.
  kit.panel(s, { x: 0.6, y: 6.41, w: 12.13, h: 0.5, fill: kit.tint(P.AMBER, 0.08), line: P.AMBER, r: 0.16 });
  s.addText([
    { text: "業主＝User：", options: { fontSize: 14, bold: true, color: P.AMBER, fontFace: F.body } },
    { text: "手握簽收筆——任何圖紙變更，非簽收不動工；", options: { fontSize: 14, color: P.INK, fontFace: F.body } },
    { text: "同類問題第三次出現，即刻停牌請示。", options: { fontSize: 14, color: P.INK, fontFace: F.body } },
  ], { x: 0.75, y: 6.41, w: 11.83, h: 0.5, align: "center", valign: "ctr", margin: 0, isTextBox: true });

  s.addNotes("工地人事：建築師管圖紙、檢查員挑毛病、工程師出方案、掌盤開工單、班組施工加複檢、總管統籌派工；而簽收筆永遠在業主手上。同一問題第三次出現即三振停牌——呢條紅線全簡報最硬。");
}

module.exports = { build };