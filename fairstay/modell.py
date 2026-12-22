"""Fair price (stage 1: comparable group) and deal rating.

The rules follow the concept document: an offer is a top deal only if it is clearly below the fair price
of similar accommodations AND clearly below the usual price of the same accommodation.
"""

from __future__ import annotations

import math
import re
import statistics
from dataclasses import dataclass, field, replace
from datetime import date, datetime

from .gegenden import GEGENDEN

SEGMENTE = ("einfach", "komfort", "villa", "luxus")
SEGMENT_NAMEN = {"einfach": "Einfach", "komfort": "Komfort", "villa": "Villa", "luxus": "Luxus"}


@dataclass(frozen=True)
class Schwelle:
    marktabschlag: float  # minimum share below the fair price
    euro_pro_nacht: float  # and at least this many euros per night below it
    bewertung: float  # minimum guest rating (0-10) for a top deal


# Start values from the concept; recalibrate after 8 weeks so that about 5 % of offers per segment are top deals.
SCHWELLEN = {
    "einfach": Schwelle(0.25, 5, 8.0),
    "komfort": Schwelle(0.20, 10, 8.3),
    "villa": Schwelle(0.20, 20, 8.5),
    "luxus": Schwelle(0.15, 60, 9.0),
}
EIGENABSCHLAG_TOP = 0.15  # top deal also needs this share below the own usual price
FAIR_BAND = 0.05  # within +-5 % of the fair price counts as fair
MIN_VERGLEICHE = 8
MAX_VERGLEICHE = 20
MIN_BEWERTUNGEN = 10  # ratings count from this many reviews on (or after a scout visit)
MIN_HISTORIE = 5  # observations needed for an own usual price
# Further below comparables than this is rarely a deal: in real data it was a room listed as a whole villa,
# or a guesthouse listed as a resort. Such offers get no rating until a scout has checked them, or until
# BESTAETIGT booking sites name the price (within BESTAETIGT_BAND) for a well reviewed stay: then the price is
# real, if perhaps for the smallest room, and the offer counts as a good price with a warning, never as a deal.
# On 20.12.2026 none of the ten such offers met it: seven came from a single site (Google's list), three had one
# or two reviews or one cheap site far below the others.
ZU_GUT = 0.50
BESTAETIGT = 3
BESTAETIGT_BAND = 0.15
# A "very good price" must also beat nearly all of its comparables (after the corrections). Prices on Bali
# spread widely: of 22 "very good prices" of 20.12.2026, 15 had a fifth to two fifths of their comparables
# cheaper still; with this rule 7 of 95 rated offers stay (about the 5 % the concept aims at).
MAX_BILLIGER = 0.10
AUSREISSER = 0.70  # a site's price below this share of the next cheapest is not taken as the offer's price
HISTORIE_TAGE = 56
# Season: how the price of a night moves with the arrival day (saison_aus), learned from stays with prices for
# several arrivals. Without a market comparison (hotel class unknown, too few comparables) an offer is rated
# against the earlier prices of the same stay with the season taken out (eigen_bewerten): never a deal, at most
# a good price, because the stay could be dear for what it is.
SAISON_MIN = 20  # stays with three or more arrivals that a day of the season needs
SAISON_NAECHTE = 3  # the nights Xotelo is asked for
SAISON_RAND = 3  # days before the first and after the last known day that still take their value
EIGEN_GUT = 0.20  # this share below the own usual price (season out): a good price
EIGEN_FAIR = 0.10  # within this share: a fair price; between: no verdict
MIN_EIGEN_TAGE = 3  # earlier prices for at least this many arrival days
KORREKTUR_GRENZE = 0.25  # corrections move the group median by at most 25 %

STUFEN = {
    "top": "Top-Deal",
    "sehr_gut": "Sehr guter Preis",
    "gut": "Guter Preis",
    "fair": "Fairer Preis",
    "teuer": "Teuer",
    "keine": "Keine Bewertung",
}

