import copy, io, re, sys, unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.grow import cities as C, gate, render, tours as T
from tools.grow.common import claim_ids, dist, slugify

BOX = {"id": "old", "name": "Old", "country": "XX", "min_lat": 50.0, "max_lat": 50.22, "min_lng": 10.0, "max_lng": 10.34}


class Cities(unittest.TestCase):
    def test_box_free(self):
        box, near = C.fit_box(40.0, 5.0, [BOX])
        self.assertIsNone(near)
        self.assertAlmostEqual(box[2] - box[0], 0.22, 3)

    def test_box_is_cut_not_overlapping(self):
        box, near = C.fit_box(50.30, 10.17, [BOX])          # 9 km kuzeyde: kutu kesilir, çakışmaz
        self.assertIsNone(near)
        self.assertGreaterEqual(box[0], BOX["max_lat"])

    def test_center_next_to_existing_city_is_refused(self):
        self.assertEqual(C.fit_box(50.23, 10.17, [BOX]), (None, "old"))
        self.assertEqual(C.fit_box(50.1, 10.1, [BOX]), (None, "old"))

    def test_rank(self):
        base = {"v": 400, "l": 10, "b": 1, "s": 300}
        self.assertGreater(C.rank(dict(base, asked=1), 0), C.rank(base, 0))      # aranan şehir öne
        self.assertGreater(C.rank(base, 0), C.rank(base, 12))                     # şehri az ülke öne
        self.assertGreater(C.rank(dict(base, s=900), 0), C.rank(base, 0))         # ünlü yerleri çok olan öne

    def test_names(self):
        self.assertEqual(C.display_name("Portland (Maine)"), "Portland, Maine")
        self.assertEqual(C.display_name("Luxembourg (city)"), "Luxembourg")
        self.assertEqual(slugify("Düsseldorf"), "dusseldorf"); self.assertEqual(slugify("Kraków Łódź ı"), "krakow-lodz-i")


