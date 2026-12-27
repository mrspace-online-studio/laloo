"""Temporary, side branch only: the six corrected pages through the same check, plus phone pictures."""
import json, re, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from tools.grow import common, gate
from tools.grow.common import dist, http, sb_all
common.UA = "walking-route-check/1.0"
FOOT = "https://routing.openstreetmap.de/routed-foot/route/v1/driving/"
PAGES = ["melbourne/federation-square-and-degraves", "melbourne/rota-1", "melbourne/docklands-and-flagstaff", "melbourne/rota-2", "zurich/limmat-and-rathaus", "montreal/rota-1"]
def walk(ps):
    d = http(FOOT + ";".join(f"{b:.6f},{a:.6f}" for a, b in ps) + "?overview=false&steps=true"); time.sleep(1.2); r = d["routes"][0]
    return round(r["distance"]), sorted({s["mode"] for l in r["legs"] for s in l["steps"]}), max(round(w["distance"]) for w in d["waypoints"]), [round(l["distance"]) for l in r["legs"]]
def sample(pts, step=150):
    res, run = [pts[0]], 0
    for a, b in zip(pts, pts[1:]):
        run += dist(*a, *b)
        if run >= step: res.append(b); run = 0
    return res + [pts[-1]] if res[-1] != pts[-1] else res
wc = {}
for p in PAGES:
    s = (ROOT / "routes" / p / "index.html").read_text(); d = json.JSONDecoder().raw_decode(s[s.index("var LR=") + 7:])[0]; pts = d["pts"]; bad = []
    real = sum(dist(*a, *b) for a, b in zip(pts, pts[1:])); segs = [(float(a), int(b)) for a, b in re.findall(r"🚶 ([\d.]+) km · (\d+) min", s)]
    a, b = walk([(m["lat"], m["lon"]) for m in d["ms"]]), walk(sample(pts))
    if real > gate.DAY_KM * 1000 or max(x for x, _ in segs) > gate.LEG_KM: bad.append("too long")
    if max(dist(*x, *y) for x, y in zip(pts, pts[1:])) > gate.MAX_STRAIGHT: bad.append("straight piece")
    if a[1] != ["walking"] or b[1] != ["walking"]: bad.append("not on foot")
    if abs(b[0] - real) > .15 * real + 100 or b[2] > 60: bad.append(f"drawn line is off the paths {b}")
    if abs(sum(x for x, _ in segs) * 1000 - real) > .05 * real + 30: bad.append("numbers do not match the line")
    for x, y, (km, mn) in zip(d["ms"], d["ms"][1:], segs):
        st = dist(x["lat"], x["lon"], y["lat"], y["lon"]); m = km * 1000; pace = m / mn / 1000 * 60
        if m > 3 * st + 600: bad.append(f"detour to {y['ad']}")
        if not (3 <= pace <= 5.7 if m >= 600 else 2 <= pace <= 9): bad.append(f"pace to {y['ad']} {pace:.1f}")
    for m in d["ms"]:
        if gate.off_path(pts, m["lat"], m["lon"]) > 60: bad.append(f"{m['ad']} is {gate.off_path(pts, m['lat'], m['lon']):.0f} m off the line")
    for h in d["hs"]:
        if gate.off_path(pts, h["lat"], h["lon"]) > 300: bad.append(f"{h['ad']} far away")
    m = d["ms"][-1]; ok, out = gate.places([{"name": m["ad"], "lat": m["lat"], "lng": m["lon"]}], "landmarks")
    print(p, "|", round(real), "m |", len(d["ms"]), "stops | router", a, "| line", b, "| last stop", m["ad"], out or "found on the map", "| PROBLEMS:", bad or "none", flush=True)
