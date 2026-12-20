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
import urllib.parse
import urllib.request
from dataclasses import replace
from datetime import date
from pathlib import Path

from .modell import Unterkunft

# the main Overpass server, then two public mirrors (a busy server answers 429 or 504)
OVERPASS_URLS = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
                 "https://overpass.private.coffee/api/interpreter")
# all of Bali; Nusa Penida and the Gilis are outside or far from every stay
BALI = (-8.90, 114.40, -8.05, 115.75)
ABFRAGE = ('[out:json][timeout:120];(way["natural"="beach"]({b});relation["natural"="beach"]({b});'
           'node["natural"="beach"]({b}););out geom;')
UMWEG = 1.3  # streets are longer than the straight line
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


def holen(ziel: Path, bbox: tuple[float, float, float, float] = BALI, heute: date | None = None) -> int:
    """Download the beaches and keep only their points: [[lat, lon], ...]. Returns the number of points."""
    daten = urllib.parse.urlencode({"data": abfrage(bbox)}).encode()
    fehler: list[str] = []
    punkte: list[list[float]] = []
    for url in OVERPASS_URLS:
        anfrage = urllib.request.Request(url, data=daten,
                                         headers={"User-Agent": "FairStay-Bali (github.com/hanoi96international-gif)"})
        try:
            with urllib.request.urlopen(anfrage, timeout=180) as antwort:
                punkte = punkte_aus(json.load(antwort))
        except Exception as e:  # try the next server
            fehler.append(f"{urllib.parse.urlsplit(url).hostname}: {type(e).__name__} {e}")
            continue
        if punkte:
            break
        fehler.append(f"{urllib.parse.urlsplit(url).hostname}: keine Strände")
    if not punkte:
        raise RuntimeError("Overpass: " + "; ".join(fehler))
    ziel.parent.mkdir(parents=True, exist_ok=True)
    stand = (heute or date.today()).isoformat()
    ziel.write_text(json.dumps({"quelle": NAMEN, "stand": stand, "punkte": punkte}, separators=(",", ":")),
                    encoding="utf-8")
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