class Tours(unittest.TestCase):
    TEXT = """* {{see
| name=The [[Pantheon]] | lat=41.8986 | long=12.4768 | wikidata=Q99309 | hours=Mon-Sat 08:00-19:30 | lastedit=2099-05-19
| content=It was built in 27 BCE, by Marcus Agrippa, and {{convert|43|m|ft}} wide&mdash;a '''record'''. The [http://x.y dome] is the largest masonry dome in the world.
}} text {{sleep|name=Hotel|lat=1|long=2}} {{listing|type=do | name=Walk | lat=41.9 | long=12.5 | content=Nice }}"""

    def test_listing_parser(self):
        got = list(T.templates(self.TEXT))
        self.assertEqual([g["_type"] for g in got], ["see", "do"])
        self.assertEqual(T.plain(got[0]["name"]), "The Pantheon")
        self.assertEqual(T.plain(got[0]["content"]), "It was built in 27 BCE, by Marcus Agrippa, and 43 m wide, a record. The dome is the largest masonry dome in the world.")

    def test_short_keeps_whole_sentences(self):
        s = T.short("Built by St. Louis in 1248, this chapel has fifteen great stained glass windows. " + "Another long sentence follows here with many words. " * 9)
        self.assertTrue(s.startswith("Built by St. Louis in 1248") and s.endswith(".") and len(s) < 460)
        self.assertEqual(T.short("Too short."), "")

    def test_closed(self):
        self.assertTrue(T.closed({"text": "The museum is temporarily closed for renovation until 2028 and nobody can go in.", "hours": ""}))
        self.assertTrue(T.closed({"text": "A lovely old palace with a famous garden and a view.", "hours": "Closed for restoration"}))
        self.assertFalse(T.closed({"text": "A lovely old palace with a famous garden and a view.", "hours": "Tue-Sun 09:00-17:00, closed Mon"}))

    def test_old_arena_is_not_a_stadium(self):
        self.assertTrue(T.SPORT.search("arena") and T.OLD.search("Roman amphitheatre | arena"))
        self.assertFalse(T.SOUR.search("Go early to avoid the queues at the entrance.")); self.assertTrue(T.SOUR.search("A place that is best avoided."))

    def test_no_half_parenthesis(self):
        self.assertEqual(T.short("The Pantry on Figueroa Street boasts that it has never closed since it first opened in 1924 (want proof? There are no locks)."),
                         "The Pantry on Figueroa Street boasts that it has never closed since it first opened in 1924.")

    def test_kind_on_the_card(self):
        self.assertEqual(T.kind_label(["church building", "mosque"], "Molla Zeyrek Mosque"), "mosque")
        self.assertEqual(T.kind_label(["palace"], "Basilica Cistern"), "cistern")
        self.assertEqual(T.kind_label(["art museum"], "Galleria Borghese"), "museum")
        self.assertEqual(T.kind_label(["museum"], "Museum of Innocence"), "museum")

    def test_same_place_twice(self):
        mk = lambda n, f: {"name": n, "fame": f, "lat": 41.893, "lng": 12.483}
        self.assertEqual([p["name"] for p in T.twins([mk("Museo Capitolino", 5), mk("Musei Capitolini", 60), mk("Vittoriano", 50)])], ["Musei Capitolini", "Vittoriano"])

    def test_breaks_and_gap(self):
        pts = [[41.0, 12.0], [41.0, 12.05]]                                       # ~4,2 km düz yol
        mk = lambda lng, **k: dict({"kind": "public", "name": "Public restroom", "info": "Free", "lat": 41.0005, "lng": lng}, **k)
        pick, n, gap = T.breaks(pts, [mk(12.01), mk(12.04), mk(12.02, info="Customers only"), mk(12.03, lat=41.02), mk(12.025, kind="water", info="Free, closed")])
        self.assertEqual((n, len(pick)), (2, 2))
        self.assertAlmostEqual(gap, 2500, delta=60)

    def test_days_are_walkable(self):
        ps = [{"q": f"Q{i}", "name": str(i), "lat": 41.0 + (i % 4) * 0.004 + (0.06 if i > 5 else 0), "lng": 12.0 + (i // 4) * 0.004, "fame": 50 - i, "kinds": []} for i in range(12)]
        days = T.split_days(ps)
        self.assertGreaterEqual(len(days), 2)
        seen = [p["q"] for d in days for p in d]
        self.assertEqual(len(seen), len(set(seen)))
        for d in days:
            for a, b in zip(d, d[1:]): self.assertLess(dist(a["lat"], a["lng"], b["lat"], b["lng"]), 2700)

    def test_ended_country_is_not_used(self):
        v = lambda i, **k: {"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": {"id": i}}}, **k}
        self.assertEqual(claim_ids({"claims": {"P17": [v("Q15180", qualifiers={"P582": []}), v("Q159")]}}, "P17"), ["Q159"])


def sound_tour():
    """Kapıdan geçen küçük örnek tur: günde 4 durak, ~3 km."""
    days = []
    for g in range(2):
        lat = 41.90 + g * 0.02
        ss = [{"name": f"Museum {g}{i}", "typ": "museum", "lat": lat, "lng": 12.45 + i * 0.012, "text": "A museum with a long and well known collection of paintings.", "address": "", "hours": "", "price": "", "src": "Rome"} for i in range(4)]
        pts = [[lat, round(12.45 + k * 0.0012, 5)] for k in range(31)]
        days.append({"km": 3.0, "min": 39, "pts": pts, "legs": [{"m": 995, "min": 13}] * 3, "wc_total": 1, "gap": 2000, "cafes": [], "ads": [], "stops": ss,
                     "breaks": [{"kind": "public", "name": "Public restroom", "info": "Free", "lat": lat + 0.001, "lng": 12.465, "off": 110, "at": 1200}]})
    return {"slug": "museums-in-2-days", "city": "rome", "cityName": "Rome", "citySlug": "rome", "theme": "museums", "what": "museums", "h1": "Rome's museums in 2 days", "date": "2026-12-27",
            "gate": {"stops": 8, "foot": True}, "days": days, "sources": ["Rome"]}


ROME = {"id": "rome", "name": "Rome", "country": "IT", "active": True, "min_lat": 41.79, "max_lat": 42.01, "min_lng": 12.34, "max_lng": 12.64}


class Gate(unittest.TestCase):
    """Bozuk tur, uydurma yer ve yanlış şehir siteye çıkamaz."""
    def broken(self, change):
        t = copy.deepcopy(sound_tour()); change(t)
        bad = gate.tour(t, ROME)
        with redirect_stdout(io.StringIO()): self.assertEqual(gate.published([t], [ROME]), [] if bad else [t])
        return " | ".join(bad)

    def test_sound_tour_passes(self):
        self.assertEqual(gate.tour(sound_tour(), ROME), [])
        self.assertEqual(len(gate.published([sound_tour()], [ROME])), 1)

    def test_200_km_walk(self):
        def far(t): t["days"][0]["pts"] = [[41.90 + k * 0.012, 12.45 + k * 0.012] for k in range(120)]
        self.assertIn("too long to walk", self.broken(far))
        self.assertIn("too long to walk", self.broken(lambda t: t["days"][1]["pts"].extend([[41.92, 12.45 + (k % 2) * 0.012] for k in range(12)])))

    def test_false_numbers(self):
        self.assertIn("the line is", self.broken(lambda t: t["days"][0].update(km=1.2)))
        self.assertIn("between two stops", self.broken(lambda t: t["days"][0].update(legs=[{"m": 5200, "min": 65}] + t["days"][0]["legs"][1:])))
        self.assertIn("not at walking pace", self.broken(lambda t: t["days"][0].update(legs=[{"m": 995, "min": 1}] * 3)))

    def test_ferry_is_not_a_walk(self):
        def ferry(t):                                                    # Hong Kong: limanı vapurla geçen "yürüyüş"
            d = t["days"][0]; d["legs"] = d["legs"][:2] + [{"m": 2529, "min": 22}]
        self.assertIn("not at walking pace", self.broken(ferry))
        self.assertIn("crosses water", self.broken(lambda t: t["days"][0]["pts"].__delitem__(slice(12, 17))))

    def test_tour_from_before_the_ferry_check(self):
        self.assertIn("never checked for ferries", self.broken(lambda t: t["gate"].pop("foot")))
        self.assertIn("crosses water", self.broken(lambda t: t["days"][0]["pts"].__delitem__(slice(12, 15))))      # 397 m: Haliç vapuru

    def test_day_is_cut_at_the_ferry(self):
        mk = lambda i: {"name": f"P{i}", "q": f"Q{i}", "lat": 41.0 + i * 0.003, "lng": 28.97, "text": "A palace with four courts and a long history behind its walls.", "kinds": ["palace"], "fame": 60 - i,
                        "address": "", "hours": "", "price": "", "edit": "", "src": "X"}
        legs = lambda ps: {"pts": [[p["lat"], p["lng"]] for p in ps], "legs": [{"m": 334, "min": 4}] * (len(ps) - 1)}
        days = [[mk(i) for i in range(6)], [mk(i) for i in range(10, 16)]]
        real = T.gate.places, T.split_days, T.walk
        T.gate.places, T.split_days = (lambda ps, theme: (ps, [])), (lambda ps, n: days)
        T.walk = lambda ps: 4 if len(ps) == 6 and ps[0]["name"] == "P0" else legs(ps)
        wc = [{"kind": "public", "name": "Public restroom", "info": "Free", "lat": 41.0 + k * 0.003, "lng": 28.9701} for k in range(20)]
        try: tour, why = T.build({"id": "x", "name": "X", "slug": "x"}, "landmarks", days[0] + days[1], wc, [], {"cafes": [], "names": set()})
        finally: T.gate.places, T.split_days, T.walk = real
        self.assertEqual([len(d["stops"]) for d in tour["days"]], [5, 6], why)

    def test_stop_in_another_place(self):
        self.assertIn("outside the city", self.broken(lambda t: t["days"][0]["stops"][2].update(lat=48.858, lng=2.294)))
        self.assertIn("off the walk", self.broken(lambda t: t["days"][0]["stops"][2].update(lat=41.906)))
        self.assertIn("comes twice", self.broken(lambda t: t["days"][1]["stops"][0].update(name="Museum 00")))

    def test_toilet_far_from_walk(self):
        self.assertIn("far from the walk", self.broken(lambda t: t["days"][0]["breaks"][0].update(lat=41.92)))
        self.assertIn("no public toilet", self.broken(lambda t: t["days"][0].update(breaks=[])))

    def test_unchecked_or_foreign_tour(self):
        self.assertIn("never checked", self.broken(lambda t: t.pop("gate")))
        self.assertIn("another city", self.broken(lambda t: t.update(city="rome2")))
        self.assertEqual(gate.published([sound_tour()], [dict(ROME, active=False)]), [])

    def test_same_walk_twice_and_turkish_words(self):
        twin = dict(sound_tour(), slug="galleries-in-2-days", h1="Rome's galleries in 2 days", theme="galleries")
        self.assertEqual(gate.twin(twin, [sound_tour()]), ["same walk as Rome's museums in 2 days"])
        with redirect_stdout(io.StringIO()): self.assertEqual(len(gate.published([sound_tour(), twin], [ROME])), 1)
        self.assertEqual(gate.twin(dict(twin, city="nice"), [sound_tour()]), [])
        self.assertIn("Turkish word", self.broken(lambda t: t["days"][0]["stops"][1].update(name="Kolezyum")))
        self.assertIn("Turkish word", self.broken(lambda t: t.update(h1="Osaka Castle and cevresi")))
        self.assertEqual(gate.tour(dict(sound_tour(), h1="Galata Köprüsü"), dict(ROME, country="TR")), [])

    def test_places(self):
        p = {"name": "Musei Capitolini", "q": "Q333906", "lat": 41.893, "lng": 12.483, "wd": {"latitude": 41.8929, "longitude": 12.4826}}
        el = lambda **t: [{"type": "way", "center": {"lat": 41.893, "lon": 12.483}, "tags": t}]
        self.assertEqual(gate.place(p, "museums", el(wikidata="Q333906", tourism="museum")), "")
        self.assertEqual(gate.place(p, "museums", el(name="Capitoline Museum", **{"name:it": "Musei Capitolini"}, tourism="museum")), "")
        self.assertIn("not on the map", gate.place(p, "museums", el(name="Bar Roma", amenity="cafe")))
        self.assertIn("not a place to visit", gate.place(p, "museums", el(name="Musei Capitolini", shop="gift")))
        self.assertIn("does not call it", gate.place(p, "sacred", el(wikidata="Q333906", tourism="museum")))
        self.assertIn("closed or gone", gate.place(p, "museums", el(wikidata="Q333906", **{"disused:tourism": "museum"})))
        self.assertIn("somewhere else", gate.place(dict(p, wd={"latitude": 45.46, "longitude": 9.19}), "museums", el(wikidata="Q333906", tourism="museum")))

    def test_city(self):
        x = {"id": "turin", "t": "Turin", "name": "Turin", "country": "IT", "min_lat": 44.96, "max_lat": 45.18, "min_lng": 7.53, "max_lng": 7.84, "toilets": 216, "center": 42}
        ent = {"id": "Q495", "claims": {"P625": [{"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": {"latitude": 45.079, "longitude": 7.676}}}}]}}
        node = [{"type": "node", "tags": {"place": "city", "name": "Torino", "name:en": "Turin"}}]
        check = lambda x=x, voy=(45.07, 7.69), iso={"IT"}, nodes=node, have=[ROME]: " | ".join(gate.city_problems(x, voy, ent, iso, nodes, have))
        self.assertEqual(check(), "")
        self.assertIn("country", check(iso={"FR"}))
        self.assertIn("somewhere else", check(voy=(45.9, 7.69)))
        self.assertIn("no city with this name", check(nodes=[{"type": "node", "tags": {"place": "city", "name": "Milano"}}]))
        self.assertIn("not enough toilets", check(x=dict(x, toilets=3)))
        self.assertIn("already on the site", check(have=[dict(ROME, id="turin")]))
        self.assertIn("overlaps", check(have=[dict(ROME, min_lat=45.0, max_lat=45.2, min_lng=7.6, max_lng=7.9)]))

    def test_opened_city_leaves_the_queue(self):
        state = {"queue": [{"id": "rome"}, {"id": "turin"}]}
        C.clean(state, [ROME]); self.assertEqual([x["id"] for x in state["queue"]], ["turin"])

    def test_silent_map_opens_nothing(self):
        real, C.gate.city = C.gate.city, lambda x, c: (_ for _ in ()).throw(gate.Down("no answer"))
        state = {"queue": [{"id": str(i), "t": str(i), "name": str(i), "country": "XX"} for i in range(5)]}
        try:
            with redirect_stdout(io.StringIO()): self.assertEqual(C.open_cities(state, [], 5), [])
        finally: C.gate.city = real
        self.assertEqual(len(state["queue"]), 5)


