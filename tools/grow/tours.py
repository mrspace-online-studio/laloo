"""Rota kurucu: 2-3 günlük temalı yürüyüş turları.
Yerler ve anlatım Wikivoyage'dan (CC BY-SA, sayfada kaynak gösterilir), tuvalet ve su Laloo verisinden (OpenStreetMap),
yürüyüş yolu ve süresi FOSSGIS yaya yönlendiricisinden gelir. Kaynakta olmayan saat, ücret ya da iddia yazılmaz."""
import difflib, html, itertools, json, math, os, re, time, urllib.parse
from datetime import date, datetime, timedelta, timezone

from . import gate
from .common import DATA, VOY, chunks, claim_ids, dist, entities, http, load, save, sb_all, slugify, wiki

FOOT = "https://routing.openstreetmap.de/routed-foot/route/v1/driving/"
NEAR = 300            # tuvalet/su yoldan en çok bu kadar uzak (metre); yakın olan tercih edilir
MAX_GAP = 4500        # günde tuvaletsiz en uzun yürüyüş
MAX_LEG = 3000        # iki durak arası en çok
MAX_DAY = 9000        # günlük yürüyüş en çok
MIN_DAY = 4           # günde en az durak
MAX_STOPS = 6
TITLES = {"nyc": "Manhattan", "la": "Los Angeles", "bay": "San Francisco", "bali": "Kuta (Bali)", "tenerife": "Puerto de la Cruz",
          "quebec": "Quebec City", "washington": "Washington, D.C.", "st-petersburg": "Saint Petersburg", "krabi": "Ao Nang",
          "cappadocia": "Göreme", "phuket": "Patong", "penang": "George Town (Malaysia)", "rio": "Rio de Janeiro", "da-nang": "Hoi An",
          "sharm": "Sharm el-Sheikh", "palma": "Palma de Mallorca", "ibiza": "Ibiza (city)", "santorini": "Fira", "corfu": "Corfu (city)",
          "rhodes": "Rhodes (city)", "jeju": "Jeju", "funchal": "Funchal", "mykonos": "Mykonos"}

# tema: (Wikidata türlerinde aranan sözcükler, sayfa adı, başlık kalıbı, açıklama sözcüğü)
THEMES = {
    "museums": (r"museum|art gallery|galleria|pinacotheca", "museums", "{c}'s museums in {n} days", "museums"),
    "old-city": (r"archaeolog|ancient|ruin|castle|palace|fort|city gate|city wall|amphitheat|roman |citadel|triumphal|tomb|mausoleum|historic (district|cent)",
                 "history", "Old {c} in {n} days", "castles, palaces and ruins"),
    "sacred": (r"church|cathedral|basilica|mosque|temple|synagogue|shrine|monastery|abbey|pagoda|chapel", "sacred-places",
               "{c}'s churches and temples in {n} days", "churches and temples"),
    "green": (r"park|garden|hill|beach|bridge|viewpoint|observation|square|fountain|waterfront|lake|island|promenade", "parks-and-views",
              "{c}'s parks, squares and views in {n} days", "parks, squares and views"),
    "landmarks": (r".", "landmarks", "{c} in {n} days: the landmarks on foot", "landmarks"),
}
ORDER = ["landmarks", "museums", "old-city", "green", "sacred"]
SKIP_NAME = re.compile(r"\b(tour|tours|pass|card|bus|tram|airport|station|information|cruise|segway|hop|class|rental|hotel|hostel|festival)\b", re.I)
SKIP_TEXT = re.compile(r"(permanently|temporarily) closed|closed (for|until|since|due|down)|\bis closed\b|been demolished|under (re)?construction|no longer (open|exists)|not open to the public|closed to (the )?(public|visitors)|\b(fuck\w*|shit(ty|s)?|cunts?)\b", re.I)
SKIP_TYPE = re.compile(r"university|embassy|company|sport|stadium|event|festival|human|airline|hotel|cemetery|neighbo|quarter|municipal|district|borough|street|organi[sz]ation|theme park", re.I)
OLD = re.compile(r"amphitheat|ancient|archaeolog|roman|ruin", re.I)      # Kolezyum spor alanı sayılmaz
SPORT = re.compile(r"stadium|sport|football|arena|soccer|baseball|racecourse|convention", re.I)
SOUR = re.compile(r"tourist trap|overpriced|lacklustre|lackluster|mediocre|complain|disappoint|\bscam|\brude\b|not worth (it|the|a )|(best|better) avoided|avoid (this|it)\b", re.I)   # tavsiye edilmeyen yer rotaya girmez
OLD_CAFE = re.compile(r"\b(since|founded|established|opened|dating|dates|open(ed)? in)\b[^.]{0,40}\b(1[5-8]\d\d|19[0-5]\d)\b|\bhistoric(al)? (caf|coffee|bar|pub)", re.I)


