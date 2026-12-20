"""Walking minutes to the nearest beach, from the beaches of OpenStreetMap.

Google's answers name a beach with walking time only for a few stays (4 of 109 in the run of 20.12.2026), so
the distance comes from the outlines of every beach on Bali (natural=beach). They are fetched once a month
over the Overpass API in the GitHub workflow and kept next to the price data; the rating fills in the
minutes where neither the hand-made facts nor Google's answer have them. The estimate is the straight line
to the nearest point of a beach, times a detour factor, at walking speed; the page writes it as "ca.".

Data: © OpenStreetMap contributors, ODbL (named on the page).
"""

from __future__ import annotations

import bisect
import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from datetime import date
from pathlib import Path

from .modell import Unterkunft

# Overpass: the main server and public mirrors (wiki.openstreetmap.org/wiki/Overpass_API), then ohsome
# (api.ohsome.org, Heidelberg University, the same OpenStreetMap data as GeoJSON, a few weeks old). First run in
# GitHub Actions (20.12.2026): overpass-api.de "Network is unreachable", two mirrors answered something else
# than JSON; the error now names status, type and the start of the answer.
OVERPASS_URLS = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
                 "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
                 "https://overpass.kumi.systems/api/interpreter")
OHSOME_URL = "https://api.ohsome.org/v1/elements/geometry"
AGENT = "FairStay-Bali/1.0 (+https://github.com/hanoi96international-gif/Bali-Villa-)"
# all of Bali; Nusa Penida and the Gilis are outside or far from every stay
BALI = (-8.90, 114.40, -8.05, 115.75)
ABFRAGE = ('[out:json][timeout:120];(way["natural"="beach"]({b});relation["natural"="beach"]({b});'
           'node["natural"="beach"]({b}););out geom;')
# Streets are longer than the straight line. Calibrated on the 7 stays (Canggu) for which Google names a walking
# time to the beach (20.12.2026): with 1.3 the estimate was 3 minutes short in the median, with 2.0 the median
# error is 0 (single stays still differ by up to 5 minutes: Google walks to a named beach, not the nearest sand).
UMWEG = 2.0
METER_PRO_MINUTE = 75
MAX_MINUTEN = 40  # farther than this, nobody walks to the beach: no value
NAMEN = "© OpenStreetMap-Mitwirkende (ODbL)"


def abfrage(bbox: tuple[float, float, float, float] = BALI) -> str:
    return ABFRAGE.format(b=",".join(f"{x:g}" for x in bbox))


def aktuell(pfad: Path, tage: int, heute: date) -> bool:
    """The file exists and was fetched at most `tage` days ago."""
    try:
        stand = date.fromisoformat(json.loads(pfad.read_text(encoding="utf-8")).get("stand", ""))
    except (OSError, ValueError, AttributeError):
        return False
    return (heute - stand).days <= tage


def _text(roh: bytes) -> str:
    """Title and the start of the visible text of an HTML answer, for the log."""
    html = roh[:20000].decode("utf-8", "replace")
    titel = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", html, flags=re.S | re.I)
    text = " ".join(text.split())
    return (f"„{' '.join(titel.group(1).split())}“ " if titel else "") + text[:200]


def _anfragen(url: str, daten: dict, methode: str = "POST") -> dict:
    """Ask by POST (form) or GET (query), return the JSON answer; anything else raises with status, type, the
    address after redirects (urllib turns a redirected POST into a GET without the form) and the text."""
    kopf = {"User-Agent": AGENT, "Accept": "application/json"}
    form = urllib.parse.urlencode(daten)
    if methode == "GET":
        anfrage = urllib.request.Request(url + "?" + form, headers=kopf)
    else:
        anfrage = urllib.request.Request(url, data=form.encode(), headers=kopf)
    try:
        with urllib.request.urlopen(anfrage, timeout=180) as antwort:
            status, typ, roh, ziel = antwort.status, antwort.headers.get("Content-Type", ""), antwort.read(), \
                antwort.geturl()
    except urllib.error.HTTPError as e:
        status, typ, roh, ziel = e.code, e.headers.get("Content-Type", "") if e.headers else "", e.read() or b"", url
    try:
        if status == 200:
            return json.loads(roh)
    except ValueError:
        pass
    weiter = f" nach {ziel.split('?')[0]}" if ziel.split("?")[0] != url else ""
    raise RuntimeError(f"{methode} HTTP {status} {typ.split(';')[0]}{weiter}: {_text(roh)}")


def quellen(bbox: tuple[float, float, float, float] = BALI):
    """(name, url, form data, reader) in the order they are tried."""
    for url in OVERPASS_URLS:
        yield urllib.parse.urlsplit(url).hostname, url, {"data": abfrage(bbox)}, punkte_aus
    sued, west, nord, ost = bbox
    yield "api.ohsome.org", OHSOME_URL, {"bboxes": f"{west:g},{sued:g},{ost:g},{nord:g}",
                                         "filter": "natural=beach"}, punkte_aus_geojson


