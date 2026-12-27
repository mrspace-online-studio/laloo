"""Tur verisini (data/tours/*.json) sayfaya çevirir. Görünüm mevcut rota sayfalarınındır (tools/route_page.py);
tasarım değişirse yalnız bu dosya ve route_page.py değişir, veri aynı kalır."""
import html, json, re
from pathlib import Path
from urllib.parse import quote

from tools.route_page import CSS, JS, em

SITE = "https://www.laloo.org"
WORDS = {2: "Two", 3: "Three"}
EXTRA = """.days{display:flex;gap:8px;flex-wrap:wrap;margin:22px 0 0}.days a{flex:1 1 90px;text-align:center;padding:10px 12px;border-radius:12px;background:var(--tag);font-weight:700;text-decoration:none}.days a.on{background:#1c4fa0;color:#fff}
.lead{font-size:18px;margin:22px 0 0;max-width:760px}.day{margin-top:26px}.day h2{margin-bottom:4px}.day .sum{color:var(--muted);margin:0 0 16px}.card .tx{margin:8px 0 0;font-size:15px}.sg .hp{flex-basis:100%}
.box{background:var(--tag);border-radius:14px;padding:14px 16px;margin:26px 0 0;font-size:15px}.ad b{display:inline-block;font-size:12px;padding:1px 7px;border-radius:7px;background:#fde8e8;color:#b3261e;margin-right:6px}"""
e = html.escape


def load_tours(root="."):
    out = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((Path(root) / "tools/grow/data/tours").glob("*.json"))]
    return sorted(out, key=lambda t: (t["date"], t["h1"]), reverse=True)


def path(t):
    return f"/routes/{t['citySlug']}/{t['slug']}/"


def dist_txt(m):
    return f"{round(m / 10) * 10} m" if m < 950 else f"{m / 1000:.1f} km"


def totals(t):
    d = t["days"]
    return {"km": round(sum(x["km"] for x in d), 1), "stops": sum(len(x["stops"]) for x in d), "wc": sum(x["wc_total"] for x in d),
            "gap": max(x["gap"] for x in d), "gap_day": max(range(len(d)), key=lambda i: d[i]["gap"]) + 1}


def summary(t):
    """Liste ve arama sonuçlarında görünen tek cümle."""
    s = totals(t)
    return f"{t['cityName']}'s {t['what']} on foot: {len(t['days'])} days, {s['stops']} stops, {s['km']} km, with a map, walking times and {s['wc']} public toilets on the way."


def wc_name(b):
    generic = {"Public restroom": "Public toilet", "Restroom": "Toilet"}
    return generic.get(b["name"], b["name"])


def off_txt(b):
    return f"{b['off']} m off the walk" if b["off"] >= 30 else "right on the walk"


def day_html(t, i, d):
    first, last = d["stops"][0]["name"], d["stops"][-1]["name"]
    tl, run = [], 0
    for k, s in enumerate(d["stops"]):
        facts = " · ".join(x for x in (s["address"], s["hours"], s["price"]) if x)
        tl.append(f'<li class="st rv" data-i="{k}"><span class="dot">{k+1}</span><div class="card"><div class="ic">{em(s["typ"])}</div><div><h3>{e(s["name"])}</h3>'
                  f'<span class="tag">{e(s["typ"])}</span><p class="tx">{e(s["text"])}</p>' + (f'<p class="nt">{e(facts)}</p>' if facts else "") + "</div></div></li>")
        if k == len(d["legs"]): break
        leg = d["legs"][k]; end = run + leg["m"] if k + 1 < len(d["legs"]) else 1e9
        row = [f"<span>🚶 {dist_txt(leg['m'])} · {leg['min']} min</span>"]
        for b in d["breaks"]:
            if run <= b["at"] < end:
                row.append(f'<span class="hp">{"🚻" if b["kind"] == "public" else "💧"} {e(wc_name(b))}{" · " + e(b["info"].replace(",", " ·")) if b.get("info") and b["kind"] == "public" else ""} · {off_txt(b)}</span>')
        for c in d["cafes"]:
            if run <= c["at"] < end: row.append(f'<span class="hp">☕ {e(c["name"])}: {e(c["text"])}</span>')
        for a in d["ads"]:
            if run <= a["at"] < end:
                name = f'<a href="{e(a["url"])}" rel="sponsored noopener">{e(a["name"])}</a>' if re.match(r"https?://", a.get("url") or "") else e(a["name"])
                row.append(f'<span class="ad"><b>Sponsored</b>{name}: {e(a["text"])}</span>')
        tl.append('<li class="sg rv">' + "".join(row) + "</li>")
        run += leg["m"]
    cards = "".join(f'<div class="tc rv"><div class="ic g">{"🚻" if b["kind"] == "public" else "💧"}</div><div><b>{e(wc_name(b))}</b>'
                    f'<span>{e(b["info"] or "No fee or hours listed")} · {off_txt(b)}</span>'
                    f'<span><a href="/?at={b["lat"]:.4f},{b["lng"]:.4f},17&amp;ref=tour-{e(t["city"])}">Open on the Laloo map</a></span></div></div>' for b in d["breaks"])
    toil = f"{d['wc_total']} public toilet{'s' if d['wc_total'] != 1 else ''} along the way"
    return (f'<section class="day" data-d="{i}" id="day-{i+1}"><h2>Day {i+1}: {e(first)} to {e(last)}</h2>'
            f'<p class="sum">{d["km"]} km · {d["min"]} min of walking · {len(d["stops"])} stops · {toil}</p>'
            f'<div class="cols"><section><ol class="tl">{"".join(tl)}</ol></section><aside><h2>Toilets &amp; water</h2>{cards}</aside></div></section>')