# ---------- Wikivoyage listeleri ----------
def templates(text):
    """{{see|...}}, {{do|...}}, {{listing|type=...}} şablonlarını iç içe parantezleri sayarak ayırır."""
    for m in re.finditer(r"\{\{\s*(see|do|eat|drink|listing)\s*\|", text, re.I):
        depth, i = 0, m.start()
        while i < len(text):
            if text.startswith("{{", i): depth += 1; i += 2; continue
            if text.startswith("}}", i):
                depth -= 1; i += 2
                if not depth: break
                continue
            i += 1
        body = text[m.end():i - 2]
        parts, buf, d = [], "", 0
        for ch in re.split(r"(\{\{|\}\}|\[\[|\]\]|\|)", body):
            if ch in ("{{", "[["): d += 1
            elif ch in ("}}", "]]"): d -= 1
            if ch == "|" and d == 0: parts.append(buf); buf = ""
            else: buf += ch
        parts.append(buf)
        f = {}
        for p in parts:
            k, eq, v = p.partition("=")
            if eq: f[k.strip().lower()] = v.strip()
        f["_type"] = (f.get("type") if m.group(1).lower() == "listing" else m.group(1)).lower() if (f.get("type") or m.group(1).lower() != "listing") else ""
        yield f


def plain(s):
    """Viki işaretlerini düz metne çevirir."""
    s = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref.*?</ref>", "", s or "", flags=re.S)
    s = re.sub(r"\{\{\s*(?:convert|cvt)\s*\|\s*([\d.,]+)\s*\|\s*([\w²]+)[^{}]*\}\}", r"\1 \2", s, flags=re.I)
    s = re.sub(r"\{\{\s*(?:km|m|ft|mi|mile|kg)\s*\|\s*([\d.,]+)[^{}]*\}\}", r"\1", s, flags=re.I)
    s = re.sub(r"\{\{\s*(?:lang|transl)[^|{}]*\|(?:[^|{}]*\|)?([^|{}]*)\}\}", r"\1", s, flags=re.I)
    for _ in range(3): s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:File|Image):[^\]]*\]\]", "", s, flags=re.I)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[https?://\S+\s+([^\]]+)\]", r"\1", s)
    s = re.sub(r"\[?https?://\S+\]?", "", s)
    s = re.sub(r"'{2,}|<[^>]+>|__\w+__", "", s)
    s = re.sub(r"\s*—\s*", ", ", html.unescape(s)).replace("\xa0", " ").replace("–", "-")
    s = re.sub(r"\(\s*[,;]?\s*\)", "", s)
    s = s.strip(" ,;.") if len(s) < 2 else s.strip()
    s = s[:1].upper() + s[1:]
    return re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s+", " ", s)).strip(" ,;")


def short(text, lo=90, hi=330):
    """Baştan bir iki tam cümle. Yarım cümle bırakmaz."""
    sents = re.split(r"(?<=[a-z0-9)\"'%][.!?])(?<!\bSt\.)(?<!\bMt\.)(?<!\bDr\.)(?<!\bNo\.)(?<!\bca\.)\s+(?=[A-Z0-9\"'(])", text)
    out = ""
    for s in sents:
        s = s.strip()
        if s and s[-1] not in ".!?": s += "."
        if out and len(out) + len(s) > hi: break
        out = (out + " " + s).strip()
        if len(out) >= lo: break
    if out.count("(") > out.count(")"): out = out[:out.rfind("(")].rstrip(" ,;") + "."      # yarım parantez
    return out if 40 <= len(out) <= hi + 120 else ""


