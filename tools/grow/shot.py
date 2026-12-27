import sys, pathlib
from playwright.sync_api import sync_playwright
base, out = sys.argv[1], pathlib.Path(sys.argv[2]); out.mkdir(exist_ok=True)
P = sys.argv[3].split(",")
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader"])
    c = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1.5, is_mobile=True, has_touch=True)
    for s in P:
        g = c.new_page(); errs = []; g.on("pageerror", lambda e: errs.append(str(e)[:120]))
        g.goto(f"{base}/routes/{s}/?v=one", wait_until="load"); g.wait_for_timeout(8000)
        print(s, "->", g.url, "| width", g.evaluate("document.documentElement.scrollWidth"), "errors", errs, "| title", g.title(), "| canvas", g.locator("#map canvas").count(), "cards", g.locator("aside .tc.rv").count(), flush=True)
        n = s.strip("/").replace("/", "_"); g.screenshot(path=str(out / (n + ".png")))
        if g.locator("aside").count():
            g.evaluate("document.querySelector('.cols').scrollIntoView({block:'start'})"); g.wait_for_timeout(1500); g.screenshot(path=str(out / (n + "_1.png")))
            g.evaluate("document.querySelector('aside').scrollIntoView({block:'center'})"); g.wait_for_timeout(1500); g.screenshot(path=str(out / (n + "_2.png")))
        g.close()
    b.close()
