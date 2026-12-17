// Two restrained Shiki themes for code on the site. Ink for code, steel italic for comments, dark brass for
// literals, conventional red/green only inside diffs. Used with defaultColor=false so CSS picks a theme
// through light-dark().
const theme = (name: string, c: Record<string, string>) => ({
  name,
  type: name.endsWith("dark") ? "dark" as const : "light" as const,
  colors: { "editor.foreground": c.fg, "editor.background": "#00000000" },
  settings: [
    { settings: { foreground: c.fg } },
    { scope: ["comment", "punctuation.definition.comment"], settings: { foreground: c.comment, fontStyle: "italic" } },
    { scope: ["string", "constant.numeric", "constant.language", "constant.character"], settings: { foreground: c.literal } },
    { scope: ["keyword", "storage", "keyword.operator.logical", "support.type.python"], settings: { foreground: c.fg, fontStyle: "bold" } },
    { scope: ["entity.name.function", "support.function"], settings: { foreground: c.fg } },
    { scope: ["markup.inserted", "punctuation.definition.inserted"], settings: { foreground: c.ins } },
    { scope: ["markup.deleted", "punctuation.definition.deleted"], settings: { foreground: c.del } },
    { scope: ["meta.diff.range", "meta.diff.header", "meta.diff.index", "punctuation.definition.range.diff"], settings: { foreground: c.comment } },
  ],
});

export const shikiThemes = {
  light: theme("sievary-light", { fg: "#000000", comment: "#5f686d", literal: "#6d4f0c", ins: "#1e6a2f", del: "#a5301e" }),
  dark: theme("sievary-dark", { fg: "#f1f1ef", comment: "#9aa3a8", literal: "#e3bd62", ins: "#7fcf8c", del: "#f08c78" }),
};
