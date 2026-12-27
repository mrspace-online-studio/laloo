"""Rota sayfaları: her yürüyüş tek sayfada, İngilizce sayfada Türkçe sözcük yok, eski adresler canlı bir sayfaya gider."""
import html, json, re, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.grow import gate          # noqa: E402

TO = re.compile(r'http-equiv="refresh" content="0; url=https://www\.laloo\.org([^"]+)"')


class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live, cls.moved = {}, {}
        for f in sorted((ROOT / "routes").rglob("index.html")):
            s = f.read_text(encoding="utf-8"); at = "/" + f.parent.relative_to(ROOT).as_posix() + "/"; to = TO.search(s)
            if to: cls.moved[at] = to[1]
            else: cls.live[at] = s

    def test_one_page_for_each_walk(self):
        walks = {}
        for at, s in self.live.items():
            i = s.find("var LR=")
            if i > 0: walks[at] = [(m["lat"], m["lon"]) for m in json.JSONDecoder().raw_decode(s[i + 7:])[0]["ms"]]
        self.assertGreater(len(walks), 40)
        ats = sorted(walks)
        self.assertEqual([(a, b) for i, a in enumerate(ats) for b in ats[i + 1:] if gate.same_walk(walks[a], walks[b])], [])

    def test_no_turkish_words_on_english_pages(self):
        left = []
        for at, s in self.live.items():
            if at.startswith("/routes/istanbul"): continue
            for x in re.findall(r"<title>(.*?)</title>|<h[123][^>]*>(.*?)</h[123]>|<span class=\"tag\">(.*?)</span>|<li><a [^>]*>(.*?)</a>", s, re.S):
                x = html.unescape("".join(x))
                if gate.TURKISH.search(x): left.append((at, x))
        self.assertEqual(left, [])

    def test_old_addresses_lead_to_a_live_page(self):
        self.assertEqual([(a, b) for a, b in self.moved.items() if b not in self.live], [])
        self.assertEqual([(at, h) for at, s in self.live.items() for h in re.findall(r'href="(/routes/[^"#?]*)"', s) if h in self.moved], [])


if __name__ == "__main__": unittest.main()