# Areas that may serve as comparables for each other, their names and centres: fairstay/gegenden.py.
NACHBARN = {g.id: set(g.nachbarn) for g in GEGENDEN}
GEGEND_NAMEN = {g.id: g.name for g in GEGENDEN}
# Centre of each area, and how far a stay of it may lie. TripAdvisor puts some stays far off: on 20.12.2026
# "Pondok Lulik" (Canggu) lay in Java and "Desa Seni" (Canggu) 37 km to the north. Such coordinates would give
# wrong walks to the beach, wrong matches with Google and a wrong place on the map, so they are not used.
GEGEND_MITTE = {g.id: g.mitte for g in GEGENDEN}
GEGEND_RADIUS_M = 15_000  # for areas without their own radius
_RADIUS_M = {g.id: g.radius_km * 1000 for g in GEGENDEN}


def lage_plausibel(u: "Unterkunft") -> bool:
    """The stay's coordinates lie in its area (unknown areas and missing coordinates count as fine)."""
    mitte = GEGEND_MITTE.get(u.gegend)
    if mitte is None or u.lat is None or u.lon is None:
        return True
    x = math.radians(u.lon - mitte[1]) * math.cos(math.radians(mitte[0]))
    return 6_371_000 * math.hypot(x, math.radians(u.lat - mitte[0])) <= _RADIUS_M.get(u.gegend, GEGEND_RADIUS_M)


def _meter(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2))
    return 6_371_000 * math.hypot(x, math.radians(lat2 - lat1))


def gegend_aus_lage(lat: float, lon: float) -> str | None:
    """The area a point lies in: of the areas whose radius holds it, the one whose centre is nearest for its
    radius; None outside all of them."""
    beste = None
    for gegend, mitte in GEGEND_MITTE.items():
        anteil = _meter(lat, lon, *mitte) / _RADIUS_M.get(gegend, GEGEND_RADIUS_M)
        if anteil <= 1 and (beste is None or anteil < beste[0]):
            beste = (anteil, gegend)
    return beste[1] if beste else None


# The names of the areas as they appear in names of stays ("Villa Shanti Canggu", "Secret Garden Bingin")
_ORTSNAMEN = {g.id: [t for t in re.split(r" & |, ", g.name) if t != "Weitere Orte im Osten"] for g in GEGENDEN}
for _id, _namen in {"karangasem": ["Karangasem", "Amlapura"], "tegalalang": ["Tegalalang"],
                    "nusapenida": ["Penida"], "lembongan": ["Lembongan"], "ceningan": ["Ceningan"]}.items():
    _ORTSNAMEN[_id] = _ORTSNAMEN.get(_id, []) + _namen
ORT_IM_NAMEN = {g: re.compile(r"\b(" + "|".join(re.escape(n) for n in namen) + r")\b", re.I)
                for g, namen in _ORTSNAMEN.items() if namen}
# Lombok and the Gilis lie east of Bali: TripAdvisor's list of Kuta holds hotels of Kuta on Lombok (Cocoon Reserve,
# The White Bay Lombok, 21.12.2026). A stay with its point there, or with such a name and no point on Bali, is not
# on Bali.
LOMBOK = (-9.10, 115.80, -8.10, 116.80)  # south, west, north, east
BALI_RAHMEN = (-8.90, 114.40, -8.05, 115.75)
NICHT_BALI = re.compile(r"\b(lombok|gili|gilis|java|jawa|flores|komodo|labuan bajo)\b", re.I)


def _im_rahmen(lat: float, lon: float, rahmen: tuple[float, float, float, float]) -> bool:
    return rahmen[0] <= lat <= rahmen[2] and rahmen[1] <= lon <= rahmen[3]


def lage_klaeren(u: "Unterkunft") -> "Unterkunft | None":
    """A stay whose point lies far outside its area (lage_plausibel), checked against its name:
    - not on Bali (point on Lombok, or a name of Lombok or Java without a point on Bali): None, it is left out;
    - the name names an area: that area, with the point if it lies there, else without (the point is wrong);
    - else the area the point lies in (TripAdvisor's lists overlap: the list of Tanah Lot holds stays of
      Jatiluwih and Bedugul);
    - else the area of its list, without the point (far off Bali, often 0 degrees or another island).
    A stay in its area stays as it is."""
    if u.lat is None or u.lon is None:
        return u
    auf_bali = _im_rahmen(u.lat, u.lon, BALI_RAHMEN)
    if _im_rahmen(u.lat, u.lon, LOMBOK) or (NICHT_BALI.search(u.name) and not auf_bali):
        return None
    if lage_plausibel(u):
        return u
    genannt = [g for g, muster in ORT_IM_NAMEN.items() if muster.search(u.name)]
    for g in genannt:
        if lage_plausibel(replace(u, gegend=g)):
            return replace(u, gegend=g)
    if genannt:
        return replace(u, gegend=u.gegend if u.gegend in genannt else genannt[0], lat=None, lon=None)
    hier = gegend_aus_lage(u.lat, u.lon) if auf_bali else None
    if hier:
        return replace(u, gegend=hier)
    return replace(u, lat=None, lon=None)


