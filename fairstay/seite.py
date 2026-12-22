"""Build the website: one static page where a visitor searches stays and flights for their own dates and party.

The page carries the collected data as JSON (a catalog of the stays, the stored offers with their rating, the
model's constants, the flights) and renders everything in the browser, so it can be served from any static host
(GitHub Pages). With a live gateway (live/worker.js on Cloudflare, address in FAIRSTAY_LIVE_URL) it asks the
current prices of the stays for exactly the dates and guests the visitor chose and rates them with the same model
(fairstay/bewertung.js, the port of modell.py); without one it shows the stored prices and says how old they are.
All text from the data sources goes in through textContent, never as HTML.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import statistics
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from . import fluege as fl
from .gegenden import GEGENDEN, INTERESSEN, NACH_ID, RATGEBER, REIHE
from .strand import KARTE
from .modell import (AUSREISSER, BESTAETIGT, BESTAETIGT_BAND, EIGENABSCHLAG_TOP, FAIR_BAND, GEGEND_NAMEN,
                     KORREKTUR_GRENZE, MAX_BILLIGER, MAX_VERGLEICHE, MIN_BEWERTUNGEN, MIN_HISTORIE, MIN_VERGLEICHE,
                     NACHBARN, SCHWELLEN, SEGMENT_NAMEN, STUFEN, ZU_GUT, SAISON_MIN, Angebot, Ergebnis, Unterkunft,
                     saison_aus, villenanlage)

STEUER = 0.21  # Bali's hotel tax and service, often missing in TripAdvisor's rates
# Photos of the properties (Google's and TripAdvisor's image servers): off. Their rights lie with hosts, guests and
# the platforms and are not cleared for this page; the operator wants nothing that is not clearly allowed. The page
# then draws a picture of the area. The addresses stay in the store (`Unterkunft.bild`) for a licensed future.
FREMDE_FOTOS = False
# what a visitor should know to choose an area
GEGEND_TEXT = {g.id: g.text for g in GEGENDEN}
GEGEND_TEIL = {g.id: g.teil for g in GEGENDEN}
GEGEND_REIHE = REIHE


def unterkunftslink(link: str | None) -> str:
    """A link from Google's list only if it looks like the property's page; search pages lead elsewhere."""
    link = sicherer_link(link)
    return "" if "search" in urlsplit(link).path.lower() else link


def sicherer_link(link: str | None) -> str:
    """Only web links; anything else from a data source becomes empty."""
    if not link:
        return ""
    return link if urlsplit(link).scheme in ("http", "https") else ""


def _auf_der_karte(u) -> bool:
    return u.lat is not None and u.lon is not None and KARTE[0] <= u.lat <= KARTE[2] and KARTE[1] <= u.lon <= KARTE[3]


def _ta_schluessel(u: Unterkunft) -> str:
    return u.quelle[3:] if u.quelle.startswith("ta:") else ""


def _google_token(u: Unterkunft) -> str:
    return u.quelle if u.quelle and not u.quelle.startswith("ta:") and not u.id.startswith("ta-") else ""


@dataclass
class Katalog:
    """One entry per real property: a TripAdvisor property and the same one at Google Hotels share it."""
    orte: list[dict] = field(default_factory=list)
    nummer: dict[str, int] = field(default_factory=dict)  # property id (either source) -> index in orte


def katalog(unterkuenfte: dict[str, Unterkunft], ergebnisse: list[Ergebnis], paare: dict[str, str],
            fotos: bool = FREMDE_FOTOS) -> Katalog:
    """Every TripAdvisor property (the live search can ask each of them for any dates) and every Google
    property with a current offer. The TripAdvisor entry takes the Google token of its pair for the link."""
    k = Katalog()
    google_von = {g: ta for ta, g in paare.items()}
    normal = {}
    for e in ergebnisse:
        if e.bewertung.normalpreis and e.angebot.naechte == 3:
            normal[e.unterkunft.id] = e.bewertung.normalpreis
    mit_angebot = {e.unterkunft.id for e in ergebnisse}
    ta_link = {e.unterkunft.id: sicherer_link(e.angebot.links.get("Tripadvisor")) for e in ergebnisse
               if e.angebot.quelle == "xotelo"}
    reihe = sorted((u for u in unterkuenfte.values() if u.id.startswith("ta-") or u.id in mit_angebot),
                   key=lambda u: (not u.id.startswith("ta-"), u.gegend, u.name))
    for u in reihe:
        ta = google_von.get(u.id)
        if ta is not None and ta in unterkuenfte:
            continue  # the same property as a TripAdvisor entry: that one stands for both
        partner = unterkuenfte.get(paare.get(u.id, ""))
        token = _google_token(u) or (_google_token(partner) if partner else "")
        k.nummer[u.id] = len(k.orte)
        if partner is not None:
            k.nummer.setdefault(partner.id, len(k.orte))
        n = normal.get(u.id) or (normal.get(partner.id) if partner else None)
        k.orte.append(_schlank({
            "id": u.id, "name": u.name, "gegend": u.gegend, "art": u.art, "seg": u.segment, "pool": u.pool,
            "sz": u.schlafzimmer, "unbek": u.groesse_unbekannt, "sterne": u.sterne, "typ": typ_wort(u),
            "note": u.bewertung, "nb": u.anzahl_bewertungen,
            "strand": round(u.strand_minuten, 1) if u.strand_minuten else None,
            "sg": u.strand_geschaetzt, "treppe": u.strand_treppe,
            # breakfast and children: what either source says (only Google knows about children)
            "fr": u.fruehstueck or bool(partner and partner.fruehstueck),
            "kf": u.kinderfreundlich or bool(partner and partner.kinderfreundlich), "pe": u.personal, "bl": u.blick, "lux": u.luxus, "gepr": u.geprueft,
            "lat": round(u.lat, 5) if _auf_der_karte(u) else None,
            "lon": round(u.lon, 5) if _auf_der_karte(u) else None,
            "ta": _ta_schluessel(u), "g": token, "tal": ta_link.get(u.id, ""),
            "normal": round(n, 2) if n else None,
            "bild": (u.bild or (partner.bild if partner else "")) if fotos else "",
        }))
    return k


# TripAdvisor's types that tell a guest more than "hotel" or "guesthouse", in German; only where they agree with
# the kind we gave the stay (a "Villa" that names itself a guesthouse stays a guesthouse). The others ("Hotel",
# "Limited Service Property", ...) say nothing more.
TYPEN = {
    "hotel": {"resort": "Resort", "specialty resort": "Resort", "boutique hotel": "Boutique-Hotel",
              "small hotel": "Kleines Hotel", "spa": "Spa-Hotel"},
    "pension": {"bed and breakfast": "B&B", "pension (b&b)": "B&B", "specialty b&b": "B&B", "inn": "Gasthaus",
                "specialty inn": "Gasthaus", "lodge": "Lodge", "cottage": "Cottages"},
}


def typ_wort(u: Unterkunft) -> str:
    if villenanlage(u):
        return "Villenanlage"
    return TYPEN.get(u.art, {}).get(u.typ.lower(), "") if u.typ and not u.luxus else ""


def _schlank(eintrag: dict) -> dict:
    """Leave out empty fields: the page reads a missing field like null, false or "" (thousands of entries)."""
    return {k: v for k, v in eintrag.items() if not (v is None or v is False or v == "")}


def _leicht(eintrag: dict) -> dict:
    """Leave out fields without a value (None, "", []): the page fills them in when it reads the offers
    (`ANGEBOT_LEER`). False stays (a booked-out offer), so does 0."""
    return {k: v for k, v in eintrag.items() if not (v is None or (isinstance(v, (str, list)) and not v))}


def _nachtpreis(a: Angebot) -> float | None:
    """The price of an offer as the rating takes it: the cheapest site, or the next one after an outlier."""
    return a.bester[1] if a.preise else None


def saison_index(angebote: list[Angebot]) -> list[list]:
    """The season for the page (modell.saison_aus): [[day, factor], ...] by day. The page turns a price seen for
    other days into a guide for the visitor's days with it, and says that it is an estimate. Stays of Google
    and of TripAdvisor have their own ids, so each stay's prices come from one source."""
    return [[tag.isoformat(), round(f, 3)] for tag, f in saison_aus(angebote).items()]


