"""Geçici: kapıyı canlı haritayla, bilerek bozuk yer ve şehirlerle dener."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.grow import gate
from tools.grow.common import load, sb_all
P = lambda name, q, lat, lng, wd=None: {"name": name, "q": q, "lat": lat, "lng": lng, "wd": wd and {"latitude": wd[0], "longitude": wd[1]}}
def t(theme, *ps):
    ok, out = gate.places(list(ps), theme)
    for p in ok: print(f"BAD-TEST {theme}: {p['name']}: PASSED")
    for n, w in out: print(f"BAD-TEST {theme}: {n}: refused, {w}")
t("landmarks", P("Trevi Fountain (real)", "Q185382", 41.9009, 12.4833), P("Eiffel Tower placed in Rome", "Q243", 41.9009, 12.4833, (48.8583, 2.2945)),
  P("Colosseum placed 3 km away", "Q10285", 41.920, 12.500), P("Palace of the Golden Cloud (invented)", "Q999999999", 41.8986, 12.4768), P("Roma Termini", "Q276414", 41.901, 12.5018))
t("museums", P("Galleria Borghese (real)", "Q841506", 41.9142, 12.4921), P("Trevi Fountain as a museum", "Q185382", 41.9009, 12.4833))
t("sacred", P("Pantheon (real)", "Q99309", 41.8986, 12.4768), P("Castel Sant'Angelo as a church", "Q203288", 41.9031, 12.4663))
cities = sb_all("cities?select=id,name,country,min_lat,min_lng,max_lat,max_lng,active&order=id")
q = {x["id"]: x for x in load("state.json", {})["queue"]}
def c(label, x): print(f"BAD-TEST city {label}:", "; ".join(gate.city(x, cities)) or "PASSED")
c("Turin (real)", q["turin"]); c("Turin said to be in France", dict(q["turin"], country="FR"))
c("Zagreb with Turin's area", dict(q["zagreb"], **{k: q["turin"][k] for k in ("min_lat", "max_lat", "min_lng", "max_lng")}))
c("invented city", dict(q["turin"], t="Lalooville", id="lalooville", name="Lalooville"))
c("Rome again", dict(q["turin"], t="Rome", id="rome", name="Rome"))
