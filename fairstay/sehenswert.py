"""Things to see on Bali from OpenStreetMap: temples, waterfalls, viewpoints, museums, markets, nature, parks.

Asked once a month with Overpass, from the servers of strand.OVERPASS_URLS (like the hotel classes in sterne.py),
and kept in daten/sehenswert.json; the page lists them per area and next to each stay, with a route at Google
Maps (a plain link). OpenStreetMap has thousands of small temples and village markets on Bali, so temples,
markets and historic places count only with a Wikidata or Wikipedia link (a sign of a place people know), the
rest needs a name; each place gets points for such a link, for being a tourist sight, for a German or English
name and for how well it is mapped (number of tags), and the file keeps the MAX best. The same name within
DOPPELT_M is one place (a temple drawn as a point and as an outline).

Data: © OpenStreetMap contributors, ODbL (named on the page).
"""

from __future__ import annotations

import json
import re
import urllib.parse
from datetime import date
from pathlib import Path
from typing import Callable

from . import strand
from .modell import gegend_aus_lage

ABFRAGE = ('[out:json][timeout:180];('
           'nwr["tourism"~"^(attraction|viewpoint|museum|gallery|theme_park|zoo|aquarium)$"]["name"]({b});'
           'nwr["natural"~"^(waterfall|volcano|hot_spring)$"]["name"]({b});'
           'nwr["waterway"="waterfall"]["name"]({b});'
           'nwr["amenity"~"^(place_of_worship|marketplace)$"]["name"]["wikidata"]({b});'
           'nwr["historic"]["name"]["wikidata"]({b});'
           'nwr["leisure"~"^(water_park|nature_reserve)$"]["name"]({b});'
           'nwr["boundary"="national_park"]["name"]({b});'
           ');out tags center qt;')
VERSION = 2  # a file of another version is fetched again (2: churches and mosques only as sights)
MAX = 900
MIN_PUNKTE = 1.0  # below: a name and little else (a dive shop drawn as a water park, an entrance gate)
DOPPELT_M = 300
GLEICH_WIKIDATA_M = 2000  # the same Wikidata item this near is the same place (the rock and the temple)
ALLGEMEIN = {"pura", "temple", "tempel", "the", "of", "bali", "and", "&"}
# kinds in the order they are tested; the page has a word and an icon for each
ARTEN = ("wasserfall", "tempel", "aussicht", "museum", "markt", "freizeit", "natur", "denkmal", "sehenswert")
_ARTPUNKTE = {"wasserfall": 2, "tempel": 1, "natur": 1, "aussicht": 1, "freizeit": 1}
SEHENSWUERDIG = ("attraction", "viewpoint", "museum", "gallery", "theme_park", "zoo", "aquarium")
WIKIPEDIA = re.compile(r"([a-z]{2,3}):(.{1,150})")


def art(tags: dict) -> str | None:
    t = tags.get
    if t("natural") == "waterfall" or t("waterway") == "waterfall":
        return "wasserfall"
    if ((t("amenity") == "place_of_worship" and t("religion") in ("hindu", "buddhist"))
            or t("historic") == "temple" or t("building") == "temple"):
        return "tempel"
    if t("tourism") == "viewpoint":
        return "aussicht"
    if t("tourism") in ("museum", "gallery"):
        return "museum"
    if t("amenity") == "marketplace":
        return "markt"
    if t("tourism") in ("theme_park", "zoo", "aquarium") or t("leisure") == "water_park":
        return "freizeit"
    if (t("natural") in ("volcano", "hot_spring") or t("leisure") == "nature_reserve"
            or t("boundary") == "national_park"):
        return "natur"
    if t("historic"):
        return "denkmal"
    if t("tourism") == "attraction":
        return "sehenswert"
    return None


def wikipedia(tags: dict) -> str:
    """'lang:Title' of the German article, else of the one the place names; empty without one."""
    for wert in (f"de:{tags['wikipedia:de']}" if tags.get("wikipedia:de") else "", tags.get("wikipedia") or ""):
        treffer = WIKIPEDIA.fullmatch(wert.strip())
        if treffer and "<" not in wert and "\n" not in wert:
            return f"{treffer.group(1)}:{treffer.group(2).strip()}"
    return ""


def punkte(tags: dict, a: str) -> float:
    p = 6 if tags.get("wikidata") or tags.get("wikipedia") else 0
    p += 2 if tags.get("tourism") in SEHENSWUERDIG else 0
    p += 1 if tags.get("name:de") or tags.get("name:en") else 0
    p += _ARTPUNKTE.get(a, 0) + min(len(tags), 20) / 10
    return round(p, 1)


def _woerter(name: str) -> frozenset[str]:
    return frozenset(w for w in re.findall(r"\w+", name.casefold()) if w not in ALLGEMEIN)