def closed(p):
    """Kapalı/tadilatta notu yerin kendisi içinse atla (metnin başı ya da saat alanı); "üst galeri kapalı" gibi ayrıntı saymaz."""
    return bool(SKIP_TEXT.search(short(p["text"]) + " " + p["hours"][:60]) or re.match(r"\s*(currently |temporarily )?closed\b", p["hours"], re.I))


def listings(title):
    """Şehrin ve semt sayfalarının koordinatlı yerleri."""
    d = http(VOY + "?action=query&format=json&list=allpages&aplimit=500&apprefix=" + urllib.parse.quote(title + "/"))
    subs = [p["title"] for p in d["query"]["allpages"]]
    out, seen = [], set()                       # New York'un semtleri yönlendirme sayfasıdır (Manhattan/Midtown): asıl sayfa bir kez okunur
    week = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for t in [title] + subs:
        # Bir hafta önceki sürüm: bozuk ya da kötü niyetli düzenleme olduysa gönüllüler o sürede geri almış olur
        d = http(VOY + "?" + urllib.parse.urlencode({"action": "query", "format": "json", "formatversion": "2", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                                                     "rvlimit": "1", "rvstart": week, "redirects": "1", "titles": t}))
        for p in d["query"]["pages"]:
            if not p.get("revisions") or p["title"] in seen: continue
            seen.add(p["title"])
            for f in templates(p["revisions"][0]["slots"]["main"]["content"]):
                try: lat, lng = float(f["lat"]), float(f["long"])
                except (KeyError, ValueError): continue
                name = plain(f.get("name"))
                if name: out.append({"name": name, "lat": lat, "lng": lng, "type": f["_type"], "text": plain(f.get("content")), "address": plain(f.get("address")),
                                     "hours": plain(f.get("hours")), "price": plain(f.get("price")), "edit": f.get("lastedit", ""), "q": f.get("wikidata", "").strip(), "wp": plain(f.get("wikipedia")),
                                     "src": p["title"]})
        time.sleep(0.1)
    return out


def rate(places):
    """Ün puanı: kaç dilde Vikipedi maddesi var. Türler Wikidata'dan. Kimliği yazılmamış yer Vikipedi adından bulunur."""
    for part in chunks([p for p in places if not re.fullmatch(r"Q\d+", p["q"])], 50):
        ask = {(p["wp"] or p["name"]): p for p in part}
        pages, red = wiki("https://en.wikipedia.org/w/api.php", prop="pageprops|coordinates", ppprop="wikibase_item", redirects="1", colimit="500", titles="|".join(t for t in ask if "|" not in t))
        for t, p in ask.items():
            for _ in range(3): t = red.get(t, t)
            g = pages.get(t) or {}
            co = (g.get("coordinates") or [None])[0]
            if co and dist(co["lat"], co["lon"], p["lat"], p["lng"]) < 1500: p["q"] = (g.get("pageprops") or {}).get("wikibase_item", "")   # aynı adlı başka yer değil
    ents = entities([p["q"] for p in places if re.fullmatch(r"Q\d+", p["q"])], "claims|sitelinks")
    kinds = entities({k for e in ents.values() for k in claim_ids(e, "P31") if isinstance(k, str)}, "labels")
    lab = lambda k: ((kinds.get(k) or {}).get("labels") or {}).get("en", {}).get("value", "")
    out = {}
    for p in places:
        e = ents.get(p["q"])
        if not e: continue
        if claim_ids(e, "P576") : continue                                           # yıkılmış / kapanmış
        p["fame"] = sum(1 for k in e.get("sitelinks", {}) if k.endswith("wiki") and k != "commonswiki")
        p["wd"] = next((v for v in claim_ids(e, "P625") if isinstance(v, dict)), None)      # bağımsız konum: kapıda karşılaştırılır
        p["kinds"] = [lab(k) for k in claim_ids(e, "P31") if isinstance(k, str) and lab(k)]
        old = out.get(p["q"])
        if not old or len(p["text"]) > len(old["text"]): out[p["q"]] = p              # aynı yer iki sayfada: uzun anlatım kalsın
    return list(out.values())


