"""Give every public page the site look: white ground, purple, orange line.

Runs on the staged copy right before deployment (indexing-pages.yml), so city
and route pages written by the nightly job, blog posts and hand-made pages all
get it, today and later. The page templates themselves stay untouched.

    python3 tools/theme.py _site
"""
import json
import re
import sys
from pathlib import Path

LINK = '<link rel="stylesheet" href="/assets/laloo-theme.css?v=3">'
MAPS = '<script src="/assets/laloo-maps.js?v=1" defer></script>'      # folds the map credits on phones
UNITS = '<script src="/assets/laloo-units.js?v=1" defer></script>'    # miles or kilometres, by phone or place
DISTANCE = re.compile(r"\d(?:</b>|</strong>)?[ \u00a0-](?:km|kilomet(?:er|re)s?|met(?:er|re)s?|m|miles?|mi)\b")
LONG_KM = re.compile(r"(?<![\d.,])(\d{1,3}\.\d{2,3})(?=(?:</b>|</strong>)?[ \u00a0-](?:km|kilomet))")
SKIP = {"index.html", "admin.html", "explore.css"}            # already drawn in the new look
SKIP_DIRS = ("no-scrape/", "assets/sponsor/", "assets/fonts/")

COLORS = {
    # ink, purple, orange
    "#10223d": "#2b1520", "#0d1522": "#2b1520", "#1c4fa0": "#7a1257", "#133c7c": "#5c0c41", "#1c7cf0": "#2b1520",
    "#f2a516": "#f07a12", "#f39a1e": "#f07a12", "#f7a31c": "#f07a12", "#7fd79a": "#f07a12",
    "#1b7a3a": "#a84800", "#22a35a": "#a84800", "#e0453a": "#a84800", "#e02424": "#7a1257", "#b01c1c": "#7a1257",
    # grounds, lines, quiet text
    "#fefef8": "#ffffff", "#e6e1d4": "#e9e1e4", "#e8f0fb": "#f6edf2", "#e3f6e8": "#fdeedd", "#fff4df": "#f4eff1", "#fff3d6": "#f4eff1",
    "#8a5a00": "#6a5560", "#5f6b7d": "#6a5560", "#6b7688": "#6a5560", "#5b6b82": "#6a5560", "#8a8578": "#6a5560", "#4a5566": "#5a4750", "#8a94a6": "#8a7480",
    "#eef3fa": "#f9f5f6", "#f5f7fa": "#faf7f8", "#e9eef3": "#f0eeee", "#d3dae3": "#ddd1d6", "#c5d0de": "#ddd1d6", "#d9dfe8": "#ddd1d6", "#c9d4e4": "#ddd1d6",
    "#f6f1e4": "#faf7f8", "#f6f2ea": "#faf7f8", "#fdfaf2": "#faf7f8", "#f6f4ec": "#faf7f8",
    "#ece6d6": "#e9e1e4", "#e9e3d3": "#e9e1e4", "#e6d7b8": "#e9e1e4", "#e3e0d6": "#e9e1e4", "#e3ddd0": "#e9e1e4", "#f3e3bd": "#e9e1e4", "#c9c2b0": "#ddd1d6",
}
RGB = {"28,79,160": "122,18,87", "16,34,61": "43,21,32", "242,165,22": "240,122,18", "127,215,154": "240,122,18", "27,122,58": "168,72,0"}
HEX = re.compile("|".join(COLORS), re.I)
RGBA = re.compile(r"(rgba?\(\s*)(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", re.I)
DARK = re.compile(r"@media\s*\(\s*prefers-color-scheme\s*:\s*dark\s*\)\s*\{", re.I)


def drop_dark(text):
    """The ground is white for everyone, so dark mode rules go."""
    while (m := DARK.search(text)):
        depth, i = 1, m.end()
        while depth and i < len(text):
            depth += {"{": 1, "}": -1}.get(text[i], 0); i += 1
        text = text[:m.start()] + text[i:]
    return text


def recolor(text):
    text = HEX.sub(lambda m: COLORS[m.group().lower()], drop_dark(text))
    def rgb(m):
        new = RGB.get(",".join(m.group(2, 3, 4)))
        return m.group(1) + new if new else m.group()
    return RGBA.sub(rgb, text)


VIEWPORT = '<meta name="viewport" content="width=device-width,initial-scale=1">'


def page(text):
    if LINK in text or "</head>" not in text: return text
    extra = LINK if 'name="viewport"' in text else VIEWPORT + "\n" + LINK
    if "maplibregl.Map(" in text: extra += "\n" + MAPS
    if DISTANCE.search(text): extra += "\n" + UNITS
    text = LONG_KM.sub(lambda m: f"{round(float(m.group()), 1):g}", text)         # 2.304 km reads as 2.3 km, 3.976 as 4
    return recolor(text).replace("</head>", extra + "\n</head>", 1)


def count_cities(root):
    """The home page says how many cities there are: 202 becomes 200+, 214 becomes 210+."""
    n = len(json.loads((root / "cities.json").read_text(encoding="utf-8"))) // 10 * 10
    home = root / "index.html"
    home.write_text(re.sub(r"(<b data-cities>)[^<]*", rf"\g<1>{n}+", home.read_text(encoding="utf-8")), encoding="utf-8")
    return n


def apply(root):
    n = 0
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.suffix not in (".html", ".css") or rel in SKIP or rel.startswith(SKIP_DIRS) or rel == "assets/laloo-theme.css": continue
        old = p.read_text(encoding="utf-8")
        new = page(old) if p.suffix == ".html" else recolor(old)
        if new != old: p.write_text(new, encoding="utf-8"); n += 1
    return n


if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "_site")
    if not (root / "index.html").exists(): sys.exit(f"{root} is not a staged site")
    print(f"site look: {apply(root)} files, {count_cities(root)}+ cities")
