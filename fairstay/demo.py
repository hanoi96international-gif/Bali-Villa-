"""Invented sample data to try the rating and the page without a data provider.

Nothing here describes a real accommodation: names are "Demo-..." and prices follow a made-up formula.
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta

from .modell import Angebot, Unterkunft
from .serpapi import ANREISE_TAGE, NAECHTE

GEGENDEN = {"canggu": 1.10, "pererenan": 1.05, "uluwatu": 1.10, "bingin": 1.00, "ubud": 0.90}
KUESTE = {"canggu", "pererenan", "uluwatu", "bingin"}
# segment: (count, base price per night in EUR, art, word in the name)
PLAN = {
    "einfach": (110, 24, "pension", "Homestay"),
    "komfort": (110, 62, "hotel", "Boutique"),
    "villa": (170, 85, "villa", "Villa"),
    "luxus": (90, 290, "villa", "Luxusvilla"),
}
PLATTFORMEN = ("Agoda", "Booking.com", "Trip.com")
HISTORIE_LAEUFE = 28  # one collection every two days over 8 weeks
HISTORIE_ANREISEN = (0, 3, 7, 14)


def _unterkuenfte(rng: random.Random) -> list[tuple[Unterkunft, float]]:
    """Accommodations and their hidden 'true' nightly price on an ordinary night."""
    liste = []
    nummer = 0
    for segment, (anzahl, basis, art, wort) in PLAN.items():
        for _ in range(anzahl):
            nummer += 1
            gegend = rng.choice(list(GEGENDEN))
            sz = 1 if segment in ("einfach", "komfort") else rng.randint(1, 4) if segment == "villa" else rng.randint(2, 5)
            strand = round(rng.uniform(2, 30)) if gegend in KUESTE else None
            note = round(min(9.9, rng.gauss(8.9, 0.45)), 1)
            u = Unterkunft(
                id=f"demo-{nummer:03d}",
                name=f"Demo-{wort} {nummer:03d}",
                gegend=gegend,
                art=art,
                schlafzimmer=sz,
                pool="eigener" if art == "villa" else ("gemeinsam" if rng.random() < 0.55 else "keiner"),
                strand_minuten=strand,
                bewertung=note,
                anzahl_bewertungen=rng.randint(4, 420),
                fruehstueck=rng.random() < {"einfach": 0.6, "komfort": 0.7, "villa": 0.4, "luxus": 0.8}[segment],
                personal=rng.random() < {"einfach": 0.0, "komfort": 0.1, "villa": 0.15, "luxus": 0.8}[segment],
                blick=rng.random() < 0.3,
                luxus=segment == "luxus",
                geprueft=rng.random() < 0.2,
                sterne=4 if art == "hotel" else None,  # hotels without a class get no rating
            )
            preis = basis * GEGENDEN[gegend] * 1.3 ** (sz - 1)
            if strand:
                preis *= 1 - 0.05 * math.log2(strand / 12)
            preis *= (1 + 0.06 * u.fruehstueck) * (1 + 0.10 * u.personal) * (1 + 0.06 * u.blick)
            preis *= 1 + 0.03 * (note - 8.9)
            preis *= math.exp(rng.gauss(0, 0.10))  # some are simply cheaper or dearer than their equipment
            liste.append((u, preis))
    return liste


def _datum_faktor(anreise) -> float:
    return 1.08 if anreise.weekday() >= 4 else 1.0


def _angebot(rng, u, preis, anreise, abgefragt, rabatt=0.0) -> Angebot:
    tag = preis * _datum_faktor(anreise) * math.exp(rng.gauss(0, 0.05)) * (1 - rabatt)
    preise = {p: round(tag * math.exp(rng.gauss(0, 0.03)), 2) for p in PLATTFORMEN if rng.random() < 0.8}
    if not preise:
        preise = {"Agoda": round(tag, 2)}
    return Angebot(u.id, anreise, NAECHTE, preise, abgefragt, links={p: "#" for p in preise})


def erzeugen(speicher, jetzt: datetime, seed: int = 7) -> None:
    rng = random.Random(seed)
    liste = _unterkuenfte(rng)
    for u, _ in liste:
        speicher.unterkunft(u)
    for lauf in range(HISTORIE_LAEUFE, 0, -1):
        abgefragt = jetzt - timedelta(days=2 * lauf)
        for u, preis in liste:
            for tage in HISTORIE_ANREISEN:
                if rng.random() < 0.7:
                    speicher.angebot(_angebot(rng, u, preis, abgefragt.date() + timedelta(days=tage), abgefragt))
    # today: some hosts cut prices for the next days, a few cut an overpriced listing to market level
    for u, preis in liste:
        kurzfristig = rng.random() < 0.12
        for tage in ANREISE_TAGE:
            if rng.random() < 0.7:
                rabatt = rng.uniform(0.15, 0.35) if kurzfristig and tage <= 5 else 0.0
                a = _angebot(rng, u, preis, jetzt.date() + timedelta(days=tage), jetzt, rabatt)
                if rabatt:  # the collector checks the best offers: most are bookable, some are gone
                    a.verfuegbar, a.geprueft_um = rng.random() < 0.85, jetzt
                speicher.angebot(a)
    speicher.commit()


# Flights: invented fares to Bali, so the flight part of the page can be tried without a data source.
FLUG_BASIS = {"FRA": 760, "MUC": 790, "BER": 800, "DUS": 780, "HAM": 810, "VIE": 770, "ZRH": 830}
AIRLINES = (("TK", 1, 17.5), ("QR", 1, 18.5), ("EK", 1, 19.0), ("SQ", 1, 17.0), ("EY", 2, 24.0), ("CX", 2, 26.0))


def _flugpreis(rng, basis: float, hin, naechte: int, umstiege: int, rabatt: float = 0.0) -> float:
    saison = 1.25 if hin.month in (7, 8, 12) else 1.0
    preis = basis * saison * (1 - 0.06 * (umstiege - 1)) * (1 + 0.004 * (naechte - 14))
    return round(preis * math.exp(rng.gauss(0, 0.08)) * (1 - rabatt))


def fluege_erzeugen(speicher, jetzt: datetime, seed: int = 11) -> None:
    from .fluege import Flug  # local: the stays part of the demo needs nothing from the flights

    rng = random.Random(seed)
    for lauf in range(HISTORIE_LAEUFE, -1, -1):
        abgefragt = jetzt - timedelta(days=2 * lauf)
        for von, basis in FLUG_BASIS.items():
            for tag in range(3, 90, 2):
                hin = jetzt.date() + timedelta(days=tag)
                if rng.random() > (0.35 if lauf else 0.8):
                    continue
                naechte = rng.choice((10, 12, 14, 14, 16, 21))
                airline, umstiege, stunden = rng.choice(AIRLINES)
                rabatt = rng.uniform(0.2, 0.35) if not lauf and rng.random() < 0.06 else 0.0
                speicher.flug(Flug(von, "DPS", hin, hin + timedelta(days=naechte),
                                   _flugpreis(rng, basis, hin, naechte, umstiege, rabatt), abgefragt, airline,
                                   umstiege, int(stunden * 60 + rng.gauss(0, 60)), "demo", "#",
                                   abgefragt - timedelta(hours=rng.randint(1, 40))))
    speicher.commit()
