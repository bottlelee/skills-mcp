// build.js — assembles the whole deck. One module per slide (slides/sNN_*.js), each exporting:
//   { section?: string, build({ pres, kit }) }
// The module creates its own slide via kit.newSlide(pres, "content"|"dark") and fills it.
// Run:  node build.js            → docs/mcp-skills-intro.pptx (themed) + QA renders under render/

const fs = require("fs");
const path = require("path");
const PptxGenJS = require("pptxgenjs");

const { THEME } = require("./lib/theme");
const kit = require("./lib/kit");
const { registerMasters } = require("./lib/masters");
const { applyTheme, toJpegs } = require("./lib/post");

// slide order; `section` starts a new navigation section at that slide (modules may also
// export `section` — this list is authoritative and kept in sync with the specs).
const SLIDES = [
  { mod: "./slides/s01_cover.js" },
  { mod: "./slides/s02_overview.js", section: "認識 mcp-skills" },
  { mod: "./slides/s03_cast.js" },
  { mod: "./slides/s04_pipeline.js" },
  { mod: "./slides/s05_case_origin.js", section: "實戰案例 · 003-boxer-hardening" },
  { mod: "./slides/s06_case_results.js" },
  { mod: "./slides/s07_governance.js", section: "制度與演化" },
  { mod: "./slides/s08_evolve.js" },
  { mod: "./slides/s09_start.js", section: "開始使用" },
  { mod: "./slides/s10_closing.js" },
];

async function main() {
  const pres = new PptxGenJS();
  pres.layout = "LAYOUT_WIDE"; // 13.33 × 7.5 — set BEFORE any slide
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.author = "mcp-skills";
  pres.company = "mcp-skills"; // no "&" anywhere (written unescaped)
  pres.title = "mcp-skills 項目介紹";
  pres.subject = "AI 裝修班組的工法檔案館";
  registerMasters(pres);

  const ctx = { pres, kit };
  let lastSection = null;
  for (const s of SLIDES) {
    const mod = require(path.resolve(__dirname, s.mod));
    const sec = s.section || mod.section || null;
    if (sec && sec !== lastSection) { pres.addSection({ title: sec }); lastSection = sec; }
    mod.build(ctx);
  }

  const out = path.join(__dirname, "..", "mcp-skills-intro.pptx");
  await pres.writeFile({ fileName: out });
  applyTheme(out, THEME); // pptxgenjs can't write theme colors — this pass does (skill rule)

  if (!process.argv.includes("--no-render")) {
    const jpgs = toJpegs(out, path.join(__dirname, "render"), 90);
    console.log("built:", out);
    console.log(jpgs.join("\n"));
  } else {
    console.log("built:", out);
  }
}

main().catch((e) => { console.error(e); process.exit(1); });