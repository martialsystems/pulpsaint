# Copyright (c) 2026 Martial Games. MIT + NO CLAUDE License (MITNC-1.0).
"""Tiny local web UI on Python's standard http.server. Binds to 127.0.0.1 by
default, loads nothing from the internet, and renders with the same code as
the CLI."""
from __future__ import annotations

import html
import os
import signal
from pathlib import Path
import io
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .backgrounds import POSTER_BGS
from .compose import FINISHES, LAYOUTS, STYLES, TEMPLATES, TEXT_CAP, TITLE_FONTS, Settings, random_seed, resolve
from .palettes import PALETTES
from .render import render
from .subjects import subject_names

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_WIDTH = int(os.environ.get("PULPSAINT_MAX_WIDTH") or 3000)   # the hosted build lowers this
# static icons: path -> (filename, content type). Cached for a day; the page itself stays no-store.
ICON_ROUTES = {
    "/favicon.svg": ("favicon.svg", "image/svg+xml; charset=utf-8"),
    "/favicon.ico": ("favicon.ico", "image/x-icon"),
    "/apple-touch-icon.png": ("apple-touch-icon.png", "image/png"),
    "/icon-192.png": ("icon-192.png", "image/png"),
    "/icon-512.png": ("icon-512.png", "image/png"),
    "/site.webmanifest": ("site.webmanifest", "application/manifest+json"),
}
ICON_CACHE = "public, max-age=86400"
GITHUB_URL = "https://github.com/martialsystems/pulpsaint"
DONATE_URL = "https://ko-fi.com/martialgames"   # the donate link on the martialgames.net homepage
PAPER_DIR = STATIC_DIR / "paper"                # the report "How the math works in Pulpsaint", served under /math/
PAPER_TYPES = {".html": "text/html; charset=utf-8", ".pdf": "application/pdf", ".css": "text/css; charset=utf-8",
               ".png": "image/png", ".woff2": "font/woff2"}
PAPER_CACHE = "public, max-age=3600"
RENDER_LOCK = threading.Lock()   # one render at a time keeps memory flat on a small host


def peak_rss_mb():
    try:
        import resource
        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    except Exception:  # no resource module on Windows
        return None

FIELDS = [("style", STYLES), ("layout", LAYOUTS), ("subject", subject_names()), ("palette", sorted(PALETTES)),
          ("background", POSTER_BGS), ("template", TEMPLATES), ("font", TITLE_FONTS), ("finish", FINISHES)]


def _select(name, opts):
    o = "".join(f'<option value="{html.escape(v)}">{html.escape(v)}</option>' for v in opts)
    return f'<label>{name}<select name="{name}"><option value="">random</option>{o}</select></label>'


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Pulpsaint</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<meta name="theme-color" content="#000000">
<style>
*{box-sizing:border-box}
body{margin:0;font:15px/1.4 system-ui,sans-serif;color:#f2f2f2;min-height:100vh;
background-color:#000;background-image:url(/logo.svg);background-repeat:no-repeat;
background-position:center center;background-attachment:fixed;background-size:contain;
display:flex;flex-direction:column}
main{flex:1;display:grid;grid-template-columns:300px 1fr;gap:20px;padding:20px}
form{display:flex;flex-direction:column;gap:8px;background:#000;padding:16px;align-self:start;
  opacity:0;transform:translateX(-24px);pointer-events:none}