@dataclass
class Unterkunft:
    id: str
    name: str
    gegend: str
    art: str  # "pension" (homestay, guesthouse), "hotel" or "villa"
    schlafzimmer: int = 1
    # TripAdvisor's "villa" is often a villa resort priced by its cheapest unit, a room or a small villa:
    # without the number of bedrooms in the name it is neither rated nor a comparable
    groesse_unbekannt: bool = False
    pool: str = "keiner"  # "eigener", "gemeinsam" or "keiner"
    strand_minuten: float | None = None  # walking minutes to the beach
    strand_geschaetzt: bool = False  # the minutes are an estimate from the map (straight line), not a route
    strand_treppe: bool = False  # the estimated way goes down a cliff (stairs or a steep path)
    bewertung: float | None = None  # guest rating 0-10
    anzahl_bewertungen: int = 0
    fruehstueck: bool = False
    kinderfreundlich: bool = False  # "Kid-friendly" at Google Hotels (TripAdvisor's list has no such label)
    personal: bool = False  # staff, chef or butler
    blick: bool = False  # sea, rice field or jungle view
    luxus: bool = False  # design or resort level: 5-star hotels, villas only after a check (kuratiert.json)
    sterne: int | None = None  # hotel class 1-5 where known
    geprueft: bool = False  # licence confirmed and visited by the scout
    lat: float | None = None
    lon: float | None = None
    quelle: str = ""  # token or id at the data source
    bild: str = ""  # address of a photo at the source (Google's or TripAdvisor's image server), never copied
    typ: str = ""  # TripAdvisor's type as given ("Resort", "Small Hotel", ...): shown, never used for the rating

    @property
    def segment(self) -> str:
        return segment_von(self)


# image servers a photo may come from: Google's (Google Hotels) and TripAdvisor's. The page loads a photo only
# after the visitor agrees (the server sees the visitor's address); nothing is copied.
BILD_SERVER = ("googleusercontent.com", "tripadvisor.com")


def bild_link(link) -> str:
    """A photo's address if it is https on one of BILD_SERVER, else empty."""
    from urllib.parse import urlsplit
    if not isinstance(link, str) or len(link) > 600:
        return ""
    teile = urlsplit(link.strip())
    host = (teile.hostname or "").lower()
    if teile.scheme != "https" or not any(host == s or host.endswith("." + s) for s in BILD_SERVER):
        return ""
    return link.strip()


def segment_von(u: Unterkunft) -> str:
    """The segment follows the equipment, never the price."""
    if u.luxus:
        return "luxus"
    if u.art == "villa" and u.pool == "eigener":
        return "villa"
    if u.art == "pension" or (u.art == "hotel" and u.sterne is not None and u.sterne <= 3):
        return "einfach"
    return "komfort"


@dataclass
class Angebot:
    unterkunft_id: str
    anreise: date
    naechte: int
    preise: dict[str, float]  # platform -> final price per night incl. taxes and service, EUR
    abgefragt: datetime
    stornierbar: bool | None = None
    links: dict[str, str] = field(default_factory=dict)  # platform -> booking link
    # set by a detail search of the offer: still bookable, and when that was checked
    verfuegbar: bool | None = None
    geprueft_um: datetime | None = None
    # where the prices come from: "google" (Google Hotels, with taxes) or "xotelo" (TripAdvisor's comparison,
    # often without taxes). Prices are compared only with prices of the same source.
    quelle: str = "google"

    @property
    def ausreisser(self) -> tuple[str, float] | None:
        """The cheapest site when it is far below every other one: at Xotelo on 20.12.2026 13 of 298 offers,
        like Vio.com 8 EUR against Trip.com 15 and Agoda 21. Such a rate is often for members, for another room
        or already gone; the offer is rated by the next price, and the card names the cheap one."""
        reihe = sorted(self.preise.items(), key=lambda kv: kv[1])
        return reihe[0] if len(reihe) >= 2 and reihe[0][1] < AUSREISSER * reihe[1][1] else None

    @property
    def bester(self) -> tuple[str, float]:
        """The price the offer is rated by: the cheapest site, unless it stands far below all others."""
        reihe = sorted(self.preise.items(), key=lambda kv: kv[1])
        return reihe[1] if self.ausreisser else reihe[0]

    @property
    def seiten_beim_preis(self) -> int:
        """How many booking sites name about the price the offer is rated by."""
        preis = self.bester[1]
        return sum(abs(p - preis) <= BESTAETIGT_BAND * preis for p in self.preise.values())