def angebote_daten(ergebnisse: list[Ergebnis], k: Katalog) -> tuple[list[dict], list[str]]:
    """The offers for the page, light, and their hints: each text once, an offer names it by number ("h")."""
    angebote, hinweise, nummer = [], [], {}
    for e in ergebnisse:
        x = _angebot(e, k)
        if x is None:
            continue
        text = x.pop("hinweis")
        if text:
            if text not in nummer:
                nummer[text] = len(hinweise)
                hinweise.append(text)
            x["h"] = nummer[text]
        angebote.append(_leicht(x))
    return angebote, hinweise


def _angebot(e: Ergebnis, k: Katalog) -> dict | None:
    """A stored offer with its rating; prices per site with a link only where it leads to the property."""
    u, a, b = e.unterkunft, e.angebot, e.bewertung
    nr = k.nummer.get(u.id)
    if nr is None:
        return None
    preise, web = [], ""
    for plattform, preis in sorted(a.preise.items(), key=lambda kv: kv[1]):
        if a.quelle == "xotelo":
            link = ""  # TripAdvisor's comparison names the sites, without links
        elif a.verfuegbar:
            link = sicherer_link(a.links.get(plattform))  # Google's links of a checked offer lead to the property
        elif plattform == "Google":
            link = ""  # Google's lowest price: the page links its property page
            web = unterkunftslink(a.links.get("Google"))
        else:
            link = unterkunftslink(a.links.get(plattform))
        preise.append([plattform, round(preis, 2), link])
    vergleiche = []
    if b.fair:
        for vid, preis in zip(b.fair.vergleiche, b.fair.preise):
            if vid in k.nummer:
                vergleiche.append([k.nummer[vid], round(preis, 2)])
        vergleiche.sort(key=lambda v: v[1])
    return {
        "o": nr, "an": a.anreise.isoformat(), "n": a.naechte, "q": a.quelle, "p": preise, "web": web,
        "t": a.abgefragt.isoformat(timespec="minutes"),
        "v": a.verfuegbar, "vt": a.geprueft_um.isoformat(timespec="minutes") if a.geprueft_um else None,
        "s": b.stufe, "pl": b.plattform, "preis": round(b.preis, 2),
        "fair": round(b.fair.wert, 2) if b.fair else None,
        "basis": round(b.fair.basis, 2) if b.fair else None,
        "markt": round(b.marktabschlag, 4) if b.marktabschlag is not None else None,
        "eigen": round(b.eigenabschlag, 4) if b.eigenabschlag is not None else None,
        "normal": round(b.normalpreis, 2) if b.normalpreis else None,
        "vg": vergleiche,
        "korr": [[text, round(w, 4)] for text, w in (b.fair.korrekturen if b.fair else [])],
        "billiger": b.fair.billiger(b.preis) if b.fair else None,
        "hinweis": b.hinweis,
        "aus": [a.ausreisser[0], round(a.ausreisser[1], 2)] if a.ausreisser else None,
    }