form.in{opacity:1;transform:none;pointer-events:auto;transition:opacity .36s ease,transform .36s ease}
@media(prefers-reduced-motion:reduce){
  form{opacity:1;transform:none;pointer-events:auto}
  form.in{transition:none}
}
label{display:flex;justify-content:space-between;gap:8px;align-items:center;color:#f2f2f2}
select,input[type=number],input[type=text],input:not([type]){
  font:inherit;padding:4px 6px;width:150px;min-width:150px;flex:0 0 150px;color:#fff;background:#1a1a1a;border:1px solid #8a8a8a;border-radius:2px}
input::placeholder{color:#9a9a9a;opacity:1}
label.chk input[type=checkbox],label:has(input[type=checkbox]) input[type=checkbox]{
  width:16px;min-width:16px;flex:none}
input[type=checkbox]{accent-color:#ff48b0;width:16px;height:16px}
#used-seed{font:13px/1.4 ui-monospace,monospace;color:#f2f2f2}
button{font:inherit;font-weight:700;padding:10px;border:2px solid #ff48b0;background:#ff48b0;color:#000;cursor:pointer}
button:hover{filter:brightness(1.08)}
a{color:#8ec8ff}
a:hover{color:#c5e2ff}
#out img{max-width:100%;max-height:85vh;border:1px solid #c8c8c8;background:#111;display:none}
body.has-art #out img{display:block}
#dl,#dj,#used-seed,details.stats{display:none}
body.has-art #dl,body.has-art #dj{display:inline}
body.has-art #used-seed,body.has-art details.stats{display:block}
#meta{font:12px/1.4 ui-monospace,monospace;white-space:pre-wrap;color:#e6e6e6}
details.stats{margin-top:4px;color:#f2f2f2}
details.stats summary{cursor:pointer;font-weight:600;color:#f2f2f2}
fieldset#gig{border:1px solid #444;margin:4px 0;padding:8px;display:flex;flex-direction:column;gap:8px}
fieldset#gig[hidden]{display:none}
fieldset#gig legend{color:#c8c8c8;padding:0 4px}
.nones{display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center;color:#f2f2f2}
.nones span{color:#c8c8c8}
.nones label{gap:6px;justify-content:flex-start}
.ts{display:grid;grid-template-columns:44px 1fr 40px;gap:4px 8px;align-items:center;color:#f2f2f2;margin:2px 0}
.ts input[type=range]{width:100%;min-width:0;accent-color:#ff48b0}
.ts .v{font:12px ui-monospace,monospace;text-align:right}
.sws{grid-column:1 / -1;display:flex;flex-wrap:wrap;gap:4px}
button.sw{width:24px;height:24px;padding:0;border:2px solid #777;border-radius:3px;font-size:10px;font-weight:700;line-height:1;color:#000;background:#ddd}
button.sw[aria-pressed=true]{outline:3px solid #ffe14d;outline-offset:1px}
button.alt{background:#1a1a1a;color:#f2f2f2;border-color:#8a8a8a}
#status{font-size:13px;color:#ffe14d;min-height:1.2em}
:focus-visible{outline:2px solid #ffe14d;outline-offset:2px}
@media(max-width:760px){main{grid-template-columns:1fr}}
footer{display:flex;flex-direction:column;align-items:center;gap:0;padding:14px 16px 20px;text-align:center;
  text-shadow:0 0 4px #000,0 0 8px #000}
footer .links{display:flex;flex-wrap:wrap;justify-content:center;align-items:center;gap:4px 28px}
footer a{display:inline-block;padding:8px 4px;text-decoration:none}
footer a:hover,footer a:focus-visible{text-decoration:underline}
footer a.math{color:#00e5ff}
footer a.gh{color:#ff48b0}
footer a.donate{color:#ffe14d}
footer .copy{font-size:13px;color:#c8c8c8;padding-top:2px}
</style></head><body>
<main><form id="f">
<label>seed<input name="seed" id="seed" type="number" value="1"></label>
<label>Random seed<input name="random_seed" id="random_seed" type="checkbox" checked></label>
FIELDS
<label>title<input name="title" placeholder="blank = made up"></label>
<label>no title<input name="no_title" type="checkbox"></label>
<div class="ts" data-part="title"><span>title</span><input type="range" name="title_size" min="50" max="200" step="5" value="100" aria-label="title size"><span class="v">100%</span>
<input type="hidden" name="title_color" value=""><div class="sws" role="group" aria-label="title colour"></div></div>
<fieldset id="gig" hidden>
<legend>Gig poster</legend>
<label>band / act<input name="band" placeholder="blank = made up"></label>
<div class="ts" data-part="band"><span>band</span><input type="range" name="band_size" min="50" max="200" step="5" value="100" aria-label="band size"><span class="v">100%</span>
<input type="hidden" name="band_color" value=""><div class="sws" role="group" aria-label="band colour"></div></div>
<label>date<input name="date" placeholder="blank = made up"></label>
<label>location<input name="venue" placeholder="blank = made up"></label>
<label>price<input name="price" placeholder="blank = made up"></label>
<div class="ts" data-part="info"><span>info</span><input type="range" name="info_size" min="50" max="200" step="5" value="100" aria-label="info size"><span class="v">100%</span>
<input type="hidden" name="info_color" value=""><div class="sws" role="group" aria-label="info colour"></div></div>
<div class="nones"><span>none:</span>
<label><input name="no_band" type="checkbox">band</label>
<label><input name="no_date" type="checkbox">date</label>
<label><input name="no_venue" type="checkbox">location</label>
<label><input name="no_price" type="checkbox">price</label></div>
<button type="button" id="swap" class="alt" title="swap the title and band text, sizes, colours and none boxes">&#8645; swap title / band</button>
</fieldset>
<label>width<input name="width" type="number" value="800" min="200" max="MAXW"></label>
<label>pixel grid<input name="grid" type="number" placeholder="auto"></label>
<button type="submit">Generate</button>
<button type="button" id="next">Next seed &rarr;</button>
<a id="dl" href="#" download>Download PNG</a>
<a id="dj" href="#" download>Download settings JSON</a>
<div id="status" role="status" aria-live="polite"></div>
<div id="used-seed" aria-live="polite"></div>
<details class="stats"><summary>Stats for nerds</summary>
<div id="meta"></div>
</details>
</form><div id="out"><img id="img" alt="generated art"></div></main>
<footer><div class="links"><a class="math" href="/math/pulpsaint-math.pdf">Math</a><a class="gh" href="GITHUB_URL" target="_blank" rel="noopener noreferrer">GH</a><a class="donate" href="DONATE_URL" target="_blank" rel="noopener noreferrer">Donate</a></div><div class="copy">&copy; 2026 Martial Games &middot; code MITNC-1.0-licensed</div></footer>
<script>
const f=document.getElementById('f');
const HOSTED=!!window.PS_HOSTED;
const ROLES=[['ink0','palette 1'],['ink1','palette 2'],['ink2','palette 3'],['ink3','palette 4'],['paper','paper'],['black','black'],['key','ink'],['white','white']];
function near(a,b){return Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2])<16;}
let PALS=null,lastData=null,busy=false,again=false,url=null,warm=null;
function pickSeed(){const n=new Uint32Array(1);crypto.getRandomValues(n);return (n[0]%2147483647)+1;}
function status(t){document.getElementById('status').textContent=t||'';}
function syncGig(){document.getElementById('gig').hidden=(f.layout.value!=='poster');}
function q(){const p=new URLSearchParams();const gigHidden=document.getElementById('gig').hidden;
for(const el of f.elements){if(!el.name||el.name==='random_seed')continue;
if(gigHidden&&el.closest&&el.closest('#gig'))continue;
if(el.type==='checkbox'){if(el.checked)p.set(el.name,'1');}
else if(el.type==='range'){if(+el.value!==100)p.set(el.name,String(+el.value/100));}
else if(el.value!=='')p.set(el.name,el.value);}return p;}
function curPalette(){return f.palette.value||(lastData&&lastData.settings.palette)||null;}
function hex(c){return '#'+c.map(x=>x.toString(16).padStart(2,'0')).join('');}
function buildSwatches(){
  const pal=PALS&&PALS[curPalette()];
  document.querySelectorAll('.ts').forEach(box=>{
    const input=box.querySelector('input[type=hidden]'),host=box.querySelector('.sws');host.textContent='';
    const mk=(role,label,col)=>{const b=document.createElement('button');b.type='button';b.className='sw';
      b.dataset.role=role;b.title=label;b.setAttribute('aria-label',box.dataset.part+' colour: '+label);
      if(col)b.style.background=col;else b.textContent='auto';
      b.setAttribute('aria-pressed',String(input.value===role));
      b.onclick=()=>{input.value=role;buildSwatches();restyle();};host.appendChild(b);};
    mk('','automatic',null);
    const shown=[];
    ROLES.forEach(([r,l])=>{
      if(!pal){if(r==='black'||r==='white')mk(r,l,r==='black'?'#000':'#fff');return;}
      const c=pal[r];
      if(shown.some(s=>near(s,c)))return;
      mk(r,l,hex(c));shown.push(c);
    });
    const cur=input.value;
    if(cur&&pal&&!host.querySelector('[data-role="'+cur+'"]')){
      const c=pal[cur];
      const hit=[...host.querySelectorAll('.sw')].find(b=>b.dataset.role&&pal[b.dataset.role]&&near(pal[b.dataset.role],c));
      if(hit)hit.setAttribute('aria-pressed','true');
    }
  });
}
let rt=null;
function restyle(){if(!document.body.classList.contains('has-art'))return;clearTimeout(rt);rt=setTimeout(()=>go(false),200);}
async function go(fresh){
  if(fresh===undefined)fresh=true;
  if(busy){again=true;return;}
  busy=true;
  if(!f.width.value)f.width.value='800';
  if(fresh&&document.getElementById('random_seed').checked)f.seed.value=pickSeed();
  const p=q();
  document.getElementById('used-seed').textContent='Seed '+f.seed.value;
  status('Rendering\u2026');
  if(HOSTED)warm=setTimeout(()=>status('Warming up the renderer\u2026 the first picture after a quiet spell takes a little longer.'),2500);
  try{
    const r=await fetch('/render.png?'+p);
    if(!r.ok)throw new Error((await r.text())||('HTTP '+r.status));
    const blob=await r.blob();
    if(url)URL.revokeObjectURL(url);
    url=URL.createObjectURL(blob);
    document.getElementById('img').src=url;
    document.body.classList.add('has-art');
    document.getElementById('dl').href='/render.png?'+p+'&download=1';
    document.getElementById('dj').href='/settings.json?'+p;
    const jr=await fetch('/settings.json?'+p);
    const data=await jr.json();
    lastData=data;
    f.seed.value=data.settings.seed;
    document.getElementById('used-seed').textContent='Seed '+data.settings.seed;
    document.getElementById('meta').textContent=JSON.stringify(data,null,1);
    buildSwatches();
    status('');
  }catch(e){status('Could not render: '+e.message);}
  finally{clearTimeout(warm);busy=false;if(again){again=false;go(false);}}
}
function swapText(){
  const d=(lastData&&String(lastData.settings.seed)===String(f.seed.value))?lastData.settings:{};
  if(!f.title.value&&!f.no_title.checked&&d.title)f.title.value=d.title;
  if(!f.band.value&&!f.no_band.checked&&d.band)f.band.value=d.band;
  for(const [a,b] of [['title','band'],['title_size','band_size'],['title_color','band_color']]){
    const t=f[a].value;f[a].value=f[b].value;f[b].value=t;}
  const c=f.no_title.checked;f.no_title.checked=f.no_band.checked;f.no_band.checked=c;
  showSizes();buildSwatches();go(false);
}
function showSizes(){document.querySelectorAll('.ts').forEach(b=>{const r=b.querySelector('input[type=range]');b.querySelector('.v').textContent=r.value+'%';});}
f.addEventListener('submit',e=>{e.preventDefault();go();});
document.getElementById('next').onclick=()=>{
  document.getElementById('random_seed').checked=false;
  f.seed.value=+f.seed.value+1;go();
};
document.getElementById('swap').onclick=swapText;
document.querySelectorAll('.ts input[type=range]').forEach(r=>{r.addEventListener('input',showSizes);r.addEventListener('change',restyle);});
f.layout.addEventListener('change',syncGig);
f.palette.addEventListener('change',buildSwatches);
syncGig();showSizes();buildSwatches();
fetch('/palettes.json').then(r=>r.json()).then(j=>{PALS=j;buildSwatches();}).catch(()=>{});
function reveal(){f.classList.add('in');}
function startIntro(){
  if(matchMedia('(prefers-reduced-motion: reduce)').matches)reveal();
  else setTimeout(reveal,1000);
}
if(document.readyState==='complete')startIntro();
else addEventListener('load',startIntro);
</script></body></html>"""



def settings_from_query(qs) -> Settings:
    g = lambda k: (qs.get(k, [""])[0] or None)
    num = lambda k: int(g(k)) if g(k) and g(k).lstrip("-").isdigit() else None
    if g("random_seed"):
        seed = random_seed()
    else:
        seed = num("seed") or 0
    s = Settings(seed=seed)
    for name, opts in FIELDS:
        v = g(name)
        if v is not None and v in opts:
            setattr(s, name, v)
    if g("no_title"):
        s.title = ""
    elif g("title"):
        s.title = g("title")[:TEXT_CAP]
    for k, attr in (("band", "band"), ("date", "date"), ("venue", "venue"), ("price", "price")):
        if g(k):
            setattr(s, attr, g(k)[:TEXT_CAP])
    for k in ("band", "date", "venue", "price"):
        if g("no_" + k):
            setattr(s, "no_" + k, True)
    for part in ("title", "band", "info"):
        z = g(part + "_size")
        try:
            if z:
                setattr(s, part + "_size", float(z))
        except ValueError:
            pass
        if g(part + "_color"):
            setattr(s, part + "_color", g(part + "_color"))
    if g("swap"):
        s.swap = True
    w = num("width")
    s.width = max(200, min(MAX_WIDTH, w)) if w else 800
    gr = num("grid")
    s.grid = max(16, min(256, gr)) if gr else None
    return s


def paper_file(path: str):
    """(file, content type) for a /math URL path, or None. Only files inside the paper folder are served."""
    rel = path[len("/math"):].lstrip("/") or "index.html"
    f = (PAPER_DIR / rel).resolve()
    if PAPER_DIR.resolve() not in f.parents or not f.is_file() or f.suffix not in PAPER_TYPES:
        return None
    return f, PAPER_TYPES[f.suffix]


def page_html(max_width: int = 0, hosted: bool = False, noindex: bool = False) -> str:
    page = PAGE.replace("GITHUB_URL", GITHUB_URL).replace("DONATE_URL", DONATE_URL).replace("FIELDS", "".join(_select(n, o) for n, o in FIELDS)).replace("MAXW", str(max_width or MAX_WIDTH))
    head = ""
    if noindex:
        head += '<meta name="robots" content="noindex, nofollow">'
    if hosted:
        head += "<script>window.PS_HOSTED=true</script>"
    return page.replace("<title>", head + "<title>", 1)


def palettes_json() -> str:
    roles = ["ink0", "ink1", "ink2", "ink3", "key", "paper", "black", "white"]
    return json.dumps({n: {r: list(p.role(r)) for r in roles} for n, p in PALETTES.items()})


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body: bytes, ctype: str, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        extra = dict(extra or {})
        self.send_header("Cache-Control", extra.pop("Cache-Control", "no-store"))
        for k, v in extra.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        if u.path == "/":
            return self._send(200, page_html().encode(), "text/html; charset=utf-8")
        if u.path == "/healthz":
            return self._send(200, b"ok", "text/plain")
        if u.path == "/palettes.json":
            return self._send(200, palettes_json().encode(), "application/json")
        if u.path == "/logo.svg":
            logo = STATIC_DIR / "logo.svg"
            return self._send(200, logo.read_bytes(), "image/svg+xml; charset=utf-8")
        if u.path in ICON_ROUTES:
            name, ctype = ICON_ROUTES[u.path]
            f = STATIC_DIR / name
            return self._send(200, f.read_bytes(), ctype, {"Cache-Control": ICON_CACHE})
        if u.path == "/math" or u.path.startswith("/math/"):
            hit = paper_file(u.path)
            if hit is None:
                return self._send(404, b"not found", "text/plain")
            f, ctype = hit
            return self._send(200, f.read_bytes(), ctype, {"Cache-Control": PAPER_CACHE,
                                                           "X-Robots-Tag": "noindex, nofollow, noarchive"})
        if u.path == "/render.png":
            s = settings_from_query(qs)
            t0 = time.time()
            with RENDER_LOCK:
                img, _, rs = render(s)
                buf = io.BytesIO()
                img.save(buf, "PNG")
            extra = {"X-Render-Ms": str(int((time.time() - t0) * 1000))}
            if peak_rss_mb() is not None:
                extra["X-Peak-Rss-Mb"] = str(peak_rss_mb())
            if qs.get("download"):
                extra["Content-Disposition"] = f'attachment; filename="pulpsaint-{rs.seed}-{rs.style}-{rs.layout}-{rs.subject}.png"'
            return self._send(200, buf.getvalue(), "image/png", extra)
        if u.path == "/settings.json":
            rs = resolve(settings_from_query(qs))
            body = json.dumps({"generator": "pulpsaint", "settings": rs.to_json()}, indent=2).encode()
            return self._send(200, body, "application/json",
                              {"Content-Disposition": f'inline; filename="pulpsaint-{rs.seed}.json"'})
        return self._send(404, b"not found", "text/plain")

    def log_message(self, fmt, *args):
        pass


def serve(host: str = "127.0.0.1", port: int = 8765):
    httpd = ThreadingHTTPServer((host, port), Handler)
    try:    # as PID 1 in a container Python ignores SIGTERM unless it has a handler, and the host then waits to kill it
        signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(SystemExit(0)))
    except (ValueError, AttributeError, OSError):
        pass
    print(f"Pulpsaint UI on http://{host}:{port}/  (Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
