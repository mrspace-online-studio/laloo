import subprocess, sys, os, threading, http.server, functools
sys.path.insert(0, os.getcwd())
from tools.grow import render
from pathlib import Path
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True, stdout=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
tours = render.load_tours(".")
for t in tours:
    p = Path("." + render.path(t)) / "index.html"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(render.tour_html(t), encoding="utf-8")
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8099), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
Path("_preview").mkdir(exist_ok=True)
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
    for t in tours:
        for day in (1, 2):
            pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            errs = []; pg.on("pageerror", lambda x: errs.append(str(x))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            pg.goto(f"http://127.0.0.1:8099{render.path(t)}?day={day}"); pg.wait_for_timeout(9000)
            pg.evaluate("document.querySelectorAll('.rv').forEach(x=>x.classList.add('in'))"); pg.wait_for_timeout(800)
            n = f"_preview/{t['citySlug']}-{t['slug']}-d{day}"
            pg.screenshot(path=n + "-top.png")
            pg.screenshot(path=n + "-full.jpg", full_page=True, type="jpeg", quality=60)
            print(n, "errors:", errs[:4], "height", pg.evaluate("document.body.scrollHeight"), "hscroll", pg.evaluate("document.documentElement.scrollWidth"))
            pg.close()
    b.close()
