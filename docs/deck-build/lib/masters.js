// masters.js — slide layouts (pptxgenjs calls them "masters"; they are layouts).
// 'content' carries the shared title block placeholders + footer + page number, so every
// content slide keeps an identical frame. 'dark' is a bare background for cover/closing heroes.

const { F, P } = require("./kit");

function registerMasters(pres) {
  // Bare dark canvas — cover (S1), closing (S10). Decoration composed per-slide with kit helpers.
  pres.defineSlideMaster({ title: "dark", background: { color: P.BG } });

  pres.defineSlideMaster({
    title: "content",
    background: { color: P.BG },
    slideNumber: { x: 11.9, y: 7.08, w: 0.83, h: 0.28, fontSize: 10, fontFace: F.body, color: P.MUTED, align: "right" },
    objects: [
      // footer lives on the layout, never on slides (skill rule)
      { text: { text: "mcp-skills · 項目介紹", options: { x: P.M, y: 7.08, w: 6, h: 0.28, fontSize: 10, fontFace: F.body, color: P.MUTED, margin: 0 } } },
      // named placeholders — fill with slide.addText(txt, { placeholder: "<name>" })
      { placeholder: { options: { name: "kicker", type: "body", x: P.M, y: 0.42, w: P.CW, h: 0.3, fontSize: 11.5, bold: true, color: P.CYAN, fontFace: F.body, align: "left", valign: "t", margin: 0 } } },
      { placeholder: { options: { name: "title", type: "title", x: P.M, y: 0.72, w: P.CW, h: 0.8, fontSize: 36, bold: true, color: P.INK, fontFace: F.head, align: "left", valign: "ctr", margin: 0 } } },
      { placeholder: { options: { name: "lead", type: "body", x: P.M, y: 1.54, w: P.CW, h: 0.42, fontSize: 13.5, color: P.SUB, fontFace: F.body, align: "left", valign: "t", margin: 0 } } },
    ],
  });
}

module.exports = { registerMasters };