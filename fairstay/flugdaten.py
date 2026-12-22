"""Collect flight prices to Bali from two sources that cost nothing.

1. Google Flights price calendar through SerpApi (engine google_flights_calendar): one search returns the
   price of a round trip of fixed length for every departure day from tomorrow to the end of next month.
   Checked against SerpApi's documentation (20.12.2026): `prices` is a list of {outbound_date, return_date,
   price}, parameters departure_id, arrival_id, type 1 (round trip), round_trip_days, date_range_start/_end,
   currency. Each search counts against the 250 free searches a month that the stays use too, so a run makes
   one search per departure airport it was given, and the workflow rotates the airports. A real answer
   (FRA, 20.12.2026) had 42 days with price and `low_price` (Google's own "cheap day") on 19 of them; another
   (MUC, same day) was empty: `error` "hasn't returned any results", `search_information.flights_results_state`
   "Fully empty". Since 22.12.2026 also one-way calendars (type 2, no round_trip_days, `return_date` empty): one
   there (airport -> DPS) and one back (DPS -> airport) give a price for every pair of days, so the page can
   show any trip from 1 night on as two single flights; round trips of the lengths of ZYKLUS stay, they are
   often cheaper than two single flights. The calendars go in turn (planen): the one asked longest ago, round
   trips half as often; one whose last two answers were empty rests for three weeks. A calendar asks
   KALENDER_TAGE days of departures (date_range_end; SerpApi's default ends with next month).
2. Aviasales data API of Travelpayouts (free for partners, no search limit, token from the partner account):
   `aviasales/v3/prices_for_dates` returns the cheapest fares that Aviasales users found in the last 48 hours;
   per airport and month the round trips and the single flights there and back (one_way true).
   Its fields (price, airline, transfers, return_transfers, duration_to, departure_at, return_at, link) follow
   the public client libraries; no answer with a real token has been seen yet, so the reader takes what is
   there and skips what is not. Raw answers are kept like those of the stays, to check it on the first run.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from .fluege import ZIEL, Flug
from .serpapi import SerpApiFehler, entschaerfen, roh_aufraeumen, roh_speichern

SERPAPI_URL = "https://serpapi.com/search.json"
AVIASALES_URL = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"
AVIASALES_SEITE = "https://www.aviasales.com"
REISETAGE = 14  # length of the trips in the price calendar, unless planned
# Trip lengths per airport, one after the other. One calendar gives one length (one diagonal of the table
# outbound x return on the page); a fare is compared with trips of about the same length (14 nights with
# 10 to 18, fluege._aehnlich), its usual price with the same trip (2 nights apart): 14 nights, the usual Bali
# holiday from here, comes twice in a round, and every length has a neighbour to compare with.
ZYKLUS = (14, 10, 21, 7, 28, 14, 17, 12)  # 28: a month on Bali is a common wish (22.12.2026)
LEER_IN_FOLGE = 2  # an airport whose last calendars were all empty ...
LEER_PAUSE = 21  # ... is asked again only after this many days
MONATE = 4  # Aviasales: departure months from this one on
NAECHTE_MIN, NAECHTE_MAX = 1, 60  # any stay from one night to two months (the visitor chooses, 22.12.2026)
KALENDER_TAGE = 120  # departures a calendar asks for, from tomorrow on
RUND_GEWICHT = 0.5  # a round-trip calendar counts as half as old: single flights (every pair of days) come first

Abruf = Callable[[str, dict], dict]


def http_abruf(url: str, params: dict) -> dict:
    """GET with the parameters; error answers become SerpApiFehler without any key in the text."""
    geheim = [params.get("api_key", ""), params.get("token", "")]
    try:
        with urllib.request.urlopen(url + "?" + urllib.parse.urlencode(params), timeout=60) as antwort:
            return json.load(antwort)
    except urllib.error.HTTPError as fehler:
        try:
            daten = json.load(fehler)
            text = (daten.get("error") or daten.get("message") or "") if isinstance(daten, dict) else ""
        except Exception:
            text = ""
        for g in geheim:
            text = entschaerfen(str(text), g)
        raise SerpApiFehler(f"HTTP {fehler.code} {text}".strip()) from None


def kalender_parameter(von: str, start: date, schluessel: str, nach: str = ZIEL, tage: int = REISETAGE,
                       ende: date | None = None) -> dict:
    """A price calendar: round trips of `tage` nights, or single flights with tage 0."""
    p = {
        "engine": "google_flights_calendar",
        "departure_id": von,
        "arrival_id": nach,
        "type": 1 if tage else 2,
        "date_range_start": start.isoformat(),
        "currency": "EUR",
        "hl": "en",
        "gl": "de",
        "adults": 1,
        "api_key": schluessel,
    }
    if tage:
        p["round_trip_days"] = tage
    if ende:
        p["date_range_end"] = ende.isoformat()
    return p


def planen(flughaefen: list[str], anzahl: int, suchen: list[tuple[str, str, int, date, int]], heute: date,
           nach: str = ZIEL) -> list[tuple[str, str, int]]:
    """Today's calendars as (from, to, nights; 0 = single flights). Per airport three kinds: single flights
    there (airport -> nach), single flights back (nach -> airport) and round trips of the next length of ZYKLUS.
    The one asked longest ago first, never asked first of all (in the order of the airports, there and back
    together); round trips count as half as old. None twice a day, none whose last calendars were all empty
    lately."""
    verlauf: dict[tuple[str, str], list[tuple[date, int]]] = {}
    for von, ziel, tage, tag, preise in suchen:
        if ziel == nach:
            art = (von, "rund" if tage else "hin")
        elif von == nach and not tage:
            art = (ziel, "rueck")
        else:
            continue
        verlauf.setdefault(art, []).append((tag, preise))
    kandidaten = []
    for i, von in enumerate(dict.fromkeys(flughaefen)):
        for k, art in enumerate(("hin", "rueck", "rund")):
            liste = sorted(verlauf.get((von, art), []))
            letzte = liste[-LEER_IN_FOLGE:]
            if (len(letzte) == LEER_IN_FOLGE and not any(p for _, p in letzte)
                    and (heute - letzte[-1][0]).days < LEER_PAUSE):
                continue
            zuletzt = liste[-1][0] if liste else None
            if zuletzt is not None and zuletzt >= heute:
                continue
            alter = (heute - zuletzt).days if zuletzt is not None else 10_000
            if art == "rund":
                alter *= RUND_GEWICHT
                aufgabe = (von, nach, ZYKLUS[len(liste) % len(ZYKLUS)])
            else:
                aufgabe = (von, nach, 0) if art == "hin" else (nach, von, 0)
            kandidaten.append((-alter, i, k, aufgabe))
    return [a for *_, a in sorted(kandidaten)[:max(0, anzahl)]]


def kalender_aus(antwort: dict, von: str, nach: str, jetzt: datetime) -> list[Flug]:
    """One fare per departure day; days without flights or price are skipped."""
    fluege = []
    for eintrag in antwort.get("prices") or []:
        try:
            hin = date.fromisoformat(eintrag.get("outbound_date") or "")
            zurueck = date.fromisoformat(eintrag["return_date"]) if eintrag.get("return_date") else None
        except ValueError:
            continue
        preis = eintrag.get("price")
        if not isinstance(preis, (int, float)) or isinstance(preis, bool) or preis <= 0 or eintrag.get("has_no_flights"):
            continue
        fluege.append(Flug(von, nach, hin, zurueck, float(preis), jetzt, quelle="google"))
    return fluege


def aviasales_parameter(von: str, monat: str, token: str, nach: str = ZIEL, einfach: bool = False) -> dict:
    return {
        "origin": von,
        "destination": nach,
        "departure_at": monat,
        "one_way": "true" if einfach else "false",
        "direct": "false",
        "sorting": "price",
        "unique": "false",
        "currency": "eur",
        "limit": 1000,
        "page": 1,
        "token": token,
    }


def _datum(wert) -> date | None:
    try:
        return datetime.fromisoformat(str(wert)).date() if wert else None
    except ValueError:
        try:
            return date.fromisoformat(str(wert)[:10])
        except ValueError:
            return None


def _ganzzahl(wert) -> int | None:
    return int(wert) if isinstance(wert, (int, float)) and not isinstance(wert, bool) else None


def aviasales_link(link: str) -> str:
    """The fare's search at Aviasales; the answer gives only the path."""
    if not link:
        return ""
    if link.startswith("/"):
        link = AVIASALES_SEITE + link
    return link if urllib.parse.urlsplit(link).scheme == "https" else ""