def modell_konstanten() -> dict:
    """The constants of modell.py for bewertung.js."""
    return {
        "SCHWELLEN": {s: {"marktabschlag": w.marktabschlag, "euro_pro_nacht": w.euro_pro_nacht,
                          "bewertung": w.bewertung} for s, w in SCHWELLEN.items()},
        "MIN_VERGLEICHE": MIN_VERGLEICHE, "MAX_VERGLEICHE": MAX_VERGLEICHE, "MIN_BEWERTUNGEN": MIN_BEWERTUNGEN,
        "MIN_HISTORIE": MIN_HISTORIE, "ZU_GUT": ZU_GUT, "BESTAETIGT": BESTAETIGT, "BESTAETIGT_BAND": BESTAETIGT_BAND,
        "MAX_BILLIGER": MAX_BILLIGER, "AUSREISSER": AUSREISSER, "KORREKTUR_GRENZE": KORREKTUR_GRENZE,
        "FAIR_BAND": FAIR_BAND, "EIGENABSCHLAG_TOP": EIGENABSCHLAG_TOP,
        "NACHBARN": {g: sorted(n) for g, n in NACHBARN.items()}, "STUFEN": STUFEN, "SEGMENTE": SEGMENT_NAMEN,
        "STEUER": STEUER,
    }


