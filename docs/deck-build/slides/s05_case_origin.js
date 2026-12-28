// s05_case_origin.js — 第 5 頁：實戰案例緣起（003-boxer-hardening · 九漏洞由來）。
// A: 業主指令橫幅 → B: 三張核心漏洞故事卡 → C: 其餘漏洞 chip 列。

function build({ pres, kit }) {
  const { P, F } = kit;
  const s = kit.newSlide(pres, "content");

  // ---- placeholder frame (kicker / title / lead) --------------------------------
  s.addText("CASE FILE 003 · 緣起", { placeholder: "kicker" });
  s.addText("一場對檔案館自身的紅隊突擊", { placeholder: "title" });
  s.addText(
    "2026 年 12 月，魔鬼檢查員向 mcp-skills 伺服器發動紅隊審查，找出九處漏洞；業主的指令只有一句。",
    { placeholder: "lead" }
  );

  // ---- A. 業主指令橫幅 ------------------------------------------------------------
  kit.panel(s, { x: 0.6, y: 2.05, w: 12.13, h: 0.78, fill: kit.tint(P.AMBER, 0.07), line: P.AMBER, r: 0.14 });
  kit.seal(s, { cx: 1.15, cy: 2.44, d: 0.5, ch: "令", color: P.AMBER });
  s.addText(
    [
      { text: "業主指令：", options: { fontSize: 14, color: P.INK, fontFace: F.body } },
      { text: "「HYPERDRIVE ON — fix all your findings」", options: { fontSize: 14, color: P.MONO_BLUE, fontFace: F.mono } },
      { text: "——九項漏洞 F1–F9，全數納入範圍。", options: { fontSize: 14, color: P.INK, fontFace: F.body } },
    ],
    { x: 1.6, y: 2.05, w: 10.9, h: 0.78, align: "left", valign: "ctr", margin: 0, isTextBox: true }
  );

  // ---- B. 三張漏洞故事卡 -----------------------------------------------------------
  const cards = [
    {
      seal: "拆", color: P.ROSE, title: "「拆牆」風波（F1 · F2）",
      body: "白日核查確認無人依賴這幅牆，批准拆卸；夜裡有人遷入倚靠，翌晨照拆無阻——新住戶頓失依托。修法：落手前於鎖內重新點名，誰倚住這幅牆，即拒拆。",
    },
    {
      seal: "檔", color: P.AMBER, title: "檔案房的碎紙機（F4）",
      body: "規約寫明審計記錄永久保存，默認設定卻在三十天後把證據悄悄碎掉——合規抽查無從對質。修法：預設永不碎紙；要碎，必須由業主明確選擇。",
    },
    {
      seal: "連", color: P.PURPLE, title: "一單失敗，全排連坐（F5）",
      body: "一張工單失敗，竟連累同組其他待簽提案一起作廢，等簽的人白等。修法：失敗只影響該單一紙，其餘原封不動。",
    },
  ];

  cards.forEach((c, i) => {
    const x = 0.6 + i * 4.12;
    const y = 3.05;
    kit.panel(s, { x, y, w: 3.9, h: 2.85, r: 0.07 });
    kit.seal(s, { cx: x + 0.55, cy: y + 0.55, d: 0.6, ch: c.seal, color: c.color });
    // 卡題：單行；box 垂直中心 (y+0.55) 對齊 seal 中心
    s.addText([{ text: c.title, options: { fontSize: 14, bold: true, color: P.INK, fontFace: F.head } }],
      { x: x + 1.0, y: y + 0.3, w: 2.75, h: 0.5, align: "left", valign: "ctr", margin: 0, isTextBox: true });
    // 故事 body：敘事短文，sz 不得低於 12
    s.addText([{ text: c.body, options: { fontSize: 12.5, color: P.SUB, fontFace: F.body } }],
      { x: x + 0.28, y: y + 0.98, w: 3.36, h: 1.5, align: "left", valign: "t", margin: 0, isTextBox: true, lineSpacingMultiple: 1.3 });
    // 卡底 chip
    kit.chip(s, { x: x + 0.28, y: y + 2.47, text: "已修復 · 納入回歸測試", sz: 10, h: 0.3, mono: false, color: P.GREEN, textColor: P.GREEN });
  });

  // ---- C. 其餘漏洞 chip 列 ----------------------------------------------------------
  s.addText([{ text: "同批修好的其他漏洞", options: { fontSize: 11, bold: true, color: P.CYAN, fontFace: F.body } }],
    { x: 0.6, y: 6.24, w: 2.3, h: 0.3, align: "left", valign: "ctr", margin: 0, isTextBox: true });

  kit.chipRow(s, {
    x: 3.0, y: 6.15, gap: 0.18,
    items: [
      { text: "提案堆積有頂 F3", color: P.GREEN, textColor: P.GREEN, sz: 10, h: 0.34, mono: false },
      { text: "還原先驗身分 F6", color: P.GREEN, textColor: P.GREEN, sz: 10, h: 0.34, mono: false },
      { text: "鎖匙偵測補網 F7", color: P.GREEN, textColor: P.GREEN, sz: 10, h: 0.34, mono: false },
      { text: "門預設只開內環 F8", color: P.GREEN, textColor: P.GREEN, sz: 10, h: 0.34, mono: false },
      { text: "錯誤訊息講人話 F9", color: P.GREEN, textColor: P.GREEN, sz: 10, h: 0.34, mono: false },
    ],
  });

  // ---- speaker notes -----------------------------------------------------------------
  s.addNotes("案例開場：紅隊審查找出九處漏洞，業主一句「全部修好」。三張卡講最核心嘅三個——拆牆風波、檔案房碎紙機、一單失敗全排連坐。用裝修比喻講，唔好讀術語。");
}

module.exports = { build };