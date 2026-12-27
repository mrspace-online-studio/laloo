"""Temporary, side branch only: measures the older route pages. Reads pages, writes one JSON, changes nothing else."""
import glob, html, json, re, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from tools.grow import common, gate
from tools.grow.common import dist, http, overpass, chunks
common.UA = "walking-route-check/1.0"
FOOT = "https://routing.openstreetmap.de/routed-foot/route/v1/driving/"
out = {"routes": [], "stops": {}, "articles": {}}

def walk(points):
    co = ";".join(f"{b:.6f},{a:.6f}" for a, b in points)
    try: d = http(FOOT + co + "?overview=full&geometries=geojson&steps=true")
    except Exception as e: return {"err": str(e)[:80]}
    time.sleep(1.2)
    if d.get("code") != "Ok": return {"err": d.get("code")}
    r = d["routes"][0]
    legs = []
    for l in r["legs"]:
        legs.append({"m": round(l["distance"]), "min": round(l["duration"] / 60, 1),
                     "other": [[s.get("mode"), s.get("name"), round(s["distance"])] for s in l["steps"] if s.get("mode") != "walking"]})
    line = r["geometry"]["coordinates"]
    return {"m": round(r["distance"]), "legs": legs, "snap": [round(w["distance"]) for w in d["waypoints"]],
            "straight": round(max([dist(a[1], a[0], b[1], b[0]) for a, b in zip(line, line[1:])] or [0]))}

def sample(pts, every=220, most=24):
    """The drawn line itself, as via points."""
    total = sum(dist(*a, *b) for a, b in zip(pts, pts[1:])); step = max(every, total / most)
    res, run = [pts[0]], 0
    for a, b in zip(pts, pts[1:]):
        run += dist(*a, *b)
        if run >= step: res.append(b); run = 0
    if res[-1] != pts[-1]: res.append(pts[-1])
    return res

old = []
for f in sorted(glob.glob(str(ROOT / "routes/*/*/index.html"))):
    s = open(f, encoding="utf-8").read()
    if 'http-equiv="refresh"' in s or "var LR=" not in s: continue
    d = json.JSONDecoder().raw_decode(s[s.index("var LR=") + 7:])[0]
    if "ms" in d: old.append((f.split("/routes/")[1][:-11], d))
print(len(old), "older route pages")
seen = {}
for slug, d in old:
    key = json.dumps([[round(m["lat"], 5), round(m["lon"], 5)] for m in d["ms"]])
    if key in seen: out["routes"].append({"slug": slug, "same_as": seen[key]}); continue
    seen[key] = slug
    a = walk([(m["lat"], m["lon"]) for m in d["ms"]]); b = walk(sample(d["pts"]))
    out["routes"].append({"slug": slug, "stops": a, "line": b})
    print(slug, a.get("m"), b.get("m"), a.get("err"), b.get("err"), [l["other"] for l in a.get("legs", []) + b.get("legs", []) if l["other"]], flush=True)

ps = {}
for slug, d in old:
    for m in d["ms"]: ps.setdefault(f"{m['lat']:.5f},{m['lon']:.5f}", {"name": m["ad"], "lat": m["lat"], "lng": m["lon"]})
print(len(ps), "stops")
def slim(e, p):
    c = e.get("center") or e
    t = e.get("tags") or {}
    return {"names": sorted({v for k, v in t.items() if re.match(r"(name|alt_name|official_name|int_name|short_name|loc_name|old_name)(:(en|tr|de|es|fr))?$", k)}),
            "vis": [x for x in gate.tags(e) if gate.VISIT.match(x)][:5], "gone": [x for x in gate.tags(e) if gate.GONE.match(x)],
            "wd": t.get("wikidata"), "type": e["type"], "d": round(dist(p["lat"], p["lng"], c["lat"], c["lon"])) if "lat" in c else None}
