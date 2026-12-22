"""Collect prices from Google Hotels through SerpApi (https://serpapi.com/google-hotels-api).

A full run makes 2 pages of 2 searches (hotels, villas) per area and arrival day: 3 x 8 x 2 x 2 = 96 searches.
The small run of the GitHub workflow (1 area x 2 arrival days x 2 searches x 2 pages = 8 searches a day) fits
the free plan.

One search per kind, without an upper price limit, so that every price level appears at its natural share.
The first run used four searches with overlapping price bands: a luxury search (from 250 EUR) returned 18 of
60 expensive villas while the villa search returned 18 of 259, so expensive villas were heavily
over-represented among the comparables and every ordinary villa looked like a deal. The villa search keeps
a lower limit: without it Google returned almost only rooms and guesthouses (6 pool villas in 36 results,
probe of 20.12.2026).
The parser was checked against a real response (villa search for Canggu, 19.12.2026, trimmed copy in
tests/fixtures). What that response showed:
- vacation rentals carry one price source each and no link per source; `link` of the property points to
  one booking page (with Google's tracking parameters, removed here),
- Google's essential_info is often wrong: "Three-Bedroom Villa" listed with "1 bedroom", a bungalow room
  listed as "Entire villa". The unit after the last " - " of the name is trusted more,
- 18 results per page, no distance to the beach.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from .gegenden import NACH_ID
from .modell import Angebot, Unterkunft, bild_link

URL = "https://serpapi.com/search.json"
GEGENDEN = {"canggu": "Canggu, Bali", "seminyak": "Seminyak, Bali", "uluwatu": "Uluwatu, Bali", "ubud": "Ubud, Bali"}
# areas only the hotel search visits in turn (with the Xotelo areas): how Google should read them
SUCHNAMEN = {"kuta": "Kuta, Bali", "sanur": "Sanur, Bali", "nusadua": "Nusa Dua, Bali", "jimbaran": "Jimbaran, Bali"}


def _suchname(gegend: str) -> str:
    """The first place of an area's name ("Kerobokan & Umalas" -> "Kerobokan"), as Google reads it."""
    g = NACH_ID.get(gegend)
    return re.split(r" & |, ", g.name)[0] if g else gegend.title()


ANREISE_TAGE = (0, 1, 2, 3, 5, 7, 10, 14)
NAECHTE = 3
# rating: 8 = 4.0+ on Google's scale of 5. The segment of each result follows from its equipment.
SUCHEN = {
    "hotels": {"rating": 8},  # hotels, guesthouses, resorts
    "villen": {"vacation_rentals": "true", "min_price": 50, "rating": 8},  # below 50 EUR nearly only rooms
}
SEITEN = 2  # pages per search, about 20 results each; every page counts as one search at SerpApi
# The hotel search asks one hotel class a day, in turn: the prices of most hotels come from Xotelo, which does
# not know the class, and every Google answer adds the class of about 20 hotels (matched by name and place).
# With several areas (hotel_gegenden) the area changes every three days: every area and class in 12 days.
# First Xotelo run (20.12.2026): 225 of 290 offers without class, most in Seminyak, Uluwatu and Ubud, where
# the daily Google search (Canggu only) never looked.
KLASSEN = ("2,3", "4", "5")
# Since 21.12.2026 the search goes where the most TripAdvisor hotels with prices lack a class (hotel_ziel; that
# day 396 hotels in 35 areas, 91 in Ubud, 55 in Seminyak, 47 in Uluwatu, only 14 with a class). Google's orders,
# asked in turn, bring other hotels of the same area and class: its own, the most reviewed (popular hotels have
# most TripAdvisor prices) and the cheapest. An area, class and order asked is not asked again for SPERRE_TAGE.
SORTIERUNGEN = ("", "13", "3")
SPERRE_TAGE = 30