@dataclass
class FairerPreis:
    wert: float
    basis: float  # median of the comparable group
    vergleiche: list[str]  # ids of the comparables
    korrekturen: list[tuple[str, float]]  # (reason, relative change)
    preise: list[float] = field(default_factory=list)  # their prices, in the order of vergleiche

    def billiger(self, preis: float) -> int:
        """How many comparables are cheaper than `preis`, after the corrections."""
        faktor = self.wert / self.basis if self.basis else 1.0
        return sum(1 for p in self.preise if p * faktor < preis)


@dataclass
class Bewertung:
    stufe: str
    plattform: str
    preis: float
    fair: FairerPreis | None
    normalpreis: float | None
    marktabschlag: float | None
    eigenabschlag: float | None
    hinweis: str = ""

    @property
    def stufe_name(self) -> str:
        return STUFEN[self.stufe]


def _note(u: Unterkunft) -> float | None:
    """The guest rating where it says something: from MIN_BEWERTUNGEN reviews on. A 10 from three guests
    moved the fair price of a guesthouse like a 10 from three hundred (Uluwatu, 20.12.2026)."""
    return u.bewertung if u.anzahl_bewertungen >= MIN_BEWERTUNGEN else None


def _distanz(u: Unterkunft, v: Unterkunft) -> float | None:
    """How different v is from u; None when v is not a valid comparable."""
    if u.id == v.id or u.segment != v.segment or u.pool != v.pool:
        return None
    if abs(u.schlafzimmer - v.schlafzimmer) > 1:
        return None
    sterne = abs(u.sterne - v.sterne) if u.sterne is not None and v.sterne is not None else 0
    if sterne > 1:
        return None
    if u.gegend != v.gegend and v.gegend not in NACHBARN.get(u.gegend, set()):
        return None
    d = 2.0 * abs(u.schlafzimmer - v.schlafzimmer) + 1.5 * sterne
    d += 0.0 if u.gegend == v.gegend else 1.0
    if _note(u) is not None and _note(v) is not None:
        d += abs(_note(u) - _note(v)) / 0.5
    if u.strand_minuten and v.strand_minuten:
        d += abs(math.log2(u.strand_minuten / v.strand_minuten))
    return d


def vergleichsgruppe(u: Unterkunft, kandidaten: list[tuple[Unterkunft, Angebot]],
                     stornierbar: bool | None = None, quelle: str | None = None) -> list[tuple[Unterkunft, float]]:
    """The most similar accommodations with a price for the same nights, nearest first."""
    treffer = []
    for v, a in kandidaten:
        if stornierbar is not None and a.stornierbar is not None and a.stornierbar != stornierbar:
            continue  # refundable and non-refundable offers are compared separately
        if quelle is not None and a.quelle != quelle:
            continue  # with or without taxes: only prices of one source are comparable
        if ohne_vergleich(v, a):
            continue
        d = _distanz(u, v)
        if d is not None:
            treffer.append((d, v, a.bester[1]))
    treffer.sort(key=lambda t: t[0])
    return [(v, p) for _, v, p in treffer[:MAX_VERGLEICHE]]


