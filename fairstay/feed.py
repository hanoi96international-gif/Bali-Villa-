"""The price alarm: an Atom feed of the top deals and very good prices of the last run.

Anyone can follow it in a feed reader, without an account anywhere: the file lies next to the page on GitHub
Pages (alarm.xml for all of Bali, alarm/<area>.xml for each area). An entry's id is the stay (or route) with its
dates, so a reader announces a deal once, and again only when the same dates come back after they were gone.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlencode
from xml.etree import ElementTree as ET

from . import fluege as fl
from .gegenden import NACH_ID
from .modell import GEGEND_NAMEN, STUFEN, Ergebnis
from .seite import STEUER

ATOM = "http://www.w3.org/2005/Atom"
GUT = ("top", "sehr_gut")
MAX_EINTRAEGE = 60
_STEUERZEICHEN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def _text(s: str) -> str:
    """Text a feed may hold: XML 1.0 forbids most control characters, a data source may send them."""
    return _STEUERZEICHEN.sub("", s or "").strip()


def _zeit(t: datetime) -> str:
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return t.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _tag(d: date) -> str:
    return f"{d.day}.{d.month}.{d.year}"


def _euro(x: float) -> str:
    return f"{round(x):,}".replace(",", ".") + " €"


def _seite(adresse: str, **werte) -> str:
    return adresse + "?" + urlencode({k: v for k, v in werte.items() if v is not None})


def unterkunft_eintraege(ergebnisse: list[Ergebnis], adresse: str, heute: date) -> list[dict]:
    """One entry per stay: its best rated offer that is still ahead and not known to be booked out."""
    beste: dict[str, Ergebnis] = {}
    rang = {s: i for i, s in enumerate(GUT)}
    for e in ergebnisse:
        a, b = e.angebot, e.bewertung
        if b.stufe not in GUT or a.anreise < heute or a.verfuegbar is False:
            continue
        alt = beste.get(e.unterkunft.id)
        if alt is None or (rang[b.stufe], b.preis) < (rang[alt.bewertung.stufe], alt.bewertung.preis):
            beste[e.unterkunft.id] = e
    eintraege = []
    for e in beste.values():
        u, a, b = e.unterkunft, e.angebot, e.bewertung
        faktor = 1 + STEUER if a.quelle == "xotelo" else 1
        preis = b.preis * faktor
        gegend = GEGEND_NAMEN.get(u.gegend, u.gegend.title())
        ab = a.anreise + timedelta(days=a.naechte)
        teile = [f"{_euro(preis)} pro Nacht bei {b.plattform}"
                 + (" (mit etwa 21 % Steuern und Service)" if a.quelle == "xotelo" else "")]
        if b.fair:
            teile.append(f"Fairer Preis für Vergleichbares: {_euro(b.fair.wert * faktor)}"
                         + (f" ({round(b.marktabschlag * 100)} % darunter)" if b.marktabschlag is not None else ""))
        teile.append(f"{a.naechte} {'Nacht' if a.naechte == 1 else 'Nächte'} ab {_tag(a.anreise)}, 2 Erwachsene")
        if a.verfuegbar:
            teile.append("Noch frei, geprüft")
        eintraege.append({
            "id": f"angebot/{quote(u.id, safe='')}/{a.anreise.isoformat()}/{a.naechte}",
            "titel": f"{STUFEN[b.stufe]}: {_text(u.name)} ({gegend})",
            "text": ". ".join(teile) + ".",
            "link": _seite(adresse, gegend=u.gegend, an=a.anreise.isoformat(), ab=ab.isoformat(), erw=2),
            "zeit": a.abgefragt,
            "gegend": u.gegend,
            "rang": (rang[b.stufe], -(b.marktabschlag or 0)),
        })
    return eintraege


def flug_eintraege(ergebnisse: list[fl.FlugErgebnis], adresse: str, heute: date) -> list[dict]:
    eintraege = []
    rang = {s: i for i, s in enumerate(GUT)}
    for e in ergebnisse:
        f, b = e.flug, e.bewertung
        if b.stufe not in GUT or f.hin < heute or f.nach != fl.ZIEL:
            continue  # single flights back from Bali are only half a trip
        von = fl.FLUGHAEFEN.get(f.von, f.von)
        teile = [f"{_euro(b.preis)} pro Person, hin und zurück" if f.zurueck else f"{_euro(b.preis)} pro Person"]
        if b.fair:
            teile.append(f"Fairer Preis für ähnliche Flüge: {_euro(b.fair.wert)}")
        teile.append(f"Abflug {_tag(f.hin)}" + (f", zurück {_tag(f.zurueck)}" if f.zurueck else ""))
        eintraege.append({
            "id": f"flug/{f.von}/{f.nach}/{f.hin.isoformat()}/{f.zurueck.isoformat() if f.zurueck else '-'}",
            "titel": f"{STUFEN[b.stufe]}: Flug {von} → Bali",
            "text": ". ".join(teile) + ". Der Preis ist der zuletzt gesehene; den aktuellen zeigt der Anbieter.",
            "link": _seite(adresse, suche="fluege", von=f.von, hin=f.hin.isoformat(),
                           rueck=f.zurueck.isoformat() if f.zurueck else None),
            "zeit": f.abgefragt,
            "gegend": None,
            "rang": (rang[b.stufe], -(b.marktabschlag or 0)),
        })
    return eintraege


def atom(eintraege: list[dict], adresse: str, datei: str, titel: str, stand: datetime) -> bytes:
    ET.register_namespace("", ATOM)
    q = lambda name: f"{{{ATOM}}}{name}"
    feed = ET.Element(q("feed"), {"{http://www.w3.org/XML/1998/namespace}lang": "de"})
    ET.SubElement(feed, q("id")).text = adresse + datei
    ET.SubElement(feed, q("title")).text = titel
    ET.SubElement(feed, q("subtitle")).text = ("Top-Deals und sehr gute Preise, mehrmals am Tag neu bewertet. "
                                               "Ohne Konto, ohne Werbung, ohne Partnerlinks.")
    ET.SubElement(feed, q("updated")).text = _zeit(stand)
    ET.SubElement(feed, q("link"), {"rel": "self", "href": adresse + datei})
    ET.SubElement(feed, q("link"), {"rel": "alternate", "type": "text/html", "href": adresse})
    autor = ET.SubElement(feed, q("author"))
    ET.SubElement(autor, q("name")).text = "FairStay Bali"
    for e in sorted(eintraege, key=lambda e: e["rang"])[:MAX_EINTRAEGE]:
        x = ET.SubElement(feed, q("entry"))
        ET.SubElement(x, q("id")).text = adresse + "#" + e["id"]
        ET.SubElement(x, q("title")).text = e["titel"]
        ET.SubElement(x, q("updated")).text = _zeit(e["zeit"])
        ET.SubElement(x, q("link"), {"rel": "alternate", "type": "text/html", "href": e["link"]})
        ET.SubElement(x, q("summary")).text = e["text"]
    return ET.tostring(feed, encoding="utf-8", xml_declaration=True)


def schreiben(ausgabe: Path, adresse: str, ergebnisse: list[Ergebnis], flug_ergebnisse: list[fl.FlugErgebnis],
              stand: datetime, heute: date) -> int:
    """alarm.xml (all of Bali, stays and flights) and alarm/<area>.xml for every area; the number of entries
    in alarm.xml. Without the page's public address (https) no feed: its links must be absolute."""
    if not adresse.startswith("https://"):
        return 0
    adresse = adresse.rstrip("/") + "/"
    unterkuenfte = unterkunft_eintraege(ergebnisse, adresse, heute)
    alle = unterkuenfte + flug_eintraege(flug_ergebnisse, adresse, heute)
    (ausgabe / "alarm.xml").write_bytes(atom(alle, adresse, "alarm.xml", "FairStay Bali · Preis-Alarm", stand))
    (ausgabe / "alarm").mkdir(parents=True, exist_ok=True)
    for g in NACH_ID:
        eigene = [e for e in unterkuenfte if e["gegend"] == g]
        name = f"alarm/{g}.xml"
        (ausgabe / name).write_bytes(atom(eigene, adresse, name,
                                          f"FairStay Bali · Preis-Alarm {GEGEND_NAMEN.get(g, g)}", stand))
    return min(len(alle), MAX_EINTRAEGE)
