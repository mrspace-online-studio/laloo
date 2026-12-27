"""Run: python3 -m unittest discover -s tests -p test_theme.py -v"""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("theme", Path(__file__).resolve().parents[1] / "tools" / "theme.py")
T = importlib.util.module_from_spec(spec); spec.loader.exec_module(T)
OLD = "<html><head><style>:root{--blue:#1c4fa0}@media (prefers-color-scheme:dark){:root{--blue:#8fb4ff}header img{background:#fefef8}}a{color:RGBA(28, 79,160,.5)}</style></head><body>x</body></html>"


class Theme(unittest.TestCase):
    def test_old_look_becomes_new_look(self):
        new = T.page(OLD)
        self.assertIn("--blue:#7a1257", new); self.assertIn("122,18,87,.5)", new); self.assertIn(T.LINK, new)
        self.assertNotIn("prefers-color-scheme", new); self.assertNotIn("8fb4ff", new)
        self.assertEqual(new.count("{"), new.count("}"))

    def test_twice_is_the_same_as_once(self):
        self.assertEqual(T.page(T.page(OLD)), T.page(OLD))
        self.assertEqual(T.recolor(T.recolor(OLD)), T.recolor(OLD))

    def test_home_and_panel_are_left_alone(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); (root / "assets" / "sponsor").mkdir(parents=True); (root / "rome").mkdir()
            for f in ("index.html", "admin.html", "rome/index.html", "assets/sponsor/a.css"): (root / f).write_text(OLD, encoding="utf-8")
            self.assertEqual(T.apply(root), 1)
            self.assertEqual((root / "index.html").read_text(encoding="utf-8"), OLD)
            self.assertEqual(T.apply(root), 0)

    def test_city_count_follows_the_list(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "cities.json").write_text(json.dumps([{"id": i} for i in range(214)]), encoding="utf-8")
            (root / "index.html").write_text("IN <b data-cities>200+</b> CITIES <b>5</b> <b data-cities>1+</b>", encoding="utf-8")
            self.assertEqual(T.count_cities(root), 210)
            self.assertEqual((root / "index.html").read_text(encoding="utf-8"), "IN <b data-cities>210+</b> CITIES <b>5</b> <b data-cities>210+</b>")

    def test_only_map_pages_get_the_credit_fold(self):
        self.assertNotIn(T.MAPS, T.page(OLD))
        self.assertEqual(T.page(OLD.replace("x</body>", "<script>new maplibregl.Map({})</script></body>")).count(T.MAPS), 1)

    def test_distances_are_rounded_and_convertible(self):
        old = OLD.replace("x</body>", "<b>2.304 km</b> <b>1.56</b> km, 2.251 kilometers, 0.8 km, 3.976 km, 24 min</body>")
        new = T.page(old)
        self.assertIn("<b>2.3 km</b> <b>1.6</b> km, 2.3 kilometers, 0.8 km, 4 km, 24 min", new)
        self.assertEqual(new.count(T.UNITS), 1); self.assertNotIn(T.UNITS, T.page(OLD))
        self.assertEqual(T.page(new), new)


if __name__ == "__main__":
    unittest.main()