def saison_aus(angebote: list[Angebot]) -> dict[date, float]:
    """How the price of a night moves with the arrival day: for every stay with prices for three or more
    arrivals (same nights; the latest per arrival should be given), each price against the stay's own median;
    per day the median of these ratios, from SAISON_MIN stays on, scaled so that the middle day is 1."""
    je_unterkunft: dict[str, dict[date, float]] = {}
    for a in angebote:
        if a.naechte != SAISON_NAECHTE or not a.preise:
            continue
        je_unterkunft.setdefault(a.unterkunft_id, {})[a.anreise] = a.bester[1]
    verhaeltnisse: dict[date, list[float]] = {}
    for preise in je_unterkunft.values():
        if len(preise) < 3:
            continue
        mitte = statistics.median(preise.values())
        for tag, preis in preise.items():
            verhaeltnisse.setdefault(tag, []).append(preis / mitte)
    index = {tag: statistics.median(r) for tag, r in verhaeltnisse.items() if len(r) >= SAISON_MIN}
    if len(index) < 2:
        return {}
    mitte = statistics.median(index.values())
    return {tag: f / mitte for tag, f in sorted(index.items())}


def saison_wert(index: dict[date, float], tag: date) -> float | None:
    """The season of a day: between two known days in a line, SAISON_RAND days beyond the ends their value."""
    if len(index) < 2:
        return None
    tage = list(index)
    if (tage[0] - tag).days > SAISON_RAND or (tag - tage[-1]).days > SAISON_RAND:
        return None
    if tag <= tage[0]:
        return index[tage[0]]
    for t0, t1 in zip(tage, tage[1:]):
        if tag <= t1:
            return index[t0] + (index[t1] - index[t0]) * (tag - t0).days / (t1 - t0).days
    return index[tage[-1]]


def eigen_bewerten(e: "Ergebnis", frueher: list[Angebot], saison: dict[date, float]) -> "Ergebnis":
    """An offer without a market comparison (no fair price) against the earlier prices of the same stay and
    nights, the season taken out: MIN_HISTORIE prices for MIN_EIGEN_TAGE arrival days at least. EIGEN_GUT below
    the usual price is a good price, as far above it is dear, within EIGEN_FAIR it is fair; never a deal."""
    b = e.bewertung
    if b.stufe != "keine" or b.fair is not None:
        return e
    jetzt = saison_wert(saison, e.angebot.anreise)
    if not jetzt:
        return e
    werte = []
    for a in frueher:
        s = saison_wert(saison, a.anreise)
        if s and a.preise and a.naechte == e.angebot.naechte:
            werte.append((a.anreise, a.bester[1] / s))
    if len(werte) < MIN_HISTORIE or len({t for t, _ in werte}) < MIN_EIGEN_TAGE:
        return e
    normal = statistics.median(p for _, p in werte) * jetzt
    eigen = 1 - b.preis / normal
    if eigen >= EIGEN_GUT:
        stufe = "gut"
    elif eigen <= -EIGEN_GUT:
        stufe = "teuer"
    elif abs(eigen) <= EIGEN_FAIR:
        stufe = "fair"
    else:
        return Ergebnis(e.unterkunft, e.angebot, Bewertung(b.stufe, b.plattform, b.preis, None, normal, None, eigen,
                                                             b.hinweis), e.historie)
    hinweis = (f"verglichen mit {len(werte)} früheren Preisen dieser Unterkunft, die Saison herausgerechnet. "
               f"{b.hinweis or 'Ohne Vergleich mit anderen Unterkünften'}")
    return Ergebnis(e.unterkunft, e.angebot, Bewertung(stufe, b.plattform, b.preis, None, normal, None, eigen, hinweis),
                    e.historie)


# a "villa" of TripAdvisor whose name says it is a group of villas ("Asa Bali Luxury Villas & Spa", "Kayu Village
# Pererenan"): its rate is the cheapest unit. 312 of 942 villas of unknown size on 21.12.2026.
ANLAGE_IM_NAMEN = re.compile(r"\b(villas|resorts?|village|residences?|suites|estate)\b", re.I)


def villenanlage(u: Unterkunft) -> bool:
    return u.art == "villa" and u.groesse_unbekannt and bool(ANLAGE_IM_NAMEN.search(u.name))


