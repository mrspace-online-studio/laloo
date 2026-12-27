import asyncio, subprocess, sys, time, glob, os
from playwright.async_api import async_playwright
B="http://localhost:8123"
log=open("_preview/log.txt","w")
def say(*a): print(*a); print(*a,file=log,flush=True)
for f in glob.glob("_preview/*.jpg"): os.remove(f)
subprocess.run("rm -rf /tmp/_site; mkdir /tmp/_site; rsync -a --exclude='.git*' --exclude=tools --exclude=tests --exclude=_notes --exclude=_preview ./ /tmp/_site/; python tools/theme.py /tmp/_site",shell=True,check=True)
ONLY=os.environ.get("ONLY",open("_preview/only.txt").read().strip()).split(",")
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
    # Yakınlaşınca harita ile pinler aynı yerde mi; işletme kartı
    c,p=await ctx(ch,390,664,{"latitude":33.9943,"longitude":-118.4788},tz="America/Los_Angeles"); await opened(p); await p.wait_for_timeout(8000); say("venice",await state(p)); await shot(p,"z1-ev")
    n=await p.locator(".laloo-pin.business").count(); say("shop pins",n)
    if n:
        await p.evaluate("openShop(shops[0])"); await p.wait_for_timeout(2500); say("shop",await state(p)); await shot(p,"z3-dukkan")
        await p.locator("#handle").tap(); await p.wait_for_timeout(700); await shot(p,"z4-dukkan-acik")
    await p.evaluate("setOpen(false)"); await p.locator("#map").dblclick(position={"x":120,"y":90}); await p.wait_for_timeout(2500); await shot(p,"z2-yakin")
    await p.set_viewport_size({"width":390,"height":844}); await p.wait_for_timeout(2000); await shot(p,"z6-boy")
    await p.evaluate("setOpen(false);document.querySelector('.laloo-pin .pin-count')?.closest('.laloo-pin').click()"); await p.wait_for_timeout(1200); await shot(p,"z5-grup")
    await c.close()
    # Konum yok, Türkçe telefon, İstanbul saat dilimi
    c,p=await ctx(wk,390,664,None,"tr-TR","Europe/Istanbul"); await opened(p); await p.wait_for_timeout(8000); say("tr",await state(p)); await shot(p,"t1-istanbul"); await c.close()
    c,p=await ctx(ch,320,568,DAM,"de-DE"); await opened(p); await p.wait_for_timeout(7000); say("320",await state(p)); await shot(p,"s1-320"); await c.close()
    c,p=await ctx(ch,1440,900,DAM,mobile=False); await opened(p); await p.wait_for_timeout(8000); say("desk",await state(p)); await shot(p,"d1-masa"); await c.close()
    c,p=await ctx(ch,394,846,None); await opened(p,"/?embed=1&at=41.0086,28.9760,15"); await p.wait_for_timeout(6000); say("embed",await state(p)); await shot(p,"e1-embed"); await c.close()
    return wk,ch