def twins(ps):
    """Aynı yerin iki yazılışı (Museo Capitolino / Musei Capitolini) tek durak sayılır; daha ünlüsü kalır."""
    out = []
    for p in sorted(ps, key=lambda p: -p["fame"]):
        if not any(dist(p["lat"], p["lng"], x["lat"], x["lng"]) < 300 and difflib.SequenceMatcher(None, p["name"].lower(), x["name"].lower()).ratio() > 0.8 for x in out): out.append(p)
    return out


def kind_label(kinds, name=""):
    """Kartta görünen kısa tür adı; route_page.py simgeleri bu sözcüklerden seçer. Yerin kendi adı önce gelir (Zeyrek Mosque kilise yazılmaz)."""
    words = ["museum", "gallery", "cathedral", "basilica", "church", "mosque", "synagogue", "shrine", "temple", "castle", "palace", "fort", "bridge",
             "garden", "park", "square", "fountain", "market", "tower", "beach", "monument", "memorial", "library", "theatre", "opera", "zoo", "aquarium",
             "amphitheatre", "archaeological site", "city gate", "hill", "viewpoint", "tomb", "skyscraper", "cistern", "pagoda", "monastery"]
    own = re.findall(r"[a-z]+", name.lower().split(" of ")[0])
    for w in reversed(own):
        if w in words: return w
    for k in kinds:
        for w in words:
            if w != "archaeological site" and w in k.lower(): return w
    return "archaeological site" if any("archaeological" in k.lower() for k in kinds) else "attraction"


# ---------- Günleri kurma ----------
def best_order(ps):
    def length(o): return sum(dist(a["lat"], a["lng"], b["lat"], b["lng"]) for a, b in zip(o, o[1:]))
    return min((o for o in itertools.permutations(ps) if o[0]["q"] <= o[-1]["q"]), key=length)


def split_days(ps, days=3):
    """En ünlü yerden başlayıp çevresindeki ünlüleri toplar; kalanla ertesi güne geçer."""
    left = sorted(ps, key=lambda p: -p["fame"])
    out = []
    while len(out) < days and len(left) >= MIN_DAY:
        for seed in left[:8]:
            day = [seed]
            while len(day) < MAX_STOPS:
                near = [p for p in left if p not in day and min(dist(p["lat"], p["lng"], x["lat"], x["lng"]) for x in day) <= 1500
                        and dist(p["lat"], p["lng"], seed["lat"], seed["lng"]) <= 2600
                        and min(dist(p["lat"], p["lng"], x["lat"], x["lng"]) for x in day) >= 60]
                if not near: break
                day.append(max(near, key=lambda p: p["fame"] / (1 + min(dist(p["lat"], p["lng"], x["lat"], x["lng"]) for x in day) / 900)))
            if len(day) >= MIN_DAY: break
        else: break
        out.append(list(best_order(day)))
        left = [p for p in left if p not in day]
    return out


def walk(stops):
    """Yaya yolu: çizgi ve ara mesafeler. Yol vapura biniyorsa o ayağın sırası (int), yol yoksa None."""
    co = ";".join(f"{p['lng']:.6f},{p['lat']:.6f}" for p in stops)
    d = http(FOOT + co + "?overview=full&geometries=geojson&steps=true")
    time.sleep(1.2)                                                       # sunucu kuralı: saniyede en çok 1 istek
    if d.get("code") != "Ok": return None
    r = d["routes"][0]
    for i, l in enumerate(r["legs"]):
        if any(s.get("mode") != "walking" for s in l["steps"]): return i
    line = [[round(y, 5), round(x, 5)] for x, y in r["geometry"]["coordinates"]]
    slim = [line[0]]
    for p in line[1:]:
        if dist(*slim[-1], *p) >= 4: slim.append(p)
    return {"pts": slim, "legs": [{"m": round(l["distance"]), "min": max(1, round(l["duration"] / 60))} for l in r["legs"]]}


def along(pts, lat, lng):
    """(yoldan uzaklık, yol başından mesafe)"""
    best, run = (1e9, 0), 0
    for a, b in zip(pts, pts[1:]):
        seg = dist(*a, *b)
        k = max(0.2, math.cos(math.radians(a[0])))
        ax, ay, bx, by, px, py = a[1] * k, a[0], b[1] * k, b[0], lng * k, lat
        den = (bx - ax) ** 2 + (by - ay) ** 2
        t = max(0, min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / den)) if den else 0
        d = dist(lat, lng, ay + t * (by - ay), (ax + t * (bx - ax)) / k)
        if d < best[0]: best = (d, run + t * seg)
        run += seg
    return best