def ohne_vergleich(u: Unterkunft, a: Angebot) -> str | None:
    """Why an offer can neither be rated nor be a comparable, or None.

    A hotel without known stars: a guesthouse-like 2-star and a 5-star resort would be compared as equals,
    until Google or a hand-made fact gives its class. This holds for Google's hotels too: of 23 "very good
    prices" of 20.12.2026, three were hotels without a class against 4-star hotels ("Canggu Beach Inn - Loft"
    28 EUR, "... - Double Room" 30 EUR). A villa of unknown size (only TripAdvisor's list): the price may be
    a room."""
    if u.luxus:
        return None
    if u.art == "hotel" and u.sterne is None:
        return "Hotelklasse noch unbekannt, ohne sie gibt es keinen fairen Vergleich"
    if a.quelle != "xotelo":
        return None
    if villenanlage(u):
        return ("Villenanlage: Tripadvisor nennt den Preis der günstigsten Villa oder des günstigsten Zimmers, "
                "ohne ihre Größe gibt es keinen fairen Vergleich")
    if u.art == "villa" and u.groesse_unbekannt:
        return ("Zahl der Schlafzimmer unbekannt: Tripadvisor nennt den günstigsten Preis, ohne die Größe gibt es "
                "keinen fairen Vergleich")
    return None


def _anteil(werte: list[bool]) -> float:
    return sum(werte) / len(werte) if werte else 0.0


def fairer_preis(u: Unterkunft, gruppe: list[tuple[Unterkunft, float]]) -> FairerPreis | None:
    """Median of the comparable group, corrected for the remaining differences."""
    if len(gruppe) < MIN_VERGLEICHE:
        return None
    basis = statistics.median(p for _, p in gruppe)
    andere = [v for v, _ in gruppe]
    korrekturen: list[tuple[str, float]] = []

    sz = statistics.median(v.schlafzimmer for v in andere)
    if u.schlafzimmer != sz:
        diff = u.schlafzimmer - sz
        wort = "mehr" if diff > 0 else "weniger"
        korrekturen.append((f"{abs(diff):g} Schlafzimmer {wort} als die Vergleiche", 1.25 ** diff - 1))

    minuten = [v.strand_minuten for v in andere if v.strand_minuten]
    if u.strand_minuten and minuten:
        mitte = statistics.median(minuten)
        aenderung = max(-0.10, min(0.10, -0.05 * math.log2(u.strand_minuten / mitte)))
        if abs(aenderung) >= 0.005:
            wort = "näher am Strand" if aenderung > 0 else "weiter vom Strand"
            korrekturen.append((f"{wort} als die Vergleiche", aenderung))

    for merkmal, gewicht, mit, ohne in (("fruehstueck", 0.06, "Frühstück inklusive", "kein Frühstück"),
                                        ("personal", 0.10, "mit Personal", "kein Personal"),
                                        ("blick", 0.06, "besonderer Blick", "kein besonderer Blick")):
        eigen = getattr(u, merkmal)
        aenderung = gewicht * (eigen - _anteil([getattr(v, merkmal) for v in andere]))
        if abs(aenderung) >= 0.01:
            korrekturen.append((mit if eigen else ohne, aenderung))

    noten = [_note(v) for v in andere if _note(v) is not None]
    if _note(u) is not None and noten:
        aenderung = max(-0.06, min(0.06, 0.03 * (_note(u) - statistics.median(noten))))
        if abs(aenderung) >= 0.005:
            wort = "bessere" if aenderung > 0 else "schlechtere"
            korrekturen.append((f"{wort} Bewertung als die Vergleiche", aenderung))

    faktor = 1.0
    for _, aenderung in korrekturen:
        faktor *= 1 + aenderung
    faktor = max(1 - KORREKTUR_GRENZE, min(1 + KORREKTUR_GRENZE, faktor))
    return FairerPreis(basis * faktor, basis, [v.id for v in andere], korrekturen, [p for _, p in gruppe])


def normalpreis(historie: list[float]) -> float | None:
    """Usual price of the accommodation: median of its observed nightly prices."""
    if len(historie) < MIN_HISTORIE:
        return None
    return statistics.median(historie)


def qualitaet_ok(u: Unterkunft) -> bool:
    if u.geprueft:
        return True
    schwelle = SCHWELLEN[u.segment].bewertung
    return u.bewertung is not None and u.anzahl_bewertungen >= MIN_BEWERTUNGEN and u.bewertung >= schwelle