for part in chunks(ps.items(), 8):
    q = "[out:json][timeout:90];(" + "".join(gate.around(p) for _, p in part) + ");out tags center;"
    els = overpass(q, timeout=60)
    if els is None: print("no answer for", [p["name"] for _, p in part]); continue
    for k, p in part:
        near = []
        for e in els:
            c = e.get("center") or e
            if "lat" in c and dist(p["lat"], p["lng"], c["lat"], c["lon"]) <= (3000 if e["type"] != "node" else 450): near.append(e)
        why = gate.place(p, "landmarks", near)
        hit = [e for e in near if any(gate.same_name(p["name"], n) for n in gate.names(e))]
        cl = sorted((slim(e, p) for e in near if gate.names(e) and any(gate.VISIT.match(x) for x in gate.tags(e))), key=lambda x: x["d"])[:8]
        out["stops"][k] = {"name": p["name"], "why": why, "hit": [slim(e, p) for e in hit][:4], "near": cl}
        if why: print("  ", p["name"], "|", why, "|", [(x["names"][:2], x["d"]) for x in cl[:3]], flush=True)
    time.sleep(2)

ART = {
 "santa-monica-to-venice-beach-bathrooms": [("Santa Monica Pier", 34.0101, -118.4960), ("Ocean Park Branch Library", 34.0009, -118.4836), ("Rose Avenue", 33.9950, -118.4812), ("Venice Beach Skatepark", 33.9873, -118.4757), ("Venice Fishing Pier", 33.9790, -118.4670)],
 "midtown-manhattan-bathrooms-walk": [("Times Square", 40.7580, -73.9855), ("Bryant Park", 40.7536, -73.9832), ("New York Public Library", 40.7532, -73.9822), ("Stavros Niarchos Foundation Library", 40.7519, -73.9817), ("Grand Central Terminal", 40.7527, -73.9772), ("Rockefeller Center", 40.7587, -73.9787), ("Heckscher Playground", 40.7681, -73.9775), ("The Shops at Columbus Circle", 40.7685, -73.9830)],
 "eiffel-tower-to-louvre-bathrooms": [("Eiffel Tower", 48.8583, 2.2945), ("Champ de Mars", 48.8560, 2.2980), ("Esplanade des Invalides", 48.8605, 2.3132), ("Petit Palais", 48.8660, 2.3146), ("Jardin des Tuileries", 48.8635, 2.3275), ("Carrousel du Louvre", 48.8617, 2.3345)],
 "istanbul-old-city-toilets-sultanahmet-grand-bazaar": [("Sultanahmet Square", 41.0070, 28.9768), ("Blue Mosque", 41.0056, 28.9762), ("Gülhane Park", 41.0125, 28.9805), ("Grand Bazaar", 41.0107, 28.9681), ("Nuruosmaniye Mosque", 41.0103, 28.9705), ("Süleymaniye Mosque", 41.0162, 28.9640), ("Spice Bazaar", 41.0165, 28.9706)],
}
for slug, ss in ART.items():
    w = walk([(a, b) for _, a, b in ss])
    q = "[out:json][timeout:90];(" + "".join(f"nwr(around:350,{a},{b})[\"name\"];nwr(around:250,{a},{b})[\"amenity\"=\"toilets\"];" for _, a, b in ss) + ");out tags center;"
    els = overpass(q, timeout=60) or []
    res = []
    for n, a, b in ss:
        def D(e): c = e.get("center") or e; return round(dist(a, b, c["lat"], c["lon"])) if "lat" in c else 99999
        hit = [e for e in els if any(gate.same_name(n, x) for x in gate.names(e)) and D(e) < 1500]
        wc = [e for e in els if (e.get("tags") or {}).get("amenity") == "toilets" and D(e) <= 260]
        res.append({"name": n, "hit": [(gate.names(e)[:2], D(e)) for e in hit][:2], "wc": len(wc), "wc_near": min([D(e) for e in wc] or [None], key=lambda x: x or 0)})
    out["articles"][slug] = {"walk": w, "stops": res, "elements": len(els)}
    print(slug, w.get("m"), res, flush=True); time.sleep(2)
(ROOT / "_oldcheck.json").write_text(json.dumps(out, ensure_ascii=False, indent=0))
