"""Hotel classes from OpenStreetMap (tag "stars"), for stays whose class neither Google nor kuratiert.json knows.

Counted on 21.12.2026 in the Geofabrik extract of Nusa Tenggara: on Bali 5,973 hotels, guesthouses, hostels,
apartments and motels, 117 of them with stars (5 stars 37, 4 stars 36, 3 stars 25, 2 stars 10, 1 star 6, "0" 2,
"3.5" 1), all with a name, nearly all big hotels and resorts (Maya Ubud, Alila Villas Uluwatu, Aston Canggu Beach
Resort ...). Few, but free and exactly the hotels Google's class search reaches late. Asked once a month with
Overpass, from the servers of strand.OVERPASS_URLS (that day overpass-api.de answered 502 and 406, the mirror
maps.mail.ru gave the count at once; the ohsome API v1 has moved and answers with its documentation).

A stay takes the class of the OpenStreetMap hotel with the same name nearby, stricter than the match with
Google (xotelo.gleich): the same distinctive words, or at least two shared and half of the longer name, up to
250 m; up to 1 km only the same words, at least two. One shared word is not enough: with the rule for Google,
"Rama Residence Padma" took the 5 stars of its neighbour "Padma Resort Legian", and "Segara Villas" the 3 stars
of "Angkul-Angkul Segara Beach Kuta" (21.12.2026). Google's class comes first, kuratiert.json last.

Data: © OpenStreetMap contributors, ODbL (named on the page).
"""

from __future__ import annotations

import json
import re
import urllib.parse
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Callable

from . import strand, xotelo
from .modell import Unterkunft

ABFRAGE = ('[out:json][timeout:120];nwr["tourism"~"^(hotel|resort|guest_house|motel|apartment)$"]["stars"]({b});'
           'out tags center;')
# "4", "4.5", "4,5", "4S" (superior): the whole stars; "0" and anything else is no class
STERNE = re.compile(r"\s*([1-5])(?:[.,]5|\s*s)?\s*", re.I)


def wert(text) -> int | None:
    treffer = STERNE.fullmatch(str(text or ""))
    return int(treffer.group(1)) if treffer else None


def hotels_aus(antwort: dict) -> list[list]:
    """[name, stars, lat, lon] of every named hotel with a valid class in an Overpass answer."""
    hotels = []
    for e in antwort.get("elements") or []:
        tags = e.get("tags") or {}
        mitte = e.get("center") or e
        name, sterne, lat, lon = (tags.get("name") or "").strip(), wert(tags.get("stars")), mitte.get("lat"), \
            mitte.get("lon")
        if name and sterne and isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            hotels.append([name[:120], sterne, round(lat, 5), round(lon, 5)])
    return sorted(hotels)


def holen(ziel: Path, bbox: tuple[float, float, float, float] = strand.BALI, heute: date | None = None,
          anfragen: Callable = strand._anfragen, protokoll: Callable[[str], None] = print) -> int:
    """Ask the Overpass servers in turn (POST, then GET) and keep the hotels of the first answer that has some.
    Returns their number; raises when no server had any (the old file stays)."""
    abfrage = ABFRAGE.format(b=",".join(f"{x:g}" for x in bbox))
    fehler: list[str] = []
    for url in strand.OVERPASS_URLS:
        host = urllib.parse.urlsplit(url).hostname
        for methode in ("POST", "GET"):
            try:
                hotels = hotels_aus(anfragen(url, {"data": abfrage}, methode))
            except Exception as e:  # the other method, then the next server
                fehler.append(f"{host}: {type(e).__name__} {e}")
                protokoll(f"Hotelsterne: {fehler[-1]}")
                continue
            if hotels:
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_text(json.dumps({"quelle": strand.NAMEN, "herkunft": f"Overpass {host}",
                                            "stand": (heute or date.today()).isoformat(), "hotels": hotels},
                                           ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                return len(hotels)
            fehler.append(f"{host}: {methode} keine Hotels")
    raise RuntimeError(f"Hotelsterne nicht geladen ({len(fehler)} Versuche): " + "; ".join(fehler[-3:]))


def aktuell(pfad: Path, tage: int, heute: date) -> bool:
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        return bool(daten.get("hotels")) and (heute - date.fromisoformat(daten.get("stand", ""))).days <= tage
    except (OSError, ValueError, AttributeError, TypeError):
        return False


def laden(pfad: Path | None) -> list[Unterkunft]:
    """The hotels of the file as Unterkunft (for xotelo.gleich); none without a file."""
    if pfad is None or not pfad.exists():
        return []
    try:
        hotels = json.loads(pfad.read_text(encoding="utf-8")).get("hotels") or []
    except (OSError, ValueError, AttributeError):
        return []
    return [Unterkunft(id=f"osm-{i}", name=str(n), gegend="", art="hotel", sterne=s, lat=lat, lon=lon)
            for i, (n, s, lat, lon) in enumerate(hotels)
            if isinstance(s, int) and 1 <= s <= 5 and isinstance(lat, (int, float)) and isinstance(lon, (int, float))]


def gleich(u: Unterkunft, o: Unterkunft) -> bool:
    abstand = xotelo._meter(u, o)
    if abstand is None or abstand > 1000:
        return False
    wu, wo = xotelo._woerter(u.name), xotelo._woerter(o.name)
    if not wu or not wo:
        return False
    if wu == wo:
        return abstand <= 250 or len(wu) >= 2
    gemeinsam = len(wu & wo)
    return abstand <= 250 and gemeinsam >= 2 and gemeinsam / max(len(wu), len(wo)) >= 0.5


def anwenden(unterkuenfte: dict[str, Unterkunft], osm: list[Unterkunft]) -> tuple[dict[str, Unterkunft], int]:
    """Hotels without a class, and "villas" of unknown size (villa resorts, like xotelo.anreichern), take the
    class of the same OpenStreetMap hotel. Returns the stays and how many got a class."""
    if not osm:
        return unterkuenfte, 0
    ergebnis, neu = dict(unterkuenfte), 0
    for i, u in unterkuenfte.items():
        if u.sterne is not None or u.lat is None or u.lon is None:
            continue
        if not (u.art == "hotel" or (u.art == "villa" and u.groesse_unbekannt)):
            continue
        treffer = [o for o in osm if abs(o.lat - u.lat) < 0.01 and abs(o.lon - u.lon) < 0.01 and gleich(u, o)]
        if treffer:
            o = min(treffer, key=lambda o: strand.meter(u.lat, u.lon, o.lat, o.lon))
            ergebnis[i] = replace(u, art="hotel", sterne=o.sterne)
            neu += 1
    return ergebnis, neu