def bewerten(u: Unterkunft, angebot: Angebot, fair: FairerPreis | None, normal: float | None) -> Bewertung:
    plattform, preis = angebot.bester
    eigen = 1 - preis / normal if normal else None
    if fair is None:
        return Bewertung("keine", plattform, preis, None, normal, None, eigen,
                         "zu wenige ähnliche Unterkünfte (gleiche Art und Größe, ähnliche Lage und Note) "
                         "für einen fairen Preis")
    markt = 1 - preis / fair.wert
    if markt >= ZU_GUT and not u.geprueft:
        seiten = angebot.seiten_beim_preis
        if seiten >= BESTAETIGT and qualitaet_ok(u):
            return Bewertung("gut", plattform, preis, fair, normal, markt, eigen,
                             f"Ungewöhnlich günstig ({markt * 100:.0f} % unter ähnlichen Unterkünften), aber "
                             f"{seiten} Buchungsseiten nennen diesen Preis. Vor dem Buchen Zimmer und Größe "
                             "ansehen: oft ist es das kleinste Zimmer.")
        warum = (f"nur {'eine Buchungsseite nennt' if seiten == 1 else f'{seiten} Buchungsseiten nennen'} "
                 "diesen Preis" if seiten < BESTAETIGT else "zu wenige oder zu schwache Bewertungen")
        return Bewertung("keine", plattform, preis, fair, normal, markt, eigen,
                         f"mehr als {ZU_GUT * 100:.0f} % unter ähnlichen Unterkünften und {warum}, Angaben "
                         "unsicher (oft ein Zimmer statt der ganzen Unterkunft, ein Schlafsaal oder ein alter Preis)")
    s = SCHWELLEN[u.segment]
    stark = (markt >= s.marktabschlag and fair.wert - preis >= s.euro_pro_nacht
             and fair.billiger(preis) <= MAX_BILLIGER * len(fair.preise))
    if stark and qualitaet_ok(u) and eigen is not None and eigen >= EIGENABSCHLAG_TOP:
        stufe = "top"
    elif stark:
        stufe = "sehr_gut"
    elif markt >= FAIR_BAND:
        stufe = "gut"
    elif markt >= -FAIR_BAND:
        stufe = "fair"
    else:
        stufe = "teuer"
    return Bewertung(stufe, plattform, preis, fair, normal, markt, eigen)


def gruende(u: Unterkunft) -> list[str]:
    """Up to three things that make the accommodation worth its price, for the card."""
    liste = []
    if u.pool == "eigener":
        liste.append("eigener Pool")
    if u.strand_minuten and u.strand_minuten <= 10:
        liste.append(f"{'ca. ' if u.strand_geschaetzt else ''}{u.strand_minuten:.0f} Gehminuten zum Strand"
                     + (", über Treppen" if u.strand_treppe else ""))
    if u.personal:
        liste.append("mit Personal")
    if u.blick:
        liste.append("besonderer Blick")
    if u.fruehstueck:
        liste.append("Frühstück inklusive")
    if u.bewertung is not None and u.anzahl_bewertungen >= MIN_BEWERTUNGEN:
        liste.append(f"Bewertung {u.bewertung:.1f}".replace(".", ","))
    return liste[:3]


@dataclass
class Ergebnis:
    unterkunft: Unterkunft
    angebot: Angebot
    bewertung: Bewertung
    historie: list[float]


def bewerte_markt(unterkuenfte: dict[str, Unterkunft], angebote: list[Angebot],
                  historie: dict[tuple[str, int], list[float]]) -> list[Ergebnis]:
    """Rate every offer against the offers for the same nights.

    historie maps (accommodation id, nights) to the nightly prices seen in the last weeks,
    without the offers being rated.
    """
    nach_naechten: dict[tuple[date, int], list[tuple[Unterkunft, Angebot]]] = {}
    for a in angebote:
        u = unterkuenfte.get(a.unterkunft_id)
        if u is not None and a.preise:
            nach_naechten.setdefault((a.anreise, a.naechte), []).append((u, a))
    ergebnisse = []
    for gruppe in nach_naechten.values():
        for u, a in gruppe:
            verlauf = historie.get((u.id, a.naechte), [])
            grund = ohne_vergleich(u, a)
            if grund:
                plattform, preis = a.bester
                bewertung = Bewertung("keine", plattform, preis, None, normalpreis(verlauf), None, None, grund)
                ergebnisse.append(Ergebnis(u, a, bewertung, verlauf))
                continue
            fair = fairer_preis(u, vergleichsgruppe(u, gruppe, a.stornierbar, a.quelle))
            ergebnisse.append(Ergebnis(u, a, bewerten(u, a, fair, normalpreis(verlauf)), verlauf))
    return ergebnisse
