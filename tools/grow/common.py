"""Büyüme işçisinin ortak parçaları: ağ istekleri, Wikivoyage/Wikidata, Supabase, mesafe hesabı.
Yapay zeka, anahtar ya da ücretli servis kullanmaz; kaynaklar açık veridir."""
import json, math, os, re, time, unicodedata, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(__file__).resolve().parent / "data"
UA = "laloo.org growth worker (hello@laloo.org)"
SB_URL = os.environ.get("SUPABASE_URL", "https://tizfdnsjhhepxnqqrzuk.supabase.co")
SB_SECRET = os.environ.get("SUPABASE_SECRET", "")
DRY = os.environ.get("GROW_DRY", "") == "1"      # 1: veritabanına hiçbir şey yazma
VOY = "https://en.wikivoyage.org/w/api.php"
WD = "https://www.wikidata.org/w/api.php"
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]


def http(url, data=None, headers=None, method=None, timeout=60, tries=3):
    """JSON döner. 429/5xx ve ağ hatasında bekleyip yeniden dener."""
    for k in range(tries):
        try:
            req = urllib.request.Request(url, data=data, method=method, headers={"User-Agent": UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                txt = r.read().decode()
                return json.loads(txt) if txt else None
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or k == tries - 1: raise
            time.sleep(5 * (k + 1))
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError):
            if k == tries - 1: raise
            time.sleep(4 * (k + 1))


# ---------- Supabase ----------
def public_key():
    """Sitenin zaten herkese açık anahtarı (index.html içinde). Okuma için yeter."""
    m = re.search(r'SB_KEY\s*=\s*"([^"]+)"', (ROOT / "index.html").read_text(encoding="utf-8"))
    return m.group(1) if m else ""


def sb(path, method="GET", body=None, prefer="", secret=True):
    if DRY and method != "GET": raise RuntimeError("dry run: no writes")
    key = SB_SECRET if (secret and SB_SECRET) else public_key()
    h = {"apikey": key, "Content-Type": "application/json"}
    if prefer: h["Prefer"] = prefer
    return http(SB_URL + "/rest/v1/" + path, None if body is None else json.dumps(body).encode(), h, method, 60)


def sb_all(path):
    out, off = [], 0
    while True:
        part = sb(f"{path}&limit=1000&offset={off}")
        out += part
        if len(part) < 1000: return out
        off += 1000


# ---------- Wikivoyage / Wikidata ----------
def wiki(api, **q):
    """MediaWiki sorgusu; devam sayfalarını birleştirir, sayfaları {başlık: veri} olarak döner."""
    base = {"action": "query", "format": "json", "formatversion": "2", "maxlag": "5", **q}
    cont, pages, redirects = {}, {}, {}
    for _ in range(40):
        d = http(api, urllib.parse.urlencode({**base, **cont}).encode())
        if d.get("error", {}).get("code") == "maxlag": time.sleep(5); continue
        qq = d.get("query", {})
        for r in qq.get("redirects", []) + qq.get("normalized", []): redirects[r["from"]] = r["to"]
        for p in qq.get("pages", []):
            t = pages.setdefault(p["title"], {})
            for k, v in p.items():
                if isinstance(v, list) and isinstance(t.get(k), list): t[k] += v
                elif isinstance(v, dict) and isinstance(t.get(k), dict): t[k].update(v)
                else: t[k] = v
        if "continue" not in d: break
        cont = d["continue"]
        time.sleep(0.2)
    return pages, redirects


def chunks(seq, n):
    seq = list(seq)
    for i in range(0, len(seq), n): yield seq[i:i + n]


def entities(ids, props="claims|sitelinks|labels"):
    out = {}
    for part in chunks([i for i in dict.fromkeys(ids) if i], 50):
        d = http(WD, urllib.parse.urlencode({"action": "wbgetentities", "format": "json", "ids": "|".join(part),
                                             "props": props, "languages": "en"}).encode())
        for k, v in d.get("entities", {}).items(): out[k] = v
        time.sleep(0.2)
    return out


def claim_ids(ent, prop):
    """Geçerli (bitiş tarihi olmayan, varsa tercihli) değerlerin Wikidata kimlikleri."""
    cl = [c for c in (ent.get("claims") or {}).get(prop, []) if c.get("rank") != "deprecated"
          and c.get("mainsnak", {}).get("snaktype") == "value"]
    best = [c for c in cl if c.get("rank") == "preferred"] or [c for c in cl if "P582" not in (c.get("qualifiers") or {})] or cl
    vals = [c["mainsnak"]["datavalue"]["value"] for c in best]
    return [v["id"] if isinstance(v, dict) and "id" in v else v for v in vals]


def article(title):
    p, _ = wiki(VOY, prop="revisions", rvprop="content", rvslots="main", redirects="1", titles=title)
    for v in p.values():
        rev = v.get("revisions")
        if rev: return v["title"], rev[0]["slots"]["main"]["content"]
    return title, ""


# ---------- Coğrafya ----------
def dist(a, b, c, d):
    """Metre (küçük mesafede düzlem yaklaşımı yeterli)."""
    k = math.cos(math.radians((a + c) / 2))
    return 111195 * math.hypot(c - a, (((d - b + 540) % 360) - 180) * k)


def overpass(query, timeout=120):
    for k in range(2):
        for s in list(OVERPASS):
            try:
                req = urllib.request.Request(s, urllib.parse.urlencode({"data": query}).encode(), {"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)["elements"]
            except Exception as e:
                print("  overpass", s.split("/")[2], e)
                OVERPASS.remove(s); OVERPASS.append(s)          # yanıt vermeyen sunucu sona geçer
        time.sleep(20)
    return None


def slugify(s):
    s = unicodedata.normalize("NFKD", s.replace("ı", "i").replace("İ", "I").replace("ø", "o").replace("Ø", "O").replace("ł", "l")
                              .replace("Ł", "L").replace("ß", "ss").replace("đ", "d").replace("Đ", "D").replace("æ", "ae"))
    return re.sub(r"[^a-z0-9]+", "-", s.encode("ascii", "ignore").decode().lower()).strip("-")


def load(name, default):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def save(name, obj, compact=False):
    p = DATA / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=None if compact else 1,
                            separators=(",", ":") if compact else None) + "\n", encoding="utf-8")
