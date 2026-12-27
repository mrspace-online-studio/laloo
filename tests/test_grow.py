import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.grow import cities as C, render, tours as T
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

    def test_no_half_parenthesis(self):
        self.assertEqual(T.short("The Pantry on Figueroa Street boasts that it has never closed since it first opened in 1924 (want proof? There are no locks)."),
                         "The Pantry on Figueroa Street boasts that it has never closed since it first opened in 1924.")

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