AIRLINES = {
    "TK": "Turkish Airlines", "QR": "Qatar Airways", "EK": "Emirates", "SQ": "Singapore Airlines",
    "EY": "Etihad", "CX": "Cathay Pacific", "KL": "KLM", "LH": "Lufthansa", "LX": "Swiss", "OS": "Austrian",
    "AF": "Air France", "BA": "British Airways", "MH": "Malaysia Airlines", "GA": "Garuda Indonesia",
    "TG": "Thai Airways", "VN": "Vietnam Airlines", "CI": "China Airlines", "BR": "EVA Air", "JL": "Japan Airlines",
    "NH": "ANA", "KE": "Korean Air", "OZ": "Asiana", "CA": "Air China", "MU": "China Eastern",
    "CZ": "China Southern", "SV": "Saudia", "WY": "Oman Air", "GF": "Gulf Air", "UL": "SriLankan",
    "AI": "Air India", "6E": "IndiGo", "TR": "Scoot", "AK": "AirAsia", "D7": "AirAsia X", "QZ": "AirAsia Indonesia",
    "ID": "Batik Air", "OD": "Batik Air Malaysia", "JT": "Lion Air", "QF": "Qantas", "JQ": "Jetstar",
    "FZ": "flydubai", "PC": "Pegasus", "DE": "Condor", "EW": "Eurowings", "MS": "Egyptair", "ET": "Ethiopian",
    "PR": "Philippine Airlines", "HU": "Hainan Airlines", "3U": "Sichuan Airlines", "MF": "Xiamen Air",
}
QUELLEN = {"aviasales": "Aviasales", "google": "Google Flights", "demo": "Beispiel"}


def _pb(feld: int, wert) -> bytes:
    """One protobuf field: a number as varint, text or bytes length-delimited."""
    def varint(n: int) -> bytes:
        aus = bytearray()
        while True:
            teil, n = n & 0x7F, n >> 7
            aus.append(teil | (0x80 if n else 0))
            if not n:
                return bytes(aus)
    if isinstance(wert, int):
        return varint(feld << 3) + varint(wert)
    roh = wert.encode() if isinstance(wert, str) else wert
    return varint(feld << 3 | 2) + varint(len(roh)) + roh


def google_flights(f: "fl.Flug", mit_daten: bool = True) -> str:
    """Google Flights with the trip filled in; the price there is live.

    The parameter tfs is a protobuf. Without dates it is, byte for byte, the address SerpApi gives for the price
    calendar FRA-DPS (google_flights_calendar_url, 20.12.2026): two legs (field 3) with airports (13, 14), one adult
    (8), economy (9), round trip (19). The date of a leg is field 2, as in the library fast-flights."""
    def strecke(tag, von, nach):
        return ((_pb(2, tag.isoformat()) if mit_daten and tag else b"")
                + _pb(13, _pb(1, 1) + _pb(2, von)) + _pb(14, _pb(1, 1) + _pb(2, nach)))
    tfs = _pb(1, 28) + _pb(2, 1) + _pb(3, strecke(f.hin, f.von, f.nach))
    if f.zurueck:
        tfs += _pb(3, strecke(f.zurueck, f.nach, f.von))
    tfs += _pb(8, 1) + _pb(9, 1) + _pb(14, 1) + _pb(16, _pb(1, 2**64 - 1)) + _pb(19, 1 if f.zurueck else 2)
    kodiert = base64.urlsafe_b64encode(tfs).decode().rstrip("=")
    return "https://www.google.com/travel/flights?" + urlencode(
        {"tfs": kodiert, "tfu": "KgIIAw", "hl": "de", "gl": "de", "curr": "EUR"})


