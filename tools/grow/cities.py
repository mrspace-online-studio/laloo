"""Yeni şehir bulucu.
Sıra: 1) ziyaretçilerin sitede arayıp bulamadığı şehirler, 2) gezginlerin Wikivoyage'da en çok okuduğu şehirler;
az şehrimiz olan ülkeler öne geçer. Bir şehir ancak yeterince gerçek umumi tuvaleti varsa açılır.
Aday havuzu bitmez: önce ~1.000 iyi yazılmış turistik şehir, sonra 8.500 şehirlik ikinci halka."""
import math, os, re, time, urllib.parse
from datetime import date, datetime, timedelta, timezone

from . import gate
from .common import (DRY, ROOT, VOY, WD, chunks, claim_ids, dist, entities, http, load, overpass, save, sb, sb_all, slugify, wiki)

HALF = 0.11                 # kutu yarısı (derece enlem, ~12 km); eski 186 şehirle aynı ölçü
MIN_TOILETS = 15            # kutuda en az umumi tuvalet
MIN_CENTER = 4              # merkeze 2 km içinde en az
RETRY_DAYS = 120            # yetersiz çıkan şehir bu kadar gün sonra yeniden denenir (OSM büyür)
QUEUE = 12                  # önceden kontrol edilip hazır bekleyen şehir
SCORE_MINUTES = float(os.environ.get("SCORE_MINUTES", "6"))
MAX_CITIES = int(os.environ.get("MAX_CITIES", "900"))   # ücretsiz veritabanı sınırı (500 MB) için emniyet
GOOD = ("Star cities", "Guide cities", "Usable cities", "Huge city articles")
AVOID = {"AF", "BF", "CF", "HT", "IQ", "IR", "KP", "LY", "ML", "NE", "SD", "SO", "SS", "SY", "UA", "YE"}   # şu an gezi uyarısı olan ülkeler
RESERVED = {"cities", "admin", "about", "assets", "blog", "hosts", "join", "no-scrape", "rate", "routes", "sss", "stories",
            "team", "tour", "tools", "tests", "en", "es", "de", "fr", "tr"}


def month_back(n):
    d = date.today().replace(day=1)
    for _ in range(n): d = (d - timedelta(days=1)).replace(day=1)
    return d


