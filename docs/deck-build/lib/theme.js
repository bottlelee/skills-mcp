// Deck theme — "Blueprint Night" (mcp-skills 項目介紹簡報).
// Dark premium tech palette: deep navy dominates, cyan family supports,
// amber + rose are the sharp accents. Fonts: Microsoft JhengHei (繁體中文,
// standard on Windows/HK Office; renders as Noto Sans CJK in this sandbox).

const THEME = {
  name: "Blueprint Night",
  headFontFace: "Microsoft JhengHei",
  bodyFontFace: "Microsoft JhengHei",
  colors: {
    dk1: "EEF4FF",   // ink (text on dark)      -> mapped to light so text reads on navy
    lt1: "0B1226",   // deck background
    dk2: "AAB9D6",   // secondary text
    lt2: "131F38",   // panel surface
    accent1: "38BDF8", // cyan
    accent2: "2DD4BF", // teal
    accent3: "FBBF24", // amber (safety / owner)
    accent4: "A78BFA", // purple
    accent5: "FB7185", // rose (red team)
    accent6: "34D399", // green
    hlink: "38BDF8",
    folHlink: "7DD3FC",
  },
};

module.exports = { THEME };