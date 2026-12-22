// Prints docs/paper/build/paper-print.html to a tagged A4 PDF with headless Chrome (puppeteer-core).
// usage: node tools/paper/print_pdf.mjs <input.html> <output.pdf>
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";

function dirWith(pkg) {
  const env = process.env.PUPPETEER_CORE_ROOT;
  const candidates = [
    env,
    path.resolve("node_modules"),
    path.resolve("deploy/worker/node_modules"),
  ].filter(Boolean);
  for (const c of candidates) {
    if (fs.existsSync(path.join(c, pkg))) return c + "/";
  }
  return path.resolve("node_modules") + "/";
}

const puppeteer = createRequire(dirWith("puppeteer-core"))("puppeteer-core");
const [input, output] = process.argv.slice(2);
const browser = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: true, args: ["--no-sandbox", "--disable-gpu"] });
const page = await browser.newPage();
await page.goto("file://" + input, { waitUntil: "networkidle0" });
await page.evaluate(() => document.fonts.ready);
const footer = '<div style="width:100%;font:9pt Liberation Serif,Times New Roman,serif;color:#444;display:flex;justify-content:space-between;padding:0 20mm">' +
  '<span>&copy; 2026 Martial Games &middot; code MITNC-1.0-licensed &middot; How the math works in Pulpsaint</span><span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>';
await page.pdf({ path: output, format: "A4", printBackground: true, tagged: true, outline: true, preferCSSPageSize: true,
  displayHeaderFooter: true, headerTemplate: "<div></div>", footerTemplate: footer });
await browser.close();
