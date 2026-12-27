"""Temporary, side branch only: the four corrected last legs on foot. Writes one JSON."""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from tools.grow import common
from tools.grow.common import http
common.UA = "walking-route-check/1.0"
FOOT = "https://routing.openstreetmap.de/routed-foot/route/v1/driving/"
L = {"degraves": [(-37.816874, 144.9676497), (-37.817318, 144.965784)], "docklands": [(-37.8191925, 144.9533975), (-37.820083, 144.946567)],
     "zurich": [(47.3729161, 8.5401756), (47.371479, 8.542667)], "montreal": [(45.5042344, -73.5529866), (45.507941, -73.560189)]}
out = {}
for k, ps in L.items():
    d = http(FOOT + ";".join(f"{b:.6f},{a:.6f}" for a, b in ps) + "?overview=full&geometries=geojson&steps=true&alternatives=true"); time.sleep(1.5)
    out[k] = [{"m": round(r["distance"]), "min": round(r["duration"] / 60, 1), "modes": sorted({s["mode"] for l in r["legs"] for s in l["steps"]}), "names": [[s.get("name"), round(s["distance"])] for l in r["legs"] for s in l["steps"]],
               "pts": [[round(y, 6), round(x, 6)] for x, y in r["geometry"]["coordinates"]]} for r in d["routes"]]
    out[k + "_snap"] = [round(w["distance"]) for w in d["waypoints"]]
    print(k, out[k + "_snap"], [(r["m"], r["min"], r["modes"], r["names"]) for r in out[k]], flush=True)
(ROOT / "_fix.json").write_text(json.dumps(out, ensure_ascii=False))
