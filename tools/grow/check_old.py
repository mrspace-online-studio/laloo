"""Temporary, side branch only: second look at the older route pages. Writes one JSON, changes nothing else."""
import glob, json, re, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from tools.grow import common, gate
from tools.grow.common import dist, http, overpass, sb_all
common.UA = "walking-route-check/1.0"
out = {"names": {}, "spots": {}, "toilets": {}, "articles": {}}
# name on the page, point on the page, words to look for around it
LOOK = [("Amsterdam Centraal", 52.37890, 4.90058, "Amsterdam Centraal|Centraal Station"), ("Barceloneta Beach", 41.37933, 2.19297, "Platja de la Barceloneta"),
 ("City Botanic Gardens", -27.47603, 153.03017, "City Botanic Gardens"), ("Parliament House", -27.47540, 153.02687, "^Parliament House"),
 ("Queen Street Mall", -27.46966, 153.02523, "Queen Street"), ("Santa Monica Pier", 34.00890, -118.49740, "^Santa Monica Pier"),
 ("Place Bellecour", 45.75766, 4.83243, "^Place Bellecour"), ("Place des Jacobins", 45.76051, 4.83383, "^Place des Jacobins"), ("Place des Terreaux", 45.76749, 4.83349, "^Place des Terreaux"),
 ("Intramuros", 14.59096, 120.97465, "^Intramuros"), ("Southern Cross Station", -37.81919, 144.95340, "^Southern Cross"), ("Docklands", -37.81754, 144.93949, "^Docklands"),
 ("Flinders Street Station", -37.81842, 144.96648, "^Flinders Street"), ("Degraves Street", -37.79361, 144.95725, "Degraves"), ("Via Dante", 45.46743, 9.18334, "^Via Dante"),
 ("Chinatown Montreal", 45.50586, -73.56470, "Chinatown|Quartier chinois"), ("Okhotny Ryad", 55.75777, 37.61651, "Охотный Ряд|Охотный ряд"), ("Osakajo-koen Station", 34.68776, 135.53440, "大阪城公園"),
 ("Osaka Station", 34.70251, 135.49618, "^大阪(駅)?$"), ("Place du Tertre", 48.88653, 2.34080, "^Place du Tertre"), ("Taipei Main Station", 25.04772, 121.51712, "臺北車站|台北車站"),
 ("Ximending", 25.04337, 121.50812, "西門町"), ("Nakamise-dori", 35.71228, 139.79649, "仲見世"), ("Heldenplatz", 48.20714, 16.36225, "^Heldenplatz"),
 ("Zurich Main Station", 47.37810, 8.53936, "Zürich HB|Zürich Hauptbahnhof"), ("Bahnhofstrasse", 47.37226, 8.53844, "^Bahnhofstrasse$"), ("Rathaus Zürich", 47.37712, 8.52646, "^Rathaus"),
 ("Darling Harbour", -33.86755, 151.19956, "^Darling Harbour")]
def near(e, a, b):
    g = [(p["lat"], p["lon"]) for p in (e.get("geometry") or []) if p] + [(p["lat"], p["lon"]) for m in e.get("members", []) for p in (m.get("geometry") or []) if p]
    if "lat" in e: g.append((e["lat"], e["lon"]))
    return round(min(dist(a, b, x, y) for x, y in g)) if g else None
for i in range(0, len(LOOK), 6):
    part = LOOK[i:i + 6]
    els = overpass("[out:json][timeout:90];(" + "".join(f'nwr(around:4000,{a},{b})["name"~"{w}"];' for _, a, b, w in part) + ");out tags geom(-90,-180,90,180);", timeout=70)
    for n, a, b, w in part:
        if els is None: out["names"][n] = None; continue
        h = [(near(e, a, b), e["type"], (e.get("tags") or {}).get("name"), {k: v for k, v in e["tags"].items() if k in ("place", "highway", "railway", "building", "tourism", "amenity", "leisure", "natural", "public_transport", "historic", "landuse", "shop", "access", "disused")}) for e in els if re.search(w, (e.get("tags") or {}).get("name", ""))]
        h = sorted([x for x in h if x[0] is not None and x[0] <= 4500], key=lambda x: x[0])
        out["names"][n] = h[:8]; print(n, h[:4], flush=True)
    time.sleep(3)
SPOTS = json.loads((ROOT / "tools/grow/_spots.json").read_text())
for n, pts in SPOTS.items():
    q = "[out:json][timeout:60];(" + "".join(f"way(around:25,{a},{b});rel(around:25,{a},{b})[\"natural\"=\"water\"];rel(around:25,{a},{b})[\"route\"=\"ferry\"];" for a, b in pts) + ");out tags;" + "".join(f"is_in({a},{b})->.x;(way(pivot.x)[\"natural\"=\"water\"];rel(pivot.x)[\"natural\"=\"water\"];way(pivot.x)[\"leisure\"];);out tags;" for a, b in pts[:3])
    els = overpass(q, timeout=60) or []
    out["spots"][n] = [{k: v for k, v in (e.get("tags") or {}).items() if not k.startswith(("name:", "addr", "source"))} for e in els][:60]
    print(n, len(els), flush=True); time.sleep(3)
places = {}
for f in sorted(glob.glob(str(ROOT / "routes/*/*/index.html"))):
    s = open(f, encoding="utf-8").read()
    if 'http-equiv="refresh"' in s or "var LR=" not in s: continue
    d = json.JSONDecoder().raw_decode(s[s.index("var LR=") + 7:])[0]
    if "ms" not in d: continue
    p = d["pts"]; la = [x[0] for x in p]; ln = [x[1] for x in p]
    box = f"lat=gte.{min(la)-.004:.4f}&lat=lte.{max(la)+.004:.4f}&lng=gte.{min(ln)-.006:.4f}&lng=lte.{max(ln)+.006:.4f}"
    if box not in places: places[box] = sb_all(f"places?select=kind,name,info,lat,lng&active=eq.true&kind=eq.public&{box}&order=id")
    off = sorted(round(gate.off_path(p, x["lat"], x["lng"])) for x in places[box])
    out["toilets"][f.split("/routes/")[1][:-11]] = [sum(o <= 150 for o in off), sum(o <= 300 for o in off), off[:1]]
print(out["toilets"], flush=True)
(ROOT / "_oldcheck2.json").write_text(json.dumps(out, ensure_ascii=False, indent=0))
