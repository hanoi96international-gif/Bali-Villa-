"""Collect stay prices from Xotelo (https://xotelo.com): free, no key, no search limit.

Xotelo reads TripAdvisor's price comparison: for a property and dates it returns the nightly rate of every
booking site TripAdvisor shows (Agoda, Booking.com, Expedia, Trip.com, the hotel's own website ...).
Checked live on 20.12.2026 (Canggu, 23.-26.12., 2 adults, EUR):
- /list?location_key=g311298 (Canggu) gives 1237 properties, 100 per page: name, key, accommodation_type
  ("Hotel", "Villa", "Guest house", ...), review_summary (rating 1-5, count), geo, url, merchandising_labels.
  Other areas: Seminyak g469404, Pecatu/Uluwatu g1380108, Ubud g297701.
- /rates?hotel_key=...&chk_in=...&chk_out=...&adults=2&currency=EUR gives result.rates [{code, name, rate}],
  rate per room and night, about 3 seconds per answer.
- The rates are often without taxes: ZIN Canggu 72 EUR at Agoda against 89 EUR with taxes at Google Hotels,
  Aston Canggu 45 against 52 (Bali's hotel tax and service are 21 %). Prices of this source are therefore
  compared only with each other (Angebot.quelle "xotelo").
Xotelo is run by one developer and lives on donations; the collector asks slowly, one property at a time.
It is not an official TripAdvisor service; before a commercial start, ask Xotelo for permission or use its
paid plan, or a partner API of Agoda or Booking.com.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from .modell import Angebot, Unterkunft, bild_link
from .serpapi import NAECHTE, PENSION_WOERTER, ZAHLWOERTER, ZIMMER_IM_NAMEN, roh_aufraeumen
from .strand import meter

URL = "https://data.xotelo.com/api/"
# TripAdvisor locations of the areas (checked 20.12.2026 against the coordinates of their properties)
ORTE = {"canggu": "g311298", "seminyak": "g469404", "uluwatu": "g1380108", "ubud": "g297701"}
PRO_GEGEND = 100  # properties per area and run, by TripAdvisor's "best value"
PAUSE = 1.0  # seconds between two requests
MAX_FEHLER = 5  # consecutive failed requests: the service is down or refuses, stop the run
# The floor of Google's hotel search (rating 8 = 4.0 of 5). Without it poorly rated places look like deals:
# "Pondok Indah Bungalow Bingin", rated 2.8 of 5, came out 43 % below the guesthouses around (20.12.2026).
MIN_NOTE = 8.0
PENSIONEN = {"guest house", "bed and breakfast", "inn", "lodge", "specialty b&b", "specialty inn",
             "homestay", "farm stay"}
VILLEN = {"villa", "vacation rental"}
# TripAdvisor's type is the owner's choice: "Serenity Eco Guesthouse", "Oasis Bungalows" and "The Pande Hill
# Homestay" are listed as villas (seen 20.12.2026). The name wins.
PENSION_IM_NAMEN = re.compile(r"\b(home ?stay|guest ?house|losmen|bungalows?|pondok)\b", re.I)
# Hostels are left out: their rate is often a bed in a dormitory, not a room for two
HOSTEL = re.compile(r"\b(hostel|dorm|dormitory)s?\b", re.I)

Abruf = Callable[[str, dict], dict]


def http_abruf(pfad: str, params: dict) -> dict:
    anfrage = urllib.request.Request(URL + pfad + "?" + urllib.parse.urlencode(params),
                                     headers={"User-Agent": "FairStay-Bali (price research, slow)"})
    try:
        with urllib.request.urlopen(anfrage, timeout=60) as antwort:
            return json.load(antwort)
    except urllib.error.HTTPError as fehler:
        raise RuntimeError(f"HTTP {fehler.code}") from None


def _zimmer(name: str) -> int:
    treffer = ZIMMER_IM_NAMEN.search(name)
    if not treffer:
        return 1
    wort = treffer.group(1).lower()
    return max(1, min(10, ZAHLWOERTER.get(wort) or int(wort)))


def unterkunft_aus(eintrag: dict, gegend: str) -> Unterkunft | None:
    """A property of the list, or None for a hostel. Pool and hotel class are not in it: villas count as
    having their own pool (nearly all villas on Bali do), hotels and resorts a shared one, guesthouses none.
    A matching property of Google Hotels later brings the stars from there (abgleich). A villa without the
    number of bedrooms in its name is of unknown size: TripAdvisor's rate is the cheapest unit, at villa
    resorts like "Kubudiuma Villas" (22 EUR) a room, at "Villa Teresa" (863 EUR) the whole house."""
    name, key = (eintrag.get("name") or "").strip(), (eintrag.get("key") or "").strip()
    if not name or not re.fullmatch(r"g\d+-d\d+", key):
        return None
    typ = (eintrag.get("accommodation_type") or "").strip().lower()
    if typ == "hostel" or HOSTEL.search(name):
        return None
    zimmer = ZIMMER_IM_NAMEN.search(name)
    if typ in PENSIONEN or PENSION_IM_NAMEN.search(name) or any(w in name.lower() for w in PENSION_WOERTER):
        art, pool = "pension", "keiner"
    elif typ in VILLEN:
        art, pool = "villa", "eigener"
    else:
        art, pool = "hotel", "gemeinsam"
    note = (eintrag.get("review_summary") or {}).get("rating")
    anzahl = (eintrag.get("review_summary") or {}).get("count")
    geo = eintrag.get("geo") or {}
    labels = " ".join(eintrag.get("merchandising_labels") or []).lower()
    return Unterkunft(
        id=f"ta-{key}",
        name=name,
        gegend=gegend,
        art=art,
        schlafzimmer=_zimmer(name) if art == "villa" else 1,
        groesse_unbekannt=art == "villa" and zimmer is None,
        pool=pool,
        bewertung=round(note * 2, 1) if isinstance(note, (int, float)) and note > 0 else None,
        anzahl_bewertungen=int(anzahl) if isinstance(anzahl, (int, float)) else 0,
        fruehstueck="breakfast included" in labels,
        lat=geo.get("latitude"),
        lon=geo.get("longitude"),
        quelle=f"ta:{key}",
        bild=bild_link(eintrag.get("image")),
    )


def tripadvisor_link(eintrag: dict) -> str:
    link = eintrag.get("url") or ""
    teile = urllib.parse.urlsplit(link)
    return link if teile.scheme == "https" and (teile.hostname or "").endswith("tripadvisor.com") else ""


def preise_aus(antwort: dict) -> dict[str, float]:
    """Nightly rate per booking site; an answer without rates (sold out, unknown dates) gives none."""
    preise: dict[str, float] = {}
    for r in ((antwort.get("result") or {}).get("rates") or []):
        name, wert = (r.get("name") or "").strip(), r.get("rate")
        if name and isinstance(wert, (int, float)) and not isinstance(wert, bool) and wert > 0:
            preise[name] = min(float(wert), preise.get(name, float("inf")))
    return preise


def sammeln(speicher, gegenden: list[str], anreise_tage: tuple[int, ...], jetzt: datetime | None = None,
            pro_gegend: int = PRO_GEGEND, abruf: Abruf = http_abruf, protokoll: Callable[[str], None] = print,
            roh: Path | None = None, pause: float = PAUSE, warten: Callable[[float], None] = time.sleep,
            heute: date | None = None) -> int:
    """List the properties of each area, then ask the rates of each for every arrival day: only properties
    rated 4.0 of 5 and better, without hostels. Arrivals count from `heute` (the date on Bali), else from
    the date of `jetzt`."""
    jetzt = jetzt or datetime.now()
    gezaehlt, fehler_folge = 0, 0

    def fragen(pfad: str, params: dict) -> dict | None:
        nonlocal fehler_folge
        if fehler_folge >= MAX_FEHLER:
            return None
        warten(pause)
        try:
            antwort = abruf(pfad, params)
        except Exception as fehler:
            fehler_folge += 1
            protokoll(f"xotelo {pfad} {params.get('hotel_key') or params.get('location_key')}: "
                      f"{type(fehler).__name__} {fehler}")
            if fehler_folge == MAX_FEHLER:
                protokoll(f"xotelo: {MAX_FEHLER} Fehler in Folge, Lauf abgebrochen")
            return None
        if antwort.get("error"):
            protokoll(f"xotelo {pfad}: {antwort['error']}")
            return None
        fehler_folge = 0
        return antwort

    for gegend in gegenden:
        ort = ORTE.get(gegend)
        if not ort:
            protokoll(f"xotelo: keine TripAdvisor-Gegend für {gegend}")
            continue
        liste: list[dict] = []
        for start in range(0, pro_gegend, 100):
            antwort = fragen("list", {"location_key": ort, "limit": min(100, pro_gegend - start), "offset": start,
                                      "sort": "best_value"})
            neu = ((antwort or {}).get("result") or {}).get("list") or []
            liste += neu
            if len(neu) < 100:
                break
        eintraege = [(e, unterkunft_aus(e, gegend)) for e in liste]
        eintraege = [(e, u) for e, u in eintraege if u is not None and (u.bewertung or 0) >= MIN_NOTE]
        for _, u in eintraege:
            speicher.unterkunft(u)
        for tage in anreise_tage:
            anreise = (heute or jetzt.date()) + timedelta(days=tage)
            antworten = {}
            for e, u in eintraege:
                antwort = fragen("rates", {"hotel_key": e["key"], "chk_in": anreise.isoformat(),
                                           "chk_out": (anreise + timedelta(days=NAECHTE)).isoformat(),
                                           "adults": 2, "rooms": 1, "currency": "EUR"})
                if antwort is None:
                    continue
                antworten[e["key"]] = antwort.get("result")
                preise = preise_aus(antwort)
                if not preise:
                    continue
                link = tripadvisor_link(e)
                speicher.angebot(Angebot(u.id, anreise, NAECHTE, preise, jetzt,
                                         links={"Tripadvisor": link} if link else {}, quelle="xotelo"))
                gezaehlt += 1
            speicher.commit()
            if roh is not None:
                tag = roh / f"{jetzt:%Y-%m-%d}"
                tag.mkdir(parents=True, exist_ok=True)
                (tag / f"xotelo-{gegend}-{anreise}.json").write_text(
                    json.dumps({"liste": liste, "preise": antworten}, ensure_ascii=False), encoding="utf-8")
            protokoll(f"xotelo {gegend} {anreise}: {len(antworten)} gefragt, Preise für "
                      f"{sum(1 for a in antworten.values() if a and a.get('rates'))}")
    if roh is not None:
        roh_aufraeumen(roh, jetzt.date())
    return gezaehlt


XOTELO_ROH = re.compile(r"^xotelo-([a-z]+)-\d{4}-\d{2}-\d{2}$")


def einlesen(ordner: Path, speicher) -> int:
    """Read the stored lists of TripAdvisor again with the current parser (descriptions only, no prices) and
    update the properties stored before; costs no request. Returns the number of updates."""
    bekannt = set(speicher.unterkuenfte())
    geaendert = 0
    for datei in sorted(ordner.glob("*/xotelo-*.json")):  # day folders in order: the newest list wins
        treffer = XOTELO_ROH.match(datei.stem)
        if not treffer:
            continue
        try:
            liste = json.loads(datei.read_text(encoding="utf-8")).get("liste") or []
        except (OSError, ValueError, AttributeError):
            continue
        for e in liste:
            u = unterkunft_aus(e, treffer.group(1)) if isinstance(e, dict) else None
            if u is not None and u.id in bekannt:
                speicher.unterkunft(u)
                geaendert += 1
    speicher.commit()
    return geaendert


# --- the same property at Google Hotels -------------------------------------------------------------------

ALLGEMEIN = {"bali", "canggu", "pererenan", "seminyak", "uluwatu", "ubud", "berawa", "echo", "beach", "resort",
             "resorts", "hotel", "hotels", "villa", "villas", "spa", "and", "the", "by", "at", "in", "of", "a",
             "private", "pool", "retreat", "suites", "boutique", "bungalows", "bungalow", "house", "home"}


def _woerter(name: str) -> set[str]:
    haus = name.rsplit(" - ", 1)[0]  # Google: "Property - Unit"
    return {w for w in re.findall(r"[a-z0-9]+", haus.lower()) if w not in ALLGEMEIN and len(w) > 1}


def _meter(a: Unterkunft, b: Unterkunft) -> float | None:
    if None in (a.lat, a.lon, b.lat, b.lon):
        return None
    return meter(a.lat, a.lon, b.lat, b.lon)


def gleich(a: Unterkunft, b: Unterkunft) -> bool:
    """Same property: at most 250 m apart and the distinctive words of the names mostly the same."""
    abstand = _meter(a, b)
    if abstand is None or abstand > 250:
        return False
    wa, wb = _woerter(a.name), _woerter(b.name)
    if not wa or not wb:
        return False
    return len(wa & wb) / min(len(wa), len(wb)) >= 0.5


def abgleich(unterkuenfte: dict[str, Unterkunft]) -> dict[str, str]:
    """TripAdvisor id -> Google id of the same property."""
    google = [u for u in unterkuenfte.values() if not u.id.startswith("ta-")]
    paare = {}
    for u in unterkuenfte.values():
        if u.id.startswith("ta-"):
            treffer = [g for g in google if gleich(u, g)]
            if treffer:
                paare[u.id] = min(treffer, key=lambda g: _meter(u, g) or 0).id
    return paare


def anreichern(unterkuenfte: dict[str, Unterkunft], paare: dict[str, str]) -> dict[str, Unterkunft]:
    """A TripAdvisor property takes what Google knows and TripAdvisor's list does not: hotel class, staff,
    the walk to the beach. Kind, pool and bedrooms stay: TripAdvisor's rate is for the cheapest unit of the
    property, while Google often lists one particular villa of it. Only a "villa" of unknown size that Google
    knows as a hotel with stars becomes a hotel: a villa resort, priced like a hotel by its cheapest unit."""
    ergebnis = dict(unterkuenfte)
    for ta, g in paare.items():
        u, v = unterkuenfte[ta], unterkuenfte[g]
        if u.art == "villa" and u.groesse_unbekannt and v.art == "hotel" and v.sterne is not None:
            u = replace(u, art="hotel")
        ergebnis[ta] = replace(u, sterne=v.sterne if v.sterne is not None else u.sterne,
                               luxus=u.luxus or v.luxus, personal=u.personal or v.personal,
                               strand_minuten=u.strand_minuten if u.strand_minuten is not None else v.strand_minuten)
    return ergebnis


RANG = {"top": 0, "sehr_gut": 1, "gut": 2, "fair": 3, "teuer": 4, "keine": 5}


def doppelte_entfernen(ergebnisse: list, paare: dict[str, str]) -> list:
    """One card per property and arrival: of a TripAdvisor and a Google offer of the same property the one with
    the more certain rating stays (a rated one before "no rating"; when equal, Google's, which may be checked)."""
    google_von = {}
    for e in ergebnisse:
        if not e.unterkunft.id.startswith("ta-"):
            google_von[(e.unterkunft.id, e.angebot.anreise)] = e
    raus = set()
    for e in ergebnisse:
        g = google_von.get((paare.get(e.unterkunft.id), e.angebot.anreise))
        if g is None:
            continue
        sicher_ta, sicher_g = e.bewertung.stufe != "keine", g.bewertung.stufe != "keine"
        raus.add(id(e) if sicher_g or not sicher_ta else id(g))
    return [e for e in ergebnisse if id(e) not in raus]