def klassen_gegend(gegenden: list[str], heute: date) -> str:
    """The area of today's hotel search, in turn after all classes were asked."""
    return gegenden[(heute.toordinal() // len(KLASSEN)) % len(gegenden)]


def hotel_ziel(offen: dict[str, int], gefragt: dict[tuple[str, str, str], date], heute: date,
               kandidaten: list[str]) -> tuple[str, str, str] | None:
    """Area, class and order of today's hotel search: the area with the most hotels without a class, there the
    class and order asked longest ago (never asked first); one asked within SPERRE_TAGE days waits. None when
    no area has open hotels or all of theirs wait."""
    beste, schluessel = None, None
    for gegend in kandidaten:
        n = offen.get(gegend, 0)
        if n <= 0:
            continue
        for i, klasse in enumerate(KLASSEN):
            for j, sortierung in enumerate(SORTIERUNGEN):
                zuletzt = gefragt.get((gegend, klasse, sortierung))
                if zuletzt is not None and (heute - zuletzt).days < SPERRE_TAGE:
                    continue
                k = (-n, zuletzt or date.min, j, i)
                if schluessel is None or k < schluessel:
                    beste, schluessel = (gegend, klasse, sortierung), k
    return beste
PENSION_WOERTER = ("homestay", "guest house", "guesthouse", "losmen", "hostel")
ZAHLWOERTER = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}
# "3BR", "3 BDR", "Three-Bedroom", "2 Bed Villa"
ZIMMER_IM_NAMEN = re.compile(r"\b(\d{1,2}|one|two|three|four|five|six|seven|eight)[\s-]*(?:bedrooms?|bdrms?|bdr|br|bed)\b", re.I)
# a unit that is a room of a property, not a whole house
NUR_ZIMMER = re.compile(r"\b(bungalow|room|studio|suite|double|twin|apartment|loft|cabin|dorm)s?\b", re.I)
TRACKING = ("aid", "label")  # Google's affiliate and tracking parameters of booking links
ROH_TAGE = 14  # raw responses are kept this many days, to re-read them after a parser fix

Abruf = Callable[[dict], dict]


def _basis(gegend: str, anreise: date, naechte: int, schluessel: str) -> dict:
    return {
        "engine": "google_hotels",
        "q": GEGENDEN.get(gegend) or SUCHNAMEN.get(gegend) or f"{_suchname(gegend)}, Bali",
        "check_in_date": anreise.isoformat(),
        "check_out_date": (anreise + timedelta(days=naechte)).isoformat(),
        "adults": 2,
        "currency": "EUR",
        "hl": "en",
        "gl": "de",
        "api_key": schluessel,
    }


def such_parameter(gegend: str, anreise: date, naechte: int, suche: str, schluessel: str,
                   seite: str | None = None, heute: date | None = None, klasse: str | None = None,
                   sortierung: str = "") -> dict:
    p = _basis(gegend, anreise, naechte, schluessel)
    p.update(SUCHEN[suche])
    if suche == "hotels" and (klasse or heute is not None):
        p["hotel_class"] = klasse or KLASSEN[heute.toordinal() % len(KLASSEN)]
    if suche == "hotels" and sortierung:
        p["sort_by"] = sortierung
    if seite:
        p["next_page_token"] = seite
    return p


class SerpApiFehler(Exception):
    """An error answer of SerpApi (no searches left, invalid key, ...); never contains the key."""


def http_abruf(params: dict) -> dict:
    url = URL + "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=60) as antwort:
            return json.load(antwort)
    except urllib.error.HTTPError as fehler:
        try:
            text = json.load(fehler).get("error", "")
        except Exception:
            text = ""
        raise SerpApiFehler(f"HTTP {fehler.code} {entschaerfen(text, params.get('api_key', ''))}".strip()) from None


def entschaerfen(wert, schluessel: str):
    """Remove the key from anything that gets printed or stored (the repository is public)."""
    if not schluessel:
        return wert
    if isinstance(wert, str):
        return wert.replace(schluessel, "***")
    if isinstance(wert, list):
        return [entschaerfen(w, schluessel) for w in wert]
    if isinstance(wert, dict):
        return {k: entschaerfen(v, schluessel) for k, v in wert.items() if k != "api_key"}
    return wert


def roh_speichern(ordner: Path, jetzt: datetime, name: str, antwort: dict, schluessel: str) -> None:
    tag = ordner / f"{jetzt:%Y-%m-%d}"
    tag.mkdir(parents=True, exist_ok=True)
    (tag / f"{name}.json").write_text(json.dumps(entschaerfen(antwort, schluessel), ensure_ascii=False),
                                      encoding="utf-8")


def roh_aufraeumen(ordner: Path, heute: date, tage: int = ROH_TAGE) -> None:
    """Delete day folders of raw responses older than `tage` days."""
    if not ordner.is_dir():
        return
    grenze = heute - timedelta(days=tage)
    for tag in ordner.iterdir():
        try:
            alt = date.fromisoformat(tag.name) < grenze
        except ValueError:
            continue
        if alt and tag.is_dir():
            shutil.rmtree(tag)


def _id(name: str, lat: float | None, lon: float | None) -> str:
    schluessel = f"{name.strip().lower()}|{round(lat or 0, 3)}|{round(lon or 0, 3)}"
    return hashlib.sha1(schluessel.encode()).hexdigest()[:12]


def _einheit(name: str) -> str:
    """Google names rentals "Property - Unit"; the unit is what is booked."""
    teile = name.rsplit(" - ", 1)
    return teile[1] if len(teile) == 2 else ""


def _schlafzimmer(name: str, einheit: str, info: str) -> int:
    for text in (einheit, name):
        treffer = ZIMMER_IM_NAMEN.search(text)
        if treffer:
            wort = treffer.group(1).lower()
            return max(1, min(10, ZAHLWOERTER.get(wort) or int(wort)))
    treffer = re.search(r"(\d+)\s+bedroom", info)
    zimmer = int(treffer.group(1)) if treffer else 1
    gaeste = re.search(r"sleeps\s+(\d+)", info)
    # "Sleeps 6" with "1 bedroom" is a listing error far more often than six people in one room
    if gaeste and int(gaeste.group(1)) >= 2 * zimmer + 2:
        zimmer = (int(gaeste.group(1)) + 1) // 2
    return max(1, min(10, zimmer))


STRAND = re.compile(r"\b(beach|pantai)\b", re.I)
DAUER = re.compile(r"^(?:(\d+)\s*hr)?\s*(?:(\d+)\s*min)?$")


def strand_zu_fuss(prop: dict) -> float | None:
    """Walking minutes to the nearest beach Google names among the nearby places (it names few)."""
    beste = None
    for ort in prop.get("nearby_places") or []:
        if not STRAND.search(ort.get("name") or ""):
            continue
        for weg in ort.get("transportations") or []:
            treffer = DAUER.match((weg.get("duration") or "").strip())
            if weg.get("type") == "Walking" and treffer and any(treffer.groups()):
                minuten = 60 * int(treffer.group(1) or 0) + int(treffer.group(2) or 0)
                beste = minuten if beste is None else min(beste, minuten)
    return float(max(1, beste)) if beste is not None else None


def unterkunft_aus(prop: dict, gegend: str) -> Unterkunft | None:
    name = (prop.get("name") or "").strip()
    if not name:
        return None
    gps = prop.get("gps_coordinates") or {}
    lat, lon = gps.get("latitude"), gps.get("longitude")
    info = " ".join(prop.get("essential_info") or []).lower()
    ausstattung = " ".join(prop.get("amenities") or []).lower()
    typ = (prop.get("type") or "").lower()
    klasse = prop.get("extracted_hotel_class") or 0
    einheit = _einheit(name)
    gebucht = (einheit or name).lower()
    nur_zimmer = "villa" not in gebucht and NUR_ZIMMER.search(gebucht) is not None

    if any(w in name.lower() for w in PENSION_WOERTER) or (klasse and klasse <= 2):
        art = "pension"
    elif (typ == "vacation rental" or "villa" in info) and not nur_zimmer:
        art = "villa"
    else:
        art = "hotel"
    alles = f"{ausstattung} {name.lower()}"
    if "private pool" in alles or (art == "villa" and "pool" in alles):
        pool = "eigener"
    elif "pool" in alles:
        pool = "gemeinsam"
    else:
        pool = "keiner"
    note = prop.get("overall_rating")
    return Unterkunft(
        id=_id(name, lat, lon),
        name=name,
        gegend=gegend,
        art=art,
        schlafzimmer=_schlafzimmer(name, einheit, info),
        pool=pool,
        strand_minuten=strand_zu_fuss(prop),
        bewertung=round(note * 2, 1) if isinstance(note, (int, float)) else None,
        anzahl_bewertungen=int(prop.get("reviews") or 0),
        fruehstueck="breakfast" in ausstattung,
        kinderfreundlich="kid-friendly" in ausstattung,
        personal=any(w in ausstattung for w in ("butler", "chef")),
        # only 5-star hotels; the luxury search filters by price, which must not decide the segment.
        # Luxury villas are marked by hand in kuratiert.json.
        luxus=klasse >= 5,
        sterne=int(klasse) if klasse else None,
        lat=lat,
        lon=lon,
        quelle=prop.get("property_token") or "",
        bild=next((b for b in (bild_link(i.get("thumbnail")) for i in prop.get("images") or [] if isinstance(i, dict))
                   if b), ""),
    )


def sauberer_link(link: str) -> str:
    """Booking link without Google's affiliate and tracking parameters."""
    teile = urllib.parse.urlsplit(link)
    query = [(k, v) for k, v in urllib.parse.parse_qsl(teile.query, keep_blank_values=True)
             if k not in TRACKING and not k.startswith("utm_")]
    return urllib.parse.urlunsplit(teile._replace(query=urllib.parse.urlencode(query)))


def _passt(quelle: str, link: str) -> bool:
    """The property's link belongs to this price source (Bluepillow.co.uk -> www.bluepillow.com)."""
    marke = quelle.lower().split(".")[0]
    host = (urllib.parse.urlsplit(link).hostname or "").lower()
    return bool(marke) and marke in host.split(".")


def preise_aus(prop: dict, naechte: int) -> tuple[dict[str, float], dict[str, str]]:
    """Final price per night per platform; falls back to Google's lowest price."""
    preise: dict[str, float] = {}
    links: dict[str, str] = {}
    for eintrag in prop.get("prices") or []:
        quelle = eintrag.get("source")
        wert = (eintrag.get("rate_per_night") or {}).get("extracted_lowest")
        if quelle and isinstance(wert, (int, float)) and wert > 0:
            preise[quelle] = float(wert)
            if eintrag.get("link"):
                links[quelle] = sauberer_link(eintrag["link"])
    if not preise:
        gesamt = (prop.get("total_rate") or {}).get("extracted_lowest")
        nacht = (prop.get("rate_per_night") or {}).get("extracted_lowest")
        if isinstance(gesamt, (int, float)) and gesamt > 0:
            preise["Google"] = float(gesamt) / naechte
        elif isinstance(nacht, (int, float)) and nacht > 0:
            preise["Google"] = float(nacht)
        if prop.get("link") and preise:
            links["Google"] = sauberer_link(prop["link"])
    elif prop.get("link"):
        # only where the link leads to the same platform: elsewhere the price would differ
        for quelle in preise:
            if quelle not in links and _passt(quelle, prop["link"]):
                links[quelle] = sauberer_link(prop["link"])
    return preise, links


def sammeln(schluessel: str, speicher, jetzt: datetime | None = None, gegenden: list[str] | None = None,
            abruf: Abruf = http_abruf, protokoll: Callable[[str], None] = print,
            anreise_tage: tuple[int, ...] = ANREISE_TAGE, suchen: list[str] | None = None,
            roh: Path | None = None, seiten: int = SEITEN, hotel_gegenden: list[str] | None = None,
            heute: date | None = None, ziel: tuple[str, str, str] | None = None,
            max_suchen: int | None = None) -> int:
    """One collection run; returns the number of stored offers. With `ziel` (hotel_ziel: area, class, order)
    the hotel search asks that and the store notes it; else with hotel_gegenden today's area of these
    (klassen_gegend) instead of each of `gegenden`; the villa search stays. Days count from `heute`, the date
    on Bali (the daily run at 22:23 UTC is already the next morning there), else from `jetzt`. With
    `max_suchen` below the plan (kontingent) only first pages, and no more searches than that."""
    jetzt = jetzt or datetime.now()
    tag = heute or jetzt.date()
    klasse, sortierung = (ziel[1], ziel[2]) if ziel else (None, "")
    gegenden, suchen = gegenden or list(GEGENDEN), suchen or list(SUCHEN)
    if max_suchen is not None and max_suchen < bedarf(gegenden, anreise_tage, suchen, seiten):
        seiten = 1
    gesucht, gezaehlt = 0, 0
    for gebiet in gegenden:
        for tage in anreise_tage:
            anreise = tag + timedelta(days=tage)
            for suche in suchen:
                if suche == "hotels" and ziel:
                    gegend = ziel[0]
                elif suche == "hotels" and hotel_gegenden:
                    gegend = klassen_gegend(hotel_gegenden, tag)
                else:
                    gegend = gebiet
                weiter = None
                for seite in range(1, seiten + 1):
                    if max_suchen is not None and gesucht >= max_suchen:
                        break
                    gesucht += 1
                    name = f"{gegend}-{anreise}-{suche}-{seite}"
                    try:
                        antwort = abruf(such_parameter(gegend, anreise, NAECHTE, suche, schluessel, weiter, tag,
                                                       klasse if suche == "hotels" else None,
                                                       sortierung if suche == "hotels" else ""))
                    except Exception as fehler:  # one failed search must not stop the run
                        text = entschaerfen(str(fehler), schluessel)
                        protokoll(f"{name}: {type(fehler).__name__} {text}".strip())
                        break
                    if roh is not None:
                        roh_speichern(roh, jetzt, name, antwort, schluessel)
                    if antwort.get("error"):
                        protokoll(f"{name}: {entschaerfen(antwort['error'], schluessel)}")
                        break
                    if suche == "hotels" and ziel and seite == 1:
                        speicher.hotelsuche_merken(ziel[0], ziel[1], ziel[2], tag)
                    for prop in antwort.get("properties") or []:
                        u = unterkunft_aus(prop, gegend)
                        if u is None:
                            continue
                        preise, links = preise_aus(prop, NAECHTE)
                        if not preise:
                            continue
                        speicher.unterkunft(u)
                        speicher.angebot(Angebot(u.id, anreise, NAECHTE, preise, jetzt, links=links))
                        gezaehlt += 1
                    weiter = (antwort.get("serpapi_pagination") or {}).get("next_page_token")
                    if not weiter:
                        break
            speicher.commit()
    if roh is not None:
        roh_aufraeumen(roh, jetzt.date())
    return gezaehlt


def bedarf(gegenden, anreise_tage, suchen, seiten: int = SEITEN) -> int:
    """The most searches a collection run makes (one per page)."""
    return len(gegenden or GEGENDEN) * len(anreise_tage) * len(suchen or SUCHEN) * seiten


ROH_NAME = re.compile(r"^(?:probe-)?([a-z]+)-(\d{4}-\d{2}-\d{2})-([a-z]+)(?:-\d+)?$")


def einlesen(ordner: Path, speicher) -> int:
    """Read the raw responses again with the current parser and update the accommodations stored before.

    Only the description of an accommodation changes (kind, bedrooms, pool, rating); prices stay as they
    were stored. Run it after a parser fix; it costs no searches. Returns the number of updates.
    """
    bekannt = set(speicher.unterkuenfte())
    geaendert = 0
    for datei in sorted(ordner.glob("*/*.json")):  # day folders in order, so the newest answer wins
        treffer = ROH_NAME.match(datei.stem)
        if not treffer:
            continue
        antwort = json.loads(datei.read_text(encoding="utf-8"))
        for prop in antwort.get("properties") or []:
            u = unterkunft_aus(prop, treffer.group(1))
            if u is not None and u.id in bekannt:
                speicher.unterkunft(u)
                geaendert += 1
    speicher.commit()
    return geaendert


def details_parameter(u: Unterkunft, a: Angebot, schluessel: str) -> dict:
    """Detail search of one property for the nights of the offer: prices of every platform, with links."""
    p = _basis(u.gegend, a.anreise, a.naechte, schluessel)
    p["property_token"] = u.quelle
    return p


def details_aus(antwort: dict, naechte: int) -> tuple[bool | None, dict[str, float], dict[str, str]]:
    """Bookable?, lowest price per night per platform, links. None: the answer says nothing (error)."""
    if antwort.get("error"):
        return None, {}, {}
    preise: dict[str, float] = {}
    links: dict[str, str] = {}
    for liste in ("featured_prices", "prices"):
        for eintrag in antwort.get(liste) or []:
            quelle = eintrag.get("source")
            nacht = (eintrag.get("rate_per_night") or {}).get("extracted_lowest")
            gesamt = (eintrag.get("total_rate") or {}).get("extracted_lowest")
            wert = nacht if isinstance(nacht, (int, float)) else (gesamt / naechte if isinstance(gesamt, (int, float))
                                                                    else None)
            if not quelle or not wert or wert <= 0:
                continue
            if quelle not in preise or wert < preise[quelle]:
                preise[quelle] = float(wert)
                link = eintrag.get("link") or ""
                if urllib.parse.urlsplit(link).scheme in ("http", "https"):
                    # Google's links lead to the property at the platform; their parameters are needed
                    links[quelle] = link
                else:
                    links.pop(quelle, None)
    return bool(preise), preise, links


def pruefen(schluessel: str, speicher, auswahl: list[tuple[Unterkunft, Angebot]], jetzt: datetime | None = None,
            abruf: Abruf = http_abruf, protokoll: Callable[[str], None] = print, roh: Path | None = None) -> int:
    """Check the chosen offers with one detail search each; returns the number of checked offers."""
    jetzt = jetzt or datetime.now()
    geprueft = 0
    for u, a in auswahl:
        name = f"details-{u.gegend}-{a.anreise}-{u.id}"
        if not u.quelle:
            continue
        try:
            antwort = abruf(details_parameter(u, a, schluessel))
        except Exception as fehler:  # one failed check must not stop the others
            protokoll(f"{name}: {type(fehler).__name__} {entschaerfen(str(fehler), schluessel)}".strip())
            continue
        if roh is not None:
            roh_speichern(roh, jetzt, name, antwort, schluessel)
        verfuegbar, preise, links = details_aus(antwort, a.naechte)
        if verfuegbar is None:
            protokoll(f"{name}: {entschaerfen(antwort.get('error'), schluessel)}")
            continue
        # a bookable offer gets the prices and links of the check; a sold-out one keeps its list price as history
        speicher.angebot(replace(a, verfuegbar=verfuegbar, geprueft_um=jetzt,
                                 preise=preise or a.preise, links=links if preise else a.links))
        geprueft += 1
        protokoll(f"{u.name}: {'verfügbar ab ' + str(round(min(preise.values()))) + ' €' if verfuegbar else 'ausgebucht'}")
    speicher.commit()
    return geprueft
