"""Build the website: one static HTML file with the rated offers, the method and a FAQ.

The file carries its data as JSON and renders it in the browser, so it can be served from any static host
(GitHub Pages). All text from the data source goes in through textContent, never as HTML.
"""

from __future__ import annotations

import base64
import html
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

from . import fluege as fl
from .strand import KARTE
from .modell import (BESTAETIGT, EIGENABSCHLAG_TOP, FAIR_BAND, GEGEND_NAMEN, KORREKTUR_GRENZE, MAX_BILLIGER,
                     MAX_VERGLEICHE, MIN_BEWERTUNGEN, MIN_HISTORIE, MIN_VERGLEICHE, SCHWELLEN, SEGMENT_NAMEN, STUFEN,
                     ZU_GUT, Ergebnis, gruende)

STEUER = 0.21  # Bali's hotel tax and service, often missing in TripAdvisor's rates
RANG = {"top": 0, "sehr_gut": 1, "gut": 2, "fair": 3, "teuer": 4, "keine": 5}
WOCHENTAGE = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
SEGMENT_TEXT = {
    "einfach": "Homestay, Gästehaus, Hotel bis 3 Sterne",
    "komfort": "Hotel ab 4 Sterne, Villa ohne eigenen Pool",
    "villa": "ganze Villa mit eigenem Pool",
    "luxus": "5-Sterne-Hotel, geprüfte Luxusvilla",
}
SEGMENT_PLURAL = {"einfach": "ähnlichen Unterkünften", "komfort": "ähnlichen Unterkünften",
                  "villa": "ähnlichen Villen", "luxus": "ähnlichen Luxus-Unterkünften"}


def _euro(wert: float) -> str:
    return f"{wert:,.0f} €".replace(",", ".")


def _prozent(wert: float) -> str:
    return f"{wert * 100:.0f} %"


def _tag(d: date) -> str:
    return f"{WOCHENTAGE[d.weekday()]}, {d.day}.{d.month}."


def _abstand(abschlag: float | None, wovon: str) -> str:
    """'31 % unter dem fairen Preis' or '8 % über ...'; empty without a value."""
    if abschlag is None:
        return ""
    richtung = "unter" if abschlag >= 0 else "über"
    return f"{abs(abschlag) * 100:.0f} % {richtung} {wovon}"


def bali(zeit: datetime) -> datetime:
    """Stored times are UTC (the collector runs on GitHub's machines); Bali is UTC+8."""
    return zeit + timedelta(hours=8)


def _uhrzeit(zeit: datetime) -> str:
    b = bali(zeit)
    return f"{b.day}.{b.month}., {b:%H:%M} Uhr"


def unterkunftslink(link: str | None) -> str:
    """A link from Google's list only if it looks like the property's page; search pages lead elsewhere."""
    link = sicherer_link(link)
    return "" if "search" in urlsplit(link).path.lower() else link


def sicherer_link(link: str | None) -> str:
    """Only web links; anything else from a data source becomes empty."""
    if not link:
        return ""
    return link if urlsplit(link).scheme in ("http", "https") else ""


def booking_suche(name: str, anreise: date, naechte: int, aid: str | None = None) -> str:
    """Booking.com search for the property with the dates; with a partner id it is a partner link."""
    haus = name.rsplit(" - ", 1)[0]  # Google writes rentals as "Property - Unit"
    werte = {"ss": f"{haus}, Bali", "checkin": anreise.isoformat(),
             "checkout": (anreise + timedelta(days=naechte)).isoformat(),
             "group_adults": 2, "group_children": 0, "no_rooms": 1}
    if aid:
        werte["aid"] = aid
    return "https://www.booking.com/searchresults.html?" + urlencode(werte)


