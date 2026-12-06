"""Drives the real web UI in Chrome (puppeteer-core). Skipped when node or Chrome is missing."""
import os
import pathlib
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer

import pytest

CHROME = os.environ.get("CHROME", "/usr/bin/google-chrome")
def _puppeteer_core():
    env = os.environ.get("PUPPETEER_CORE")
    if env:
        return env
    for p in (
        pathlib.Path("node_modules/puppeteer-core/lib/puppeteer/puppeteer-core.js"),
        pathlib.Path("deploy/worker/node_modules/puppeteer-core/lib/puppeteer/puppeteer-core.js"),
    ):
        if p.exists():
            return str(p)
    return "node_modules/puppeteer-core/lib/puppeteer/puppeteer-core.js"


CORE = _puppeteer_core()


@pytest.mark.skipif(not (shutil.which("node") and os.path.exists(CHROME) and os.path.exists(CORE)),
                    reason="needs node, Chrome and puppeteer-core")
def test_web_ui_in_a_real_browser(tmp_path):
    from pulpsaint.server import Handler
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    out = pathlib.Path(os.environ.get("BROWSER_OUT", tmp_path / "shots"))
    try:
        r = subprocess.run(["node", str(pathlib.Path(__file__).with_name("browser_check.mjs")),
                            f"http://127.0.0.1:{httpd.server_address[1]}", str(out)],
                           capture_output=True, text=True, timeout=600)
    finally:
        httpd.shutdown()
    assert r.returncode == 0, r.stdout + r.stderr
