"""Her gece çalışan büyüme adımı: yeni şehir açar, sıradakileri kontrol eder, yeni rota yazar.
update.yml bunu build.py'den önce çağırır; build.py aynı koşuda verileri çeker ve sayfaları üretir."""
import os, sys, traceback
from datetime import date, timedelta
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.grow import cities as C, tours as R                      # noqa: E402
from tools.grow.common import DRY, load, save, sb_all               # noqa: E402
import pages                                                        # noqa: E402


def slug_of(c):
    return pages.SLUGS.get(c["id"]) or pages.slugify(pages.NAMES.get(c["id"], {}).get("en") or c["name"]) or c["id"]


def main():
    n_city, n_tour = int(os.environ.get("GROW_CITIES", "2")), int(os.environ.get("GROW_TOURS", "2"))
    state, notes, bad = load("state.json", {}), [], []
    cities = sb_all("cities?select=id,name,country,min_lat,min_lng,max_lat,max_lng,active&order=id")
    here = [c for c in cities if c["active"]]          # tuvaletleri yüklü şehirler; bu koşuda açılana rota sonraki koşuda
    n_city = state.get("open_now", n_city)              # bir kerelik daha büyük açılış; açılınca silinir
    print(f"{len(cities)} cities in the database")
    C.clean(state, cities)
    first = [("queue", lambda: C.refill(state, cities))] if len(state["queue"]) < n_city else []       # kuyruk boşsa önce doldur
    for label, step in first + [("cities", lambda: C.open_cities(state, cities, n_city)), ("queue", lambda: C.refill(state, cities)),
                                ("routes", lambda: R.grow(state, here, slug_of, n_tour))]:
        print(f"== {label}")
        try: got = step()
        except Exception as e:
            traceback.print_exc(); bad.append(f"{label}: {e}"); continue
        if label == "cities" and not DRY: cities += [dict(x, active=True) for x in got]      # kuyruk yeni açılanı yeniden seçmesin
        if label == "cities" and not DRY and "open_now" in state:          # yetişmeyen şehirler sonraki koşuda açılır
            state["open_now"] -= len(got)
            if state["open_now"] <= 0: del state["open_now"]
        names = [x.get("h1") or x["name"] for x in got]
        notes.append(f"queue {len(names)}" if label == "queue" else f"+{len(names)} {label}" + (f" ({', '.join(names)})" if names else ""))
        if label == "queue" and not names: bad.append("no city is ready to open")
    # Sessizce durmasın: 3 gündür yeni şehir yoksa koşu panelde kırmızı görünür
    last = max((x["date"] for x in state.get("opened", [])), default=None)
    if last and last < (date.today() - timedelta(days=3)).isoformat(): bad.append(f"no new city since {last}")
    save("state.json", state)
    text = f"{len(cities)} cities, " + ", ".join(notes) + (" | PROBLEM " + "; ".join(bad) if bad else "")
    print(text)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f: f.write(f"summary={text[:290]}\nok={'false' if bad else 'true'}\n")


if __name__ == "__main__": main()