FAKE={
 "cities":[{"id":i,"name":n,"country":c,"active":True} for i,n,c in [("amsterdam","Amsterdam","NL"),("istanbul","Istanbul","TR"),("tokyo","Tokyo","JP"),("nyc","New York","US"),("paris","Paris","FR"),("rome","Rome","IT")]],
 "suggestions":[{"id":1,"name":"Vondelpark, güney girişi","city":"amsterdam","address":"Vondelpark","note":"Clean, free","created_at":"2026-12-18T10:00:00","photos":[],"lat":52.35,"lng":4.86},{"id":2,"name":"Ueno Park, müze yanı","city":"tokyo","address":"Ueno","note":"","created_at":"2026-12-22T10:00:00","photos":[]}],
 "business_signups":[{"id":5,"business_name":"Örnek Kafe","category":"cafe","city":"paris","address":"Rue Örnek 1","blurb":"Coffee","contact_name":"Örnek","email":"ornek@example.com","created_at":"2026-12-20T10:00:00"}],
 "stories":[{"id":"a1","title":"A quiet morning by the canal","nickname":"traveler","cities":[],"body":"x y z","created_at":"2026-12-21T10:00:00","status":"pending","photos":[],"places":[]}],
 "reviews":[{"id":9,"place_name":"Gülhane Parkı","stars":4,"comment":None,"city":"istanbul","created_at":"2026-12-24T10:00:00","status":"pending","tags":["clean"]}],
 "muni_profiles":[{"id":1,"city":"amsterdam","name":"City of Amsterdam","email_domain":"amsterdam.nl","status":"claimed","claimed_at":"2026-12-01"},{"id":2,"city":"rome","name":"Comune di Roma","email_domain":"comune.roma.it","status":"open"}],
 "stats_returning":[{"devices":1240,"returning_pct":21}],"stats_business":[{"name":"Örnek Kafe","city":"paris","views":320,"clicks":24,"click_pct":7.5,"routes":9,"codes":3}],"stats_daily":[{"day":"2026-12-26","visitors":80,"visits":101,"business_clicks":3}],"stats_ref":[{"ref":"direct","visitors":600,"visits":800}],"stats_city":[{"city":"paris","visitors":200,"business_clicks":9}],
 "businesses":[{"id":"b1","name":"Örnek Kafe","category":"cafe","city":"paris","address":"Rue Örnek 1","plan":"free","plan_price_usd":0,"active":True,"created_at":"2026-12-01T00:00:00","last_verified":"2026-12-10"}],
 "places":[{"id":1,"name":"Amstelpark","area":"Zuid","fee":"Free","hours":"24/7","city":"amsterdam","active":True,"lat":52.3,"lng":4.9}],
 "admins":[{"email":"panel"}],"rpc/admin_members":[{"id":3,"nickname":"aday-1","email":"aday@example.com","status":"pending","created_at":"2026-12-23T10:00:00","seq":None,"invite_code":"abc123","invited":0,"stories":0,"reviews":1}]+[{"id":100+i,"nickname":f"üye-{i}","email":"uye@example.com","status":"approved","created_at":"2026-12-01T10:00:00","seq":i,"tier":100,"invite_code":"abc123","invited":0,"stories":0,"reviews":1} for i in range(1,38)],"rpc/laloo_viewer_list":[]}
import json
async def panel(pw):
    ch=await pw.chromium.launch()
    async def sb(r):
        path=r.request.url.split("/rest/v1/")[-1].split("?")[0]
        await r.fulfill(status=200,content_type="application/json",headers={"access-control-allow-origin":"*","access-control-allow-headers":"*"},body=json.dumps(FAKE.get(path,[])))
    for tag,w,h in (("m",390,844),("d",1280,860)):
        c,p=await ctx(ch,w,h,None,"tr-TR",mobile=tag=="m")
        await c.route("**/tizfdnsjhhepxnqqrzuk.supabase.co/**",sb)
        await p.goto(B+"/admin.html"); await p.wait_for_timeout(700); await shot(p,f"a-{tag}-giris")
        await p.evaluate("localStorage.setItem('laloo_admin',JSON.stringify({access_token:'x',refresh_token:'y',expires_at:9999999999,email:'panel@example.com'}))")
        await p.reload(); await p.wait_for_timeout(1200); await shot(p,f"a-{tag}-kutu")
        say("panel",tag,await p.evaluate("document.documentElement.scrollWidth-innerWidth"))
        for t in ("stats","tips","biz","muni","sugg","reddit","stories","revs","mem","set"):
            if tag=="m": await p.locator("#openMenu").click(); await p.wait_for_timeout(300)
            if tag=="m" and t=="stats": await shot(p,"a-m-menu")
            await p.locator(f"nav button[data-t={t}]").click(); await p.wait_for_timeout(500)
            say("tab",tag,t,(await p.locator("#main h2").first.text_content())[:40],await p.evaluate("document.documentElement.scrollWidth-innerWidth"))
            if t in ("stats","tips","biz","muni","sugg","mem","set"): await shot(p,f"a-{tag}-{t}")
        await c.close()
