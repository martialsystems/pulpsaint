// Layout check for the paper, run in headless Chrome with print media at the printed text width (A4 less margins).
// Fails (exit 1) if any display equation, table, algorithm, code block, figure or other element is wider than the page body.
// usage: node tools/paper/check_layout.mjs <abs path of paper-print.html> [text width in mm, default 170]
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
const [input, mm = "170"] = process.argv.slice(2);
const browser = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.emulateMediaType("print");
await page.setViewport({ width: Math.round(Number(mm) / 25.4 * 96), height: 1200 });
await page.goto("file://" + input, { waitUntil: "networkidle0" });
await page.evaluate(() => document.fonts.ready);
const res = await page.evaluate(() => {
  const body = document.body.getBoundingClientRect();
  const bad = [];
  const eqs = [...document.querySelectorAll(".eq")];
  eqs.forEach((eq, i) => {
    const b = eq.querySelector(".body");
    const k = eq.querySelector(".katex-display, .katex");
    const need = k ? k.scrollWidth : 0;
    if (b.scrollWidth > b.clientWidth + 0.5 || (k && k.getBoundingClientRect().right > b.getBoundingClientRect().right + 0.5))
      bad.push({ kind: "equation", n: eq.querySelector(".no")?.textContent?.trim(), scroll: b.scrollWidth, client: b.clientWidth });
  });
  for (const el of document.body.querySelectorAll("*")) {
    if (el.closest(".katex-mathml") || el.closest(".eq .body") || el.closest(".webnote")) continue;
    const r = el.getBoundingClientRect();
    if (r.width && r.right > body.right + 1) bad.push({ kind: "wide element", tag: el.tagName, cls: el.className?.toString().slice(0, 30), right: Math.round(r.right), body: Math.round(body.right), text: (el.textContent || "").slice(0, 40) });
  }
  return { equations: eqs.length, bad };
});
console.log(`equations checked: ${res.equations}; problems: ${res.bad.length}`);
for (const b of res.bad.slice(0, 40)) console.log(JSON.stringify(b));
await browser.close();
process.exit(res.bad.length ? 1 : 0);