def airbnb_vergleich(u, a) -> str:
    """Airbnb's own search for whole homes around a villa, for the same nights and at least its bedrooms.

    It compares, it does not find the same villa: Airbnb has no open interface (its affiliate programme ended
    in 2021), does not list at Google Hotels (none of 1,430 prices of 20.12.2026 came from Airbnb), and its terms
    forbid reading its pages by program. A link to its search is what is allowed."""
    if u.art != "villa":
        return ""
    p = {"checkin": a.anreise.isoformat(), "checkout": (a.anreise + timedelta(days=a.naechte)).isoformat(),
         "adults": 2, "room_types[]": "Entire home/apt"}
    if u.schlafzimmer:
        p["min_bedrooms"] = u.schlafzimmer
    if u.lat is not None and u.lon is not None:
        d = 0.012  # about 1.3 km to each side
        p.update(ne_lat=round(u.lat + d, 4), ne_lng=round(u.lon + d, 4), sw_lat=round(u.lat - d, 4),
                 sw_lng=round(u.lon - d, 4), search_by_map="true")
    ort = quote(GEGEND_NAMEN.get(u.gegend, u.gegend.title()).replace(" ", "-"))
    return f"https://www.airbnb.de/s/{ort}--Bali--Indonesia/homes?" + urlencode(p)


def _auf_der_karte(u) -> bool:
    return u.lat is not None and u.lon is not None and KARTE[0] <= u.lat <= KARTE[2] and KARTE[1] <= u.lon <= KARTE[3]


def osm_lage(u) -> str:
    """The property on OpenStreetMap, with a marker."""
    if u.lat is None or u.lon is None:
        return ""
    lat, lon = round(u.lat, 5), round(u.lon, 5)
    return f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=17/{lat}/{lon}"


def _gesamt_text(preis: float, a) -> str:
    """What the stay costs as a whole, with Bali's 21 % where the source shows prices without them."""
    nacht = "Nacht" if a.naechte == 1 else "Nächte"
    if a.quelle == "xotelo":
        return f"{a.naechte} {nacht} zusammen ca. {_euro(preis * a.naechte * (1 + STEUER))} mit Steuern"
    return f"{a.naechte} {nacht} zusammen {_euro(preis * a.naechte)} mit Steuern"


def google_suche(name: str) -> str:
    return "https://www.google.com/search?" + urlencode({"q": f"{name.rsplit(' - ', 1)[0]} Bali"})


def google_hotels(token: str) -> str:
    """The property's page at Google Hotels. Checked 20.12.2026: the page id in Google's own address for a
    property is exactly the property_token of the search results. The dates are chosen on that page."""
    return f"https://www.google.com/travel/hotels/entity/{quote(token, safe='')}?hl=de&gl=de"


def _links(e: Ergebnis, aid: str | None) -> list[dict]:
    """Prices with a link where it leads to the property (otherwise plain text), then the property's page at
    Google Hotels.

    A checked offer has Google's links to the property on each platform. From the list only links that look
    like the property's page are kept; a search by name led elsewhere too often and stays only for Booking.com
    with a partner id.
    """
    u, a = e.unterkunft, e.angebot
    if a.quelle == "xotelo":
        # TripAdvisor's comparison names the sites but gives no links: the prices as text, then the property's
        # page at TripAdvisor (all prices there) and a search at Google
        links = [{"text": f"{p} {_euro(v)}", "link": "", "preis": True}
                 for p, v in sorted(a.preise.items(), key=lambda kv: kv[1])[:4]]
        ta = sicherer_link(a.links.get("Tripadvisor"))
        if ta:
            links.append({"text": "Alle Preise bei Tripadvisor", "link": ta, "preis": False})
        if aid:
            links.append({"text": "Bei Booking.com suchen", "link": booking_suche(u.name, a.anreise, a.naechte, aid),
                          "preis": False})
        links.append({"text": "Bei Google Hotels suchen", "link": google_suche(u.name), "preis": False})
        return links
    seite_google = google_hotels(u.quelle) if u.quelle and not u.quelle.startswith("ta:") else ""
    links = []
    for plattform, preis in sorted(a.preise.items(), key=lambda kv: kv[1]):
        if a.verfuegbar:
            link = sicherer_link(a.links.get(plattform))
        elif plattform == "Google":
            # Google's lowest price over its partners: its property page shows them
            links.append({"text": f"Google Hotels {_euro(preis)}", "link": seite_google or google_suche(u.name),
                          "preis": True})
            eigene = unterkunftslink(a.links.get("Google"))
            if eigene:
                links.append({"text": "Website der Unterkunft", "link": eigene, "preis": False})
            continue
        else:
            link = unterkunftslink(a.links.get(plattform))
            if not link and plattform == "Booking.com" and aid:
                link = booking_suche(u.name, a.anreise, a.naechte, aid)
        links.append({"text": f"{plattform} {_euro(preis)}", "link": link, "preis": True})
    if aid and not a.verfuegbar and "Booking.com" not in a.preise:
        links.append({"text": "Bei Booking.com suchen", "link": booking_suche(u.name, a.anreise, a.naechte, aid),
                      "preis": False})
    if "Google" not in a.preise or a.verfuegbar:
        links.append({"text": "Bei Google Hotels ansehen", "link": seite_google or google_suche(u.name),
                      "preis": False})
    return links