async def video(pw):
    ch=await pw.chromium.launch(args=["--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
    c=await ch.new_context(viewport={"width":390,"height":760},locale="en-US",timezone_id="Europe/Amsterdam",device_scale_factor=2,has_touch=True,is_mobile=True,service_workers="block",geolocation=DAM,permissions=["geolocation"])
    await c.route("**/rest/v1/events",lambda r:r.abort())
    await c.add_init_script("addEventListener('DOMContentLoaded',()=>{const d=document.createElement('div');d.style.cssText='position:fixed;z-index:99999;width:34px;height:34px;margin:-17px;border-radius:50%;background:#2b152055;border:2px solid #fff;pointer-events:none;opacity:0;transition:opacity .15s';document.documentElement.append(d);const f=t=>{d.style.left=t.clientX+'px';d.style.top=t.clientY+'px';d.style.opacity=1};addEventListener('touchstart',e=>f(e.touches[0]),true);addEventListener('touchmove',e=>f(e.touches[0]),true);addEventListener('touchend',()=>{d.style.opacity=0},true)})")
    p=await c.new_page(); await opened(p); await p.wait_for_timeout(9000)
    os.makedirs("/tmp/fr",exist_ok=True); s=await c.new_cdp_session(p); frames=[]
    import base64
    async def got(e):
        frames.append((e["metadata"]["timestamp"],e["data"])); await s.send("Page.screencastFrameAck",{"sessionId":e["sessionId"]})
    s.on("Page.screencastFrame",lambda e:asyncio.ensure_future(got(e)))
    await s.send("Page.startScreencast",{"format":"jpeg","quality":85,"maxWidth":780,"maxHeight":1520,"everyNthFrame":1})
    async def tap(q,w=1500):
        b=await p.locator(q).first.bounding_box(); x,y=b["x"]+b["width"]/2,b["y"]+b["height"]/2
        await s.send("Input.dispatchTouchEvent",{"type":"touchStart","touchPoints":[{"x":x,"y":y}]}); await p.wait_for_timeout(90)
        await s.send("Input.dispatchTouchEvent",{"type":"touchEnd","touchPoints":[]}); await p.wait_for_timeout(w)
    await p.wait_for_timeout(1500)
    y=await p.evaluate("document.querySelector('.lead-top').getBoundingClientRect().top")
    await drag(p,150,y,y-300,24); await p.wait_for_timeout(1300)
    await drag(p,150,600,330,24); await p.wait_for_timeout(1200)
    await tap(".row >> nth=2",2400)
    await tap("#next",1700); await tap("[data-f=water]",2000); await tap("[data-f=all]",1500)
    await tap("#city-line",1800); await tap("#phrase [data-shut]",700)
    await p.locator("#q").fill("Tokyo"); await p.wait_for_timeout(2200); await tap("#qres button",6000)
    await tap("#handle",1800); await tap("#map-button",1500)
    await s.send("Page.stopScreencast"); await p.wait_for_timeout(300)
    say("frames",len(frames)); t0=frames[0][0]; lst=[]
    for i,(t,d) in enumerate(frames):
        open(f"/tmp/fr/{i:05}.jpg","wb").write(base64.b64decode(d)); nxt=frames[i+1][0] if i+1<len(frames) else t+1
        lst.append(f"file '/tmp/fr/{i:05}.jpg'\nduration {max(.01,nxt-t):.3f}")
    open("/tmp/fr/l.txt","w").write("\n".join(lst))
    r=subprocess.run("ffmpeg -y -loglevel error -f concat -safe 0 -i /tmp/fr/l.txt -vf 'fps=30,scale=780:-2,format=yuv420p' -c:v libx264 -crf 24 -movflags +faststart _preview/laloo-yeni.mp4",shell=True,capture_output=True,text=True); say("ffmpeg",r.returncode,r.stderr[:300])
    await c.close()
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
        if "video" in ONLY: await video(pw)
        if "panel" in ONLY: await panel(pw)
try: asyncio.run(main())
except Exception as e: say("FAIL",repr(e)[:800])
srv.terminate()
