"""Collect flight prices to Bali from two sources that cost nothing.

1. Google Flights price calendar through SerpApi (engine google_flights_calendar): one search returns the
   price of a round trip of fixed length for every departure day from tomorrow to the end of next month.
   Checked against SerpApi's documentation (20.12.2026): `prices` is a list of {outbound_date, return_date,
   price}, parameters departure_id, arrival_id, type 1 (round trip), round_trip_days, date_range_start/_end,
   currency. Each search counts against the 250 free searches a month that the stays use too, so a run makes
   one search per departure airport it was given, and the workflow rotates the airports. A real answer
   (FRA, 20.12.2026) had 42 days with price and `low_price` (Google's own "cheap day") on 19 of them; another
   (MUC, same day) was empty: `error` "hasn't returned any results", `search_information.flights_results_state`
   "Fully empty". The trip length changes in turn (REISELAENGEN).
2. Aviasales data API of Travelpayouts (free for partners, no search limit, token from the partner account):
   `aviasales/v3/prices_for_dates` returns the cheapest fares that Aviasales users found in the last 48 hours.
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
REISETAGE = 14  # length of the trips in the price calendar, unless rotated
# Lengths in turn, per airport and day. A fare is only compared with trips of about the same length (and its
# usual price with the same trip), so every length needs its own history: 14 days, the usual Bali holiday from
# here, comes twice as often, which still gives a route about 10 calendars of 14 days in 8 weeks (a top deal
# needs 5), and 3 weeks about 5.
REISELAENGEN = (14, 21, 14)
MONATE = 3  # Aviasales: departure months from this one on
NAECHTE_MIN, NAECHTE_MAX = 5, 35  # other round trips are not holidays on Bali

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


def kalender_parameter(von: str, start: date, schluessel: str, nach: str = ZIEL, tage: int = REISETAGE) -> dict:
    return {
        "engine": "google_flights_calendar",
        "departure_id": von,
        "arrival_id": nach,
        "type": 1,
        "round_trip_days": tage,
        "date_range_start": start.isoformat(),
        "currency": "EUR",
        "hl": "en",
        "gl": "de",
        "adults": 1,
        "api_key": schluessel,
    }


def reiselaenge(von: str, heute: date) -> int:
    """The trip length of today's calendar for this airport; airports of the same day differ."""
    return REISELAENGEN[(heute.toordinal() + sum(map(ord, von))) % len(REISELAENGEN)]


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


def aviasales_parameter(von: str, monat: str, token: str, nach: str = ZIEL) -> dict:
    return {
        "origin": von,
        "destination": nach,
        "departure_at": monat,
        "one_way": "false",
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


def aviasales_aus(antwort: dict, jetzt: datetime) -> list[Flug]:
    """Round trips of 5 to 35 nights; one-way fares and broken entries are skipped."""
    if not isinstance(antwort, dict) or antwort.get("success") is False:
        return []
    fluege = []
    for e in antwort.get("data") or []:
        if not isinstance(e, dict):
            continue
        hin, zurueck = _datum(e.get("departure_at")), _datum(e.get("return_at"))
        preis = e.get("price")
        if hin is None or zurueck is None or not isinstance(preis, (int, float)) or isinstance(preis, bool) or preis <= 0:
            continue
        if not NAECHTE_MIN <= (zurueck - hin).days <= NAECHTE_MAX:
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
            nach: str = ZIEL, heute: date | None = None) -> int:
    """One flight run for the given departure airports; returns the number of stored fares.

    quelle "google": one price-calendar search per airport (counts at SerpApi), "aviasales": one request per
    airport and departure month (free). Departures count from `heute`, the date on Bali, else from `jetzt`."""
    jetzt = jetzt or datetime.now()
    heute = heute or jetzt.date()
    gezaehlt = 0
    for von in abflug:
        if quelle == "google":
            tage = reiselaenge(von, heute)
            anfragen = [(f"flug-google-{von}-{nach}-{tage}t", SERPAPI_URL,
                         kalender_parameter(von, heute + timedelta(days=1), schluessel, nach, tage))]
        else:
            anfragen = [(f"flug-aviasales-{von}-{nach}-{m}", AVIASALES_URL, aviasales_parameter(von, m, schluessel, nach))
                        for m in _monate(heute, MONATE)]
        for name, url, params in anfragen:
            try:
                antwort = abruf(url, params)
            except Exception as fehler:  # one failed request must not stop the run
                protokoll(f"{name}: {type(fehler).__name__} {entschaerfen(str(fehler), schluessel)}".strip())
                continue
            if roh is not None:
                roh_speichern(roh, jetzt, name, antwort, schluessel)
            fehler = antwort.get("error") if isinstance(antwort, dict) else "keine JSON-Antwort"
            if fehler:
                protokoll(f"{name}: {entschaerfen(str(fehler), schluessel)}")
                continue
            fluege = (kalender_aus(antwort, von, nach, jetzt) if quelle == "google" else aviasales_aus(antwort, jetzt))
            for f in fluege:
                speicher.flug(f)
            gezaehlt += len(fluege)
            protokoll(f"{name}: {len(fluege)} Preise")
        speicher.commit()
    if roh is not None:
        roh_aufraeumen(roh, jetzt.date())
    return gezaehlt


def reihum(flughaefen: list[str], anzahl: int, heute: date) -> list[str]:
    """`anzahl` airports for today, in turn, so that every airport gets a search every few days."""
    if not flughaefen or anzahl <= 0:
        return []
    anzahl = min(anzahl, len(flughaefen))
    start = (heute.toordinal() * anzahl) % len(flughaefen)
    return [flughaefen[(start + i) % len(flughaefen)] for i in range(anzahl)]
