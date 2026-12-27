import asyncio, subprocess, sys, time, re
from playwright.async_api import async_playwright
B="http://localhost:8124"; log=open("_preview/birim.txt","w")
def say(*a): print(*a); print(*a,file=log,flush=True)
subprocess.run("rm -rf /tmp/_s2 _preview/b-*.jpg; mkdir /tmp/_s2; rsync -a --exclude='.git*' --exclude=tools --exclude=tests --exclude=_notes --exclude=_preview ./ /tmp/_s2/; python tools/theme.py /tmp/_s2",shell=True,check=True)
subprocess.Popen([sys.executable,"-m","http.server","8124","-d","/tmp/_s2"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
TXT="""()=>{const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT),o=[];while(w.nextNode()){const n=w.currentNode;if(n.parentElement.closest('script,style,noscript'))continue;const b=n.previousSibling&&n.previousSibling.nodeType===1?n.previousSibling.textContent.slice(-6):'';const t=b+n.data;for(const m of t.matchAll(/.{0,26}\\d ?-?(km|kilo\\w+|met(er|re)s?|m|mi|miles?|ft|yd)\\b.{0,22}/g))o.push(m[0])}return [...new Set(o)].slice(0,9)}"""
PAGES=["/routes/zurich/limmat-and-rathaus/","/routes/barcelona/","/routes/barcelona/rota-1/","/routes/kyoto/sacred-places-in-3-days/","/routes/los-angeles/","/routes/santa-monica-to-venice-beach-bathrooms/","/tr/routes/santa-monica-to-venice-beach-bathrooms/","/es/routes/santa-monica-to-venice-beach-bathrooms/","/tr/los-angeles/","/rome/","/about/","/tr/about/","/sss/rome/","/blog/2026-11-18-barcelona/","/blog/2026-11-24-amsterdam/","/blog/2026-11-20-barcelona/","/routes/macau/landmarks-in-3-days/"]
async def ctx(b,lang,tz,w=390,h=844):
    c=await b.new_context(viewport={"width":w,"height":h},locale=lang,timezone_id=tz,device_scale_factor=2,has_touch=True,is_mobile=True,service_workers="block",geolocation={"latitude":52.3731,"longitude":4.8926},permissions=["geolocation"])
    await c.route("**/rest/v1/events",lambda r:r.abort()); return c
async def main():
    async with async_playwright() as pw:
        wk=await pw.webkit.launch()
        for lang,tz in (("en-US","America/Los_Angeles"),("de-DE","Europe/Berlin"),("en-GB","Europe/London")):
            c=await ctx(wk,lang,tz); p=await c.new_page(); p.on("pageerror",lambda e:say("PAGEERROR",str(e)[:200]))
            for u in PAGES if lang!="en-GB" else PAGES[:4]:
                await p.goto(B+u,wait_until="domcontentloaded"); await p.wait_for_timeout(500)
                say("==",lang,u,await p.evaluate("window.lalooUnits&&lalooUnits.system()")); [say("    ",x) for x in await p.evaluate(TXT)]
                if u in PAGES[:4]: await p.screenshot(path=f"_preview/b-{lang}-{PAGES.index(u)}.jpg",type="jpeg",quality=72)
            await c.close()
        for lang,tz in (("en-US","Europe/Amsterdam"),("en-GB","Europe/London"),("tr-TR","America/Los_Angeles"),("tr","America/Los_Angeles")):
            c=await ctx(wk,lang,tz,h=664); p=await c.new_page(); p.on("pageerror",lambda e:say("PAGEERROR",str(e)[:200]))
            await p.goto(B+"/",wait_until="domcontentloaded"); await p.wait_for_timeout(9000)
            q="[document.getElementById('distance').textContent,lalooUnits.system(),...[...document.querySelectorAll('.row b')].slice(0,30).map(b=>b.textContent)].join(' ')"
            say("== ev",lang,tz,await p.evaluate(q)); await p.screenshot(path=f"_preview/b-ev-{lang}-{tz[:3]}.jpg",type="jpeg",quality=74)
            await p.locator("#menu-button").tap(); await p.wait_for_timeout(500); await p.screenshot(path=f"_preview/b-menu-{lang}-{tz[:3]}.jpg",type="jpeg",quality=74)
            o="km" if "mi" in await p.evaluate("lalooUnits.system()==='km'?'km':'mi'") else "mi"
            await p.locator(f"[data-unit={o}]").tap(); await p.wait_for_timeout(300); say("   secince",o,await p.evaluate(q),await p.evaluate("[...document.querySelectorAll('[data-unit]')].map(b=>b.dataset.unit+b.getAttribute('aria-pressed')).join()"))
            await p.goto(B+PAGES[0],wait_until="domcontentloaded"); await p.wait_for_timeout(400); say("   rota",(await p.evaluate(TXT))[:3])
            if lang=="en-US":
                await p.wait_for_timeout(3000); await p.locator("#play").tap(); await p.wait_for_timeout(5000); say("   3D",await p.evaluate("document.getElementById('hudt').textContent"))
            await c.close()
        await wk.close()
asyncio.run(main())
