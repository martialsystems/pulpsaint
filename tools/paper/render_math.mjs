// Reads a JSON list of {tex, display} on argv[2], writes the KaTeX HTML list on argv[3].
// argv[4] = "html" (PDF build: visible glyphs only) or "htmlAndMathml" (web build).
import fs from "node:fs";
import { pathToFileURL } from "node:url";
import path from "node:path";
const katexPath = process.env.KATEX_DIST
  ? path.join(process.env.KATEX_DIST, "katex.mjs")
  : path.resolve("node_modules/katex/dist/katex.mjs");
if (!fs.existsSync(katexPath)) {
  throw new Error("KaTeX not found. Install katex or set KATEX_DIST to its dist/ folder.");
}
const { default: katex } = await import(pathToFileURL(katexPath).href);

const items = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const output = process.argv[4] || "html";
const out = items.map(({ tex, display }) => katex.renderToString(tex, {
  displayMode: !!display, output, throwOnError: true, strict: "error", trust: false,
  macros: { "\\R": "\\mathbb{R}", "\\clip": "\\operatorname{clip}", "\\smoothstep": "\\operatorname{S}" },
}));
fs.writeFileSync(process.argv[3], JSON.stringify(out));
