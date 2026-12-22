"""Fair price for flights to Bali and deal rating, built like the rating of the stays.

A flight is compared with similar flights of the same collection: same departure airport, departure within a
few days, a similar length of stay and about the same number of stops. Their median, corrected for what is
left (fewer stops, shorter travel time), is the fair price. A top deal must also be clearly below the usual
price of the route for that time, from our own price history.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import date, datetime

ZIEL = "DPS"
FLUGHAEFEN = {
    "FRA": "Frankfurt", "MUC": "München", "BER": "Berlin", "DUS": "Düsseldorf", "HAM": "Hamburg",
    "STR": "Stuttgart", "CGN": "Köln/Bonn", "VIE": "Wien", "ZRH": "Zürich", "GVA": "Genf", "AMS": "Amsterdam",
    "DPS": "Bali (Denpasar)",
}
# the country of each departure airport: the page can search a whole country (the cheapest of all its airports)
LAENDER = {"DE": "Deutschland", "AT": "Österreich", "CH": "Schweiz", "NL": "Niederlande"}
LAND = {"FRA": "DE", "MUC": "DE", "BER": "DE", "DUS": "DE", "HAM": "DE", "STR": "DE", "CGN": "DE",
        "VIE": "AT", "ZRH": "CH", "GVA": "CH", "AMS": "NL"}
# departure airports of a run unless set otherwise (FAIRSTAY_ABFLUG)
ABFLUG = ("FRA", "MUC", "BER", "DUS", "HAM", "STR", "CGN", "VIE", "ZRH", "GVA", "AMS")

MARKTABSCHLAG = 0.20  # "very good price": at least this share below the fair price
EURO_ABSCHLAG = 80  # and at least this many euros per person
EIGENABSCHLAG_TOP = 0.15  # top deal: also this share below the usual price of the route
FAIR_BAND = 0.05
MIN_VERGLEICHE = 8
MAX_VERGLEICHE = 25
MIN_HISTORIE = 5
HISTORIE_TAGE = 56
# Cached fares this far below similar flights were, in other projects of this kind, nearly always a stale
# or broken price (one leg only, a fare that is long gone). No rating until such data is understood.
ZU_GUT = 0.45
TAGE_FENSTER = 10  # comparable flights leave at most this many days earlier or later
MARKT_TAGE = 7  # fares seen in the last days count as the market too (the latest sighting of each)
GLEICHE_REISE_TAGE = 3  # the usual price: the same trip, leaving at most this many days apart
KORREKTUR_GRENZE = 0.20
PRO_UMSTIEG = 0.08  # one stop fewer is worth this much more
PRO_STUNDE = 0.015  # one hour longer on the way is worth this much less (at most 12 %)

STUFEN = {
    "top": "Top-Deal",
    "sehr_gut": "Sehr guter Preis",
    "gut": "Guter Preis",
    "fair": "Fairer Preis",
    "teuer": "Teuer",
    "keine": "Keine Bewertung",
}


@dataclass
class Flug:
    """The cheapest fare a source knows for one trip: per person, in EUR, out and back."""
    von: str  # IATA code of the departure airport (or city)
    nach: str
    hin: date
    zurueck: date | None  # None: one way
    preis: float
    abgefragt: datetime  # when we collected it
    airline: str = ""  # IATA code of the airline
    umstiege: int | None = None  # stops, the more of both ways; None: the source does not say
    dauer: int | None = None  # minutes from take-off to landing, outbound
    quelle: str = ""  # "aviasales", "google"
    link: str = ""
    gefunden: datetime | None = None  # when the source saw the fare (cached data)

    @property
    def naechte(self) -> int | None:
        return (self.zurueck - self.hin).days if self.zurueck else None

    @property
    def reise(self) -> tuple:
        """The trip without airline: one fare per trip and stop count is compared."""
        return (self.von, self.nach, self.hin, self.zurueck)


@dataclass
class FairerFlugpreis:
    wert: float
    basis: float
    vergleiche: list[Flug]
    korrekturen: list[tuple[str, float]]


@dataclass
class FlugBewertung:
    stufe: str
    preis: float
    fair: FairerFlugpreis | None
    normalpreis: float | None
    marktabschlag: float | None
    eigenabschlag: float | None
    hinweis: str = ""

    @property
    def stufe_name(self) -> str:
        return STUFEN[self.stufe]


@dataclass
class FlugErgebnis:
    flug: Flug
    bewertung: FlugBewertung
    historie: list[float]


def _aehnlich(f: Flug, g: Flug, selbst: bool = False, tage: int = TAGE_FENSTER) -> float | None:
    """How different g is from f; None when g is no comparable. With selbst, the same fare seen earlier
    counts too (for the usual price)."""
    if g is f or f.von != g.von or f.nach != g.nach or (f.zurueck is None) != (g.zurueck is None):
        return None
    if not selbst and f.reise == g.reise and f.airline == g.airline and f.umstiege == g.umstiege:
        return None  # the same fare from another source or run
    abstand = abs((f.hin - g.hin).days)
    stopps = abs(f.umstiege - g.umstiege) if f.umstiege is not None and g.umstiege is not None else 0
    if abstand > tage or stopps > 1:
        return None
    d = abstand / 3 + 2.0 * stopps
    if f.naechte is not None:
        n, m = f.naechte, g.naechte
        if abs(n - m) > (max(3, round(0.3 * n)) if tage > GLEICHE_REISE_TAGE else 2):
            return None
        d += abs(n - m) / 2
    return d


def vergleichsgruppe(f: Flug, kandidaten: list[Flug]) -> list[Flug]:
    """The most similar flights, nearest first; per trip and stop count only the cheapest fare."""
    beste: dict[tuple, tuple[float, Flug]] = {}
    for g in kandidaten:
        d = _aehnlich(f, g)
        if d is None:
            continue
        schluessel = (g.reise, g.umstiege)
        if schluessel not in beste or g.preis < beste[schluessel][1].preis:
            beste[schluessel] = (d, g)
    return [g for _, g in sorted(beste.values(), key=lambda t: (t[0], t[1].preis))[:MAX_VERGLEICHE]]


def fairer_preis(f: Flug, gruppe: list[Flug]) -> FairerFlugpreis | None:
    if len(gruppe) < MIN_VERGLEICHE:
        return None
    basis = statistics.median(g.preis for g in gruppe)
    korrekturen: list[tuple[str, float]] = []
    dauern = [g.dauer for g in gruppe if g.dauer]
    if f.dauer and len(dauern) >= MIN_VERGLEICHE // 2:
        # the travel time holds the stops too: a stop fewer is mostly hours less on the way
        stunden = (f.dauer - statistics.median(dauern)) / 60
        aenderung = max(-0.12, min(0.12, -PRO_STUNDE * stunden))
        if abs(aenderung) >= 0.01:
            wort = "kürzer unterwegs" if aenderung > 0 else "länger unterwegs"
            korrekturen.append((f"{abs(stunden):.0f} Std. {wort} als die Vergleiche", aenderung))
    elif f.umstiege is not None and any(g.umstiege is not None for g in gruppe):
        diff = statistics.median(g.umstiege for g in gruppe if g.umstiege is not None) - f.umstiege
        if diff:
            wort = "weniger" if diff > 0 else "mehr"
            korrekturen.append((f"{abs(diff):g} {'Umstieg' if abs(diff) == 1 else 'Umstiege'} {wort} als die "
                                "Vergleiche", PRO_UMSTIEG * diff))
    faktor = 1.0
    for _, aenderung in korrekturen:
        faktor *= 1 + aenderung
    faktor = max(1 - KORREKTUR_GRENZE, min(1 + KORREKTUR_GRENZE, faktor))
    return FairerFlugpreis(basis * faktor, basis, gruppe, korrekturen)


def normalpreis(f: Flug, frueher: list[Flug]) -> tuple[float | None, list[float]]:
    """Usual price of this trip: median of the earlier fares for about the same dates and stops, in the order
    they were seen."""
    werte = [g.preis for g in sorted(frueher, key=lambda g: g.abgefragt)
             if g.umstiege == f.umstiege and _aehnlich(f, g, selbst=True, tage=GLEICHE_REISE_TAGE) is not None]
    return (statistics.median(werte) if len(werte) >= MIN_HISTORIE else None), werte


def bewerten(f: Flug, fair: FairerFlugpreis | None, normal: float | None) -> FlugBewertung:
    eigen = round(1 - f.preis / normal, 6) if normal else None
    if fair is None:
        return FlugBewertung("keine", f.preis, None, normal, None, eigen, "zu wenige ähnliche Flüge")
    markt = round(1 - f.preis / fair.wert, 6)  # 20 % below is 20 %, not 19.999...
    if markt >= ZU_GUT:
        return FlugBewertung("keine", f.preis, fair, normal, markt, eigen,
                             f"mehr als {ZU_GUT * 100:.0f} % unter ähnlichen Flügen: vermutlich ein veralteter "
                             "oder unvollständiger Preis")
    stark = markt >= MARKTABSCHLAG and fair.wert - f.preis >= EURO_ABSCHLAG
    if stark and eigen is not None and eigen >= EIGENABSCHLAG_TOP:
        stufe = "top"
    elif stark:
        stufe = "sehr_gut"
    elif markt >= FAIR_BAND:
        stufe = "gut"
    elif markt >= -FAIR_BAND:
        stufe = "fair"
    else:
        stufe = "teuer"
    return FlugBewertung(stufe, f.preis, fair, normal, markt, eigen)


def markt(aktuell: list[Flug], frueher: list[Flug], stand: datetime) -> list[Flug]:
    """The fares of the current run and the latest sighting of every other fare of the last days."""
    gesehen = {(f.reise, f.airline, f.umstiege) for f in aktuell}
    neueste: dict[tuple, Flug] = {}
    for g in frueher:
        schluessel = (g.reise, g.airline, g.umstiege)
        if schluessel in gesehen or (stand - g.abgefragt).days >= MARKT_TAGE:
            continue
        if schluessel not in neueste or g.abgefragt > neueste[schluessel].abgefragt:
            neueste[schluessel] = g
    return aktuell + list(neueste.values())


def bewerte_fluege(aktuell: list[Flug], frueher: list[Flug], stand: datetime | None = None) -> list[FlugErgebnis]:
    """Rate every fare of the current run against similar fares of the last days and its own earlier fares."""
    stand = stand or max((f.abgefragt for f in aktuell), default=datetime.now())
    # only fares of the same way (from, to, round trip or not) can be alike: grouped, the rating stays fast
    # with thousands of single flights
    art = lambda f: (f.von, f.nach, f.zurueck is None)
    vergleich: dict[tuple, list[Flug]] = {}
    for g in markt(aktuell, frueher, stand):
        vergleich.setdefault(art(g), []).append(g)
    vorher: dict[tuple, list[Flug]] = {}
    for g in frueher:
        vorher.setdefault(art(g), []).append(g)
    ergebnisse = []
    for f in aktuell:
        fair = fairer_preis(f, vergleichsgruppe(f, vergleich.get(art(f), [])))
        normal, verlauf = normalpreis(f, vorher.get(art(f), []))
        ergebnisse.append(FlugErgebnis(f, bewerten(f, fair, normal), verlauf))
    return ergebnisse
