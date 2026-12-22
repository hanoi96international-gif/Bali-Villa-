"""Collect stay prices from Xotelo (https://xotelo.com): free, no key, no search limit.

Xotelo reads TripAdvisor's price comparison: for a property and dates it returns the nightly rate of every
booking site TripAdvisor shows (Agoda, Booking.com, Expedia, Trip.com, the hotel's own website ...).
Checked live on 20.12.2026 (Canggu, 23.-26.12., 2 adults, EUR):
- /list?location_key=g311298 (Canggu) gives 1237 properties, 100 per page: name, key, accommodation_type
  ("Hotel", "Villa", "Guest house", ...), review_summary (rating 1-5, count), geo, url, merchandising_labels;
  `result.total_count` gives the size of a list. /search is only for paying RapidAPI customers.
- The places of all Bali areas are in gegenden.py (two diagnosis runs on 20.12.2026). Lists nest: Denpasar's
  1605 properties hold Sanur's 514, Karangasem's 753 hold Amed, Sidemen and Candidasa, Canggu's 1237 hold
  Pererenan's 135, Ubud's 2860 hold Mas, Sayan, Peliatan and others. The key of a list entry carries the place
  of the list ("g297694-d545823" for a hotel in Sanur listed under Denpasar); its own place is in the url
  (Hotel_Review-g297700-d545823). `zuordnen` gives every property one area and one key.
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
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from .gegenden import GEGENDEN
from .modell import Angebot, Unterkunft, bild_link
from .serpapi import NAECHTE, PENSION_WOERTER, ZAHLWOERTER, ZIMMER_IM_NAMEN, roh_aufraeumen
from .strand import meter

URL = "https://data.xotelo.com/api/"
# TripAdvisor places of the areas, and the area of each place
ORTE = {g.id: g.ta for g in GEGENDEN if g.ta}
ORT_GEGEND = {ort: g.id for g in GEGENDEN for ort in g.ta}
PRO_LAUF = 500  # properties per run and arrival day whose rates are asked, shared by the size of the areas
MIN_JE_GEGEND = 5
MAX_LISTE = 3000  # properties listed per area: the whole list, so the page knows every place (Ubud: 2860)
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
        typ=(eintrag.get("accommodation_type") or "").strip()[:40],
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
            anzahl: int = PRO_LAUF, abruf: Abruf = http_abruf, protokoll: Callable[[str], None] = print,
            roh: Path | None = None, pause: float = PAUSE, warten: Callable[[float], None] = time.sleep,
            heute: date | None = None, runde: int = 0, max_liste: int = MAX_LISTE, tage_reihum: int = 1) -> int:
    """List all properties of each area (once a day, the list is kept with the raw answers), give each property
    one area (`zuordnen`) and store those rated 4.0 of 5 and better, without hostels; then ask the rates of
    `anzahl` of them for every arrival day, shared by the size of the areas (`verteilen`): in each area the
    first half of TripAdvisor's "best value" order in every run, the rest in turn (`runde`). Arrivals count
    from `heute` (the date on Bali), else from the date of `jetzt`."""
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

    listen: dict[str, list[dict]] = {}
    for gegend in gegenden:
        orte = ORTE.get(gegend)
        if not orte:
            protokoll(f"xotelo: keine TripAdvisor-Gegend für {gegend}")
            continue
        gemerkt = roh / f"{jetzt:%Y-%m-%d}" / f"xotelo-liste-{gegend}.json" if roh is not None else None
        liste = _gemerkte_liste(gemerkt)
        if liste is None:
            liste = [e for ort in orte for e in liste_holen(fragen, ort, max_liste)]
            if gemerkt is not None and liste:
                gemerkt.parent.mkdir(parents=True, exist_ok=True)
                gemerkt.write_text(json.dumps({"liste": liste}, ensure_ascii=False), encoding="utf-8")
        listen[gegend] = liste
    bewertet: dict[str, list[tuple[dict, Unterkunft]]] = {}
    alle_ids = []
    for gegend, eintraege in zuordnen(listen).items():
        paare = [(e, unterkunft_aus(e, gegend)) for e in eintraege]
        alle_ids += [u.id for _, u in paare if u is not None]
        paare = [(e, u) for e, u in paare if u is not None and (u.bewertung or 0) >= MIN_NOTE]
        for _, u in paare:
            speicher.unterkunft(u)
        bewertet[gegend] = paare
        protokoll(f"xotelo {gegend}: {len(listen.get(gegend, []))} gelistet, {len(eintraege)} in der Gegend, "
                  f"{len(paare)} ab 4,0 von 5 gespeichert")
    weg = speicher.ta_vereinen(alle_ids)
    if weg:
        protokoll(f"xotelo: {weg} doppelte Einträge zusammengeführt")
    speicher.commit()
    je_gegend = verteilen({g: len(p) for g, p in bewertet.items()}, anzahl)
    for gegend, paare in bewertet.items():
        eintraege = auswahl(paare, je_gegend.get(gegend, 0), runde, tage_reihum)
        if not eintraege:
            continue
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
                    json.dumps({"liste": [e for e, _ in eintraege], "preise": antworten}, ensure_ascii=False),
                    encoding="utf-8")
            protokoll(f"xotelo {gegend} {anreise}: {len(antworten)} gefragt, Preise für "
                      f"{sum(1 for a in antworten.values() if a and a.get('rates'))}")
    if roh is not None:
        roh_aufraeumen(roh, jetzt.date())
    return gezaehlt


def zuordnen(listen: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """Every property once, in the area of its own TripAdvisor place (the place in its url), else in the area
    of the smallest list that holds it; with the key of its own place. In the order of each list."""
    ziel: dict[str, tuple[tuple[int, int], str]] = {}  # property number -> (rank, area)
    gesehen = []
    for gegend, liste in listen.items():
        for e in liste:
            if not isinstance(e, dict):
                continue
            m = re.fullmatch(r"(g\d+)-d(\d+)", (e.get("key") or "").strip())
            if not m:
                continue
            nummer = m.group(2)
            u = re.search(rf"Hotel_Review-(g\d+)-d{nummer}(?!\d)", e.get("url") or "")
            ort = u.group(1) if u else m.group(1)
            eigene = ORT_GEGEND.get(ort)
            wohin = eigene or gegend
            rang = (0 if eigene else 1, len(liste))
            if nummer not in ziel or rang < ziel[nummer][0]:
                ziel[nummer] = (rang, wohin)
            gesehen.append((nummer, {**e, "key": f"{ort}-d{nummer}"}))
    ergebnis: dict[str, list[dict]] = {g: [] for g in listen}
    vergeben = set()
    for nummer, e in gesehen:
        if nummer in vergeben:
            continue
        vergeben.add(nummer)
        ergebnis.setdefault(ziel[nummer][1], []).append(e)
    # each area in the order of its own list first (the "best value" order), then what came from wider lists
    for gegend, eintraege in ergebnis.items():
        eigene_reihe = {(x.get("key") or "").split("-d")[-1]: i for i, x in enumerate(listen.get(gegend) or [])
                        if isinstance(x, dict)}
        eintraege.sort(key=lambda x: eigene_reihe.get(x["key"].split("-d")[-1], len(eigene_reihe)))
    return ergebnis


def verteilen(groessen: dict[str, int], gesamt: int, mindestens: int = MIN_JE_GEGEND) -> dict[str, int]:
    """How many rates to ask in each area: shares of `gesamt` by the number of its properties, so that every
    area goes through its list in about the same number of runs; at least `mindestens`, at most all."""
    summe = sum(groessen.values())
    if summe <= gesamt:
        return dict(groessen)
    return {g: min(n, max(mindestens, round(gesamt * n / summe))) for g, n in groessen.items()}


def liste_holen(fragen, ort: str, max_liste: int = MAX_LISTE) -> list[dict]:
    """The whole list of a TripAdvisor location, 100 a page, in its "best value" order."""
    liste: list[dict] = []
    start = 0
    while start < max_liste:
        antwort = fragen("list", {"location_key": ort, "limit": 100, "offset": start, "sort": "best_value"})
        ergebnis = (antwort or {}).get("result") or {}
        neu = ergebnis.get("list") or []
        liste += neu
        start += 100
        gesamt = ergebnis.get("total_count")
        if len(neu) < 100 or (isinstance(gesamt, int) and start >= gesamt):
            break
    return liste


def _gemerkte_liste(datei: Path | None) -> list[dict] | None:
    if datei is None or not datei.exists():
        return None
    try:
        liste = json.loads(datei.read_text(encoding="utf-8")).get("liste")
    except (OSError, ValueError, AttributeError):
        return None
    return liste if isinstance(liste, list) and liste else None


def auswahl(eintraege: list, anzahl: int, runde: int, tage: int = 1) -> list:
    """A quarter every run (the most popular places, whose prices matter most), then a window of the rest
    that moves on with every `runde`, so that every listed place gets a price every few days (with all 37
    areas, 500 rates a run and 4 runs a day about every 3 to 4 days; with a half fixed it was a month).
    The arrival day goes round with the runs too (`tage` of them): when the number of windows and of days have
    a common factor, a window would always meet the same days, so after each common turn (their least common
    multiple of runs) the windows shift by one run."""
    fest = min(anzahl // 4, len(eintraege))
    rest, n = eintraege[fest:], anzahl - fest
    if not rest or n <= 0:
        return eintraege[:fest]
    fenster = -(-len(rest) // n)
    k = (runde + runde // math.lcm(fenster, max(1, tage))) % fenster
    return eintraege[:fest] + rest[k * n:(k + 1) * n]


XOTELO_ROH = re.compile(r"^xotelo-([a-z]+)-\d{4}-\d{2}-\d{2}$")
XOTELO_LISTE = re.compile(r"^xotelo-liste-([a-z]+)$")


def einlesen(ordner: Path, speicher) -> int:
    """Read the stored lists of TripAdvisor again with the current parser (descriptions only, no prices) and
    update the properties stored before; costs no request. Returns the number of updates."""
    bekannt = set(speicher.unterkuenfte())
    geaendert = 0
    for tag in sorted(p for p in ordner.iterdir() if p.is_dir()):  # day folders in order: the newest list wins
        listen: dict[str, list[dict]] = {}
        for datei in sorted(tag.glob("xotelo-*.json")):
            treffer = XOTELO_ROH.match(datei.stem) or XOTELO_LISTE.match(datei.stem)
            if not treffer:
                continue
            try:
                liste = json.loads(datei.read_text(encoding="utf-8")).get("liste") or []
            except (OSError, ValueError, AttributeError):
                continue
            listen.setdefault(treffer.group(1), []).extend(liste)
        for gegend, liste in zuordnen(listen).items():
            for e in liste:
                u = unterkunft_aus(e, gegend)
                if u is not None and u.id in bekannt:
                    speicher.unterkunft(u)
                    geaendert += 1
    speicher.commit()
    return geaendert


# --- the same property at Google Hotels -------------------------------------------------------------------

ALLGEMEIN = {"bali", "canggu", "pererenan", "seminyak", "uluwatu", "ubud", "kuta", "legian", "sanur", "nusa", "dua",
             "jimbaran", "berawa", "echo", "beach", "resort",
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
    """Same property: at most 250 m apart and the distinctive words of the names mostly the same, or up to 1 km
    with the same distinctive words, at least two of them ("The Kayuan Lumbur Resort Ubud": 313 m between
    TripAdvisor's and Google's point, 21.12.2026)."""
    abstand = _meter(a, b)
    if abstand is None or abstand > 1000:
        return False
    wa, wb = _woerter(a.name), _woerter(b.name)
    if not wa or not wb:
        return False
    if abstand > 250:
        return wa == wb and len(wa) >= 2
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


# the refresh between the big runs: the prices the page shows first, asked again for their own dates
FRISCH_ANZAHL = 90  # rates per refresh (about 4 seconds each: 6 minutes)
FRISCH_ALTER = timedelta(minutes=25)  # a rate seen this recently is not asked again
FRISCH_JE_GEGEND = 3  # besides the deals: the cheapest rates of every area
FRISCH_RANG = {"top": 0, "sehr_gut": 1, "gut": 2}


def frisch_auswahl(ergebnisse: list, anzahl: int, jetzt: datetime, heute: date) -> list:
    """The Xotelo offers the page shows first: top deals, very good and good prices, then the cheapest of every
    area; within each the oldest first; one per property, none seen in the last `FRISCH_ALTER`, no past arrival."""
    kandidaten = [e for e in ergebnisse if e.angebot.quelle == "xotelo" and e.angebot.anreise >= heute
                  and jetzt - e.angebot.abgefragt >= FRISCH_ALTER and e.unterkunft.quelle.startswith("ta:")]
    guenstigste: dict[str, list] = {}
    for e in sorted(kandidaten, key=lambda e: e.bewertung.preis):
        liste = guenstigste.setdefault(e.unterkunft.gegend, [])
        if len(liste) < FRISCH_JE_GEGEND:
            liste.append(e)
    billig = {id(e) for liste in guenstigste.values() for e in liste}

    def rang(e) -> tuple:
        stufe = FRISCH_RANG.get(e.bewertung.stufe, 3 if id(e) in billig else 4)
        return stufe, e.angebot.abgefragt
    auswahl, gesehen = [], set()
    for e in sorted((e for e in kandidaten if rang(e)[0] < 4), key=rang):
        if e.unterkunft.id not in gesehen:
            gesehen.add(e.unterkunft.id)
            auswahl.append(e)
    return auswahl[:max(0, anzahl)]


def auffrischen(speicher, ergebnisse: list, anzahl: int = FRISCH_ANZAHL, jetzt: datetime | None = None,
                abruf: Abruf = http_abruf, protokoll: Callable[[str], None] = print, pause: float = PAUSE,
                warten: Callable[[float], None] = time.sleep, heute: date | None = None,
                bis: datetime | None = None, uhr: Callable[[], datetime] | None = None) -> int:
    """Ask again the rates of `frisch_auswahl` for the same dates and store them as new offers, each with the
    minute it was seen (the page takes the newest of each property and trip); stop at `bis` (UTC like the
    store), after `MAX_FEHLER` failures in a row, or when done."""
    uhr = uhr or (lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    jetzt = jetzt or uhr()
    heute = heute or jetzt.date()
    gezaehlt, fehler_folge, gefragt = 0, 0, 0
    for e in frisch_auswahl(ergebnisse, anzahl, jetzt, heute):
        if bis is not None and uhr() >= bis:
            protokoll(f"xotelo frisch: Zeit um nach {gefragt} Abfragen")
            break
        a = e.angebot
        warten(pause)
        gefragt += 1
        try:
            antwort = abruf("rates", {"hotel_key": e.unterkunft.quelle[3:], "chk_in": a.anreise.isoformat(),
                                      "chk_out": (a.anreise + timedelta(days=a.naechte)).isoformat(),
                                      "adults": 2, "rooms": 1, "currency": "EUR"})
        except Exception as fehler:
            fehler_folge += 1
            protokoll(f"xotelo frisch {e.unterkunft.quelle}: {type(fehler).__name__} {fehler}")
            if fehler_folge >= MAX_FEHLER:
                protokoll(f"xotelo frisch: {MAX_FEHLER} Fehler in Folge, abgebrochen")
                break
            continue
        fehler_folge = 0
        if antwort.get("error"):
            continue
        preise = preise_aus(antwort)
        if not preise:
            continue
        speicher.angebot(Angebot(a.unterkunft_id, a.anreise, a.naechte, preise, uhr(), links=dict(a.links),
                                 quelle="xotelo"))
        gezaehlt += 1
    speicher.commit()
    protokoll(f"xotelo frisch: {gefragt} gefragt, {gezaehlt} Preise neu")
    return gezaehlt
