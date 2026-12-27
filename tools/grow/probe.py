import json, urllib.request, urllib.parse, time
UA={"User-Agent":"laloo.org growth worker (hello@laloo.org)"}
def get(u):
    t=time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60) as r: d=r.read().decode()
        print("OK",round(time.time()-t,1),len(d),u[:140]); return json.loads(d)
    except Exception as e: print("ERR",e,u[:200]); return None
d=get("https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikivoyage/all-access/2026/11/all-days")
if d:
    a=d["items"][0]["articles"]; print(len(a),[(x["article"],x["views"]) for x in a[:60]], a[-3:])
q="https://en.wikivoyage.org/w/api.php?action=query&format=json&formatversion=2&redirects=1&prop=categories|coordinates|pageprops&cllimit=500&titles="+urllib.parse.quote("Düsseldorf|Dusseldorf|Hallstatt|Ottawa|Kaş|Winchester|Nuremberg|Cordoba (Spain)|Greenville|Kyiv|Nara|New York City|Bali")
d=get(q)
if d:
    for p in d["query"]["pages"]: print(p["title"],p.get("coordinates"),p.get("pageprops"),[c["title"] for c in p.get("categories",[])])
    print(d["query"].get("redirects"),d["query"].get("normalized"))
d=get("https://en.wikivoyage.org/w/api.php?action=query&format=json&list=allcategories&acprefix=&aclimit=1&acmin=1")
for c in ("Star cities","Guide cities","Usable cities","Outline cities"):
    d=get("https://en.wikivoyage.org/w/api.php?action=query&format=json&prop=categoryinfo&titles=Category:"+urllib.parse.quote(c)); print(c,d and d["query"]["pages"])
d=get("https://en.wikivoyage.org/w/api.php?action=query&format=json&formatversion=2&prop=revisions&rvprop=content&rvslots=main&titles="+urllib.parse.quote("Rome/Old Rome"))
if d:
    s=d["query"]["pages"][0]["revisions"][0]["slots"]["main"]["content"]; i=s.find("==See=="); print(len(s)); print(s[i:i+3500])
d=get("https://en.wikivoyage.org/w/api.php?action=query&format=json&list=allpages&aplimit=100&apprefix="+urllib.parse.quote("Rome/")); print(d and [p["title"] for p in d["query"]["allpages"]])
d=get("https://routing.openstreetmap.de/routed-foot/route/v1/driving/12.4919,41.8909;12.4867,41.8916?overview=full&geometries=geojson"); print(json.dumps(d)[:600])