class Workflow(unittest.TestCase):
    def test_no_key_twice(self):
        """Aynı ayar iki kez yazılırsa GitHub dosyayı hiç çalıştırmaz ve gece güncellemesi durur."""
        for f in (Path(__file__).resolve().parents[1] / ".github/workflows").glob("*.yml"):
            seen = {}
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines()):
                m = re.match(r"( *)(- )?([A-Za-z_][\w-]*):(\s|$)", line)
                if not m: continue
                depth = len(m[1]) + (2 if m[2] else 0)
                seen = {k: v for k, v in seen.items() if k <= depth}
                if m[2]: seen[depth] = set()
                self.assertNotIn(m[3], seen.setdefault(depth, set()), f"{f.name}:{n + 1}")
                seen[depth].add(m[3])


class Page(unittest.TestCase):
    def test_every_ready_tour_renders(self):
        for t in render.load_tours(Path(__file__).resolve().parents[1]):
            h = render.tour_html(t)
            self.assertIn("CC BY-SA 4.0", h); self.assertIn("OpenStreetMap contributors", h)
            self.assertEqual(h.count('class="day"'), len(t["days"]))
            self.assertGreaterEqual(len(t["days"]), 2)
            for d in t["days"]:
                self.assertGreaterEqual(d["wc_total"], 1); self.assertLessEqual(d["gap"], T.MAX_GAP); self.assertLessEqual(d["km"], T.MAX_DAY / 1000)


if __name__ == "__main__": unittest.main()