def tour_html(t):
    s, n = totals(t), len(t["days"])
    url, title, desc = SITE + path(t), f"{t['h1']}: a walk with every bathroom stop", summary(t)
    gap = f"{s['gap'] / 1000:.1f} km" if s["gap"] >= 950 else f"{s['gap']} m"
    lead = (f"{WORDS[n]} days, {s['stops']} stops and {s['km']} km on foot, in walking order. There are {s['wc']} public toilets close to the walk, "
            f"and the longest stretch without one is {gap}, on day {s['gap_day']}.")
    data = [{"pts": d["pts"], "city": t["cityName"],
             "ms": [{"lat": x["lat"], "lon": x["lng"], "ad": x["name"], "sira": k + 1, "typ": x["typ"], "nt": x["text"], "em": em(x["typ"])} for k, x in enumerate(d["stops"])],
             "hs": [{"lat": b["lat"], "lon": b["lng"], "ad": wc_name(b), "tur": "toilet" if b["kind"] == "public" else "drinking water"} for b in d["breaks"]]} for d in t["days"]]
    ld = {"@context": "https://schema.org", "@type": "TouristTrip", "name": t["h1"], "description": desc, "touristType": "Walking", "url": url,
          "itinerary": [{"@type": "ItemList", "name": f"Day {i+1}", "itemListElement": [{"@type": "ListItem", "position": k + 1, "item": {
              "@type": "TouristAttraction", "name": x["name"], "geo": {"@type": "GeoCoordinates", "latitude": x["lat"], "longitude": x["lng"]}}}
              for k, x in enumerate(d["stops"])]} for i, d in enumerate(t["days"])],
          "provider": {"@type": "Organization", "name": "Laloo", "url": SITE}}
    js = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    tabs = "".join(f'<a href="?day={i+1}" data-d="{i}">Day {i+1}</a>' for i in range(n))
    src = ", ".join(f'<a href="https://en.wikivoyage.org/wiki/{quote(x.replace(" ", "_"))}" rel="noopener">{e(x)}</a>' for x in t["sources"])
    city = f"/{t['citySlug']}/"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} · Laloo</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/favicon-512.png"><link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png"><meta name="theme-color" content="#fefef8">
<script type="application/ld+json">{js(ld)}</script>
<style>{CSS}
{EXTRA}</style></head><body>
<header class="top"><a href="/"><img src="/logo-header.png" alt="LALOO" width="120" height="34"></a><nav><a href="/routes/">Routes</a> <span>›</span> <a href="{e(city)}">{e(t['cityName'])}</a></nav></header>
<section class="hero"><div class="hin"><p class="kick">{e(t['cityName'])} · {n}-day walking tour</p><h1>{e(t['h1'])}</h1><div class="chips"><span class="chip"><b>{s['km']}</b> km</span><span class="chip"><b>{n}</b> days</span><span class="chip"><b>{s['stops']}</b> stops</span><span class="chip g"><b>{s['wc']}</b> toilets on the way</span></div></div></section>
<main>
<div class="mapwrap"><div id="map" aria-label="3D route map"></div><div id="hud"><div class="bar"><i></i></div><span id="hudt"></span></div><div class="btns"><button id="play" type="button">▶ Walk the route in 3D</button></div>
<noscript><p class="nt">The interactive map needs JavaScript. Every stop is listed below.</p></noscript></div>
<p class="lead">{e(lead)}</p>
<nav class="days" aria-label="Days">{tabs}</nav>
{"".join(day_html(t, i, d) for i, d in enumerate(t["days"]))}
<div class="box">Opening hours and prices are listed only where a traveler updated them recently. Check the official site before you go, and carry a coin for the paid toilets.</div>
<a class="cta" href="{e(city)}">All public bathrooms in {e(t['cityName'])} →</a>
<p class="attr">Stop descriptions are shortened from Wikivoyage: {src}, by Wikivoyage contributors, <a href="https://creativecommons.org/licenses/by-sa/4.0/" rel="license noopener">CC BY-SA 4.0</a>; the text of this tour is shared under the same license. Toilets, water and map data © <a href="https://www.openstreetmap.org/copyright" rel="noopener">OpenStreetMap contributors</a>. Walking directions by <a href="https://routing.openstreetmap.de/about.html" rel="noopener">FOSSGIS</a>; <a href="https://www.openstreetmap.org/fixthemap" rel="noopener">fix the map</a>. Put together {t['date']}.</p>
</main>
<footer><a href="/">laloo.org</a> · <a href="/routes/">Routes</a> · <a href="{e(city)}">{e(t['cityName'])}</a> · © OpenStreetMap contributors · OpenFreeMap</footer>
<link rel="stylesheet" href="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css">
<script src="https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js" defer></script>
<script>(function(){{var T={js(data)},d=Math.min(T.length,Math.max(1,parseInt(new URLSearchParams(location.search).get("day"),10)||1))-1;
document.querySelectorAll(".day").forEach(function(s){{if(+s.dataset.d!==d)s.remove()}});document.querySelectorAll(".days a").forEach(function(a){{a.classList.toggle("on",+a.dataset.d===d)}});window.LR=T[d]}})();</script>
<script>{JS}</script>
</body></html>
"""
