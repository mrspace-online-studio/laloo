"""Son kapı: buradan geçmeyen şehir ve rota siteye çıkmaz.
- city():  şehir açılmadan hemen önce ad, ülke ve konumu üç ayrı kaynakla (Wikivoyage, Wikidata, OpenStreetMap) karşılaştırır.
- place(): rotaya girecek her yeri OpenStreetMap ve Wikidata'da o noktada arar; olmayan, kapalı ya da konuya uymayan elenir.
- tour():  bitmiş turu veriden baştan ölçer; kurucunun yazdığı sayılara güvenmez. pages.py her sayfa üretiminde yeniden çalıştırır.
Harita servisi yanıt vermezse Down atılır: denetlenemeyen hiçbir şey açılmaz, sonraki koşu yeniden dener."""
import difflib, math, re, time

from .common import VOY, claim_ids, chunks, dist, entities, overpass, slugify, wiki

DAY_KM = 9            # bir günde en çok yürüyüş
LEG_KM = 3            # iki durak arası en çok
SPREAD = 5000         # aynı günün en uzak iki durağı (kuş uçuşu, metre)
MAX_STRAIGHT = 300    # çizgide tek düz parça; uzunu vapur hattıdır (Eminönü-Karaköy 397 m, Hong Kong 506 m)
OFF_STOP = 300        # durak çizilen yoldan en çok bu kadar uzak
OFF_WC = 320          # tuvalet/su yoldan en çok bu kadar uzak
SAME_SPOT = 400       # rehberdeki nokta ile haritadaki yer arası en çok
BOX_KM = 45           # şehir kutusunun en uzun kenarı
MIN_WC, MIN_WC_CENTER = 15, 4

# OpenStreetMap'te gezilecek yer sayılan etiketler
VISIT = re.compile(r"^(tourism=(museum|gallery|attraction|artwork|viewpoint|zoo|aquarium)|historic=(?!no$)|museum=|heritage=|memorial=|castle_type="
                   r"|amenity=(place_of_worship|theatre|arts_centre|library|marketplace|fountain|monastery|townhall|planetarium|exhibition_centre|music_venue)"
                   r"|leisure=(park|garden|nature_reserve|marina)|natural=(beach|peak|hill|cape|bay|water|wood|cliff|volcano|spring)|place=(square|island|islet)"
                   r"|man_made=(tower|bridge|pier|lighthouse|obelisk|observatory)|bridge=|tower:type=|landuse=(recreation_ground|religious|forest)|water="
                   r"|building=(church|cathedral|chapel|mosque|temple|shrine|synagogue|monastery|basilica|palace|castle|museum|tower|pagoda|bridge)|highway=pedestrian)")
FITS = {
    "museums": re.compile(r"^(tourism=(museum|gallery)|museum=|amenity=arts_centre|building=museum)"),
    "old-city": re.compile(r"^(historic=(?!no$)|castle_type=|heritage=|building=(palace|castle)|ruins=yes)"),
    "sacred": re.compile(r"^(amenity=(place_of_worship|monastery)|historic=(church|cathedral|chapel|mosque|temple|monastery|shrine|synagogue)|building=(church|cathedral|chapel|mosque|temple|shrine|synagogue|monastery|basilica|pagoda))"),
    "cafe": re.compile(r"^(amenity=(cafe|restaurant|bar|pub|ice_cream|biergarten)|shop=(pastry|confectionery|chocolate|bakery|coffee|tea))"),
    "green": re.compile(r"^(leisure=|natural=|place=|tourism=viewpoint|man_made=(bridge|pier)|bridge=|landuse=|highway=pedestrian|amenity=fountain|water=)"),
}
GONE = re.compile(r"^(disused|abandoned|demolished|razed|removed|destroyed)(:(tourism|historic|amenity|building|leisure|man_made))?=(?!no$)|^(access=(no|private)|building=construction|construction=)|^opening_hours=(\"?closed\"?|off)\b", re.I)


class Down(RuntimeError):
    """Kaynak yanıt vermedi: karar verilemez."""