def mit_marker(link: str, marker: str | None) -> str:
    """Travelpayouts partner id on a link of the source, replacing one that may be there."""
    link = sicherer_link(link)
    if not link or not marker:
        return link
    teile = urlsplit(link)
    werte = [(k, v) for k, v in parse_qsl(teile.query, keep_blank_values=True) if k != "marker"]
    return urlunsplit(teile._replace(query=urlencode(werte + [("marker", marker)])))


def _flugkarte(e: "fl.FlugErgebnis", marker: str | None) -> dict:
    """A rated fare; texts and links with the visitor's party are made in the browser."""
    f, b = e.flug, e.bewertung
    vergleiche = []
    if b.fair:
        # the cheapest ten are enough for the scale and the table (the page holds thousands of fares)
        for g in sorted(b.fair.vergleiche, key=lambda g: g.preis)[:10]:
            vergleiche.append([g.hin.isoformat(), g.naechte, AIRLINES.get(g.airline, g.airline), round(g.preis)])
    return {
        "von": f.von, "nach": f.nach,
        "hin": f.hin.isoformat(), "zurueck": f.zurueck.isoformat() if f.zurueck else "", "naechte": f.naechte,
        "airline": AIRLINES.get(f.airline, f.airline), "umstiege": f.umstiege, "dauer": f.dauer,
        "stufe": b.stufe, "preis": round(b.preis),
        "fair": round(b.fair.wert) if b.fair else None, "basis": round(b.fair.basis) if b.fair else None,
        "markt": round(b.marktabschlag, 4) if b.marktabschlag is not None else None,
        "eigen": round(b.eigenabschlag, 4) if b.eigenabschlag is not None else None,
        "normal": round(b.normalpreis) if b.normalpreis else None,
        "vg": vergleiche,
        "korr": [[text, round(w, 4)] for text, w in (b.fair.korrekturen if b.fair else [])],
        "hinweis": b.hinweis,
        "t": (f.gefunden or f.abgefragt).isoformat(timespec="minutes"),
        "quelle": QUELLEN.get(f.quelle, f.quelle.title()),
        "link": mit_marker(f.link, marker if f.quelle == "aviasales" else None),
    }


def flugkarten(ergebnisse: list["fl.FlugErgebnis"], marker: str | None = None) -> list[dict]:
    """One entry per trip (departure airport and dates): its cheapest fare; dearer airlines are comparables."""
    beste: dict[tuple, "fl.FlugErgebnis"] = {}
    for e in ergebnisse:
        reise = e.flug.reise
        if reise not in beste or e.flug.preis < beste[reise].flug.preis:
            beste[reise] = e
    karten = [_flugkarte(e, marker) for e in beste.values()]
    karten.sort(key=lambda k: (k["hin"], k["von"], k["preis"]))
    return karten


def einzelfluege(ergebnisse: list["fl.FlugErgebnis"], marker: str | None = None) -> list[list]:
    """Single flights there (airport -> Bali) and back (Bali -> airport), the cheapest per way and day, short:
    [from, to, day, price, level, share below similar flights, seen, source, link, airline, stops]. The page
    adds one there and one back up to any trip, from one night on."""
    beste: dict[tuple, "fl.FlugErgebnis"] = {}
    for e in ergebnisse:
        f = e.flug
        if f.zurueck is not None:
            continue
        schluessel = (f.von, f.nach, f.hin)
        if schluessel not in beste or f.preis < beste[schluessel].flug.preis:
            beste[schluessel] = e
    aus = []
    for e in sorted(beste.values(), key=lambda e: (e.flug.hin, e.flug.von, e.flug.nach)):
        f, b = e.flug, e.bewertung
        aus.append([f.von, f.nach, f.hin.isoformat(), round(b.preis), b.stufe,
                    round(b.marktabschlag, 3) if b.marktabschlag is not None else None,
                    (f.gefunden or f.abgefragt).isoformat(timespec="minutes"), QUELLEN.get(f.quelle, f.quelle.title()),
                    mit_marker(f.link, marker if f.quelle == "aviasales" else None),
                    AIRLINES.get(f.airline, f.airline), f.umstiege])
    return aus