def breaks(pts, places):
    """Yol üstündeki tuvaletlerden günü dengeli bölenleri seçer; en uzun tuvaletsiz aralığı da hesaplar."""
    total = sum(dist(*a, *b) for a, b in zip(pts, pts[1:]))
    near = []
    for p in places:
        off, at = along(pts, p["lat"], p["lng"])
        if off <= NEAR and "closed" not in (p.get("info") or "").lower(): near.append(dict(p, off=round(off / 10) * 10, at=round(at)))
    good = [p for p in near if p["kind"] == "public" and "Customers" not in (p.get("info") or "")]
    marks = sorted([0, total] + [p["at"] for p in good])
    gap = max(b - a for a, b in zip(marks, marks[1:]))
    pick = []
    for target in [total * f for f in ((0.2, 0.5, 0.8) if total > 3000 else (0.33, 0.75))]:
        cand = [p for p in good if all(abs(p["at"] - x["at"]) > 250 for x in pick)]
        if cand: pick.append(min(cand, key=lambda p: abs(p["at"] - target) + p["off"] * 2 - (150 if "Free" in (p.get("info") or "") else 0) - (80 if p["name"] not in ("Public restroom", "Restroom") else 0)))
    water = sorted((p for p in near if p["kind"] == "water" and p["off"] <= 100), key=lambda p: p["off"])[:1]
    return sorted(pick + water, key=lambda p: p["at"]), len(good), round(gap / 50) * 50


def recent(edit):
    return bool(re.match(r"\d{4}", edit)) and int(edit[:4]) >= date.today().year - 2


def build(city, theme, all_places, helpers, sponsors, used):
    """Tek tur. Sağlam çıkmazsa (None, sebep)."""
    words, slug, h1, what = THEMES[theme]
    ps = [dict(p, fame=p["fame"] * (0.3 if p["name"] in used["names"] else 1)) for p in all_places      # şehrin önceki turundaki yer geri plana
          if re.search(words, " | ".join(p["kinds"][:2] + [p["name"]]), re.I) and short(p["text"])]
    if theme == "landmarks": ps = [p for p in ps if p["fame"] >= 6]
    ps = sorted(ps, key=lambda p: -p["fame"])[:40]
    if len(ps) < 2 * MIN_DAY: return None, f"only {len(ps)} good places"
    ps, gone = gate.places(ps, theme)                     # haritada o noktada olmayan, kapalı ya da konuya uymayan yer rotaya hiç girmez
    for name, why in gone: print(f"    left out {name}: {why}")
    if len(ps) < 2 * MIN_DAY: return None, f"only {len(ps)} places passed the map check"
    days, drop = [], []
    for stops in split_days(ps, 7):                       # yedi aday günden kontrolü geçen ilk üçü
        if len(days) == 3: break
        w = walk(stops)
        if isinstance(w, int):                            # vapurla geçilen yerde günü böl, durağı çok olan yakada kal
            stops = max(stops[:w + 1], stops[w + 1:], key=len)
            w = walk(stops) if len(stops) >= MIN_DAY else None
        if not isinstance(w, dict): drop.append("no path on foot"); continue
        m = sum(l["m"] for l in w["legs"])
        if m > MAX_DAY or max(l["m"] for l in w["legs"]) > MAX_LEG: drop.append(f"{m / 1000:.1f} km"); continue
        wc, n_wc, gap = breaks(w["pts"], helpers)
        if not n_wc or gap > MAX_GAP: drop.append("no toilet" if not n_wc else f"{gap} m without a toilet"); continue
        cafes, had = [], {c["name"] for x in days for c in x["cafes"]}
        for p in [p for p in used["cafes"] if p["name"] not in had]:
            off, at = along(w["pts"], p["lat"], p["lng"])
            if off <= 200: cafes.append(dict(name=p["name"], lat=p["lat"], lng=p["lng"], text=short(p["text"], 60, 240), src=p["src"], off=round(off / 10) * 10, at=round(at)))
        cafes = [c for c in cafes if c["text"]][:3]
        if cafes: cafes = gate.places(cafes, "cafe")[0][:1]          # kafe de haritada o noktada olmalı
        ads = []
        for b in sponsors:
            off, at = along(w["pts"], b["lat"], b["lng"])
            if off <= 250: ads.append({"name": b["name"], "lat": b["lat"], "lng": b["lng"], "text": plain(b.get("blurb") or ""), "url": b.get("website"), "off": round(off / 10) * 10, "at": round(at)})
        days.append({"km": round(m / 1000, 1), "min": sum(l["min"] for l in w["legs"]), "pts": w["pts"], "legs": w["legs"], "wc_total": n_wc, "gap": gap,
                     "breaks": [{k: p.get(k) for k in ("kind", "name", "info", "lat", "lng", "off", "at")} for p in wc], "cafes": cafes, "ads": ads[:2],
                     "stops": [{"name": p["name"], "typ": kind_label(p["kinds"], p["name"]), "lat": round(p["lat"], 6), "lng": round(p["lng"], 6), "text": short(p["text"]),
                                "address": p["address"][:80], "hours": p["hours"][:120] if recent(p["edit"]) else "", "price": p["price"][:80] if recent(p["edit"]) else "",
                                "src": p["src"]} for p in stops]})
    if len(days) < 2: return None, f"only {len(days)} full day from {len(ps)} places ({', '.join(drop)})"
    n = len(days)
    if theme == "sacred":
        kinds = " ".join(s["typ"] for d in days for s in d["stops"])
        chr_, oth = bool(re.search("church|cathedral|basilica", kinds)), bool(re.search("temple|shrine", kinds))
        what = "churches" if chr_ and not oth and "mosque" not in kinds else "temples and shrines" if oth and not chr_ else "sacred places"
        h1 = "{c}'s " + what + " in {n} days"
    name = city["name"]
    return {"slug": f"{slug}-in-{n}-days", "city": city["id"], "cityName": name, "citySlug": city["slug"], "theme": theme, "what": what, "h1": h1.format(c=name, n=n),
            "date": date.today().isoformat(), "gate": {"date": date.today().isoformat(), "foot": True, "stops": sum(len(d["stops"]) for d in days), "left_out": len(gone)}, "days": days, "sources": sorted({s["src"] for d in days for s in d["stops"] + d["cafes"]})}, ""