def ask(query):
    els = overpass(query, timeout=45)
    if els is None: raise Down("map service did not answer")
    return els


def tags(el): return [f"{k}={v}" for k, v in (el.get("tags") or {}).items()]


def names(el):
    return [x.strip() for k, v in (el.get("tags") or {}).items() if re.match(r"(name|alt_name|official_name|int_name|short_name|loc_name|old_name)(:|$)", k) for x in v.split(";")]


def same_name(a, b):
    """Yazım farkı kabul, başka yer değil: 'The Vatican Museum' = 'Vatican Museums'."""
    a, b = (re.sub(r"^(the|la|le|il|el)-", "", slugify(x)) for x in (a, b))
    if not a or not b: return False
    if difflib.SequenceMatcher(None, a, b).ratio() >= 0.82: return True
    s, l = sorted((set(a.split("-")), set(b.split("-"))), key=len)
    return len(s) >= 2 and s <= l


# ---------- Yerler ----------
def place(p, theme, els):
    """Yer haritada gerçekten orada mı, açık mı, konuya uyuyor mu? Sorun yoksa boş metin."""
    wd = p.get("wd")
    if wd and dist(p["lat"], p["lng"], wd["latitude"], wd["longitude"]) > 2 * SAME_SPOT: return "Wikidata has it somewhere else"
    hit = [e for e in els if (p.get("q") and (e.get("tags") or {}).get("wikidata") == p["q"]) or any(same_name(p["name"], n) for n in names(e))]
    if not hit: return "not on the map at this spot"
    exact = [e for e in hit if p.get("q") and e["tags"].get("wikidata") == p["q"]]
    if any(GONE.match(t) for e in exact or hit for t in tags(e)): return "closed or gone on the map"
    seen = [t for e in hit for t in tags(e)]
    if theme != "cafe" and not any(VISIT.match(t) for t in seen): return "not a place to visit on the map"
    want = FITS.get(theme)
    if want and not any(want.match(t) for t in seen): return f"map does not call it a {theme} place"
    return ""


def around(p):
    at = f"(around:{SAME_SPOT},{p['lat']},{p['lng']})"
    exact = f"nwr{at}[\"wikidata\"=\"{p['q']}\"];" if p.get("q") else ""
    return exact + f"nwr{at}[\"name\"][~\"^(tourism|historic|leisure|natural|man_made|heritage|building|amenity|place|bridge|shop)$\"~\".\"];"


def places(ps, theme):
    """(geçenler, [(ad, sebep)])"""
    ok, out = [], []
    for part in chunks(ps, 10):
        els = ask("[out:json][timeout:90];(" + "".join(around(p) for p in part) + ");out tags center;")
        for p in part:
            def near(e):
                c = e.get("center") or e
                return "lat" in c and dist(p["lat"], p["lng"], c["lat"], c["lon"]) <= (3000 if e.get("type") != "node" else SAME_SPOT + 50)   # büyük parkın ortası uzak olabilir
            why = place(p, theme, [e for e in els if near(e)])
            if why: out.append((p["name"], why))
            else: ok.append(p)
        time.sleep(2)
    return ok, out


# ---------- Tur ----------
# Bir yürüyüş tek sayfada durur, İngilizce sayfada Türkçe sözcük kalmaz (Kasım'daki eski rotalarda ikisi de olmuştu; tests/test_routes.py onlara da bakar)
TURKISH = re.compile(r"\b(m[üu]zesi|müze|botanik|bah[çc]e(si)?|kolezyum|bazilika(s[ıi])?|katedral(i)?|sahili|[çc]evresi|k[ıi]z[ıi]l|meydan[ıi]|[şs]ehir|merkez(i)?|sanat|tepesi"
                     r"|k[öo]pr[üu](s[üu])?|kilise(si)?|saray[ıi]|kalesi|tarih[iî]|yap[ıi]|gotik)\b", re.I)
SPEAKS = {"TR", "CY", "AZ"}      # bu ülkelerde yerin kendi adı Türkçe olabilir