def _billiger_text(b) -> str:
    """How the price stands among the comparables, after the corrections."""
    if not b.fair or not b.fair.preise:
        return ""
    n, alle = b.fair.billiger(b.preis), len(b.fair.preise)
    if n == 0:
        return f"Günstiger als alle {alle} Vergleiche (nach den Unterschieden)."
    return f"{n} von {alle} Vergleichen sind noch günstiger (nach den Unterschieden)."


def _karte(e: Ergebnis, verlauf: list[tuple[str, float]], nummer: dict, preise: dict, aid: str | None) -> dict:
    u, a, b = e.unterkunft, e.angebot, e.bewertung
    vergleiche = []  # [number in the name table, price]: names are stored once for the whole page
    if b.fair:
        for vid in b.fair.vergleiche:
            preis = preise.get((vid, a.anreise, a.naechte))
            if preis is not None and vid in nummer:
                vergleiche.append([nummer[vid], round(preis)])
        vergleiche.sort(key=lambda v: v[1])
    note = ""
    if u.bewertung is not None and u.anzahl_bewertungen:
        note = f"{u.bewertung:.1f}".replace(".", ",") + f" ({u.anzahl_bewertungen} Bewertungen)"
    return {
        "id": u.id,
        "name": u.name,
        "segment": u.segment,
        "segment_name": SEGMENT_NAMEN[u.segment],
        "gegend": u.gegend,
        "gegend_name": GEGEND_NAMEN.get(u.gegend, u.gegend.title()),
        "schlafzimmer": u.schlafzimmer,
        "villa": u.art == "villa",
        "note": note,
        "stufe": b.stufe,
        "stufe_name": b.stufe_name,
        "rang": RANG[b.stufe],
        "preis": round(b.preis),
        "preis_text": _euro(b.preis),
        "fair": round(b.fair.wert) if b.fair else None,
        "fair_text": _euro(b.fair.wert) if b.fair else "",
        "basis_text": _euro(b.fair.basis) if b.fair else "",
        "markt": round(b.marktabschlag, 3) if b.marktabschlag is not None else None,
        "markt_text": _abstand(b.marktabschlag, "dem fairen Preis"),
        "ersparnis_text": (f"{_euro(b.fair.wert - b.preis)} pro Nacht günstiger"
                           if b.fair and b.fair.wert - b.preis >= 1 else ""),
        "eigen_text": (_abstand(b.eigenabschlag, f"dem üblichen Preis ({_euro(b.normalpreis)})")
                       if b.normalpreis else ""),
        "vergleich": f"{len(b.fair.vergleiche)} {SEGMENT_PLURAL[u.segment]}" if b.fair else "",
        "vergleiche": vergleiche,
        "korrekturen": [f"{text}: {'+' if w > 0 else '−'}{abs(w) * 100:.0f} %" for text, w in
                        (b.fair.korrekturen if b.fair else [])],
        "billiger_text": _billiger_text(b),
        "ausreisser_text": (f"{a.ausreisser[0]} zeigt {_euro(a.ausreisser[1])}, weit unter allen anderen Seiten: "
                            "oft ein Tarif für Mitglieder, ein anderes Zimmer oder schon vergeben. Bewertet ist "
                            "der nächste Preis." if a.ausreisser else ""),
        "steuer_text": _euro(b.preis * (1 + STEUER)) if a.quelle == "xotelo" else "",
        "hinweis": b.hinweis,
        "gruende": gruende(u),
        "geprueft": u.geprueft,
        "verfuegbar": a.verfuegbar,
        "quelle": a.quelle,
        "plattformen": len(a.preise),
        "preis_zeit": _uhrzeit(a.abgefragt),
        "geprueft_zeit": _uhrzeit(a.geprueft_um) if a.geprueft_um else "",
        "anreise": a.anreise.isoformat(),
        "anreise_text": _tag(a.anreise),
        "abreise_text": _tag(a.anreise + timedelta(days=a.naechte)),
        "naechte": a.naechte,
        "links": _links(e, aid) + [l for l in (
            {"text": "Ähnliche Villen bei Airbnb", "link": airbnb_vergleich(u, a), "preis": False},
            {"text": "Lage (OpenStreetMap)", "link": osm_lage(u), "preis": False}) if l["link"]],
        "gesamt_text": _gesamt_text(b.preis, a),
        "lat": round(u.lat, 4) if _auf_der_karte(u) else None,
        "lon": round(u.lon, 4) if _auf_der_karte(u) else None,
        "strand": u.strand_minuten,
        "pool": u.pool,
        "verlauf": [round(v) for _, v in verlauf][-28:],
        "normal": round(b.normalpreis) if b.normalpreis else None,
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


def _umstiege(n: int | None) -> str:
    return "" if n is None else "Direktflug" if n == 0 else "1 Umstieg" if n == 1 else f"{n} Umstiege"


def _dauer(minuten: int | None) -> str:
    return f"{minuten // 60} Std. {minuten % 60:02d} Min." if minuten else ""


def _flugkarte(e: "fl.FlugErgebnis", marker: str | None) -> dict:
    f, b = e.flug, e.bewertung
    vergleiche = []
    if b.fair:
        for g in sorted(b.fair.vergleiche, key=lambda g: g.preis):
            vergleiche.append([_tag(g.hin) + (f" · {g.naechte} N." if g.naechte is not None else ""),
                               AIRLINES.get(g.airline, g.airline), round(g.preis)])
    quelle = QUELLEN.get(f.quelle, f.quelle.title())
    links = []
    eigener = mit_marker(f.link, marker if f.quelle == "aviasales" else None)
    if eigener:
        links.append({"text": f"Bei {quelle} {_euro(f.preis)}", "link": eigener, "preis": True})
    if f.quelle == "google":  # the price calendar has no link of its own: the same trip at Google Flights
        links.append({"text": "Bei Google Flights ansehen", "link": google_flights(f), "preis": True})
    else:
        links.append({"text": "Bei Google Flights vergleichen", "link": google_flights(f), "preis": not eigener})
    return {
        "id": "|".join(str(x) for x in (f.von, f.hin, f.zurueck or "")),
        "von": f.von,
        "von_name": fl.FLUGHAEFEN.get(f.von, f.von),
        "nach_name": fl.FLUGHAEFEN.get(f.nach, f.nach),
        "hin": f.hin.isoformat(),
        "monat": f.hin.isoformat()[:7],
        "hin_text": _tag(f.hin),
        "zurueck_text": _tag(f.zurueck) if f.zurueck else "",
        "naechte": f.naechte,
        "airline": AIRLINES.get(f.airline, f.airline),
        "umstiege": _umstiege(f.umstiege),
        "dauer": _dauer(f.dauer),
        "stufe": b.stufe,
        "stufe_name": b.stufe_name,
        "rang": RANG[b.stufe],
        "preis": round(b.preis),
        "preis_text": _euro(b.preis),
        "fair": round(b.fair.wert) if b.fair else None,
        "fair_text": _euro(b.fair.wert) if b.fair else "",
        "basis_text": _euro(b.fair.basis) if b.fair else "",
        "markt": round(b.marktabschlag, 3) if b.marktabschlag is not None else None,
        "markt_text": _abstand(b.marktabschlag, "dem fairen Preis"),
        "ersparnis_text": (f"{_euro(b.fair.wert - b.preis)} günstiger" if b.fair and b.fair.wert - b.preis >= 1 else ""),
        "eigen_text": (_abstand(b.eigenabschlag, f"dem üblichen Preis dieser Reise ({_euro(b.normalpreis)})")
                       if b.normalpreis else ""),
        "normal": round(b.normalpreis) if b.normalpreis else None,
        "verlauf": [round(v) for v in e.historie][-28:],
        "vergleich": f"{len(b.fair.vergleiche)} ähnlichen Flügen" if b.fair else "",
        "vergleiche": vergleiche,
        "korrekturen": [f"{text}: {'+' if w > 0 else '−'}{abs(w) * 100:.0f} %" for text, w in
                        (b.fair.korrekturen if b.fair else [])],
        "hinweis": b.hinweis,
        "gesehen": _uhrzeit(f.gefunden or f.abgefragt),
        "quelle": quelle,
        "links": links,
    }


def flugkarten(ergebnisse: list["fl.FlugErgebnis"], marker: str | None = None) -> list[dict]:
    """One card per trip (departure airport and dates): its cheapest fare; dearer airlines are comparables."""
    beste: dict[tuple, "fl.FlugErgebnis"] = {}
    for e in ergebnisse:
        reise = e.flug.reise
        if reise not in beste or e.flug.preis < beste[reise].flug.preis:
            beste[reise] = e
    karten = [_flugkarte(e, marker) for e in beste.values()]
    karten.sort(key=lambda k: (k["rang"], -(k["markt"] if k["markt"] is not None else -9), k["hin"]))
    return karten


def _methode() -> str:
    zeilen = "".join(
        f"<tr><th>{html.escape(SEGMENT_NAMEN[s])}</th><td>{html.escape(SEGMENT_TEXT[s])}</td>"
        f"<td>ab {_prozent(w.marktabschlag)} und {_euro(w.euro_pro_nacht)} pro Nacht</td></tr>"
        for s, w in SCHWELLEN.items())
    return f"""
<section id="methode" class="abschnitt">
  <h2>So bewerten wir einen Preis</h2>
  <ol class="schritte">
    <li><b>Ähnliche Unterkünfte finden.</b> Für dieselben Nächte suchen wir {MIN_VERGLEICHE} bis {MAX_VERGLEICHE}
      Unterkünfte derselben Klasse in derselben oder einer benachbarten Gegend: gleiche Art von Pool, höchstens ein
      Schlafzimmer und bei Hotels höchstens ein Stern Unterschied.</li>
    <li><b>Nur Gleiches vergleichen.</b> Die Preise kommen aus Google Hotels (mit Steuern) und aus dem
      Preisvergleich von Tripadvisor (oft ohne Steuern). Ein Preis wird nur mit Preisen derselben Quelle verglichen.
      Hotels, deren Sterne wir noch nicht kennen, bewerten wir nicht: Ein Surfcamp und ein Luxushotel wären sonst
      Vergleiche füreinander.</li>
    <li><b>Fairen Preis rechnen.</b> Der mittlere ihrer Preise (Median) ist der Ausgangspunkt. Unterschiede rechnen
      wir heraus: mehr Schlafzimmer, näher am Strand, Frühstück, Personal, Blick, bessere Bewertung. Zusammen
      ändern diese Korrekturen den Preis um höchstens {_prozent(KORREKTUR_GRENZE)}.</li>
    <li><b>Mit dem eigenen Preis vergleichen.</b> Wir merken uns jeden Tag den Preis jeder Unterkunft. Aus
      mindestens {MIN_HISTORIE} Beobachtungen der letzten 8 Wochen entsteht ihr üblicher Preis.</li>
  </ol>
  <h3>Die Stufen</h3>
  <dl class="stufen">
    <div><dt><span class="stufe top">{STUFEN['top']}</span></dt><dd>deutlich unter dem fairen Preis (Schwelle der
      Klasse) <b>und</b> mindestens {_prozent(EIGENABSCHLAG_TOP)} unter dem eigenen üblichen Preis, dazu eine gute
      Bewertung aus mindestens {MIN_BEWERTUNGEN} Bewertungen</dd></div>
    <div><dt><span class="stufe sehr_gut">{STUFEN['sehr_gut']}</span></dt><dd>deutlich unter dem fairen Preis
      (Schwelle der Klasse) und günstiger als {10 - round(MAX_BILLIGER * 10)} von 10 ähnlichen Unterkünften</dd></div>
    <div><dt><span class="stufe gut">{STUFEN['gut']}</span></dt><dd>{_prozent(FAIR_BAND)} oder mehr unter dem
      fairen Preis</dd></div>
    <div><dt><span class="stufe fair">{STUFEN['fair']}</span></dt><dd>bis {_prozent(FAIR_BAND)} darunter oder
      darüber</dd></div>
    <div><dt><span class="stufe teuer">{STUFEN['teuer']}</span></dt><dd>mehr als {_prozent(FAIR_BAND)} über dem
      fairen Preis</dd></div>
    <div><dt><span class="stufe keine">{STUFEN['keine']}</span></dt><dd>weniger als {MIN_VERGLEICHE} ähnliche
      Unterkünfte, oder mehr als {_prozent(ZU_GUT)} unter dem fairen Preis: Das war in unseren Daten fast immer ein
      einzelnes Zimmer, das als ganze Villa angeboten wurde, ein Schlafsaal oder ein alter Preis. Nennen
      mindestens {BESTAETIGT} Buchungsseiten den Preis und ist die Unterkunft gut bewertet, zeigen wir ihn als
      „{STUFEN['gut']}“ mit einem Hinweis, nie als Deal</dd></div>
  </dl>
  <h3>Die Klassen und ihre Schwellen</h3>
  <div class="tabelle"><table>
    <thead><tr><th>Klasse</th><th>Was dazu gehört</th><th>„Sehr guter Preis“</th></tr></thead>
    <tbody>{zeilen}</tbody>
  </table></div>
  <p class="klein">Die Klasse richtet sich nach der Ausstattung, nie nach dem Preis: Eine günstige Luxusvilla bleibt
    eine Luxusvilla und wird mit Luxusvillen verglichen.</p>
  <h3>Flüge</h3>
  <p>Ein Flug wird genauso bewertet. Die Vergleiche sind Flüge vom selben Flughafen, die höchstens
    {fl.TAGE_FENSTER} Tage früher oder später starten, ähnlich lange bleiben und höchstens einen Umstieg mehr oder
    weniger haben, gesehen in den letzten {fl.MARKT_TAGE} Tagen. Der Median ihrer Preise, korrigiert um die
    Reisezeit, ist der faire Preis. <b>Sehr guter Preis</b>: mindestens {_prozent(fl.MARKTABSCHLAG)} und
    {_euro(fl.EURO_ABSCHLAG)} pro Person darunter. <b>Top-Deal</b>: dazu mindestens {_prozent(fl.EIGENABSCHLAG_TOP)}
    unter dem üblichen Preis derselben Reise aus unserer Preisgeschichte. Mehr als {_prozent(fl.ZU_GUT)} unter
    ähnlichen Flügen bewerten wir nicht: Dann ist der Preis meist veraltet oder unvollständig.</p>
</section>"""


FRAGEN = [
    ("Woher kommen die Preise?",
     "Aus Google Hotels (mit Steuern und Gebühren) und aus dem Preisvergleich von Tripadvisor, den der freie "
     "Dienst Xotelo ausliest (Agoda, Booking.com, Expedia, Trip.com und andere, oft ohne Steuern). Jeden Morgen "
     "(Bali-Zeit), für 3 Nächte und 2 Personen. Preise ändern sich schnell: Maßgeblich ist der Preis auf der "
     "Buchungsseite."),
    ("Kann ich hier buchen?",
     "Nein. FairStay zeigt, ob ein Preis gut ist, und verlinkt zur Buchungsseite. Gebucht wird dort."),
    ("Warum steht bei manchen Angeboten „Keine Bewertung“?",
     "Weil wir lieber nichts sagen als etwas Falsches: Es gab zu wenige ähnliche Unterkünfte, oder der Preis war "
     "so niedrig, dass vermutlich nur ein Zimmer statt der ganzen Unterkunft angeboten wird."),
    ("Was heißt „Geprüft“?",
     "Jemand von uns hat die Unterkunft besucht und die Angaben bestätigt. Das gibt es im Prototyp noch nicht."),
    ("Warum gibt es noch kaum Top-Deals?",
     "Ein Top-Deal muss auch unter dem üblichen Preis der Unterkunft liegen. Dafür brauchen wir mindestens "
     f"{MIN_HISTORIE} Tage Preisgeschichte je Unterkunft; die Seite sammelt erst seit Dezember 2026."),
]


FLUG_FRAGEN = [
    ("Woher kommen die Flugpreise?",
     "Aus dem Preis-Speicher von Aviasales (über Travelpayouts): die günstigsten Preise, die Reisende dort in den "
     "letzten Tagen gefunden haben, pro Person für Hin- und Rückflug. Ein solcher Preis kann inzwischen weg sein. "
     "Jede Karte nennt, wann er gesehen wurde, und verlinkt Google Flights zum Vergleich mit dem aktuellen Preis."),
]


def _fragen(partner: bool, mit_fluegen: bool = False) -> str:
    geld = ("Ja: Links zu Buchungsseiten sind Partnerlinks. Bucht jemand darüber, bekommt FairStay eine Provision; "
            "der Preis bleibt gleich, und an der Bewertung ändert das nichts."
            if partner else
            "Im Prototyp nicht: Die Links sind normale Links ohne Provision. Später werden Partnerlinks "
            "gekennzeichnet, an der Bewertung ändern sie nichts.")
    eintraege = FRAGEN[:2] + [("Verdient FairStay an den Links?", geld)] + FRAGEN[2:]
    if mit_fluegen:
        eintraege[1:1] = FLUG_FRAGEN
    teile = "".join(f"<details><summary>{html.escape(f)}</summary><p>{html.escape(a)}</p></details>"
                    for f, a in eintraege)
    return f'<section id="fragen" class="abschnitt"><h2>Fragen</h2>{teile}</section>'


def bauen(ergebnisse: list[Ergebnis], tagesverlauf: dict, stand: datetime, demo: bool,
          booking_aid: str | None = None, flug_ergebnisse: list | None = None, flug_marker: str | None = None,
          flug_stand: datetime | None = None, strand_quelle: str = "", kueste: list | None = None) -> str:
    nummer: dict[str, int] = {}
    namen: list[list] = []
    for e in ergebnisse:
        if e.unterkunft.id not in nummer:
            nummer[e.unterkunft.id] = len(namen)
            namen.append([e.unterkunft.name, e.unterkunft.schlafzimmer])
    preise = {(e.unterkunft.id, e.angebot.anreise, e.angebot.naechte): e.angebot.bester[1] for e in ergebnisse}
    # sold-out offers stay comparables (their price was the market), but are not shown
    ausgebucht = len({e.unterkunft.id for e in ergebnisse if e.angebot.verfuegbar is False})
    karten = [_karte(e, tagesverlauf.get((e.unterkunft.id, e.angebot.naechte), []), nummer, preise, booking_aid)
              for e in ergebnisse if e.angebot.verfuegbar is not False]
    # checked and bookable first within a level
    karten.sort(key=lambda k: (k["rang"], not k["verfuegbar"], -(k["markt"] if k["markt"] is not None else -9),
                               k["anreise"]))
    anreisen = sorted({(k["anreise"], k["anreise_text"]) for k in karten})
    daten = {
        "karten": karten,
        "namen": namen,
        "segmente": SEGMENT_NAMEN,
        "gegenden": sorted({(k["gegend"], k["gegend_name"]) for k in karten}),
        "anreisen": anreisen,
        "ausgebucht": ausgebucht,
        "kueste": kueste or [],  # land rings [[lat, lon], ...] for the map
        "rahmen": list(KARTE),
    }
    fluege = flugkarten(flug_ergebnisse or [], flug_marker)
    daten["fluege"] = fluege
    daten["flughaefen"] = sorted({(k["von"], k["von_name"]) for k in fluege}, key=lambda v: v[1])
    daten["flugmonate"] = sorted({k["monat"] for k in fluege})
    daten["flug_stand"] = f"Flugpreise von {_uhrzeit(flug_stand)} (Bali-Zeit)" if flug_stand and fluege else ""
    # no "<" at all inside the script element: names from the data source cannot end it or open a comment
    json_text = json.dumps(daten, ensure_ascii=False).replace("<", "\\u003c")
    unterkuenfte = len({k["id"] for k in karten})
    deals = len({k["id"] for k in karten if k["stufe"] in ("top", "sehr_gut")})
    if demo:
        hinweis = "Prototyp mit erfundenen Beispieldaten: keine echte Unterkunft, keine echten Preise."
        stand_text = "Beispieldaten"
    else:
        hinweis = ("Prototyp: Die Bewertung lernt noch. Preise ändern sich schnell, maßgeblich ist die "
                   "Buchungsseite.")
        stand_text = f"Preise von {_uhrzeit(stand)} (Bali-Zeit)"
    # the day's numbers in one line; a zero says nothing to a visitor and is left out
    zahlen = f'<div><b>{unterkuenfte}</b><span>Unterkünfte geprüft</span></div>'
    if deals:
        zahlen += f'<div><b>{deals}</b><span>{"sehr guter Preis" if deals == 1 else "sehr gute Preise"}</span></div>'
    zahlen += f'<div><b>{len(anreisen)}</b><span>{"Anreisetag" if len(anreisen) == 1 else "Anreisetage"}</span></div>'
    if fluege:
        flugdeals = sum(k["stufe"] in ("top", "sehr_gut") for k in fluege)
        zahlen += f'<div><b>{len(fluege)}</b><span>Flugreisen bewertet</span></div>'
        if flugdeals:
            zahlen += f'<div><b>{flugdeals}</b><span>sehr gute Flugpreise</span></div>'
    fuss = ("Links zu Buchungsseiten sind Partnerlinks: FairStay erhält eine Provision, der Preis bleibt gleich."
            if booking_aid or flug_marker else "Prototyp ohne Partnerlinks: FairStay verdient an keinem Link.")
    quellen = sorted({k["quelle"] for k in fluege})
    flugquellen = (f" Flugpreise pro Person, Hin- und Rückflug, Quelle: {' und '.join(quellen)}." if fluege else "")
    ersetzen = {
        "{{HINWEIS}}": html.escape(hinweis),
        "{{STAND}}": html.escape(stand_text),
        "{{ZAHLEN}}": zahlen,
        "{{METHODE}}": _methode(),
        "{{FRAGEN}}": _fragen(bool(booking_aid or flug_marker), bool(fluege)),
        "{{FUSS}}": html.escape(fuss + flugquellen + (f" Lage der Strände: {strand_quelle}." if strand_quelle else "")),
        "{{REL}}": "sponsored noopener" if booking_aid or flug_marker else "nofollow noopener",
        "{{DATEN}}": json_text,  # last: the data may contain any of the markers above
    }
    seite = SEITE
    for marke, wert in ersetzen.items():
        seite = seite.replace(marke, wert)
    return seite


# the page itself (HTML, CSS and the script that renders the cards) lives next to this file
SEITE = (Path(__file__).with_name("seite.html")).read_text(encoding="utf-8")
