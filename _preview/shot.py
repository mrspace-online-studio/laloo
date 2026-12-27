import asyncio, subprocess, sys, time, glob, os
from playwright.async_api import async_playwright
B="http://localhost:8123"
log=open("_preview/log.txt","w")
def say(*a): print(*a); print(*a,file=log,flush=True)
for f in glob.glob("_preview/*.jpg"): os.remove(f)
subprocess.run("rm -rf /tmp/_site; mkdir /tmp/_site; rsync -a --exclude='.git*' --exclude=tools --exclude=tests --exclude=_notes --exclude=_preview ./ /tmp/_site/; python tools/theme.py /tmp/_site",shell=True,check=True)
ONLY=os.environ.get("ONLY","home,pages").split(",")
srv=subprocess.Popen([sys.executable,"-m","http.server","8123","-d","/tmp/_site"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
DAM={"latitude":52.3731,"longitude":4.8926}
async def ctx(b,w,h,loc=None,lang="en-US",tz="Europe/Amsterdam",mobile=True):
    k=dict(viewport={"width":w,"height":h},locale=lang,timezone_id=tz,device_scale_factor=2 if mobile else 1,has_touch=mobile,is_mobile=mobile,service_workers="block")
    if loc: k.update(geolocation=loc,permissions=["geolocation"])
    c=await b.new_context(**k)
    await c.route("**/rest/v1/events",lambda r:r.abort())
    p=await c.new_page()
    p.on("pageerror",lambda e:say("PAGEERROR",str(e)[:300]))
    p.on("console",lambda m:say("console",m.type,m.text[:200]) if m.type=="error" and "events" not in m.text and "ERR_FAILED" not in m.text else None)
    return c,p
async def opened(p,url="/"):
    await p.goto(B+url,wait_until="domcontentloaded"); await p.wait_for_timeout(500)
    if await p.locator("#dd-splash").count(): await p.locator("#dd-splash").click()
    await p.wait_for_timeout(500)
async def shot(p,name): await p.screenshot(path=f"_preview/{name}.jpg",type="jpeg",quality=72); say("shot",name)
async def state(p): return await p.evaluate("({lead:document.getElementById('lead-name').textContent,d:document.getElementById('distance').textContent,label:document.getElementById('handle').textContent,det:document.getElementById('lead-details').textContent,open:document.querySelector('.explorer').classList.contains('open'),rows:document.querySelectorAll('.row').length,line:document.getElementById('city-line').textContent,map:document.querySelector('.map-stage').offsetHeight,over:document.documentElement.scrollWidth-innerWidth})")
async def drag(p,x,y1,y2,steps=12):
    s=await p.context.new_cdp_session(p)
    await s.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":x,"y":y1}]})
    for i in range(1,steps+1):
        await s.send("Input.dispatchTouchEvent",{"type":"touchMove","touchPoints":[{"x":x,"y":y1+(y2-y1)*i/steps}]}); await p.wait_for_timeout(16)
    await s.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]}); await p.wait_for_timeout(700)
async def home(pw):
    wk=await pw.webkit.launch(); ch=await pw.chromium.launch(args=["--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
    # iPhone motoru (WebKit), konum Dam Meydanı
    c,p=await ctx(wk,390,664,DAM); await opened(p); await p.wait_for_timeout(7000)
    say("wk",await state(p)); await shot(p,"w1-ev")
    await p.locator("#handle").tap(); await p.wait_for_timeout(600); say("handle",await state(p)); await shot(p,"w2-liste")
    await p.locator(".row").nth(3).tap(); await p.wait_for_timeout(1200); say("row",await state(p)); await shot(p,"w3-secim")
    await p.locator("#next").tap(); await p.wait_for_timeout(1000); say("next",await state(p))
    await p.locator("[data-f=water]").tap(); await p.wait_for_timeout(1200); say("water",await state(p)); await shot(p,"w4-su")
    await p.locator("[data-f=all]").tap(); await p.locator("#menu-button").tap(); await p.wait_for_timeout(400); await shot(p,"w5-menu")
    await p.locator("#menu [data-shut]").tap(); await p.locator("#city-line").tap(); await p.wait_for_timeout(400); await shot(p,"w6-soru")
    await p.locator("#phrase [data-shut]").tap(); await p.locator("#bookmark").tap(); await p.locator("#saved-button").tap(); await p.wait_for_timeout(900); say("saved",await state(p)); await shot(p,"w7-kayit")
    await p.locator("#mode-close").tap(); await p.locator("#q").fill("Tokyo"); await p.wait_for_timeout(2500); await shot(p,"w8-arama")
    if await p.locator("#qres button").count():
        await p.locator("#qres button").first.tap(); await p.wait_for_timeout(6000); say("tokyo",await state(p)); await shot(p,"w9-tokyo")
    await c.close()
    # Android motoru, gerçek vektör harita, parmakla çekme
    c,p=await ctx(ch,390,844,DAM); await opened(p); await p.wait_for_timeout(9000); say("ch",await state(p)); await shot(p,"c1-ev")
    y=await p.evaluate("document.querySelector('.lead-top').getBoundingClientRect().top")
    await drag(p,120,y,y-330); say("pull up",await state(p)); await shot(p,"c2-cek")
    await drag(p,120,600,250); say("scroll",await p.evaluate("document.getElementById('scroller').scrollTop")); await shot(p,"c3-kaydir")
    await drag(p,120,250,700); await drag(p,120,250,700); say("back to top",await p.evaluate("document.getElementById('scroller').scrollTop"),await state(p))
    await drag(p,120,y-300,y); await p.wait_for_timeout(300); say("pull down",await state(p))
    await c.close()
    # Konum yok, Türkçe telefon, İstanbul saat dilimi
    c,p=await ctx(wk,390,664,None,"tr-TR","Europe/Istanbul"); await opened(p); await p.wait_for_timeout(8000); say("tr",await state(p)); await shot(p,"t1-istanbul"); await c.close()
    c,p=await ctx(ch,320,568,DAM,"de-DE"); await opened(p); await p.wait_for_timeout(7000); say("320",await state(p)); await shot(p,"s1-320"); await c.close()
    c,p=await ctx(ch,1440,900,DAM,mobile=False); await opened(p); await p.wait_for_timeout(8000); say("desk",await state(p)); await shot(p,"d1-masa"); await c.close()
    c,p=await ctx(ch,394,846,None); await opened(p,"/?embed=1&at=41.0086,28.9760,15"); await p.wait_for_timeout(6000); say("embed",await state(p)); await shot(p,"e1-embed"); await c.close()
    return wk,ch
PAGES=[l.split() for l in open("_preview/pages.txt") if l.strip()]
async def pages(pw):
    ch=await pw.chromium.launch(args=["--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
    c,p=await ctx(ch,390,844,None)
    for name,url,*o in PAGES:
        try:
            await p.goto(B+url,wait_until="domcontentloaded"); await p.wait_for_timeout(3500 if "map" in o else 900)
            await p.screenshot(path=f"_preview/p-{name}.jpg",type="jpeg",quality=62,full_page="full" in o,clip={"x":0,"y":0,"width":390,"height":1700} if "full" in o else None)
            say("page",name,await p.evaluate("document.documentElement.scrollWidth-innerWidth"))
        except Exception as e: say("PAGEFAIL",name,str(e)[:200])
    await c.close()
async def main():
    async with async_playwright() as pw:
        if "home" in ONLY: await home(pw)
        if "pages" in ONLY: await pages(pw)
try: asyncio.run(main())
except Exception as e: say("FAIL",repr(e)[:800])
srv.terminate()