def holen(ziel: Path, bbox: tuple[float, float, float, float] = BALI, heute: date | None = None,
          anfragen=None) -> int:
    """Download the beaches and keep only their points: [[lat, lon], ...]. Returns the number of points."""
    anfragen = anfragen or _anfragen
    fehler: list[str] = []
    punkte: list[list[float]] = []
    quelle = ""
    for name, url, daten, lesen in quellen(bbox):
        for methode in ("POST", "GET"):  # some servers redirect a POST and lose the query
            try:
                punkte = lesen(anfragen(url, daten, methode))
            except Exception as e:  # the other method, then the next server
                fehler.append(f"{name}: {type(e).__name__} {e}")
                continue
            if punkte:
                break
            fehler.append(f"{name}: {methode} keine Strände")
        if punkte:
            quelle = name
            break
    for f in fehler:
        print(f"Strände: {f}")
    if not punkte:
        raise RuntimeError("keine Quelle für Strände erreichbar")
    ziel.parent.mkdir(parents=True, exist_ok=True)
    stand = (heute or date.today()).isoformat()
    ziel.write_text(json.dumps({"quelle": NAMEN, "server": quelle, "stand": stand, "punkte": punkte},
                               separators=(",", ":")), encoding="utf-8")
    return len(punkte)


def punkte_aus(antwort: dict) -> list[list[float]]:
    """Every point of every beach outline, rounded to about 10 m, without repeats."""
    gesehen: set[tuple[float, float]] = set()

    def dazu(lat, lon):
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            gesehen.add((round(lat, 4), round(lon, 4)))

    for e in antwort.get("elements") or []:
        if e.get("type") == "node":
            dazu(e.get("lat"), e.get("lon"))
        for p in e.get("geometry") or []:
            dazu(p.get("lat"), p.get("lon"))
        for m in e.get("members") or []:  # relations: outlines of their ways
            for p in m.get("geometry") or []:
                dazu(p.get("lat"), p.get("lon"))
    return [list(p) for p in sorted(gesehen)]


def punkte_aus_geojson(antwort: dict) -> list[list[float]]:
    """The same points from ohsome's GeoJSON (coordinates as [lon, lat], polygons nested)."""
    gesehen: set[tuple[float, float]] = set()

    def durch(koordinaten):
        if (isinstance(koordinaten, list) and len(koordinaten) >= 2
                and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in koordinaten[:2])):
            gesehen.add((round(koordinaten[1], 4), round(koordinaten[0], 4)))
        elif isinstance(koordinaten, list):
            for k in koordinaten:
                durch(k)

    for f in antwort.get("features") or []:
        g = (f or {}).get("geometry") or {}
        if g.get("type") == "GeometryCollection":
            for teil in g.get("geometries") or []:
                durch((teil or {}).get("coordinates"))
        else:
            durch(g.get("coordinates"))
    return [list(p) for p in sorted(gesehen)]


def laden(pfad: Path | None) -> list[tuple[float, float]]:
    if pfad is None or not pfad.exists():
        return []
    return sorted(tuple(p) for p in json.loads(pfad.read_text(encoding="utf-8")).get("punkte") or [])


def meter(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance on the earth; flat is exact enough over a few kilometres."""
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2))
    y = math.radians(lat2 - lat1)
    return 6_371_000 * math.hypot(x, y)


FENSTER = MAX_MINUTEN * METER_PRO_MINUTE / UMWEG / 111_000  # degrees of latitude that can still be walked


def gehminuten(lat: float, lon: float, punkte: list[tuple[float, float]]) -> float | None:
    """Minutes to the nearest beach point; `punkte` sorted by latitude (as laden and punkte_aus give them)."""
    von = bisect.bisect_left(punkte, lat - FENSTER, key=lambda p: p[0])
    bis = bisect.bisect_right(punkte, lat + FENSTER, key=lambda p: p[0])
    if von >= bis:
        return None
    naechster = min(meter(lat, lon, p[0], p[1]) for p in punkte[von:bis])
    minuten = max(1.0, round(naechster * UMWEG / METER_PRO_MINUTE))
    return minuten if minuten <= MAX_MINUTEN else None


def anwenden(unterkuenfte: dict[str, Unterkunft], punkte: list[tuple[float, float]]) -> dict[str, Unterkunft]:
    """Fill in the walk to the beach where nothing better is known; such values are marked as estimates."""
    if not punkte:
        return unterkuenfte
    ergebnis = {}
    for i, u in unterkuenfte.items():
        if u.strand_minuten is None and u.lat is not None and u.lon is not None:
            minuten = gehminuten(u.lat, u.lon, punkte)
            if minuten is not None:
                u = replace(u, strand_minuten=minuten, strand_geschaetzt=True)
        ergebnis[i] = u
    return ergebnis
