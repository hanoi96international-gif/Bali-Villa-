"""Build the website: one static HTML file with the rated offers, the method and a FAQ.

The file carries its data as JSON and renders it in the browser, so it can be served from any static host
(GitHub Pages). All text from the data source goes in through textContent, never as HTML.
"""

from __future__ import annotations

import base64
import html
import json
from datetime import date, datetime, timedelta
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

from . import fluege as fl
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
        "links": _links(e, aid),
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
          flug_stand: datetime | None = None, strand_quelle: str = "") -> str:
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
    zahlen = (f'<div><b>{unterkuenfte}</b><span>Unterkünfte geprüft</span></div>'
              f'<div><b>{deals}</b><span>sehr gute Preise</span></div>'
              f'<div><b>{len(anreisen)}</b><span>{"Anreisetag" if len(anreisen) == 1 else "Anreisetage"}</span></div>')
    if fluege:
        flugdeals = sum(k["stufe"] in ("top", "sehr_gut") for k in fluege)
        zahlen += (f'<div><b>{len(fluege)}</b><span>Flugreisen bewertet</span></div>'
                   f'<div><b>{flugdeals}</b><span>sehr gute Flugpreise</span></div>')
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


SEITE = """<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<meta name="description" content="FairStay Bali zeigt, ob der Preis einer Unterkunft auf Bali gut ist: verglichen mit ähnlichen Unterkünften und mit dem üblichen Preis.">
<title>FairStay Bali · Ist der Preis gut?</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%230e6e5c'/%3E%3Cpath d='M9 17l5 5 9-11' stroke='white' stroke-width='3.5' fill='none' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E">
<style>
:root { --bg: #f7f5f0; --card: #fff; --ink: #1b2428; --quiet: #5e6a70; --line: #e4dfd4; --accent: #0e6e5c;
  --accent-soft: #e2f1ec; --top: #0b6b3a; --sehr: #2f8f57; --gut: #d9efe1; --fair: #edebe5; --teuer: #fbe3d3;
  --teuer-ink: #9a3b07; --warn: #fff4d1; --warn-ink: #6b5200; --radius: 16px; }
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body { margin: 0; font: 16px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; background: var(--bg);
  color: var(--ink); -webkit-text-size-adjust: 100%; }
a { color: var(--accent); }
.innen { max-width: 1040px; margin: 0 auto; padding: 0 16px; }
.leiste { position: sticky; top: 0; z-index: 5; background: rgba(247, 245, 240, 0.92); backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--line); }
.leiste .innen { display: flex; align-items: center; justify-content: space-between; height: 52px; gap: 12px; }
.marke { font-weight: 750; font-size: 18px; color: var(--ink); text-decoration: none; letter-spacing: -0.01em; }
.marke span { color: var(--accent); }
.leiste nav { display: flex; gap: 14px; font-size: 14px; }
.leiste nav a { color: var(--quiet); text-decoration: none; }
.held { background: linear-gradient(160deg, #0e6e5c 0%, #12806b 55%, #3aa184 100%); color: #fff; }
.held .innen { padding-top: 28px; padding-bottom: 28px; }
.held h1 { margin: 0; font-size: clamp(26px, 6vw, 40px); line-height: 1.15; letter-spacing: -0.02em; max-width: 720px; }
.held p { margin: 10px 0 0; max-width: 640px; opacity: 0.93; }
.zahlen { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 18px; }
.zahlen div { background: rgba(255, 255, 255, 0.14); border-radius: 12px; padding: 8px 12px; flex: 1 1 0; min-width: 96px; max-width: 180px; }
.zahlen b { display: block; font-size: 22px; line-height: 1.2; }
.zahlen span { font-size: 13px; opacity: 0.9; }
.stand { font-size: 13px; opacity: 0.85; margin-top: 12px; }
.banner { margin: 16px 0 0; padding: 10px 14px; border-radius: 12px; background: var(--warn); color: var(--warn-ink);
  font-size: 14px; }
.abschnitt { padding: 28px 0 8px; scroll-margin-top: 56px; }
h2 { font-size: 22px; margin: 0 0 12px; letter-spacing: -0.01em; }
h3 { font-size: 16px; margin: 22px 0 8px; }
.beste { display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); }
.tabs { display: flex; gap: 6px; overflow-x: auto; padding: 2px 0 8px; scrollbar-width: none; }
.tabs::-webkit-scrollbar { display: none; }
.tab { flex: 0 0 auto; border: 1px solid var(--line); background: var(--card); color: var(--ink); border-radius: 999px;
  padding: 7px 14px; font: inherit; font-size: 14px; cursor: pointer; }
.tab[aria-pressed="true"] { background: var(--ink); color: #fff; border-color: var(--ink); }
.tab small { opacity: 0.7; margin-left: 4px; }
.filter { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 4px 0 12px; font-size: 14px; }
.filter select { font: inherit; border: 1px solid var(--line); border-radius: 10px; padding: 7px 9px;
  background: var(--card); color: var(--ink); max-width: 100%; }
.filter label { display: flex; gap: 6px; align-items: center; color: var(--quiet); }
.zusammenfassung { margin: 0 0 12px; font-size: 14px; color: var(--quiet); }
.liste { display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); }
.karte { background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); padding: 14px;
  display: flex; flex-direction: column; gap: 9px; min-width: 0; }
.karte.deal { border-color: #a9d8bd; box-shadow: 0 1px 0 #a9d8bd; }
.kopf { display: flex; justify-content: space-between; gap: 10px; align-items: start; }
.name { font-weight: 650; line-height: 1.3; overflow-wrap: anywhere; }
.meta { color: var(--quiet); font-size: 13px; margin-top: 2px; }
.stufe { flex: 0 0 auto; font-size: 12px; font-weight: 650; border-radius: 999px; padding: 3px 9px; white-space: nowrap; }
.stufe.top { background: var(--top); color: #fff; } .stufe.sehr_gut { background: var(--sehr); color: #fff; }
.stufe.gut { background: var(--gut); color: #134e2c; } .stufe.fair, .stufe.keine { background: var(--fair); color: var(--quiet); }
.stufe.teuer { background: var(--teuer); color: var(--teuer-ink); }
.preise { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }
.preis { font-size: 26px; font-weight: 750; letter-spacing: -0.01em; }
.preis small { font-size: 13px; font-weight: 400; color: var(--quiet); }
.fair { color: var(--quiet); font-size: 13px; }
.abschlag { font-size: 14px; }
.abschlag b { color: var(--top); } .abschlag b.neutral { color: var(--quiet); } .abschlag b.mehr { color: var(--teuer-ink); }
.hinweis { font-size: 13px; color: var(--warn-ink); background: var(--warn); border-radius: 8px; padding: 6px 9px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chip { font-size: 12px; background: var(--fair); border-radius: 6px; padding: 2px 7px; }
.chip.geprueft { background: #dcefff; color: #0b4a7a; }
.status { font-size: 13px; display: flex; flex-wrap: wrap; gap: 4px 10px; color: var(--quiet); }
.status .frei { color: var(--top); font-weight: 600; }
.links { display: flex; flex-wrap: wrap; gap: 6px; font-size: 13px; }
.links a { color: var(--ink); text-decoration: none; border: 1px solid var(--line); border-radius: 9px; padding: 6px 9px; }
.links a.preis-link:first-child { background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 600; }
.links .ohne-link { border: 1px dashed var(--line); border-radius: 9px; padding: 6px 9px; color: var(--quiet); }
details { font-size: 14px; }
summary { cursor: pointer; color: var(--accent); }
.rechnung { margin: 8px 0 0; padding: 10px 12px; background: var(--bg); border-radius: 10px; font-size: 13px; }
.rechnung p { margin: 0 0 6px; }
.rechnung ul { margin: 0 0 6px; padding-left: 18px; }
.rechnung table { width: 100%; border-collapse: collapse; margin-top: 4px; }
.rechnung td { padding: 2px 0; vertical-align: top; } .rechnung td:last-child { text-align: right; white-space: nowrap; padding-left: 8px; }
svg.verlauf { width: 100%; height: 44px; display: block; }
.legende { font-size: 11px; color: var(--quiet); margin-top: 2px; }
.mehr-knopf { display: block; margin: 16px auto 0; font: inherit; border: 1px solid var(--line); background: var(--card);
  border-radius: 999px; padding: 9px 18px; cursor: pointer; }
.leer { color: var(--quiet); padding: 18px 0; }
.schritte { padding-left: 20px; margin: 0; } .schritte li { margin-bottom: 10px; }
.stufen { margin: 0; display: grid; gap: 10px; } .stufen div { display: grid; grid-template-columns: 150px 1fr; gap: 10px; align-items: start; }
.stufen dt { margin: 0; } .stufen dd { margin: 0; font-size: 14px; }
.tabelle { overflow-x: auto; }
table.klassen, .tabelle table { border-collapse: collapse; width: 100%; font-size: 14px; background: var(--card);
  border-radius: 12px; overflow: hidden; }
.tabelle th, .tabelle td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }
.tabelle thead th { background: var(--accent-soft); font-size: 13px; }
.klein { font-size: 13px; color: var(--quiet); }
#fragen details { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 10px 14px; margin-bottom: 8px; }
#fragen summary { color: var(--ink); font-weight: 600; }
#fragen p { margin: 8px 0 0; color: var(--quiet); }
footer { border-top: 1px solid var(--line); margin-top: 28px; padding: 18px 0 32px; color: var(--quiet); font-size: 13px; }
footer p { margin: 0 0 6px; }
@media (max-width: 520px) {
  .leiste nav { gap: 10px; font-size: 13px; }
  .stufen div { grid-template-columns: 1fr; gap: 4px; }
}
</style>
</head>
<body>
<div class="leiste"><div class="innen">
  <a class="marke" href="#">Fair<span>Stay</span> Bali</a>
  <nav aria-label="Abschnitte"><a href="#angebote">Unterkünfte</a><a href="#fluege" id="nav-fluege" hidden>Flüge</a><a href="#methode">Methode</a><a href="#fragen">Fragen</a></nav>
</div></div>
<header class="held"><div class="innen">
  <h1>Ist der Preis für deine Unterkunft auf Bali gut?</h1>
  <p>Wir vergleichen jeden Preis mit ähnlichen Unterkünften für dieselben Nächte und mit dem üblichen Preis derselben
    Unterkunft. Von der Pension bis zur Luxusvilla, jeden Morgen neu. Für Flüge nach Bali genauso.</p>
  <div class="zahlen">{{ZAHLEN}}</div>
  <div class="stand">{{STAND}}</div>
</div></header>
<main class="innen">
  <p class="banner">{{HINWEIS}}</p>
  <section class="abschnitt" id="beste-abschnitt" hidden>
    <h2>Die besten Preise gerade</h2>
    <div class="beste"></div>
  </section>
  <section class="abschnitt" id="angebote">
    <h2>Alle Angebote</h2>
    <div class="tabs" role="group" aria-label="Klasse"></div>
    <div class="filter">
      <select id="gegend" aria-label="Gegend"><option value="">Alle Gegenden</option></select>
      <select id="anreise" aria-label="Anreise"><option value="">Jede Anreise</option></select>
      <select id="sortierung" aria-label="Sortierung">
        <option value="bewertung">Beste Bewertung zuerst</option>
        <option value="ersparnis">Größte Ersparnis zuerst</option>
        <option value="preis">Niedrigster Preis zuerst</option>
      </select>
      <label><input type="checkbox" id="nurdeals"> nur sehr gute Preise</label>
    </div>
    <p class="zusammenfassung" aria-live="polite"></p>
    <div class="liste"></div>
    <button class="mehr-knopf" type="button" hidden>Mehr anzeigen</button>
  </section>
  <section class="abschnitt" id="fluege" hidden>
    <h2>Flüge nach Bali</h2>
    <p class="klein flug-stand"></p>
    <div class="tabs" role="group" aria-label="Abflughafen"></div>
    <div class="filter">
      <select id="flugmonat" aria-label="Monat"><option value="">Jeder Monat</option></select>
      <select id="flugsortierung" aria-label="Sortierung der Flüge">
        <option value="bewertung">Beste Bewertung zuerst</option>
        <option value="ersparnis">Größte Ersparnis zuerst</option>
        <option value="preis">Niedrigster Preis zuerst</option>
        <option value="datum">Frühester Abflug zuerst</option>
      </select>
      <label><input type="checkbox" id="flugdeals"> nur sehr gute Preise</label>
    </div>
    <p class="zusammenfassung" aria-live="polite"></p>
    <div class="liste"></div>
    <button class="mehr-knopf" type="button" hidden>Mehr anzeigen</button>
  </section>
  {{METHODE}}
  {{FRAGEN}}
</main>
<footer><div class="innen">
  <p>Unterkünfte: Preise pro Nacht für 2 Personen, aus Google Hotels (mit Steuern und Gebühren) und aus dem
    Preisvergleich von Tripadvisor über Xotelo (oft ohne Steuern); verglichen wird nur innerhalb einer Quelle. {{FUSS}}</p>
  <p>FairStay Bali ist ein Prototyp. {{STAND}}</p>
</div></footer>
<script id="daten" type="application/json">{{DATEN}}</script>
<script>
const daten = JSON.parse(document.getElementById('daten').textContent);
const REL = '{{REL}}';
const SEITE = 24;
const zustand = { segment: '', gegend: '', anreise: '', sortierung: 'bewertung', nurDeals: false, zeigen: SEITE };
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const istDeal = k => k.stufe === 'top' || k.stufe === 'sehr_gut';
// today on Bali (UTC+8): arrivals before it are over and are not shown
const heute = new Date(Date.now() + 8 * 3600e3).toISOString().slice(0, 10);
daten.karten = daten.karten.filter(k => k.anreise >= heute);
daten.anreisen = daten.anreisen.filter(([iso]) => iso >= heute);
const ersparnis = k => k.markt == null ? -9 : k.markt;

// With "every arrival" each accommodation appears once, with its best offer.
function auswahl(ohneSegment) {
  let karten = daten.karten;
  if (zustand.gegend) karten = karten.filter(k => k.gegend === zustand.gegend);
  if (zustand.anreise) karten = karten.filter(k => k.anreise === zustand.anreise);
  else {
    const gesehen = new Set();
    karten = karten.filter(k => !gesehen.has(k.id) && gesehen.add(k.id));
  }
  if (!ohneSegment && zustand.segment) karten = karten.filter(k => k.segment === zustand.segment);
  return karten;
}

function tabs() {
  const box = document.querySelector('#angebote .tabs');
  const basis = auswahl(true);
  box.replaceChildren();
  for (const [id, name] of [['', 'Alle']].concat(Object.entries(daten.segmente))) {
    const anzahl = id ? basis.filter(k => k.segment === id).length : basis.length;
    const b = el('button', 'tab', name);
    b.type = 'button';
    b.append(el('small', null, String(anzahl)));
    b.setAttribute('aria-pressed', String(zustand.segment === id));
    b.addEventListener('click', () => { zustand.segment = id; zustand.zeigen = SEITE; neu(); });
    box.append(b);
  }
}

const SVG = 'http://www.w3.org/2000/svg';
function linie(svg, attrs) {
  const l = document.createElementNS(SVG, attrs.points ? 'polyline' : 'line');
  for (const [k, v] of Object.entries(attrs)) l.setAttribute(k, v);
  l.setAttribute('vector-effect', 'non-scaling-stroke');
  svg.append(l);
}

// Daily prices of the last weeks, the usual price dashed, today's price as the last point.
function verlauf(werte, normal, heute, deal, text) {
  if (werte.length < 2) return null;
  const box = el('div');
  const svg = document.createElementNS(SVG, 'svg');
  svg.setAttribute('class', 'verlauf'); svg.setAttribute('viewBox', '0 0 280 44'); svg.setAttribute('preserveAspectRatio', 'none');
  svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', `Preisverlauf, heute ${heute} Euro`);
  box.append(svg);
  const reihe = werte.concat([heute]);
  const alle = normal ? reihe.concat([normal]) : reihe;
  const lo = Math.min(...alle) * 0.95, hi = Math.max(...alle) * 1.05;
  const x = i => 4 + i / (reihe.length - 1) * 268, y = v => 37 - (v - lo) / (hi - lo) * 30;
  if (normal) linie(svg, { x1: 0, x2: 280, y1: y(normal), y2: y(normal), stroke: '#c9c3b6', 'stroke-dasharray': '4 4' });
  linie(svg, { points: werte.map((v, i) => `${x(i)},${y(v)}`).join(' '), fill: 'none', stroke: '#9aa5ab', 'stroke-width': 1.5 });
  const farbe = deal ? '#0b6b3a' : '#1b2428', n = reihe.length - 1;
  linie(svg, { x1: x(n - 1), y1: y(werte[n - 1]), x2: x(n), y2: y(heute), stroke: farbe, 'stroke-width': 1.5 });
  linie(svg, { x1: x(n), y1: y(heute), x2: x(n), y2: y(heute), stroke: farbe, 'stroke-width': 7, 'stroke-linecap': 'round' });
  box.append(el('div', 'legende', `${text || `Preis der letzten ${werte.length} Tage`} · gestrichelt: üblicher Preis · Punkt: heute`));
  return box;
}

function rechnung(k) {
  const d = el('details');
  d.append(el('summary', null, `So kommt der faire Preis zustande`));
  const r = el('div', 'rechnung');
  r.append(el('p', null, `Mittlerer Preis (Median) von ${k.vergleich} für dieselben Nächte: ${k.basis_text}.`));
  if (k.korrekturen.length) {
    r.append(el('p', null, 'Unterschiede zu ihnen:'));
    const ul = el('ul');
    for (const t of k.korrekturen) ul.append(el('li', null, t));
    r.append(ul);
  } else r.append(el('p', null, 'Keine Unterschiede, die den Preis ändern.'));
  r.append(el('p', null, `Fairer Preis: ${k.fair_text} pro Nacht.`));
  if (k.billiger_text) r.append(el('p', null, k.billiger_text));
  r.append(el('p', null, k.normal ? `Üblicher Preis dieser Unterkunft: ${k.normal} €.`
    : 'Für einen üblichen Preis dieser Unterkunft fehlen noch Beobachtungen.'));
  if (k.vergleiche.length) {
    r.append(el('p', null, 'Die Vergleiche:'));
    const t = el('table');
    for (const [nr, preis] of k.vergleiche) {
      const [name, zimmer] = daten.namen[nr], z = el('tr');
      z.append(el('td', null, k.villa ? `${name} (${zimmer} SZ)` : name), el('td', null, `${preis} €`));
      t.append(z);
    }
    r.append(t);
  }
  d.append(r);
  return d;
}

function karte(k) {
  const c = el('article', istDeal(k) ? 'karte deal' : 'karte');
  const kopf = el('div', 'kopf');
  const titel = el('div');
  titel.append(el('div', 'name', k.name));
  const zimmer = k.villa ? ` · ${k.schlafzimmer} Schlafzimmer` : '';
  titel.append(el('div', 'meta', `${k.gegend_name} · ${k.segment_name}${zimmer}`));
  titel.append(el('div', 'meta', `${k.anreise_text} bis ${k.abreise_text} · ${k.naechte} Nächte`));
  kopf.append(titel, el('span', `stufe ${k.stufe}`, k.stufe_name));
  c.append(kopf);

  const preise = el('div', 'preise');
  const preis = el('span', 'preis', k.preis_text); preis.append(el('small', null, ' / Nacht'));
  preise.append(preis);
  if (k.fair_text) preise.append(el('span', 'fair', `fairer Preis ${k.fair_text}`));
  c.append(preise);

  abschlag(c, k);

  const status = el('div', 'status');
  if (k.verfuegbar) status.append(el('span', 'frei', `✓ Noch frei, geprüft ${k.geprueft_zeit}`));
  else if (k.quelle === 'xotelo') status.append(el('span', null,
    `Preise von ${k.plattformen} Buchungsseiten laut Tripadvisor, ${k.preis_zeit}; oft ohne Steuern (auf Bali 21 %, `
    + `dann ca. ${k.steuer_text})`));
  else status.append(el('span', null, `Preis von ${k.preis_zeit}, Verfügbarkeit nicht geprüft`));
  c.append(status);
  if (k.ausreisser_text) c.append(el('div', 'hinweis', k.ausreisser_text));

  const chips = el('div', 'chips');
  if (k.geprueft) chips.append(el('span', 'chip geprueft', 'Geprüft'));
  for (const g of k.gruende) chips.append(el('span', 'chip', g));
  if (k.note && !k.gruende.some(g => g.startsWith('Bewertung'))) chips.append(el('span', 'chip', `Bewertung ${k.note}`));
  if (chips.childElementCount) c.append(chips);

  const v = verlauf(k.verlauf, k.normal, k.preis, istDeal(k));
  if (v) c.append(v);

  c.append(linkleiste(k));
  if (k.fair_text) c.append(rechnung(k));
  return c;
}

function abschlag(c, k) {
  if (k.markt_text) {
    const a = el('div', 'abschlag');
    a.append(el('b', k.markt < -0.05 ? 'mehr' : k.markt < 0.05 ? 'neutral' : null, k.markt_text));
    if (k.ersparnis_text && k.markt >= 0.05) a.append(document.createTextNode(` · ${k.ersparnis_text}`));
    if (k.eigen_text) a.append(document.createTextNode(` · ${k.eigen_text}`));
    c.append(a);
  }
  if (k.hinweis) c.append(el('div', 'hinweis', k.stufe === 'keine' ? `Keine Bewertung: ${k.hinweis}` : k.hinweis));
}

function linkleiste(k) {
  const links = el('div', 'links');
  for (const l of k.links) {
    if (!l.link) { links.append(el('span', 'ohne-link', l.text)); continue; }
    const a = el('a', l.preis ? 'preis-link' : null, l.text);
    a.href = l.link; a.rel = REL; a.target = '_blank';
    links.append(a);
  }
  return links;
}

function sortiert(karten) {
  if (zustand.sortierung === 'preis') return karten.slice().sort((a, b) => a.preis - b.preis);
  if (zustand.sortierung === 'ersparnis') return karten.slice().sort((a, b) => ersparnis(b) - ersparnis(a));
  return karten;
}

function beste() {
  const box = document.querySelector('.beste');
  const gesehen = new Set();
  const karten = daten.karten.filter(k => istDeal(k) && !gesehen.has(k.id) && gesehen.add(k.id)).slice(0, 3);
  document.getElementById('beste-abschnitt').hidden = !karten.length;
  box.replaceChildren(...karten.map(karte));
}

function liste() {
  let karten = auswahl(false);
  if (zustand.nurDeals) karten = karten.filter(istDeal);
  karten = sortiert(karten);
  const deals = karten.filter(istDeal).length;
  document.querySelector('#angebote .zusammenfassung').textContent =
    `${karten.length} ${karten.length === 1 ? 'Angebot' : 'Angebote'} · davon ${deals} mit sehr gutem Preis` +
    (daten.ausgebucht ? ` · ${daten.ausgebucht} bei der Prüfung ausgebucht und ausgeblendet` : '');
  const box = document.querySelector('#angebote .liste');
  box.replaceChildren(...karten.slice(0, zustand.zeigen).map(karte));
  if (!karten.length) box.append(el('p', 'leer', daten.karten.length ? 'Gerade nichts in dieser Auswahl.' : 'Noch keine Preise gesammelt.'));
  const mehr = document.querySelector('#angebote .mehr-knopf');
  mehr.hidden = karten.length <= zustand.zeigen;
  mehr.textContent = `Mehr anzeigen (${karten.length - zustand.zeigen})`;
}

function neu() { tabs(); liste(); }

function fuellen(id, eintraege) {
  const s = document.getElementById(id);
  for (const [wert, name] of eintraege) { const o = el('option', null, name); o.value = wert; s.append(o); }
  return s;
}
fuellen('gegend', daten.gegenden).addEventListener('change', e => { zustand.gegend = e.target.value; zustand.zeigen = SEITE; neu(); });
fuellen('anreise', daten.anreisen.map(([iso, text]) => [iso, `Anreise ${text}`]))
  .addEventListener('change', e => { zustand.anreise = e.target.value; zustand.zeigen = SEITE; neu(); });
document.getElementById('sortierung').addEventListener('change', e => { zustand.sortierung = e.target.value; liste(); });
document.getElementById('nurdeals').addEventListener('change', e => { zustand.nurDeals = e.target.checked; zustand.zeigen = SEITE; liste(); });
document.querySelector('#angebote .mehr-knopf').addEventListener('click', () => { zustand.zeigen += SEITE; liste(); });
beste();
neu();
// ---- flights ----
const fz = { von: '', monat: '', sortierung: 'bewertung', nurDeals: false, zeigen: SEITE };
daten.fluege = daten.fluege.filter(k => k.hin >= heute);
const MONATE = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'];
const monatName = m => `${MONATE[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}`;

function flugrechnung(k) {
  const d = el('details');
  d.append(el('summary', null, 'So kommt der faire Preis zustande'));
  const r = el('div', 'rechnung');
  r.append(el('p', null, `Mittlerer Preis (Median) von ${k.vergleich}: ${k.basis_text}.`));
  if (k.korrekturen.length) {
    r.append(el('p', null, 'Unterschiede zu ihnen:'));
    const ul = el('ul');
    for (const t of k.korrekturen) ul.append(el('li', null, t));
    r.append(ul);
  }
  r.append(el('p', null, `Fairer Preis: ${k.fair_text} pro Person.`));
  r.append(el('p', null, k.normal ? `Üblicher Preis dieser Reise: ${k.normal} €.`
    : 'Für einen üblichen Preis dieser Reise fehlen noch Beobachtungen.'));
  if (k.vergleiche.length) {
    r.append(el('p', null, 'Die Vergleiche (Abflug, Airline):'));
    const t = el('table');
    for (const [wann, airline, preis] of k.vergleiche) {
      const z = el('tr');
      z.append(el('td', null, airline ? `${wann}, ${airline}` : wann), el('td', null, `${preis} €`));
      t.append(z);
    }
    r.append(t);
  }
  d.append(r);
  return d;
}

function flugkarte(k) {
  const c = el('article', istDeal(k) ? 'karte deal' : 'karte');
  const kopf = el('div', 'kopf');
  const titel = el('div');
  titel.append(el('div', 'name', `${k.von_name} → ${k.nach_name}`));
  titel.append(el('div', 'meta', k.zurueck_text ? `${k.hin_text} bis ${k.zurueck_text} · ${k.naechte} Nächte`
    : `${k.hin_text} · nur Hinflug`));
  const wie = [k.airline, k.umstiege, k.dauer && `Hinflug ${k.dauer}`].filter(Boolean).join(' · ');
  if (wie) titel.append(el('div', 'meta', wie));
  kopf.append(titel, el('span', `stufe ${k.stufe}`, k.stufe_name));
  c.append(kopf);
  const preise = el('div', 'preise');
  const preis = el('span', 'preis', k.preis_text); preis.append(el('small', null, ' pro Person'));
  preise.append(preis);
  if (k.fair_text) preise.append(el('span', 'fair', `fairer Preis ${k.fair_text}`));
  c.append(preise);
  abschlag(c, k);
  c.append(el('div', 'status', `Preis gesehen ${k.gesehen} bei ${k.quelle}; er kann inzwischen weg sein`));
  const v = verlauf(k.verlauf, k.normal, k.preis, istDeal(k), `Preis dieser Reise, ${k.verlauf.length}× gesehen`);
  if (v) c.append(v);
  c.append(linkleiste(k));
  if (k.fair_text) c.append(flugrechnung(k));
  return c;
}

function flugauswahl(ohneVon) {
  let karten = daten.fluege;
  if (fz.monat) karten = karten.filter(k => k.monat === fz.monat);
  if (!ohneVon && fz.von) karten = karten.filter(k => k.von === fz.von);
  return karten;
}

function flugtabs() {
  const box = document.querySelector('#fluege .tabs');
  const basis = flugauswahl(true);
  box.replaceChildren();
  for (const [id, name] of [['', 'Alle']].concat(daten.flughaefen)) {
    const b = el('button', 'tab', name);
    b.type = 'button';
    b.append(el('small', null, String(id ? basis.filter(k => k.von === id).length : basis.length)));
    b.setAttribute('aria-pressed', String(fz.von === id));
    b.addEventListener('click', () => { fz.von = id; fz.zeigen = SEITE; flugneu(); });
    box.append(b);
  }
}

function flugliste() {
  let karten = flugauswahl(false);
  if (fz.nurDeals) karten = karten.filter(istDeal);
  if (fz.sortierung === 'preis') karten = karten.slice().sort((a, b) => a.preis - b.preis);
  else if (fz.sortierung === 'ersparnis') karten = karten.slice().sort((a, b) => ersparnis(b) - ersparnis(a));
  else if (fz.sortierung === 'datum') karten = karten.slice().sort((a, b) => a.hin < b.hin ? -1 : a.hin > b.hin ? 1 : a.preis - b.preis);
  const deals = karten.filter(istDeal).length;
  document.querySelector('#fluege .zusammenfassung').textContent =
    `${karten.length} ${karten.length === 1 ? 'Reise' : 'Reisen'} · davon ${deals} mit sehr gutem Preis`;
  const box = document.querySelector('#fluege .liste');
  box.replaceChildren(...karten.slice(0, fz.zeigen).map(flugkarte));
  if (!karten.length) box.append(el('p', 'leer', 'Gerade nichts in dieser Auswahl.'));
  const mehr = document.querySelector('#fluege .mehr-knopf');
  mehr.hidden = karten.length <= fz.zeigen;
  mehr.textContent = `Mehr anzeigen (${karten.length - fz.zeigen})`;
}

function flugneu() { flugtabs(); flugliste(); }

if (daten.fluege.length) {
  document.getElementById('fluege').hidden = false;
  document.getElementById('nav-fluege').hidden = false;
  document.querySelector('#fluege .flug-stand').textContent =
    `Hin und zurück, Preis pro Person mit Steuern und Gebühren. Je Reise die günstigste Verbindung. ${daten.flug_stand}`;
  fuellen('flugmonat', daten.flugmonate.map(m => [m, monatName(m)]))
    .addEventListener('change', e => { fz.monat = e.target.value; fz.zeigen = SEITE; flugneu(); });
  document.getElementById('flugsortierung').addEventListener('change', e => { fz.sortierung = e.target.value; flugliste(); });
  document.getElementById('flugdeals').addEventListener('change', e => { fz.nurDeals = e.target.checked; fz.zeigen = SEITE; flugliste(); });
  document.querySelector('#fluege .mehr-knopf').addEventListener('click', () => { fz.zeigen += SEITE; flugliste(); });
  flugneu();
}
</script>
</body>
</html>
"""
