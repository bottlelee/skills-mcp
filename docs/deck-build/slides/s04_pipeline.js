// s04_pipeline.js — S4「全流程圖（蛇形八階段流水線）」
// 兩行 × 4 卡的蛇形流程：第一排由左至右（階段1→4），第二排由右至左（階段5→8）；
// 「關卡」以 ROSE chip 標記，第7關「終局驗收」面板描 ROSE 邊（關卡本體）。底部說明帶兩行。

function build({ pres, kit }) {
  const { F, P } = kit;
  const s = kit.newSlide(pres, "content");

  // -------------------------------------------------- 標題區（master placeholder） --
  s.addText("WORKFLOW · 全流程圖", { placeholder: "kicker" });
  s.addText("由口頭需求，到業主簽收", { placeholder: "title" });
  s.addText("八個階段層層設卡：每一關過到，先至放行下一關。", { placeholder: "lead" });

  // ------------------------------------------------------ 版面常數（13.33 × 7.5） --
  const COLX = [0.6, 3.71, 6.82, 9.93]; // 四欄 x；卡 w2.78 h1.62，gap≈0.33
  const ROWY = [2.1, 4.17];             // row1 y / row2 y（row2 上移，令底部說明帶離頁腳 ≥0.3"）
  const CW = 2.78, CH = 1.62;

  // ------------------------------------------------------ 蛇形行間連接（downArrow） --
  // row1 尾（階段4下方、兩行之間）→ row2 首（階段5同在欄3）；縮短避免碰到 row2 頂（尾端 4.10 < 4.17）
  s.addShape("downArrow", { x: 11.19, y: 3.8, w: 0.26, h: 0.3, fill: { color: P.ARROW }, line: { type: "none" } });

  // ------------------------------------------------------ 卡間橫向箭頭 --
  // row1：左→右（rightArrow，欄i與i+1之間，y=2.8）；row2：右→左（leftArrow，欄i+1與i之間，y=4.87）
  for (let i = 0; i < 3; i++) {
    kit.arrow(s, { x: COLX[i] + CW + 0.06, y: ROWY[0] + 0.7, w: 0.22, h: 0.2, dir: "r" }); // row1 正向
    s.addShape("leftArrow", { x: COLX[i + 1] - 0.28, y: ROWY[1] + 0.7, w: 0.22, h: 0.2, fill: { color: P.ARROW }, line: { type: "none" } }); // row2 反向
  }

  // ------------------------------------------------------ 八階段資料 --
  const STAGES = [
    { ch: "主", color: P.AMBER, title: "業主需求", desc: "業主一句話，班組就開工", chip: null },
    { ch: "築", color: P.BLUE, title: "規格圖則", desc: "把需求寫成可驗收的規格書", chip: "關卡 · 紅隊審圖則" },
    { ch: "裁", color: P.ORANGE, title: "裁決分診", desc: "逐項裁定：哪些即時修、哪些記錄在案", chip: null, descSz: 10 }, // 說明較長，spec 准 sz10
    { ch: "畫", color: P.PURPLE, title: "施工方案", desc: "方案、物料清單與時序一次出齊", chip: "關卡 · 紅隊審方案" },
    { ch: "單", color: P.AMBER, title: "工單排期", desc: "六十二張工單，次序與依賴排好", chip: "關卡 · 紅隊審工單" },
    { ch: "作", color: P.GREEN, title: "施工複檢", desc: "照圖施工，逐張容器復驗", chip: null },
    { ch: "收", color: P.ROSE, title: "終局驗收", desc: "交收前最後一輪攻擊測試", chip: null },
    { ch: "簽", color: P.AMBER, title: "業主簽收", desc: "批准合併，正式交樓", chip: null },
  ];

  // ------------------------------------------------------ 蛇形定位 --
  // row1（y2.1）：階段1-4 由左至右；row2（y4.17）：階段5-8 由右至左；卡內元素以 x/y 常量平移，隨 ROWY 自動跟隨
  const place = STAGES.map((_, i) => {
    if (i < 4) return { col: i, row: 0 };                       // 1→4：欄0..3，向左往右
    return { col: 7 - i, row: 1 };                              // 5在欄3、6在欄2、7在欄1、8在欄0
  });

  STAGES.forEach((st, i) => {
    const { col, row } = place[i];
    const x = COLX[col], y = ROWY[row];
    const isGate = st.title === "終局驗收"; // 第7關：關卡本體，面板描 ROSE

    kit.panel(s, { x, y, w: CW, h: CH, r: 0.09, line: isGate ? P.ROSE : P.LINE, lw: isGate ? 1.5 : 1 });
    kit.seal(s, { cx: x + 0.45, cy: y + 0.47, d: 0.5, ch: st.ch, color: st.color });

    // 標題 row（單行）：N · 名稱（N · 用卡片色，名稱 INK）
    s.addText([
      { text: `${i + 1} · `, options: { fontSize: 13, bold: true, color: st.color, fontFace: F.head } },
      { text: st.title, options: { fontSize: 13, bold: true, color: P.INK, fontFace: F.head } },
    ], { x: x + 0.82, y: y + 0.16, w: 1.9, h: 0.34, align: "left", valign: "ctr", margin: 0, isTextBox: true });

    // 說明 caption（最多兩行；stage3 說明較長，spec 准 sz10）
    s.addText([{ text: st.desc, options: { fontSize: st.descSz || 10.5, color: P.SUB, fontFace: F.body } }], {
      x: x + 0.22, y: y + 0.82, w: 2.4, h: 0.5, align: "left", valign: "t", margin: 0, isTextBox: true, lineSpacingMultiple: 1.15,
    });

    // 「關卡」chip（卡底部；kit.chip 自動寬度）
    if (st.chip) {
      const cw = kit.textW(st.chip, 10, { mono: false }) + 0.34;
      if (cw > CW - 0.4) console.warn(`s04: chip near/over card width (${st.title}): ~${cw.toFixed(2)}" / card ${CW}"`);
      kit.chip(s, { x: x + 0.2, y: y + 1.24, text: st.chip, sz: 10, h: 0.28, mono: false, color: P.ROSE, lineColor: P.ROSE });
    }
  });

  // ------------------------------------------------------ 底部說明帶（y6.05 h0.7；底 6.75，離頁腳 0.33"） --
  const BAND_Y = 6.05;
  kit.panel(s, { x: 0.6, y: BAND_Y, w: 12.13, h: 0.7, fill: P.PANEL_2, line: P.LINE, r: 0.12 });
  s.addText([
    { text: "地盤總管全程督工：", options: { fontSize: 12, bold: true, color: P.CYAN, fontFace: F.head } },
    { text: "每張工單機械核驗＋獨立複跑，綠了先 commit。", options: { fontSize: 12, color: P.SUB, fontFace: F.body } },
  ], { x: 0.95, y: BAND_Y + 0.09, w: 11.5, h: 0.32, align: "left", valign: "ctr", margin: 0, isTextBox: true });
  s.addText([
    { text: "任何寫入：", options: { fontSize: 12, bold: true, color: P.TEAL, fontFace: F.head } },
    { text: "一律兩段式提案、由業主簽收，班組不會直接改圖紙。", options: { fontSize: 12, color: P.SUB, fontFace: F.body } },
  ], { x: 0.95, y: BAND_Y + 0.37, w: 11.5, h: 0.32, align: "left", valign: "ctr", margin: 0, isTextBox: true });

  s.addNotes("蛇形流程：第一排由業主需求到施工方案，第二排由工單排期到業主簽收；紅卡是關卡——魔鬼檢查員把關。總管派工、機械核驗加獨立複跑，寫入一律兩段式簽收。");
}

module.exports = { build };