def same_walk(a, b):
    """İki durak listesi [(lat, lng)] aynı yürüyüş mü? Beş duraktan dördü iki yönde de aynı noktadaysa evet."""
    def share(x, y): return sum(any(dist(*p, *q) < 150 for q in y) for p in x) / len(x)
    return bool(a and b) and min(share(a, b), share(b, a)) >= 0.8


def spots(t): return [(s["lat"], s["lng"]) for d in t["days"] for s in d["stops"]]


def twin(t, others):
    """Aynı şehirde aynı yürüyüşü anlatan başka tur var mı?"""
    hit = next((o for o in others if o["city"] == t["city"] and same_walk(spots(t), spots(o))), None)
    return [f"same walk as {hit['h1']}"] if hit else []


def off_path(pts, lat, lng):
    best = 1e9
    k = max(0.2, math.cos(math.radians(lat)))
    for a, b in zip(pts, pts[1:]):
        ax, ay, bx, by, px, py = a[1] * k, a[0], b[1] * k, b[0], lng * k, lat
        den = (bx - ax) ** 2 + (by - ay) ** 2
        t = max(0, min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / den)) if den else 0
        best = min(best, dist(lat, lng, ay + t * (by - ay), (ax + t * (bx - ax)) / k))
    return best


def tour(t, city):
    """Bitmiş turun sorunları. Boş liste = yayınlanabilir."""
    bad = []
    days = t.get("days") or []
    if not 2 <= len(days) <= 3: bad.append(f"{len(days)} days")
    if t.get("city") != city["id"]: bad.append("belongs to another city")
    if not (t.get("gate") or {}).get("stops"): bad.append("stops were never checked on the map")
    if not (t.get("gate") or {}).get("foot"): bad.append("never checked for ferries")
    if city.get("country") not in SPEAKS:
        for x in [t.get("h1") or ""] + [s["name"] for d in days for s in d["stops"]]:
            if TURKISH.search(x): bad.append(f"Turkish word left in: {x}")
    seen = []
    for i, d in enumerate(days, 1):
        say = lambda w: bad.append(f"day {i}: {w}")
        ss, pts, legs = d["stops"], d["pts"], d["legs"]
        if not 4 <= len(ss) <= 6: say(f"{len(ss)} stops")
        if len(legs) != len(ss) - 1 or len(pts) < 10: say("walk is incomplete"); continue
        real = sum(dist(*a, *b) for a, b in zip(pts, pts[1:]))
        if real > DAY_KM * 1000: say(f"{real / 1000:.0f} km is too long to walk")
        if abs(real - d["km"] * 1000) > 0.1 * real + 200: say(f"says {d['km']} km, the line is {real / 1000:.1f} km")
        if max(l["m"] for l in legs) > LEG_KM * 1000: say(f"{max(l['m'] for l in legs) / 1000:.1f} km between two stops")
        if max(dist(*a, *b) for a, b in zip(pts, pts[1:])) > MAX_STRAIGHT: say("the line crosses water or jumps")
        for a, b, l in zip(ss, ss[1:], legs):
            straight = dist(a["lat"], a["lng"], b["lat"], b["lng"])
            if l["m"] > 3 * straight + 600: say(f"long detour from {a['name']} to {b['name']}")
            pace = l["m"] / max(1, l["min"]) / 1000 * 60
            if not (3 <= pace <= 5.7 if l["m"] >= 600 else 2 <= pace <= 9): say(f"{a['name']} to {b['name']} is not at walking pace")      # vapur, teleferik
        for s in ss:
            if not (city["min_lat"] <= s["lat"] <= city["max_lat"] and city["min_lng"] <= s["lng"] <= city["max_lng"]): say(f"{s['name']} is outside the city")
            if off_path(pts, s["lat"], s["lng"]) > OFF_STOP: say(f"{s['name']} is off the walk")
            if max(dist(s["lat"], s["lng"], x["lat"], x["lng"]) for x in ss) > SPREAD: say(f"{s['name']} is far from the others")
            if len(s["name"]) < 2 or len(s["text"]) < 40: say("a stop without a name or text")
            if any(s["name"] == x["name"] or dist(s["lat"], s["lng"], x["lat"], x["lng"]) < 30 for x in seen): say(f"{s['name']} comes twice")
            seen.append(s)
        for b in d["breaks"] + d["cafes"] + d["ads"]:
            if off_path(pts, b["lat"], b["lng"]) > OFF_WC: say(f"{b['name']} is far from the walk")
        if d["wc_total"] < 1 or not any(b["kind"] == "public" for b in d["breaks"]): say("no public toilet")
    return list(dict.fromkeys(bad))