def adresse_pruefen(adresse: str) -> str:
    """The page's public address with a closing slash, only https and without query or fragment; else ""."""
    teile = urlsplit((adresse or "").strip())
    if teile.scheme != "https" or not teile.netloc or teile.query or teile.fragment:
        return ""
    return urlunsplit(("https", teile.netloc.lower(), teile.path.rstrip("/") + "/", "", ""))


def _js(name: str) -> str:
    text = (Path(__file__).with_name(name)).read_text(encoding="utf-8")
    if "</" in text:
        raise ValueError(f"{name} must not contain '</' (it is inlined into a script element)")
    return text


def bauen(ergebnisse: list[Ergebnis], stand: datetime, demo: bool, booking_aid: str | None = None,
          flug_ergebnisse: list | None = None, flug_marker: str | None = None, flug_stand: datetime | None = None,
          strand_quelle: str = "", kueste: list | None = None, unterkuenfte: dict[str, Unterkunft] | None = None,
          paare: dict[str, str] | None = None, live_url: str = "", impressum: str = "",
          adresse: str = "", saison: list | None = None, sterne_quelle: str = "",
          sehenswert: tuple[list, str] | None = None, kurs: dict | None = None,
          bilder: dict[str, dict] | None = None) -> str:
    """The page. `unterkuenfte` (all known properties, after the corrections of the run) widens the catalog
    for the live search; without it the catalog holds the properties of `ergebnisse`."""
    if unterkuenfte is None:
        unterkuenfte = {e.unterkunft.id: e.unterkunft for e in ergebnisse}
    else:  # the rated version of a property wins (stars from Google, hand-made facts, beach)
        unterkuenfte = dict(unterkuenfte) | {e.unterkunft.id: e.unterkunft for e in ergebnisse}
    k = katalog(unterkuenfte, ergebnisse, paare or {})
    angebote, hinweise = angebote_daten(ergebnisse, k)
    # every area of Bali for the filter, also before its first prices; others only with properties
    gegenden = sorted({o["gegend"] for o in k.orte} | {g for g in GEGEND_REIHE if g in GEGEND_TEIL},
                      key=lambda g: GEGEND_REIHE.index(g) if g in GEGEND_REIHE else len(GEGEND_REIHE))
    # round trips to Bali as cards; single flights (both ways) short, the page combines them
    fluege = flugkarten([e for e in flug_ergebnisse or [] if e.flug.zurueck and e.flug.nach == fl.ZIEL], flug_marker)
    einzel = einzelfluege([e for e in flug_ergebnisse or [] if e.flug.zurueck is None], flug_marker)
    live = live_url.strip().rstrip("/")
    if live and urlsplit(live).scheme != "https":
        live = ""
    # the page's public address: the price alarm feeds lie next to it (feed.schreiben), their links are absolute
    adresse = adresse_pruefen(adresse)
    daten = {
        "demo": demo,
        "stand": stand.isoformat(timespec="minutes") if stand else "",
        "live": live,
        "partner": {"booking": booking_aid or "", "tp": flug_marker or ""},
        # the operator's details (repository variable FAIRSTAY_IMPRESSUM, one line each), shown as text only
        "impressum": [z.strip()[:200] for z in impressum.splitlines() if z.strip()][:15],
        # id, name, text, island part, centre (for the transfer guide of the trip planner)
        "gegenden": [[g, GEGEND_NAMEN.get(g, g.title()), GEGEND_TEXT.get(g, ""), GEGEND_TEIL.get(g, ""),
                      [round(x, 3) for x in NACH_ID[g].mitte] if g in NACH_ID else None]
                     for g in gegenden],
        # the guide per area (gegenden.RATGEBER): interests, best months, when to go, what to know
        "interessen": list(INTERESSEN),
        "ratgeber": {g: [list(RATGEBER[g].passt), list(RATGEBER[g].monate), RATGEBER[g].wann, RATGEBER[g].text]
                     for g in gegenden if g in RATGEBER},
        "orte": k.orte,
        "angebote": angebote,
        "hinweise": hinweise,
        # [[day, factor], ...]: guide values for other days; from the stored offers of the last two weeks
        # (__main__), else from the offers of the page
        "saison": saison if saison is not None else saison_index([e.angebot for e in ergebnisse]),
        "modell": modell_konstanten(),
        "fluege": fluege,
        "einzel": einzel,
        # [code, name, country]; and the countries with their airports, for a search from a whole country
        "flughaefen": [[c, n, fl.LAND.get(c, "")] for c, n in fl.FLUGHAEFEN.items() if c != fl.ZIEL],
        "laender": [[l, name, [c for c in fl.FLUGHAEFEN if fl.LAND.get(c) == l]]
                    for l, name in fl.LAENDER.items() if any(fl.LAND.get(c) == l for c in fl.FLUGHAEFEN)],
        "airlines": AIRLINES,
        "flug_stand": flug_stand.isoformat(timespec="minutes") if flug_stand and (fluege or einzel) else "",
        "flug_regeln": {"MARKTABSCHLAG": fl.MARKTABSCHLAG, "EURO_ABSCHLAG": fl.EURO_ABSCHLAG,
                        "EIGENABSCHLAG_TOP": fl.EIGENABSCHLAG_TOP, "ZU_GUT": fl.ZU_GUT,
                        "TAGE_FENSTER": fl.TAGE_FENSTER, "MARKT_TAGE": fl.MARKT_TAGE},
        "strand_quelle": strand_quelle,
        "sterne_quelle": sterne_quelle,
        # things to see (sehenswert.laden): [name, kind, lat, lon, points, wikipedia], and their credit line
        "sehenswert": (sehenswert or ([], ""))[0],
        "sehenswert_quelle": (sehenswert or ([], ""))[1],
        # rupiah per euro (kurs.laden), for the costs of the trip plan; None: euros only
        "kurs": kurs,
        # free photos of the areas in the folder bilder/ next to the page, with their credit (bilder.laden)
        "bilder": {g: b for g, b in (bilder or {}).items() if g in gegenden},
        "kueste": kueste or [],  # land rings [[lat, lon], ...] for the map
        "rahmen": list(KARTE),
        "alarm": adresse,  # base of alarm.xml and alarm/<area>.xml; empty: no feeds
    }
    # no "<" at all inside the script element: names from the data source cannot end it or open a comment
    json_text = json.dumps(daten, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    ersetzen = {
        "{{REL}}": "sponsored noopener" if booking_aid or flug_marker else "nofollow noopener",
        "{{ALARM}}": (f'<link rel="alternate" type="application/atom+xml" title="FairStay Bali · Preis-Alarm" '
                      f'href="{html.escape(adresse)}alarm.xml">') if adresse else "",
        "{{BEWERTUNG_JS}}": _js("bewertung.js"),
        "{{LINKS_JS}}": _js("links.js"),
        "{{DATEN}}": json_text,  # last: the data may contain any of the markers above
    }
    seite = SEITE
    for marke, wert in ersetzen.items():
        seite = seite.replace(marke, wert)
    return seite


DATEN_ANFANG = '<script id="daten" type="application/json">'


def aufteilen(seite: str) -> tuple[str, str]:
    """The page without its data and the data as JSON, for the published page: the browser shows the head and the
    search at once and loads the data alongside (preloaded). The name carries a hash of the data, so a cache never
    mixes a new page with old data."""
    anfang = seite.index(DATEN_ANFANG) + len(DATEN_ANFANG)
    ende = seite.index("</script>", anfang)
    daten = seite[anfang:ende]
    name = f"daten.json?v={hashlib.sha1(daten.encode()).hexdigest()[:12]}"
    seite = (seite[:anfang - len(DATEN_ANFANG)] + f'<script id="daten" type="application/json" data-src="{name}">'
             + seite[ende:])
    vorladen = f'<link rel="preload" href="{name}" as="fetch" crossorigin="anonymous">\n'
    return seite.replace("</head>", vorladen + "</head>", 1), daten


# the page itself (HTML, CSS and the script that renders it) lives next to this file
SEITE = (Path(__file__).with_name("seite.html")).read_text(encoding="utf-8")
