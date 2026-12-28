// s09_start.js — S9「三步開工（快速上手）」
// 三張步驟卡：大數字＋卡題＋描述＋命令 chips；底部說明帶：交付判定與深入閱讀。

function build({ pres, kit }) {
  const { F, P } = kit;
  const s = kit.newSlide(pres, "content");

  // -------------------------------------------------- 標題區（master placeholder） --
  s.addText("GET STARTED · 三步開工", { placeholder: "kicker" });
  s.addText("由零到開工，只是三步", { placeholder: "title" });
  s.addText("一個下午，就為你的 AI 班組搬入一座新檔案館。", { placeholder: "lead" });

  // ------------------------------------------- A. 三張步驟卡（y2.1 h3.5 w3.9 pitch4.12） --
  const Y = 2.1;
  const steps = [
    { num: "1", color: P.CYAN, title: "伺服器上場",
      desc: "一行指令啟動服務：本地班組用 stdio，中央部署用 http。",
      chips: [{ text: "python -m mcp_skills stdio", color: P.CYAN, mono: true },
              { text: "python -m mcp_skills http", color: P.BLUE, mono: true }] },
    { num: "2", color: P.PURPLE, title: "接入 AI 工具",
      desc: "在常用的 AI 工具加入一個 MCP 設定，班組自然識得翻目錄。",
      chips: [{ text: "streamable-http · sse", color: P.PURPLE, mono: true },
              { text: "三種接法，同一座檔案館", color: P.PURPLE, mono: false }] },
    { num: "3", color: P.AMBER, title: "開工使用",
      desc: "開工前翻目錄、照工法施工；完工打卡記錄；想改圖紙，提案等業主簽收。",
      chips: [{ text: "record_skill_run", color: P.GREEN, mono: true },
              { text: "propose → apply", color: P.AMBER, mono: true }] },
  ];
  steps.forEach((st, i) => {
    const x = 0.6 + i * 4.12;
    kit.panel(s, { x, y: Y, w: 3.9, h: 3.5, r: 0.08 });

    // 大數字＋卡題（單行）
    s.addText([{ text: st.num, options: { fontSize: 40, bold: true, color: st.color, fontFace: F.head } }], {
      x: x + 0.3, y: Y + 0.2, w: 0.7, h: 0.7, align: "left", valign: "t", margin: 0, isTextBox: true,
    });
    s.addText([{ text: st.title, options: { fontSize: 15, bold: true, color: P.INK, fontFace: F.head } }], {
      x: x + 0.95, y: Y + 0.34, w: 2.7, h: 0.4, align: "left", valign: "t", margin: 0, isTextBox: true,
    });

    // 描述（sz12.5，三行為限）
    s.addText([{ text: st.desc, options: { fontSize: 12.5, color: P.SUB, fontFace: F.body, lineSpacingMultiple: 1.3 } }], {
      x: x + 0.3, y: Y + 1.05, w: 3.3, h: 0.85, align: "left", valign: "t", margin: 0, isTextBox: true,
    });

    // 命令 chips（x+0.3 起直排，間距 0.42）
    st.chips.forEach((c, j) => {
      kit.chip(s, { x: x + 0.3, y: Y + 2.15 + j * 0.42, text: c.text, color: c.color, sz: 10, h: 0.32, mono: c.mono });
    });
  });

  // ------------------------------------------- B. 底部說明帶（y5.85 h0.95） --
  kit.panel(s, { x: 0.6, y: 5.85, w: 12.13, h: 0.95, fill: P.PANEL_2, line: P.LINE, r: 0.1 });
  s.addText([
    { text: "交付判定只有一個：", options: { fontSize: 12, bold: true, color: P.GREEN, fontFace: F.body } },
    { text: "make test——容器門全綠，先至算完成；本機跑綠不算數。", options: { fontSize: 12, color: P.SUB, fontFace: F.body } },
  ], { x: 0.95, y: 6.01, w: 11.5, h: 0.32, align: "left", valign: "t", margin: 0, isTextBox: true });
  s.addText([
    { text: "深入閱讀：", options: { fontSize: 12, bold: true, color: P.BLUE, fontFace: F.body } },
    { text: "README.md（產品契約） · docs/design.md（設計） · specs/003-boxer-hardening/（實戰全記錄）", options: { fontSize: 12, color: P.SUB, fontFace: F.body } },
  ], { x: 0.95, y: 6.37, w: 11.5, h: 0.32, align: "left", valign: "t", margin: 0, isTextBox: true });

  s.addNotes("三步：啟動 server（stdio 本地／http 中央）、接 MCP client、然後照閉環使用——開工前翻目錄、完工打卡、改動提案等簽收。交付判定只有一個：容器門 make test 全綠。");
}

module.exports = { build };