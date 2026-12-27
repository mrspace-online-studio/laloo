"""Temporary, side branch only: where the four misplaced stops really are. Writes one JSON."""
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from tools.grow import common
from tools.grow.common import overpass, sb_all
common.UA = "walking-route-check/1.0"
Q = {
 "degraves": 'nwr(around:500,-37.8176,144.9664)["name"~"Degraves"];',
 "docklands": '(way(around:700,-37.8178,144.9458)["name"~"Harbour Esplanade|Promenade|NewQuay|New Quay"];nwr(around:700,-37.8178,144.9458)["name"]["leisure"~"^(park|garden|marina)$"];nwr(around:700,-37.8178,144.9458)["name"]["tourism"];nwr(around:700,-37.8178,144.9458)["name"~"^(Docklands|Victoria Harbour)"];);',
 "zurich": '(nwr(around:450,47.3717,8.5427)["name"~"Rathaus"];nwr(around:120,47.3717,8.5427)["amenity"="townhall"];nwr(around:120,47.3717,8.5427)["wikidata"]["building"];);',
 "montreal": 'nwr(around:650,45.5078,-73.5603)["name"~"Chinatown|chinois|Sun Yat|Sun-Yat",i];',
}
out = {}
for k, q in Q.items():
    out[k] = overpass("[out:json][timeout:60];" + q + "out tags geom;", timeout=60); print(k, len(out[k] or [])); time.sleep(2)
for k, (a, b, c, d) in {"melbourne": (-37.824, -37.804, 144.936, 144.976), "zurich": (47.366, 47.381, 8.530, 8.550), "montreal": (45.499, 45.513, -73.570, -73.548)}.items():
    out["p_" + k] = sb_all(f"places?select=id,kind,name,info,lat,lng&active=eq.true&kind=in.(public,water)&lat=gte.{a}&lat=lte.{b}&lng=gte.{c}&lng=lte.{d}&order=id")
(ROOT / "_fix.json").write_text(json.dumps(out, ensure_ascii=False))