def aviasales_aus(antwort: dict, jetzt: datetime, einfach: bool = False) -> list[Flug]:
    """Round trips of NAECHTE_MIN to NAECHTE_MAX nights, or with einfach the single flights; the other kind
    and broken entries are skipped."""
    if not isinstance(antwort, dict) or antwort.get("success") is False:
        return []
    fluege = []
    for e in antwort.get("data") or []:
        if not isinstance(e, dict):
            continue
        hin, zurueck = _datum(e.get("departure_at")), _datum(e.get("return_at"))
        preis = e.get("price")
        if hin is None or not isinstance(preis, (int, float)) or isinstance(preis, bool) or preis <= 0:
            continue
        if einfach:
            if zurueck is not None:
                continue
        elif zurueck is None or not NAECHTE_MIN <= (zurueck - hin).days <= NAECHTE_MAX:
            continue
        stopps = [s for s in (_ganzzahl(e.get("transfers")), _ganzzahl(e.get("return_transfers"))) if s is not None]
        fluege.append(Flug(
            von=str(e.get("origin") or e.get("origin_airport") or "").upper(),
            nach=str(e.get("destination") or e.get("destination_airport") or "").upper(),
            hin=hin, zurueck=zurueck, preis=float(preis), abgefragt=jetzt,
            airline=str(e.get("airline") or ""),
            umstiege=max(stopps) if stopps else None,
            dauer=_ganzzahl(e.get("duration_to")) or None,
            quelle="aviasales",
            link=aviasales_link(str(e.get("link") or "")),
        ))
    return [f for f in fluege if f.von and f.nach]