def top_views():
    """Son 3 tam ayın en çok okunan Wikivoyage sayfaları; ortanca değer tek aylık sıçramaları eler."""
    seen = {}
    for n in (1, 2, 3):
        m = month_back(n)
        try:
            d = http(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikivoyage/all-access/{m.year}/{m.month:02d}/all-days")
        except Exception as e:
            print("  top views", m, e); continue
        for a in d["items"][0]["articles"]: seen.setdefault(a["article"].replace("_", " "), []).append(a["views"])
    return {t: (sorted(v)[1] if len(v) == 3 else 0) for t, v in seen.items() if ":" not in t and "/" not in t}


def members(cat):
    out, cont = [], {}
    while True:
        d = http(VOY, urllib.parse.urlencode({"action": "query", "format": "json", "list": "categorymembers", "cmtitle": "Category:" + cat,
                                              "cmnamespace": "0", "cmlimit": "500", **cont}).encode())
        out += [m["title"] for m in d["query"]["categorymembers"]]
        if "continue" not in d: return out
        cont = d["continue"]


def views60(titles):
    """Listede olmayan sayfalar için son 60 günlük okunma, aylığa bölünmüş."""
    out = {}
    for part in chunks(titles, 50):
        try: pages, _ = wiki(VOY, prop="pageviews", pvipdays="60", titles="|".join(part))
        except Exception as e: print("  pageviews", e); continue
        for t, p in pages.items(): out[t] = sum(v or 0 for v in (p.get("pageviews") or {}).values()) // 2
        time.sleep(0.2)
    return out


def describe(titles, views):
    """Başlıklar -> şehir adayları (tür, konum, ülke)."""
    pages, redirects = {}, {}
    for part in chunks(titles, 50):
        p, r = wiki(VOY, prop="categories|coordinates|pageprops", ppprop="wikibase_item|disambiguation", redirects="1", cllimit="500", colimit="500",
                    clcategories="|".join("Category:" + c for c in GOOD + ("Has warning box", "UNESCO World Heritage Sites", "Previous Destinations of the month")), titles="|".join(part))
        pages.update(p); redirects.update(r)
        time.sleep(0.2)
    rows = []
    for t, p in pages.items():
        cats = {c["title"].split(":", 1)[1] for c in p.get("categories", [])}
        q = (p.get("pageprops") or {}).get("wikibase_item")
        if "/" in t or not q or not cats & set(GOOD) or "Has warning box" in cats: continue
        co = (p.get("coordinates") or [None])[0]
        rows.append({"t": t, "q": q, "lat": co and co["lat"], "lng": co and co["lon"], "v": views.get(t, 0),
                     "b": round((1.5 if "UNESCO World Heritage Sites" in cats else 1) * (1.2 if "Previous Destinations of the month" in cats else 1)
                                * (1.2 if cats & {"Star cities", "Guide cities"} else 1), 2)})
    ents = entities([r["q"] for r in rows], "claims|sitelinks")
    land = entities([c for e in ents.values() for c in claim_ids(e, "P17")[:1]], "claims")
    out = []
    for r in rows:
        e = ents.get(r["q"], {})
        c = claim_ids(e, "P17")[:1]
        cc = claim_ids(land.get(c[0], {}), "P297")[:1] if c else []
        if r["lat"] is None:
            p = claim_ids(e, "P625")[:1]
            if not p: continue
            r["lat"], r["lng"] = p[0]["latitude"], p[0]["longitude"]
        if not cc or cc[0] in AVOID: continue
        r["cc"] = cc[0]
        r["l"] = sum(1 for k in e.get("sitelinks", {}) if k.endswith("wikivoyage"))    # kaç dilde gezi rehberi var
        r["lat"], r["lng"] = round(r["lat"], 4), round(r["lng"], 4)
        out.append(r)
    return out, redirects


def pool(state):
    """Aylık yenilenen aday havuzu. İyi yazılmış şehirler azalınca ikinci halka (Usable cities) eklenir."""
    p = load("pool.json", {})
    fresh = p.get("built") and date.fromisoformat(p["built"]) > date.today() - timedelta(days=30)
    if fresh and not state.get("widen"): return p["cities"]
    wide = bool(state.pop("widen", False) or p.get("wide"))
    views = top_views()
    if not views and p: return p["cities"]
    names = set(views)
    extra = members("Star cities") + members("Guide cities") + (members("Usable cities") if wide else [])
    names |= set(extra)
    views.update(views60([t for t in names if not views.get(t)]))      # 3 ayın üçünde de listede olmayanın gerçek okunması
    rows, _ = describe(sorted(names), views)
    score = {r["t"]: r["s"] for r in p.get("cities", []) if r.get("s") is not None}      # gezi yeri puanı ayda bir değişmez
    for r in rows:
        if r["t"] in score: r["s"] = score[r["t"]]
    rows.sort(key=lambda r: -r["v"])
    save("pool.json", {"built": date.today().isoformat(), "wide": wide, "cities": rows}, compact=True)
    print(f"Pool: {len(rows)} cities (wide={wide})")
    return rows


def searched(cities):
    """Ziyaretçilerin arayıp kapsam dışı kaldığı yerler: {Wikivoyage başlığı: (aday, kaç farklı ziyaretçi)}."""
    since = (datetime.now(timezone.utc) - timedelta(days=180)).strftime("%Y-%m-%dT%H:%M:%SZ")
    try: ev = sb_all(f"events?select=target,device&type=eq.search&target=not.is.null&created_at=gt.{since}&order=id")
    except Exception as e: print("  searches unavailable", e); return {}
    who = {}
    for x in ev:
        t = re.sub(r"\s+", " ", x["target"]).strip()
        if 3 <= len(t) <= 60 and "|" not in t: who.setdefault(t[:1].upper() + t[1:], set()).add(x["device"])
    if not who: return {}
    rows, red = describe(list(who), {})
    seen = views60([r["t"] for r in rows])
    for r in rows: r["v"] = seen.get(r["t"], 0)
    out = {}
    for t, dev in who.items():
        for _ in range(3): t = red.get(t, t)
        r = next((r for r in rows if r["t"] == t), None)
        if r and not any(c["min_lat"] <= r["lat"] <= c["max_lat"] and c["min_lng"] <= r["lng"] <= c["max_lng"] for c in cities):
            old = out.get(t)
            out[t] = (r, dev | (old[1] if old else set()))
    return {t: (r, len(d)) for t, (r, d) in out.items()}


def fit_box(lat, lng, cities):
    """Mevcut şehir kutularına taşmayan kutu. Merkezi başka şehrin dibindeyse None."""
    w = HALF / max(0.2, math.cos(math.radians(lat)))
    b = [lat - HALF, lng - w, lat + HALF, lng + w]
    for c in cities:
        if not (b[0] < c["max_lat"] and c["min_lat"] < b[2] and b[1] < c["max_lng"] and c["min_lng"] < b[3]): continue
        cuts = [(c["max_lat"], 0, lat - c["max_lat"], HALF), (c["min_lat"], 2, c["min_lat"] - lat, HALF),
                (c["max_lng"], 1, lng - c["max_lng"], w), (c["min_lng"], 3, c["min_lng"] - lng, w)]
        val, side, room, full = max(cuts, key=lambda x: x[2] / x[3])      # merkeze en çok yer bırakan kenardan kes
        if room < full * 0.4: return None, c["id"]
        b[side] = val
    return [round(x, 3) for x in b], None


def toilets(box, lat, lng):
    q = (f"[out:json][timeout:90];nwr[\"amenity\"=\"toilets\"][\"access\"!~\"^(private|no)$\"]({box[0]},{box[1]},{box[2]},{box[3]});out center;")
    els = overpass(q)
    if els is None: return None
    pts = {(round(e.get("lat") or e["center"]["lat"], 5), round(e.get("lon") or e["center"]["lon"], 5)) for e in els if "lat" in e or "center" in e}
    return len(pts), sum(1 for a, o in pts if dist(lat, lng, a, o) <= 2000)


def display_name(title):
    return re.sub(r"\s*\(([^)]+)\)", r", \1", re.sub(r"\s*\((city|town)\)", "", title))


# Gezilecek yer sayılan Wikidata türleri (müze, saray, kale, katedral, tapınak, meydan, anıt, park, köprü...)
SIGHTS = ("Q570116 Q33506 Q207694 Q17431399 Q2772772 Q588140 Q16735822 Q23413 Q16560 Q57831 Q751876 Q1785071 Q16970 Q2977 Q56242215 Q120560 Q163687 Q32815 "
          "Q44539 Q5393308 Q845945 Q697295 Q34627 Q44613 Q160742 Q839954 Q4989906 Q575759 Q179700 Q12280 Q12518 Q1440300 Q22698 Q167346 Q174782 Q483453 "
          "Q54831 Q24354 Q153562 Q43501 Q2281788 Q82117 Q57821 Q570600 Q381885 Q162875 Q109607 Q9259 Q40080 Q2319498 Q11303 Q35509 Q34038 Q8502").split()


def sights(r):
    """Şehrin 5 km çevresindeki en ünlü 15 gezi yerinin puanı (kaç dilde Vikipedi maddesi var, toplamı)."""
    q = ('SELECT (SUM(?s) AS ?n) WHERE { { SELECT ?i (MAX(?k) AS ?s) WHERE { SERVICE wikibase:around { ?i wdt:P625 ?p . bd:serviceParam wikibase:center "Point(%s %s)"^^geo:wktLiteral ; '
         'wikibase:radius "5" . } ?i wikibase:sitelinks ?k . FILTER(?k >= 8) ?i wdt:P31 ?t . VALUES ?t { %s } } GROUP BY ?i ORDER BY DESC(?s) LIMIT 15 } }'
         % (r["lng"], r["lat"], " ".join("wd:" + x for x in SIGHTS)))
    try:
        d = http("https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q, "format": "json"}), timeout=70, tries=2)
        return int(float((d["results"]["bindings"] or [{}])[0].get("n", {}).get("value", 0)))
    except Exception as e:
        print("  sights", r["t"], e); return None


def rank(r, in_country):
    """Ünlü gezi yerleri x gezginlerin okuması (kaç dilde rehberi olduğu dahil), ülkedeki şehir sayımıza göre kısılmış.
    Ziyaretçilerin sitede arayıp bulamadığı şehir öne geçer."""
    read = (r["v"] + 20) ** 0.4 * (1 + r["l"] / 10) * r.get("b", 1)
    return (r.get("s") or 0) ** 1.4 * read / (1 + in_country / 8) * (1 + 2 * min(2, r.get("asked") or 0))


def clean(state, cities):
    """Açılmış şehir kuyrukta kalmasın (önceki koşu yarıda kaldıysa da)."""
    have = {c["id"] for c in cities}
    state["queue"] = [x for x in state.get("queue", []) if x["id"] not in have]


def refill(state, cities):
    """Hazır kuyruğunu doldurur."""
    queue = state.setdefault("queue", [])
    rejected = state.setdefault("rejected", {})
    limit = (date.today() - timedelta(days=RETRY_DAYS)).isoformat()
    taken_ids = {c["id"] for c in cities} | {x["id"] for x in queue}
    taken_slugs = {slugify(c["name"]) for c in cities} | {slugify(x["name"]) for x in queue}
    boxes = list(cities) + queue
    count = {}
    for c in boxes: count[c["country"]] = count.get(c["country"], 0) + 1
    asked = searched(cities)
    rows = {r["t"]: dict(r) for r in pool(state)}
    for t, (r, n) in asked.items(): rows.setdefault(t, dict(r)); rows[t]["asked"] = n
    done = {x["t"] for x in queue}
    todo = [r for t, r in rows.items() if t not in done and not (t in rejected and rejected[t][0] > limit)]
    inside = lambda r: any(c["min_lat"] <= r["lat"] <= c["max_lat"] and c["min_lng"] <= r["lng"] <= c["max_lng"] for c in boxes)
    todo = [r for r in todo if not inside(r)]                     # zaten haritada olan
    # Gezi yeri puanı aylık havuzda saklanır; her koşuda en umutlu 150 adaydan eksik olanlar, süre yettiğince tamamlanır
    todo.sort(key=lambda r: -(r["v"] + 5) * (1 + r["l"] / 5) * r.get("b", 1) * (1 + 9 * bool(r.get("asked"))))
    known = {r["t"]: r for r in load("pool.json", {}).get("cities", [])}
    fresh = [r for r in todo[:150] if r.get("s") is None]
    start = time.time()
    for r in fresh:
        if time.time() - start > SCORE_MINUTES * 60: break
        r["s"] = sights(r)
        if r["t"] in known: known[r["t"]]["s"] = r["s"]
        time.sleep(0.5)
    if fresh:
        p = load("pool.json", {}); p["cities"] = list(known.values()); save("pool.json", p, compact=True)
        print(f"  sight scores: {sum(1 for r in fresh if r.get('s') is not None)} of {len(fresh)} in {time.time() - start:.0f} s")
    todo = [r for r in todo if r.get("s")]
    tries = 0
    while len(queue) < QUEUE and todo and tries < 40:
        todo.sort(key=lambda r: -rank(r, count.get(r["cc"], 0)))
        r = todo.pop(0)
        name = display_name(r["t"]); slug = slugify(name)
        def no(why): rejected[r["t"]] = [date.today().isoformat(), why]; print(f"  - {r['t']}: {why}")
        if inside(r): continue
        if slug in taken_ids or slug in taken_slugs or slug in RESERVED or not slug: no("name taken"); continue
        box, near = fit_box(r["lat"], r["lng"], boxes)
        if not box: no(f"already covered by {near}"); continue
        tries += 1
        n = toilets(box, r["lat"], r["lng"])
        time.sleep(3)
        if n is None: print("  overpass is down, stopping"); break
        if n[0] < MIN_TOILETS or n[1] < MIN_CENTER: no(f"not enough toilets yet ({n[0]} in city, {n[1]} in center)"); continue
        item = {"id": slug, "t": r["t"], "name": name, "country": r["cc"], "min_lat": box[0], "min_lng": box[1], "max_lat": box[2],
                "max_lng": box[3], "toilets": n[0], "center": n[1], "asked": r.get("asked", 0), "views": r["v"],
                "checked": date.today().isoformat()}
        queue.append(item); boxes.append(item); taken_ids.add(slug); taken_slugs.add(slug)
        count[r["cc"]] = count.get(r["cc"], 0) + 1
        print(f"  + {name} ({r['cc']}): {n[0]} toilets, {n[1]} in center" + (f", searched by {r['asked']} visitors" if r.get("asked") else ""))
    if len(todo) < 40 and len(fresh) < 40: state["widen"] = True     # havuz azaldı: sonraki koşu ikinci halkayı ekler
    return queue


def open_cities(state, cities, n):
    """Kuyruğun başındaki n şehri açar. build.py aynı koşuda tuvaletlerini çeker ve sayfalarını yazar."""
    clean(state, cities)
    room = MAX_CITIES - len(cities)
    if room <= 0: raise RuntimeError(f"city limit reached ({MAX_CITIES}); check the database size, then raise MAX_CITIES")
    opened, left, unsure = [], [], 0
    for x in state.get("queue", []):
        if len(opened) >= min(n, room) or unsure >= 2: left.append(x); continue           # harita servisi kapalıysa uğraşma, sonraki koşu
        try: bad = gate.city(x, cities + opened)
        except Exception as e: print(f"  ! {x['name']} could not be checked, not opened: {e}"); left.append(x); unsure += 1; continue     # denetlenemeyen açılmaz
        if bad:
            print(f"  x {x['name']} kept off the site: {'; '.join(bad)}")
            state.setdefault("rejected", {})[x["t"]] = [date.today().isoformat(), "gate: " + "; ".join(bad)]
            continue
        row = {k: x[k] for k in ("id", "name", "country", "min_lat", "min_lng", "max_lat", "max_lng")}
        if not DRY: sb("cities?on_conflict=id", "POST", [dict(row, active=True)], "resolution=ignore-duplicates,return=minimal")
        opened.append(x)
        print(f"  opened {x['name']} ({x['country']})")
    if not DRY:
        state["queue"] = left
        state.setdefault("opened", []).extend({"id": x["id"], "name": x["name"], "country": x["country"], "date": date.today().isoformat()} for x in opened)
    return opened