def city_titles(state, cities):
    """Şehir id -> Wikivoyage başlığı ve okunma. Adı tutmayan şehir (40 km'den uzak) atlanır."""
    known = state.setdefault("titles", {})
    miss = [c for c in cities if c["id"] not in known or known[c["id"]][0] != TITLES.get(c["id"], known[c["id"]][0])]   # elle verilen ad değiştiyse yeniden sor
    for part in chunks(miss, 50):
        ask = {TITLES.get(c["id"], c["name"]): c for c in part}
        pages, red = wiki(VOY, prop="coordinates|pageviews", pvipdays="30", redirects="1", colimit="500", titles="|".join(ask))
        for t, c in ask.items():
            for _ in range(3): t = red.get(t, t)
            p = pages.get(t) or {}
            co = (p.get("coordinates") or [None])[0]
            ok = co and dist(co["lat"], co["lon"], (c["min_lat"] + c["max_lat"]) / 2, (c["min_lng"] + c["max_lng"]) / 2) < 40000
            known[c["id"]] = [t if ok else "", sum(v or 0 for v in (p.get("pageviews") or {}).values())]
    return known


def grow(state, cities, slug_of, n):
    """n yeni tur kurar. Sıra: en az turu olan ve en çok okunan şehir; denenip olmayan tema 120 gün beklenir."""
    titles = city_titles(state, cities)
    done = state.setdefault("tours", {})            # "şehir/tema": "tarih" ya da "tarih sebep"; olmayan 120 gün sonra yeniden denenir
    old = (date.today() - timedelta(days=120)).isoformat()
    for k in [k for k, v in done.items() if " " in v and v[:10] < old]: del done[k]
    home = {c["id"]: c for c in cities}
    for f in sorted((DATA / "tours").glob("*.json")):          # kapı sıkılaşınca eski tur da yeniden ölçülür; geçmeyen silinir ve baştan kurulur
        t = json.loads(f.read_text(encoding="utf-8"))
        bad = gate.tour(t, home[t["city"]]) if t["city"] in home else []
        if bad:
            print(f"  x {t['h1']} taken down, to be rebuilt: {'; '.join(bad[:3])}")
            f.unlink(); done.pop(f"{t['city']}/{t['theme']}", None)
    made, tries = [], 0
    def turns(cid): return sum(1 for k in done if k.startswith(cid + "/"))
    order = sorted((c for c in cities if titles.get(c["id"], ["", 0])[0]), key=lambda c: (turns(c["id"]), -titles[c["id"]][1]))
    want = [tuple(x.split("/")) for x in os.environ.get("GROW_WANT", "").split(",") if "/" in x]
    if want: order = sorted((c for c in cities if c["id"] in {w[0] for w in want}), key=lambda c: [w[0] for w in want].index(c["id"]))
    for c in order:
        if len(made) >= n or tries >= 8: break
        theme = next((w[1] for w in want if w[0] == c["id"]), None) or next((t for t in ORDER if f"{c['id']}/{t}" not in done), None)
        if not theme: continue
        tries += 1
        title = titles[c["id"]][0]
        try:
            ls = [p for p in listings(title) if c["min_lat"] <= p["lat"] <= c["max_lat"] and c["min_lng"] <= p["lng"] <= c["max_lng"]]
            raw = [p for p in ls if p["type"] in ("see", "do") and p["text"]]
            for p in raw:
                if closed(p) and re.fullmatch(r"Q\d+", p["q"]): print(f"    guide says closed {p['name']}: {(short(p['text']) + ' | ' + p['hours'])[:140]}")
            sights = rate([p for p in raw if not SKIP_NAME.search(p["name"]) and not closed(p)])
            def unfit(p):
                kinds = " | ".join(p["kinds"])
                if p["fame"] < 3: return "little known"
                if SKIP_TYPE.search(p["kinds"][0] if p["kinds"] else "") and not OLD.search(kinds): return "kind: " + p["kinds"][0]
                if SPORT.search(kinds) and not OLD.search(kinds): return "kind: " + kinds
                return "guide does not recommend it" if SOUR.search(short(p["text"])) else ""
            for p in sights:
                if p["fame"] >= 60 and unfit(p): print(f"    famous but not used {p['name']}: {unfit(p)[:80]}")
            sights = twins([p for p in sights if not unfit(p)])
            cafes = [p for p in ls if p["type"] in ("eat", "drink") and OLD_CAFE.search(p["text"]) and not closed(p) and not SOUR.search(p["text"])]
            helpers = sb_all(f"places?select=kind,name,info,lat,lng&city=eq.{c['id']}&active=eq.true&kind=in.(public,water)&lat=not.is.null&order=id")
            ads = sb_all(f"businesses?select=name,lat,lng,blurb,website&active=eq.true&city=eq.{c['id']}&lat=not.is.null&order=id")
            prev = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((DATA / "tours").glob(f"{c['id']}--*.json"))]
            names = {s["name"] for t in prev if t["theme"] != theme for d in t["days"] for s in d["stops"]}
            tour, why = build(dict(c, slug=slug_of(c)), theme, sights, helpers, ads, {"cafes": cafes, "names": names})
            bad = (gate.tour(tour, c) or gate.twin(tour, [t for t in prev if t["theme"] != theme])) if tour else []
            if bad: tour, why = None, "gate: " + "; ".join(bad[:3])
        except Exception as e:
            print(f"  ! {c['id']}/{theme}: {type(e).__name__} {e}"); continue        # ağ hatası: sonraki koşuda yeniden
        done[f"{c['id']}/{theme}"] = date.today().isoformat() + ("" if tour else " " + why)
        if not tour: print(f"  - {c['id']}/{theme}: {why} (from {len(ls)} listings, {len(sights)} known places)"); continue
        save(f"tours/{c['id']}--{tour['slug']}.json", tour, compact=True)
        made.append(tour)
        print(f"  + {tour['h1']}: " + "; ".join(f"day {i+1} {d['km']} km, {len(d['stops'])} stops, {d['wc_total']} toilets on the way" for i, d in enumerate(made[-1]["days"])))
    return made
