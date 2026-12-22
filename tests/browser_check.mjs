// Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
// Real-browser check of the web UI. usage: node browser_check.mjs BASE_URL OUT_DIR
// needs puppeteer-core (PUPPETEER_CORE=/path/to/puppeteer-core/lib/esm/puppeteer/puppeteer-core.js) and Chrome.
const [BASE, OUT] = process.argv.slice(2);
const core = process.env.PUPPETEER_CORE || "node_modules/puppeteer-core/lib/puppeteer/puppeteer-core.js";
const mod = await import(core);
const puppeteer = mod.default ?? mod;
import fs from "node:fs";
fs.mkdirSync(OUT, { recursive: true });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const results = []; let failed = 0;
function check(name, ok, extra = "") { results.push({ name, ok: !!ok, extra: String(extra) }); if (!ok) failed++; console.log((ok ? "PASS " : "FAIL ") + name + (extra ? "  " + extra : "")); }
const b = await puppeteer.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", headless: "new", args: ["--no-sandbox"] });

async function run(label, vp) {
  const p = await b.newPage(); await p.setViewport(vp);
  const reqs = []; p.on("request", r => reqs.push(r.url()));
  const errs = []; p.on("pageerror", e => errs.push(String(e)));
  await p.goto(BASE + "/", { waitUntil: "load" });
  await sleep(250);
  const s0 = await p.evaluate(() => ({ form: getComputedStyle(document.getElementById("f")).opacity, art: document.body.classList.contains("has-art") }));
  check(`${label} intro: logo first, form hidden`, +s0.form < 0.2 && !s0.art, JSON.stringify(s0));
  await p.screenshot({ path: `${OUT}/${label}-1-intro.png` });
  await sleep(2000);
  const s1 = await p.evaluate(() => ({ form: getComputedStyle(document.getElementById("f")).opacity, imgShown: getComputedStyle(document.getElementById("img")).display }));
  check(`${label} intro: form slides in, no picture until asked`, +s1.form === 1 && s1.imgShown === "none", JSON.stringify(s1));
  check(`${label} no generation before click`, !reqs.some(u => u.includes("/render.png")));
  await p.screenshot({ path: `${OUT}/${label}-2-form.png` });
  // earlier features still work: black page + logo, Stats for nerds, random seed, empty width = 800
  const look = await p.evaluate(() => { const c = getComputedStyle(document.body); return { bg: c.backgroundColor, img: c.backgroundImage, stats: document.querySelector("details.stats") ? document.querySelector("details.stats").open : null, rand: document.getElementById("random_seed").checked }; });
  check(`${label} black page with the logo, Stats for nerds collapsed, Random seed on`, look.bg === "rgb(0, 0, 0)" && /logo\.svg/.test(look.img) && look.stats === false && look.rand === true, JSON.stringify(look));
  await p.select("select[name=style]", "pixel"); await p.select("select[name=layout]", "sticker");
  await p.$eval("input[name=width]", e => { e.value = ""; });
  const seeds = [];
  for (let i = 0; i < 2; i++) {
    await p.click("button[type=submit]");
    await p.waitForFunction(n => document.getElementById("used-seed").textContent.length > 5 && !document.getElementById("status").textContent && document.body.classList.contains("has-art") && document.getElementById("img").complete && (window.__n = (window.__n || 0)) >= 0, {}, i);
    await sleep(600);
    seeds.push(await p.$eval("#seed", e => e.value));
  }
  const m0 = JSON.parse(await p.$eval("#meta", e => e.textContent));
  check(`${label} Random seed gives a new seed each Generate, empty width falls back to 800`, seeds[0] !== seeds[1] && m0.settings.width === 800, seeds.join("/") + " w" + m0.settings.width);
  await p.evaluate(() => { document.querySelector("details.stats").open = true; });
  check(`${label} Stats for nerds opens and shows the settings JSON`, (await p.$eval("#meta", e => e.textContent)).includes('"generator"'));
  await p.evaluate(() => { document.querySelector("details.stats").open = false; document.body.classList.remove("has-art"); });
  await p.$eval("input[name=width]", e => { e.value = "800"; });
  // pick the poster layout and fill the gig fields with long text
  await p.select("select[name=layout]", "poster");
  await p.select("select[name=palette]", "bubblegum");
  await p.select("select[name=template]", "icon");
  await p.select("select[name=style]", "cartoon");
  await p.evaluate(() => document.getElementById("random_seed").click());
  await p.$eval("#seed", e => { e.value = "5"; });
  const gigShown = await p.evaluate(() => !document.getElementById("gig").hidden);
  check(`${label} gig fieldset appears for posters`, gigShown);
  const longBand = "THE ELECTRIC MAYHEM ORCHESTRA AND THEIR TRAVELING SHOW";
  const maxlens = await p.evaluate(() => [...document.querySelectorAll("#f input[type=text],#f input:not([type])")].filter(i => i.maxLength > 0 && i.maxLength < 1e6).length);
  check(`${label} no character limits on text boxes`, maxlens === 0, maxlens);
  await p.type("input[name=band]", longBand);
  await p.click("button[type=submit]");
  await p.waitForFunction(() => document.body.classList.contains("has-art") && document.getElementById("img").complete && !document.getElementById("status").textContent, { timeout: 120000 });
  await sleep(500);
  const meta1 = JSON.parse(await p.$eval("#meta", e => e.textContent));
  check(`${label} Generate renders a gig poster with the band`, meta1.settings.layout === "poster" && meta1.settings.band === longBand && meta1.settings.seed === 5, `seed ${meta1.settings.seed}`);
  const dim = await p.$eval("#img", e => [e.naturalWidth, e.naturalHeight]);
  check(`${label} picture is a real image`, dim[0] >= 400 && dim[1] > dim[0], dim.join("x"));
  const hash = async () => p.$eval("#img", async e => { const c = document.createElement("canvas"); c.width = 64; c.height = 80; const x = c.getContext("2d"); x.drawImage(e, 0, 0, 64, 80); const d = x.getImageData(0, 0, 64, 80).data; let h = 0; for (let i = 0; i < d.length; i++) h = (h * 31 + d[i]) >>> 0; return h; });
  const h1 = await hash();
  await p.screenshot({ path: `${OUT}/${label}-3-poster.png` });
  // swatches reflect the palette
  const sw = await p.evaluate(() => [...document.querySelectorAll(".ts[data-part=band] .sw")].map(s => [s.dataset.role, s.style.background]));
  const bgs = sw.map(x => x[1]).filter(Boolean);
  const unique = new Set(bgs.map(x => x.replace(/\s/g,'')));
  check(`${label} swatches are visibly distinct, with black and white`, sw.some(x => x[0] === "ink2" && x[1]) && sw.some(x => x[0] === "white") && sw.some(x => x[0] === "black") && unique.size === bgs.length && sw.length >= 6 && sw.length <= 9, sw.map(x => x[0]).join(",")+" "+sw.length);
  const before = await p.evaluate(() => [...document.querySelectorAll(".ts[data-part=band] .sw")].find(s => s.dataset.role === "ink3").style.background);
  await p.select("select[name=palette]", "sludge");
  const after = await p.evaluate(() => [...document.querySelectorAll(".ts[data-part=band] .sw")].find(s => s.dataset.role === "ink3").style.background);
  check(`${label} palette change refreshes the swatches`, before !== after, `${before} -> ${after}`);
  await p.select("select[name=palette]", "bubblegum");
  // colour + size: same seed re-renders by itself
  const nreq = reqs.filter(u => u.includes("/render.png")).length;
  await p.evaluate(() => [...document.querySelectorAll(".ts[data-part=band] .sw")].find(s => s.dataset.role === "white").click());
  await p.waitForFunction(n => performance.getEntriesByType("resource").filter(r => r.name.includes("/render.png")).length > n, {}, nreq);
  await p.waitForFunction(() => !document.getElementById("status").textContent && document.getElementById("img").complete);
  await sleep(400);
  const h2 = await hash();
  const meta2 = JSON.parse(await p.$eval("#meta", e => e.textContent));
  check(`${label} band colour white: same seed, JSON records it`, meta2.settings.seed === 5 && meta2.settings.band_color === "white" && h2 !== h1, `seed ${meta2.settings.seed}`);
  await p.$eval("input[name=title_size]", e => { e.value = 150; e.dispatchEvent(new Event("input", { bubbles: true })); e.dispatchEvent(new Event("change", { bubbles: true })); });
  await p.waitForFunction(() => JSON.parse(document.getElementById("meta").textContent).settings.title_size === 1.5, { timeout: 120000 });
  check(`${label} size slider re-renders the same seed`, +(await p.$eval("#seed", e => e.value)) === 5);
  // swap
  const t0 = meta2.settings.title;
  await p.click("#swap");
  await p.waitForFunction(() => JSON.parse(document.getElementById("meta").textContent).settings.swap === false && JSON.parse(document.getElementById("meta").textContent).settings.band_size === 1.5, { timeout: 120000 });
  await sleep(300);
  const meta3 = JSON.parse(await p.$eval("#meta", e => e.textContent));
  check(`${label} swap exchanges title/band text, size and colour, same seed`,
    meta3.settings.title === longBand && meta3.settings.band === t0 && meta3.settings.title_color === "white" && meta3.settings.band_size === 1.5 && meta3.settings.seed === 5,
    `${meta3.settings.title} / ${meta3.settings.band}`);
  await p.screenshot({ path: `${OUT}/${label}-4-swapped.png` });
  // none box
  await p.evaluate(() => document.querySelector("input[name=no_date]").click());
  await p.evaluate(() => document.querySelector("input[name=no_price]").click());
  await p.click("#next");
  await p.waitForFunction(() => JSON.parse(document.getElementById("meta").textContent).settings.no_date === true, { timeout: 120000 });
  const meta4 = JSON.parse(await p.$eval("#meta", e => e.textContent));
  check(`${label} none boxes leave lines off and are recorded`, meta4.settings.no_date && meta4.settings.no_price && !meta4.settings.no_venue);
  await sleep(300);
  await p.screenshot({ path: `${OUT}/${label}-5-none.png` });
  // download + no source served
  const dl = await p.$eval("#dl", e => e.href);
  const r = await p.evaluate(async u => { const x = await fetch(u); return [x.status, x.headers.get("content-type"), x.headers.get("content-disposition")]; }, dl);
  check(`${label} download link serves a PNG attachment`, r[0] === 200 && r[1] === "image/png" && /attachment/.test(r[2] || ""), r.join(" | "));
  const py = await p.evaluate(async base => { const out = []; for (const u of ["/pulpsaint/compose.py", "/compose.py", "/server.py", "/pulpsaint/__init__.py", "/static/compose.py", "/%2e%2e/server.py", "/worker.py", "/main.py"]) { const x = await fetch(base + u); const t = await x.text(); out.push([u, x.status, /def |import /.test(t) && !/<html/i.test(t)]); } return out; }, BASE);
  check(`${label} no .py file is served`, py.every(x => x[1] !== 200 || !x[2]), JSON.stringify(py.map(x => x[1])));
  const overflow = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  check(`${label} no sideways scrolling`, overflow <= 1, overflow);
  check(`${label} no page errors`, errs.length === 0, errs.join(";"));
  await p.close();
}
await run("desktop", { width: 1366, height: 900 });
await sleep(+(process.env.RUN_GAP_MS || 0));
await run("phone", { width: 390, height: 844, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
await b.close();
fs.writeFileSync(`${OUT}/results.json`, JSON.stringify(results, null, 1));
console.log(failed ? `${failed} FAILED` : "ALL PASSED");
process.exit(failed ? 1 : 0);
