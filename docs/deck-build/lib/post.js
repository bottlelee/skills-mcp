// post.js — write-phase helpers shared by build.js and tools/: apply the deck theme
// (skill's apply_theme.js) and rasterize a pptx to JPGs for visual QA.

const fs = require("fs");
const os = require("os");
const path = require("path");
const { execFileSync } = require("child_process");

const SKILL_SCRIPTS = "/home/haibinl/.agents/skills/pptx/scripts";
const APPLY_THEME = path.join(SKILL_SCRIPTS, "apply_theme.js");

/** applyTheme(pptxPath, THEME) — rewrites the deck in place with our theme colors. */
function applyTheme(pptxPath, THEME) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "decktheme_"));
  const json = path.join(dir, "theme.json");
  fs.writeFileSync(json, JSON.stringify({ name: THEME.name, colors: THEME.colors }));
  execFileSync(process.execPath, [APPLY_THEME, pptxPath, json], {
    env: { ...process.env, NODE_PATH: path.join(__dirname, "..", "node_modules") },
    stdio: "inherit",
  });
}

/** toJpegs(pptxPath, outDir, r=100) → [jpgPaths]. Unique LO profile per call = parallel-safe. */
function toJpegs(pptxPath, outDir, r = 100) {
  fs.mkdirSync(outDir, { recursive: true });
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "loprofile_"));
  execFileSync("soffice", [
    `-env:UserInstallation=file://${profile}`, "--headless", "--convert-to", "pdf",
    "--outdir", outDir, pptxPath,
  ], { env: { ...process.env, SAL_USE_VCLPLUGIN: "svp" }, stdio: "pipe", timeout: 180000 });
  // soffice writes the PDF into --outdir (== outDir), not beside the source pptx.
  const base = path.join(outDir, path.basename(pptxPath, ".pptx"));
  const pdf = fs.existsSync(base + ".pdf") ? base + ".pdf" : pptxPath.replace(/\.pptx$/, ".pdf");
  if (!fs.existsSync(pdf)) throw new Error("soffice produced no PDF for " + pptxPath);
  execFileSync("pdftoppm", ["-jpeg", "-r", String(r), pdf, base], { stdio: "pipe" });
  fs.rmSync(pdf, { force: true });
  return fs.readdirSync(outDir).filter((f) => f.startsWith(path.basename(base)) && f.endsWith(".jpg"))
    .sort().map((f) => path.join(outDir, f));
}

module.exports = { applyTheme, toJpegs };