def published(tours, cities):
    """Sayfa üretiminde son süzgeç: yalnız açık şehrin, denetimden geçen turu."""
    home = {c["id"]: c for c in cities if c.get("active", True)}
    out = []
    for t in tours:
        if t["city"] not in home: continue
        bad = tour(t, home[t["city"]]) or twin(t, out)
        if bad: print(f"tour kept off the site: {t.get('h1')}: {'; '.join(bad[:4])}")
        else: out.append(t)
    return out


# ---------- Şehir ----------
def city_problems(x, voy, ent, iso, nodes, cities):
    """voy: Wikivoyage noktası (lat, lng); ent: Wikidata maddesi; iso: noktanın haritadaki ülke kodları; nodes: çevredeki yerleşim noktaları."""
    bad = []
    lat, lng = voy
    base = re.split(r"[,(]", x["t"])[0].strip()
    if not (x["min_lat"] < lat < x["max_lat"] and x["min_lng"] < lng < x["max_lng"]): bad.append("center is outside its own area")
    if max(dist(x["min_lat"], lng, x["max_lat"], lng), dist(lat, x["min_lng"], lat, x["max_lng"])) > BOX_KM * 1000: bad.append("area is too big")
    p = claim_ids(ent, "P625")[:1]
    if not p or dist(lat, lng, p[0]["latitude"], p[0]["longitude"]) > 15000: bad.append("Wikidata has it somewhere else")
    if x["country"] not in iso: bad.append(f"map says country {'/'.join(sorted(iso)) or 'unknown'}, not {x['country']}")
    if not any((e.get("tags") or {}).get("wikidata") == ent.get("id") or any(same_name(base, n) for n in names(e)) for e in nodes): bad.append("no city with this name there on the map")
    if x["toilets"] < MIN_WC or x["center"] < MIN_WC_CENTER: bad.append("not enough toilets")
    for c in cities:
        if c["id"] == x["id"] or slugify(c["name"]) == slugify(x["name"]): bad.append("already on the site")
        elif min(x["max_lat"], c["max_lat"]) - max(x["min_lat"], c["min_lat"]) > 0.002 and min(x["max_lng"], c["max_lng"]) - max(x["min_lng"], c["min_lng"]) > 0.002: bad.append(f"overlaps {c['name']}")
    return bad


def city(x, cities):
    pages, _ = wiki(VOY, prop="coordinates|pageprops", ppprop="wikibase_item", redirects="1", titles=x["t"])
    pg = next(iter(pages.values()), {})
    q = (pg.get("pageprops") or {}).get("wikibase_item")
    if not q: return ["no guide page with this name"]
    ent = entities([q], "claims").get(q, {})
    co = (pg.get("coordinates") or [None])[0]
    wd = claim_ids(ent, "P625")[:1]
    if not co and not wd: return ["no coordinates"]
    lat, lng = (co["lat"], co["lon"]) if co else (wd[0]["latitude"], wd[0]["longitude"])
    els = ask(f"[out:json][timeout:60];is_in({lat},{lng})->.a;area.a[\"ISO3166-1\"];out tags;node(around:12000,{lat},{lng})[\"place\"~\"^(city|town)$\"];out tags center;")
    iso = {e["tags"]["ISO3166-1"] for e in els if e.get("type") == "area"}
    time.sleep(2)
    return city_problems(x, (lat, lng), ent, iso, [e for e in els if e.get("type") == "node"], cities)