def doppelt(a: tuple, b: tuple) -> bool:
    """(name, lat, lon, wikidata): the same Wikidata item nearby, or names of which one holds the other's words
    ("Tanah Lot", "Tanah Lot Temple") close together."""
    abstand = strand.meter(a[1], a[2], b[1], b[2])
    if a[3] and a[3] == b[3]:
        return abstand <= GLEICH_WIKIDATA_M
    wa, wb = _woerter(a[0]), _woerter(b[0])
    return abstand <= DOPPELT_M and bool(wa) and bool(wb) and (wa <= wb or wb <= wa)


def orte_aus(antwort: dict, maximal: int = MAX) -> list[list]:
    """[name, kind, lat, lon, points, wikipedia] of the best named places on Bali in an Overpass answer.
    Houses of worship count as temples when Hindu or Buddhist; churches and mosques only as a marked sight."""
    orte = []
    for e in antwort.get("elements") or []:
        tags = e.get("tags") or {}
        mitte = e.get("center") or e
        lat, lon = mitte.get("lat"), mitte.get("lon")
        name = re.sub(r"\s+", " ", str(tags.get("name:de") or tags.get("name:en") or tags.get("name") or "")).strip()
        a = art(tags)
        if not name or a is None or not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            continue
        if gegend_aus_lage(lat, lon) is None:  # Java and Lombok lie inside the box, far from every area
            continue
        if (tags.get("amenity") == "place_of_worship" and tags.get("religion") not in ("hindu", "buddhist")
                and tags.get("tourism") not in SEHENSWUERDIG):
            continue
        p = punkte(tags, a)
        if p >= MIN_PUNKTE:
            orte.append(([name[:80], a, round(lat, 5), round(lon, 5), p, wikipedia(tags)],
                         (name, lat, lon, str(tags.get("wikidata") or ""))))
    orte.sort(key=lambda o: (-o[0][4], o[0][0]))
    behalten: list[tuple] = []
    for o in orte:
        if not any(doppelt(o[1], b[1]) for b in behalten):
            behalten.append(o)
    return [o for o, _ in behalten[:maximal]]


def holen(ziel: Path, bbox: tuple[float, float, float, float] = strand.BALI, heute: date | None = None,
          anfragen: Callable = strand._anfragen, protokoll: Callable[[str], None] = print) -> int:
    """Ask the Overpass servers in turn (POST, then GET) and keep the places of the first answer that has some.
    Returns their number; raises when no server had any (the old file stays)."""
    abfrage = ABFRAGE.format(b=",".join(f"{x:g}" for x in bbox))
    fehler: list[str] = []
    for url in strand.OVERPASS_URLS:
        host = urllib.parse.urlsplit(url).hostname
        for methode in ("POST", "GET"):
            try:
                orte = orte_aus(anfragen(url, {"data": abfrage}, methode))
            except Exception as e:  # the other method, then the next server
                fehler.append(f"{host}: {type(e).__name__} {e}")
                protokoll(f"Sehenswertes: {fehler[-1]}")
                continue
            if orte:
                ziel.parent.mkdir(parents=True, exist_ok=True)
                arten = {a: sum(o[1] == a for o in orte) for a in ARTEN}
                protokoll("Sehenswertes: " + ", ".join(f"{n} {a}" for a, n in arten.items() if n))
                ziel.write_text(json.dumps({"version": VERSION, "quelle": strand.NAMEN, "herkunft": f"Overpass {host}",
                                            "stand": (heute or date.today()).isoformat(), "orte": orte},
                                           ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                return len(orte)
            fehler.append(f"{host}: {methode} nichts Sehenswertes")
    raise RuntimeError(f"Sehenswertes nicht geladen ({len(fehler)} Versuche): " + "; ".join(fehler[-3:]))


def aktuell(pfad: Path, tage: int, heute: date) -> bool:
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        return (bool(daten.get("orte")) and daten.get("version") == VERSION
                and (heute - date.fromisoformat(daten.get("stand", ""))).days <= tage)
    except (OSError, ValueError, AttributeError, TypeError):
        return False


def laden(pfad: Path | None) -> tuple[list[list], str]:
    """The places of the file, checked, and the credit line; none without a file."""
    if pfad is None or not pfad.exists():
        return [], ""
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [], ""
    orte = []
    for o in daten.get("orte") or []:
        if (isinstance(o, list) and len(o) == 6 and isinstance(o[0], str) and o[1] in ARTEN
                and all(isinstance(x, (int, float)) for x in o[2:5]) and isinstance(o[5], str) and o[4] >= MIN_PUNKTE):
            orte.append([o[0][:80], o[1], o[2], o[3], o[4], o[5] if WIKIPEDIA.fullmatch(o[5]) else ""])
    return orte, str(daten.get("quelle") or strand.NAMEN) if orte else ""
