import sys, time, pathlib
from playwright.sync_api import sync_playwright
base, out = sys.argv[1], pathlib.Path(sys.argv[2]); out.mkdir(exist_ok=True)
P = ["melbourne/federation-square-and-degraves", "melbourne/rota-1", "melbourne/docklands-and-flagstaff", "melbourne/rota-2", "zurich/limmat-and-rathaus", "montreal/rota-1"]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader"])
    c = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    for s in P:
        g = c.new_page(); errs = []; g.on("pageerror", lambda e: errs.append(str(e)[:120]))
        g.goto(f"{base}/routes/{s}/", wait_until="load"); g.wait_for_timeout(9000)
        w = g.evaluate("document.documentElement.scrollWidth"); print(s, "width", w, "errors", errs, "canvas", g.locator("#map canvas").count(), flush=True)
        g.screenshot(path=str(out / (s.replace("/", "_") + ".png"))); 
        g.evaluate("document.querySelector('.tl').scrollIntoView()"); g.wait_for_timeout(1500); g.screenshot(path=str(out / (s.replace("/", "_") + "_2.png"))); g.close()
    b.close()
