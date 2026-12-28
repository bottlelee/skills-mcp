// preview.js — build ONE slide module into a standalone pptx and render it to JPGs, so you can
// visually QA your own slide without touching the shared deck output. Parallel-safe.
//
//   node tools/preview.js slides/s03_cast.js            # renders → render/s03_cast-*.jpg
//
// Your module must export build({ pres, kit }) exactly like the real deck expects.

const fs = require("fs");
const path = require("path");
const PptxGenJS = require("pptxgenjs");

const { THEME } = require("../lib/theme");
const kit = require("../lib/kit");
const { registerMasters } = require("../lib/masters");
const { applyTheme, toJpegs } = require("../lib/post");

async function main() {
  const rel = process.argv[2];
  if (!rel) { console.error("usage: node tools/preview.js slides/sNN_name.js"); process.exit(1); }
  const modPath = path.resolve(process.cwd(), rel);
  if (!fs.existsSync(modPath)) { console.error("module not found:", modPath); process.exit(1); }

  const pres = new PptxGenJS();
  pres.layout = "LAYOUT_WIDE";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  registerMasters(pres);

  require(modPath).build({ pres, kit });

  const name = path.basename(modPath).replace(/\.js$/, "");
  const outDir = path.join(__dirname, "..", "render");
  fs.mkdirSync(outDir, { recursive: true });
  const pptx = path.join(outDir, `prev-${name}.pptx`);
  if (fs.existsSync(pptx)) fs.rmSync(pptx);
  await pres.writeFile({ fileName: pptx });
  applyTheme(pptx, THEME);

  // fresh renders only for this slide
  for (const f of fs.readdirSync(outDir)) {
    if (f.startsWith(`prev-${name}-`) && f.endsWith(".jpg")) fs.rmSync(path.join(outDir, f));
  }
  const jpgs = toJpegs(pptx, outDir, 100);
  console.log(jpgs.join("\n"));
}

main().catch((e) => { console.error(e && e.message ? e.message : e); process.exit(1); });