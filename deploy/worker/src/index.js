// Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
// Hosted Pulpsaint: this Worker serves the page and hands /render.png and /settings.json to a
// Cloudflare Container that runs the real pulpsaint package. The Container sleeps when idle.
import { Container, getContainer } from "@cloudflare/containers";
import { PAGE, PALETTES, LOGO, MAX_WIDTH, ICONS } from "./generated.js";

export class Renderer extends Container {
  defaultPort = 8080;
  sleepAfter = "2m";          // scale to zero two minutes after the last request
  enableInternet = false;     // the renderer needs no outbound network
  envVars = { PULPSAINT_MAX_WIDTH: String(MAX_WIDTH) };

  ready = null;   // resolves once the renderer answers; reset when it stops

  async fetch(request) {
    if (!this.ctx.container.running || !this.ready) {
      this.ready = this.startAndWaitForPorts({
        ports: 8080,
        cancellationOptions: { instanceGetTimeoutMS: 30000, portReadyTimeoutMS: 90000 },
      }).catch((e) => { this.ready = null; throw e; });
    }
    await this.ready;
    return this.containerFetch(request, 8080);
  }

  onStop() { this.ready = null; }
}

const COMMON = {
  "x-robots-tag": "noindex, nofollow, noarchive",
  "referrer-policy": "no-referrer",
  "x-content-type-options": "nosniff",
  "cache-control": "no-store",
};

function reply(body, type, status = 200, extra = {}) {
  return new Response(body, { status, headers: { "content-type": type, ...COMMON, ...extra } });
}

function bytesFromB64(b64) {
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function iconReply(entry) {
  const body = entry.b64 ? bytesFromB64(entry.b64) : entry.body;
  return new Response(body, {
    status: 200,
    headers: {
      "content-type": entry.type,
      "cache-control": "public, max-age=86400",
      "x-robots-tag": "noindex, nofollow, noarchive",
      "referrer-policy": "no-referrer",
      "x-content-type-options": "nosniff",
    },
  });
}

// The report "How the math works in Pulpsaint" lives in ../../pulpsaint/static/paper and is served from the
// ASSETS binding under /math/. Every response keeps the site's noindex and nosniff headers.
async function mathReply(request, env, pathname) {
  const rel = pathname.replace(/^\/math\/?/, "") || "index.html";
  const res = await env.ASSETS.fetch(new Request(new URL("/" + rel, request.url), { method: request.method }));
  if (res.status !== 200) return reply("not found", "text/plain", 404);
  const out = new Response(res.body, res);
  out.headers.set("cache-control", "public, max-age=3600");
  for (const k of ["x-robots-tag", "referrer-policy", "x-content-type-options"]) out.headers.set(k, COMMON[k]);
  return out;
}

function pick(ip) {            // two renderers at most; a visitor sticks to one so it stays warm
  let h = 0;
  for (const c of ip) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return "r" + (h % 2);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "GET" && request.method !== "HEAD") return reply("method not allowed", "text/plain", 405);
    if (url.pathname === "/math" || url.pathname.startsWith("/math/")) return mathReply(request, env, url.pathname);
    switch (url.pathname) {
      case "/": return reply(PAGE, "text/html; charset=utf-8");
      case "/logo.svg": return reply(LOGO, "image/svg+xml; charset=utf-8");
      case "/palettes.json": return reply(PALETTES, "application/json");
      case "/robots.txt": return reply("User-agent: *\nDisallow: /\n", "text/plain");
      case "/healthz": return reply("ok", "text/plain");
      case "/render.png":
      case "/settings.json": break;
      default:
        if (ICONS[url.pathname]) return iconReply(ICONS[url.pathname]);
        return reply("not found", "text/plain", 404);
    }
    const ip = request.headers.get("cf-connecting-ip") || "unknown";
    const { success } = await env.LIMITER.limit({ key: ip });
    if (!success) {
      return reply("Slow down a little: this hosted copy limits how many pictures one person can make per minute.",
        "text/plain", 429, { "retry-after": "30" });
    }
    const q = new URLSearchParams(url.search);
    const w = parseInt(q.get("width") || "", 10);
    if (Number.isFinite(w) && w > MAX_WIDTH) q.set("width", String(MAX_WIDTH));
    for (const k of ["title", "band", "date", "venue", "price"]) {      // the package caps at 200 anyway
      if ((q.get(k) || "").length > 400) q.set(k, q.get(k).slice(0, 400));
    }
    const target = new Request(`http://renderer${url.pathname}?${q}`, { method: "GET", headers: { accept: request.headers.get("accept") || "*/*" } });
    try {
      const res = await getContainer(env.RENDERER, pick(ip)).fetch(target);
      const out = new Response(res.body, res);
      for (const [k, v] of Object.entries(COMMON)) out.headers.set(k, v);
      return out;
    } catch (e) {
      return reply("The renderer is starting up or busy. Try again in a few seconds.", "text/plain", 503, { "retry-after": "5" });
    }
  },
};
