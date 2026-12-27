import asyncio, subprocess, sys, time, json
from playwright.async_api import async_playwright
B="http://localhost:8123"
log=open("_preview/log.txt","w")
def say(*a): print(*a); print(*a,file=log,flush=True)
subprocess.run("rm -rf /tmp/_site _preview/*.jpg; mkdir /tmp/_site; rsync -a --exclude='.git*' --exclude=tools --exclude=tests --exclude=_notes --exclude=_preview ./ /tmp/_site/; python tools/theme.py /tmp/_site",shell=True,check=True)
srv=subprocess.Popen([sys.executable,"-m","http.server","8123","-d","/tmp/_site"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); time.sleep(1)
DAM=[52.3731,4.8926]; VENICE=[33.9943,-118.4788]
# Telefonun soru penceresi: istenen süre sonra istenen cevap. Aynı sayfada ikinci istek, ret varsa anında ret alır (Safari gibi).
MOCK="""(()=>{const plan=%s;let n=0,id=0,answered=null;window.__geo={calls:0,cleared:0};
const give=(ok,no,step)=>{ if(step.deny){answered='deny';no({code:1})} else if(step.miss){no({code:step.miss})} else {answered='ok';ok({coords:{latitude:step.at[0],longitude:step.at[1],accuracy:step.acc||20}})} };
const fake={watchPosition(ok,no){__geo.calls++;const my=++id,live={on:true};(this.w=this.w||{})[my]=live;
 const steps=plan[Math.min(n++,plan.length-1)];
 steps.forEach(s=>{ if(s.never)return; setTimeout(()=>live.on&&give(ok,no,s),s.after) });return my},
 clearWatch(i){__geo.cleared++;if(this.w&&this.w[i])this.w[i].on=false},getCurrentPosition(){} };
Object.defineProperty(navigator,'geolocation',{value:fake,configurable:true})})()"""
TRACE="""addEventListener('DOMContentLoaded',()=>{window.__seen=[];const t0=performance.now();setInterval(()=>{try{const c=map.getCenter(),z=map.getZoom(),w=document.querySelector('.map-stage').classList.contains('arriving');const k=[c.lat.toFixed(3),c.lng.toFixed(3),z,w?'bekliyor':'acik',document.getElementById('lead-name').textContent.slice(0,30)].join(' ');if(__seen.at(-1)?.split('|')[1]!==k)__seen.push(Math.round((performance.now()-t0)/100)/10+'s|'+k)}catch(e){}},50)})"""
async def page(b,plan,url="/",lang="en-US",tz="America/Los_Angeles",w=390,h=664,mobile=True,skip=False,real=None):
    k=dict(viewport={"width":w,"height":h},locale=lang,timezone_id=tz,device_scale_factor=2 if mobile else 1,has_touch=mobile,is_mobile=mobile,service_workers="block")
    if real: k.update(geolocation={"latitude":real[0],"longitude":real[1]},permissions=["geolocation"])
    c=await b.new_context(**k); await c.route("**/rest/v1/events",lambda r:r.abort())
    p=await c.new_page(); p.on("pageerror",lambda e:say("PAGEERROR",str(e)[:300]))
    if plan is not None: await p.add_init_script(MOCK % json.dumps(plan))
    await p.add_init_script(TRACE)
    await p.goto(B+url,wait_until="domcontentloaded")
    if skip:
        await p.wait_for_timeout(300)
        if await p.locator("#dd-splash").count(): await p.locator("#dd-splash").click()
    return c,p
async def shot(p,n): await p.screenshot(path=f"_preview/{n}.jpg",type="jpeg",quality=74)
async def info(p,name):
    d=await p.evaluate("""({seen:window.__seen,here:document.getElementById('locate').getAttribute('aria-pressed')+' '+document.getElementById('locate').className,bar:document.getElementById('loc-bar').hidden?'-':document.getElementById('loc-bar').innerText,label:document.getElementById('handle').textContent,lead:document.getElementById('lead-name').textContent+' '+document.getElementById('distance').textContent,line:document.getElementById('city-line').textContent,splash:!!document.getElementById('dd-splash'),geo:window.__geo,credits:document.getElementById('credits').getAttribute('aria-expanded'),over:document.documentElement.scrollWidth-innerWidth})""")
    say("==",name); [say("   ",k,v) for k,v in d.items()]
async def main():
    async with async_playwright() as pw:
        wk=await pw.webkit.launch(); ch=await pw.chromium.launch(args=["--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
        # 1 soru açılış ekranında gelir, 3 sn sonra izin
        c,p=await page(wk,[[{"after":3000,"at":VENICE}]]); await p.wait_for_timeout(2500); await shot(p,"1a-soru-aninda"); await p.wait_for_timeout(8500); await info(p,"1 acilista izin"); await shot(p,"1b-izin"); await p.wait_for_timeout(4500); await shot(p,"1c-kaynak-kapali"); await info(p,"1c")
        await p.locator("#credits").tap(); await p.wait_for_timeout(300); await shot(p,"1d-kaynak-acik")
        await p.evaluate("map.panBy([260,120],{animate:false});map.fire('dragstart')"); await p.wait_for_timeout(900); await info(p,"1e kaydirinca"); await shot(p,"1e-kaydir")
        await p.locator("#locate").tap(); await p.wait_for_timeout(1800); await info(p,"1f dugmeyle geri"); await shot(p,"1f-geri"); await c.close()
        # 2 ret: şehir merkezi + düğme; düğmeye basınca telefon engelliyor
        c,p=await page(wk,[[{"after":3000,"deny":1}],[{"after":20,"deny":1}]]); await p.wait_for_timeout(13000); await info(p,"2 ret"); await shot(p,"2a-ret")
        await p.locator("#loc-on").tap(); await p.wait_for_timeout(900); await info(p,"2b engelli"); await shot(p,"2b-engelli"); await p.locator("#loc-close").tap(); await p.wait_for_timeout(300); await info(p,"2c kapat"); await c.close()
        # 3 ret, sonra düğmeyle izin
        c,p=await page(wk,[[{"after":2000,"deny":1}],[{"after":1500,"at":DAM}]],lang="tr-TR",skip=True); await p.wait_for_timeout(6000); await shot(p,"3a-ret-tr"); await p.locator("#loc-on").tap(); await p.wait_for_timeout(600); await info(p,"3a soruyor"); await p.wait_for_timeout(6000); await info(p,"3b sonra izin"); await shot(p,"3b-sonra-izin"); await c.close()
        # 4 önceden izinli, önce kaba sonra ince ölçü
        c,p=await page(wk,[[{"after":150,"at":[34.02,-118.46],"acc":2500},{"after":2500,"at":VENICE,"acc":15}]],skip=True); await p.wait_for_timeout(9000); await info(p,"4 onceden izinli, kaba sonra ince"); await c.close()
        # 5 pencereye cevap yok; sonra geç izin
        c,p=await page(wk,[[{"after":16000,"at":DAM}]],skip=True); await p.wait_for_timeout(3000); await shot(p,"5a-bekliyor"); await p.wait_for_timeout(9500); await info(p,"5 cevap yok, sehir merkezi"); await shot(p,"5b-merkez"); await p.wait_for_timeout(8000); await info(p,"5c gec izin"); await c.close()
        # 6 uydu yok (kod 2/3), kaba konum gelir
        c,p=await page(wk,[[{"after":500,"miss":3}],[{"after":500,"at":DAM,"acc":900}]],skip=True); await p.wait_for_timeout(7000); await info(p,"6 uydu yok, kaba"); await c.close()
        c,p=await page(wk,[[{"after":300,"miss":2}]],skip=True); await p.wait_for_timeout(7000); await info(p,"6b hic yok"); await c.close()
        # 7 yer gösteren link: sormaz, yerinde kalır; köşedeki düğme kişiye götürür
        c,p=await page(wk,[[{"after":600,"at":VENICE}]],url="/?at=52.3731,4.8926,16",skip=True); await p.wait_for_timeout(6000); await info(p,"7 link"); await shot(p,"7a-link"); await p.locator("#locate").tap(); await p.wait_for_timeout(6000); await info(p,"7b linkte dugme"); await c.close()
        # 8 Geç düğmesi
        c,p=await page(wk,[[{"never":1}]],lang="de-DE",tz="Europe/Berlin",w=320,h=568,skip=True); await p.wait_for_timeout(1500); await shot(p,"8a-bekliyor-320"); await p.locator("#loc-skip").tap(); await p.wait_for_timeout(5000); await info(p,"8 gec"); await shot(p,"8b-320"); await c.close()
        # 9 WebKit'in kendi konumu: izinli ve izinsiz
        c,p=await page(wk,None,real=DAM,skip=True); await p.wait_for_timeout(8000); await info(p,"9 webkit gercek izin"); await c.close()
        c,p=await page(wk,None,skip=True); await p.wait_for_timeout(8000); await info(p,"9b webkit gercek ret"); await c.close()
        # 10 Chromium, vektör harita; telefon ve bilgisayar
        c,p=await page(ch,None,real=DAM,h=844,skip=True); await p.wait_for_timeout(9000); await info(p,"10 android"); await shot(p,"10a-android"); await p.wait_for_timeout(4000); await shot(p,"10b-android-i"); await c.close()
        c,p=await page(ch,None,real=DAM,w=1440,h=900,mobile=False,skip=True); await p.wait_for_timeout(9000); await info(p,"10c masa"); await shot(p,"10c-masa"); await c.close()
        c,p=await page(ch,None,url="/?embed=1&at=41.0086,28.9760,15",w=394,h=700); await p.wait_for_timeout(6000); await info(p,"11 embed"); await shot(p,"11-embed"); await c.close()
        # 12 arka plandan dönüş: 6 dakika sonra başka yerde
        c,p=await page(wk,[[{"after":200,"at":DAM}],[{"after":500,"at":VENICE}]],skip=True); await p.wait_for_timeout(5000)
        await p.evaluate("""()=>{const n=Date.now;Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'));const t=n();Date.now=()=>n()+360000;Object.defineProperty(document,'hidden',{value:false,configurable:true});document.dispatchEvent(new Event('visibilitychange'))}"""); await p.wait_for_timeout(6000); await info(p,"12 geri donus"); await c.close()
        # 13 rota haritaları
        for i,u in enumerate(("/routes/zurich/limmat-and-rathaus/","/routes/rome/")):
            c=await ch.new_context(viewport={"width":390,"height":844},device_scale_factor=2,has_touch=True,is_mobile=True,service_workers="block"); p=await c.new_page(); p.on("pageerror",lambda e:say("PAGEERROR",str(e)[:300]))
            await p.goto(B+u); 
            if "rome" in u:
                a=await p.evaluate("[...document.querySelectorAll('a[href]')].map(a=>a.pathname).filter(x=>/^\\/routes\\/rome\\/.+/.test(x))[0]||''"); say("rome",a)
                if a: await p.goto(B+a)
            await p.wait_for_timeout(5000); await shot(p,f"13{i}-rota-acik"); say("rota",u,await p.evaluate("[...document.querySelectorAll('.maplibregl-ctrl-attrib')].map(e=>e.className+' '+e.textContent)")); await p.wait_for_timeout(9000); say("sonra",await p.evaluate("[...document.querySelectorAll('.maplibregl-ctrl-attrib')].map(e=>e.className)")); await shot(p,f"13{i}-rota-kapali"); await c.close()
        await wk.close(); await ch.close()
asyncio.run(main())