def _monate(heute: date, anzahl: int) -> list[str]:
    monate, jahr, monat = [], heute.year, heute.month
    for _ in range(anzahl):
        monate.append(f"{jahr:04d}-{monat:02d}")
        jahr, monat = (jahr + 1, 1) if monat == 12 else (jahr, monat + 1)
    return monate


def sammeln(speicher, abflug: list[str], quelle: str, schluessel: str, jetzt: datetime | None = None,
            abruf: Abruf = http_abruf, protokoll: Callable[[str], None] = print, roh: Path | None = None,
            nach: str = ZIEL, heute: date | None = None, laengen: dict[str, int] | None = None,
            aufgaben: list[tuple[str, str, int]] | None = None, pause: float = 0.3,
            warten: Callable[[float], None] | None = None) -> int:
    """One flight run; returns the number of stored fares.

    quelle "google": one price-calendar search per entry of `aufgaben` (from, to, nights; 0 = single flights;
    see planen), else per airport of `abflug` a round trip of its length in `laengen` or REISETAGE; each counts
    at SerpApi, the store notes each calendar. "aviasales" (free): per airport and departure month the round
    trips and the single flights there and back. Departures count from `heute`, the date on Bali, else from
    `jetzt`."""
    import time
    jetzt = jetzt or datetime.now()
    heute = heute or jetzt.date()
    warten = warten or time.sleep
    gezaehlt = 0
    if quelle == "google":
        aufgaben = aufgaben if aufgaben is not None else [(v, nach, (laengen or {}).get(v, REISETAGE)) for v in abflug]
        start = heute + timedelta(days=1)
        gruppen = [[(f"flug-google-{v}-{z}-{f'{t}t' if t else 'einfach'}", SERPAPI_URL,
                     kalender_parameter(v, start, schluessel, z, t, start + timedelta(days=KALENDER_TAGE)), (v, z, t))]
                   for v, z, t in aufgaben]
    else:
        gruppen = [[(f"flug-aviasales-{a}-{b}-{m}{'-einfach' if e else ''}", AVIASALES_URL,
                     aviasales_parameter(a, m, schluessel, b, e), (a, b, 0 if e else -1))
                    for m in _monate(heute, MONATE) for a, b, e in ((von, nach, False), (von, nach, True), (nach, von, True))]
                   for von in abflug]
    for anfragen in gruppen:
        for name, url, params, (von, ziel, tage) in anfragen:
            if quelle != "google":
                warten(pause)
            try:
                antwort = abruf(url, params)
                if (quelle == "google" and isinstance(antwort, dict) and "date_range" in str(antwort.get("error") or "")
                        and "date_range_end" in params):
                    # a window the engine does not take: its default (to the end of next month) instead
                    protokoll(f"{name}: {entschaerfen(str(antwort['error']), schluessel)}; ohne date_range_end")
                    antwort = abruf(url, {k: v for k, v in params.items() if k != "date_range_end"})
            except Exception as fehler:  # one failed request must not stop the run
                protokoll(f"{name}: {type(fehler).__name__} {entschaerfen(str(fehler), schluessel)}".strip())
                continue
            if roh is not None:
                roh_speichern(roh, jetzt, name, antwort, schluessel)
            fehler = antwort.get("error") if isinstance(antwort, dict) else "keine JSON-Antwort"
            fluege = [] if fehler else (kalender_aus(antwort, von, ziel, jetzt) if quelle == "google"
                                        else aviasales_aus(antwort, jetzt, einfach=tage == 0))
            beantwortet = not fehler or (isinstance(antwort, dict) and (antwort.get("search_information") or {})
                                         .get("flights_results_state") == "Fully empty")
            if quelle == "google" and beantwortet:
                # an empty calendar is an answer too: the planner lets such an airport rest
                speicher.flugsuche_merken(von, ziel, tage, heute, len(fluege))
            if fehler:
                protokoll(f"{name}: {entschaerfen(str(fehler), schluessel)}")
                continue
            for f in fluege:
                speicher.flug(f)
            gezaehlt += len(fluege)
            protokoll(f"{name}: {len(fluege)} Preise")
        speicher.commit()
    if roh is not None:
        roh_aufraeumen(roh, jetzt.date())
    return gezaehlt

