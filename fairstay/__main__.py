"""Command line: python -m fairstay demo | sammeln | einlesen | seite."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import (bilder, demo, feed, flugdaten, fluege, kontingent, kurs, kuratiert, sehenswert, seite, serpapi, sterne, strand,
               xotelo)
from .modell import (HISTORIE_TAGE, STUFEN, ZU_GUT, Angebot, Ergebnis, Unterkunft, bewerte_markt, eigen_bewerten,
                     lage_klaeren, lage_plausibel, qualitaet_ok, saison_aus)

# offers worth a detail search, best first
PRUEFEN_STUFEN = ("top", "sehr_gut")  # then too good to believe, then "gut"
from .gegenden import NACH_ID
from .speicher import Speicher


# The page shows the offers of the last six runs: Xotelo runs every 6 hours, each run one arrival in turn (from
# tomorrow to two months ahead, FAIRSTAY_XOTELO_ANREISE), so the page has prices for each of them; Google Hotels
# once a day. Of an offer seen more than once in that time (property, arrival, nights) the latest counts.
FENSTER = timedelta(hours=38)


@dataclass
class Markt:
    ergebnisse: list[Ergebnis]
    unterkuenfte: dict[str, Unterkunft]
    paare: dict[str, str]
    stand: datetime
    lauf_start: datetime
    saison: dict = field(default_factory=dict)  # day -> factor (modell.saison_aus), for the page too
    osm_sterne: int = 0  # hotel classes taken from OpenStreetMap (sterne.anwenden)


def sterne_pfad(straende: Path | None) -> Path | None:
    """The hotel classes of OpenStreetMap (command 'sterne') are kept next to the beaches."""
    return straende.with_name("sterne.json") if straende is not None else None


def offene_hotels(speicher: Speicher, jetzt: datetime, osm: Path | None = None) -> dict[str, int]:
    """Per area the TripAdvisor stays with prices of the last HISTORIE_TAGE that Google's class would let us
    rate: hotels without a class (neither from Google nor from OpenStreetMap) and "villas" of unknown size (a
    villa resort Google knows as a hotel with stars becomes one, xotelo.anreichern)."""
    mit_preis = {a.unterkunft_id for a in speicher.angebote(jetzt - timedelta(days=HISTORIE_TAGE))}
    unterkuenfte = speicher.unterkuenfte()
    unterkuenfte = xotelo.anreichern(unterkuenfte, xotelo.abgleich(unterkuenfte))
    unterkuenfte, _ = sterne.anwenden(unterkuenfte, sterne.laden(osm))
    offen: dict[str, int] = {}
    for i, u in unterkuenfte.items():
        if i in mit_preis and i.startswith("ta-") and not u.luxus and (
                (u.art == "hotel" and u.sterne is None) or (u.art == "villa" and u.groesse_unbekannt)):
            offen[u.gegend] = offen.get(u.gegend, 0) + 1
    return offen


def neueste(angebote: list[Angebot]) -> list[Angebot]:
    """The latest offer of every property, arrival and length of stay."""
    beste: dict[tuple, Angebot] = {}
    for a in angebote:
        schluessel = (a.unterkunft_id, a.anreise, a.naechte)
        if schluessel not in beste or a.abgefragt > beste[schluessel].abgefragt:
            beste[schluessel] = a
    return list(beste.values())


def _bewerten(speicher: Speicher, von_hand: Path | None,
              straende: Path | None = None) -> tuple[list[Ergebnis], datetime, datetime]:
    """Rate the offers of the last day against the history before it; also returns the time of the latest
    offer and the start of the window."""
    m = markt_bewerten(speicher, von_hand, straende)
    return m.ergebnisse, m.stand, m.lauf_start


def markt_bewerten(speicher: Speicher, von_hand: Path | None, straende: Path | None = None) -> Markt:
    stand = speicher.letzter_lauf()
    if stand is None:
        sys.exit("Keine Preise gespeichert. Erst 'sammeln' oder 'demo' ausführen.")
    lauf_start = stand.replace(second=0, microsecond=0) - FENSTER
    angebote = neueste(speicher.angebote(lauf_start))
    unterkuenfte = speicher.unterkuenfte()
    # a point far outside the stay's area: another area (overlapping lists), a wrong point, or not on Bali
    zaehler = {"gegend": 0, "lage": 0, "raus": 0}
    for i, u in list(unterkuenfte.items()):
        if lage_plausibel(u):
            continue
        neu = lage_klaeren(u)
        if neu is None:
            del unterkuenfte[i]
            zaehler["raus"] += 1
        else:
            unterkuenfte[i] = neu
            zaehler["gegend" if neu.lat is not None else "lage"] += 1
    if any(zaehler.values()):
        print(f"Lage geprüft: {zaehler['gegend']} Unterkünfte in die Gegend ihres Punkts verlegt, bei "
              f"{zaehler['lage']} der Punkt verworfen, {zaehler['raus']} nicht auf Bali (weggelassen)")
    angebote = [a for a in angebote if a.unterkunft_id in unterkuenfte]
    # the same property at TripAdvisor and at Google Hotels: stars and staff from Google, one card on the page
    paare = xotelo.abgleich(unterkuenfte)
    unterkuenfte = xotelo.anreichern(unterkuenfte, paare)
    # classes Google does not know: the same hotel in OpenStreetMap (before the hand-made facts, which win)
    unterkuenfte, osm_sterne = sterne.anwenden(unterkuenfte, sterne.laden(sterne_pfad(straende)))
    if osm_sterne:
        print(f"{osm_sterne} Hotelklassen aus OpenStreetMap")
    if von_hand is not None:
        try:
            eintraege = kuratiert.laden(von_hand)
        except (kuratiert.KuratiertFehler, json.JSONDecodeError) as fehler:
            sys.exit(f"{von_hand}: {fehler}")
        unterkuenfte = kuratiert.anwenden(unterkuenfte, eintraege)
        if eintraege:
            namen = {kuratiert._schluessel(u.name) for u in unterkuenfte.values()}
            fehlen = [n for n in eintraege if n not in namen]
            print(f"{len(eintraege) - len(fehlen)} Angaben von Hand angewendet"
                  + (f", ohne Treffer: {', '.join(fehlen)}" if fehlen else ""))
    punkte = strand.laden(straende)
    if punkte:
        klippen = strand.klippen_laden(straende)
        unterkuenfte = strand.anwenden(unterkuenfte, punkte, klippen)
        treppen = sum(u.strand_treppe for u in unterkuenfte.values())
        print(f"Strandminuten aus {len(punkte)} Strandpunkten von OpenStreetMap geschätzt"
              + (f", {treppen} Wege über Klippen" if klippen else ""))
    ergebnisse = bewerte_markt(unterkuenfte, angebote, speicher.historie(lauf_start))
    # without a market comparison (hotel class unknown, too few comparables): against the stay's own earlier
    # prices, with the season taken out (learned from the stored offers of the same weeks)
    gespeichert = speicher.angebote(lauf_start - timedelta(days=HISTORIE_TAGE))
    saison = saison_aus(neueste(gespeichert))
    frueher: dict[str, list[Angebot]] = {}
    for a in gespeichert:
        if a.abgefragt < lauf_start:
            frueher.setdefault(a.unterkunft_id, []).append(a)
    ergebnisse = [eigen_bewerten(e, frueher.get(e.unterkunft.id, []), saison) for e in ergebnisse]
    eigen = sum(e.bewertung.fair is None and e.bewertung.stufe != "keine" for e in ergebnisse)
    print(f"Eigener Normalpreis: {eigen} Angebote ohne Vergleichsgruppe bewertet")
    return Markt(xotelo.doppelte_entfernen(ergebnisse, paare), unterkuenfte, paare, stand, lauf_start, saison,
                 osm_sterne)


def zaehlen(ergebnisse: list[Ergebnis]) -> list[str]:
    """Lines for the log: offers per source and level, and why offers stay without a rating."""
    zeilen = []
    for quelle in sorted({e.angebot.quelle for e in ergebnisse}):
        teil = [e for e in ergebnisse if e.angebot.quelle == quelle]
        stufen = Counter(e.bewertung.stufe for e in teil)
        zeilen.append(f"{quelle}: {len(teil)} Angebote, {len({e.unterkunft.id for e in teil})} Unterkünfte ("
                      + ", ".join(f"{STUFEN[s]} {stufen[s]}" for s in STUFEN if stufen[s]) + ")")
    gruende = Counter(e.bewertung.hinweis.split(":")[0].split(",")[0] or "ohne Hinweis"
                      for e in ergebnisse if e.bewertung.stufe == "keine")
    for grund, n in gruende.most_common():
        zeilen.append(f"keine Bewertung, {n}×: {grund}")
    return zeilen


def bali_heute() -> date:
    return (datetime.now(timezone.utc) + timedelta(hours=8)).date()


def lauf_nummer(jetzt: datetime | None = None) -> int:
    """Counts sections of 6 hours, so that runs every 6 hours each take the next arrival in turn. The sections
    start at 03, 09, 15 and 21 o'clock on Bali: the schedules (06:23, 11:53, 17:53, 23:53 there) lie well inside,
    a start late by up to 3 hours still counts for its own section."""
    b = (jetzt or datetime.now(timezone.utc).replace(tzinfo=None)) + timedelta(hours=8 - 3)
    return b.date().toordinal() * 4 + b.hour // 6


def _pruefen_rang(e: Ergebnis) -> int | None:
    """Order of the detail checks: deals first, then offers too cheap to believe (the check names the prices
    of all sites, BESTAETIGT of them confirm the price), then good prices; None for the rest."""
    b = e.bewertung
    if b.stufe in ("top", "sehr_gut"):
        return PRUEFEN_STUFEN.index(b.stufe)
    if b.stufe == "keine" and (b.marktabschlag or 0) >= ZU_GUT and qualitaet_ok(e.unterkunft):
        return 2
    return 3 if b.stufe == "gut" else None


def auswahl_pruefen(ergebnisse: list[Ergebnis], anzahl: int, heute: date) -> list[tuple[Unterkunft, Angebot]]:
    """The best offers that are not checked yet, one per accommodation, arrival from today on."""
    # only Google's offers: the detail search needs Google's property token
    kandidaten = [e for e in ergebnisse
                  if _pruefen_rang(e) is not None and e.angebot.geprueft_um is None
                  and e.angebot.anreise >= heute and e.angebot.quelle == "google" and e.unterkunft.quelle]
    kandidaten.sort(key=lambda e: (_pruefen_rang(e), -(e.bewertung.marktabschlag or 0)))
    gewaehlt, gesehen = [], set()
    for e in kandidaten:
        if e.unterkunft.id not in gesehen and len(gewaehlt) < anzahl:
            gesehen.add(e.unterkunft.id)
            gewaehlt.append((e.unterkunft, e.angebot))
    return gewaehlt


QUELLEN_DES_LAUFS = {"google": "Google Hotels", "xotelo": "Xotelo", "fluege-google": "Google Flights",
                     "fluege-aviasales": "Aviasales"}


def lauf_pruefen(speicher: Speicher, seit: datetime, erwartet: list[str]) -> tuple[list[str], list[str]]:
    """What the run since `seit` stored per source, and the expected sources that brought nothing.

    A source can fail without failing its step: SerpApi answers an empty quota with an error per search, Xotelo
    and the flight step may fail on purpose (continue-on-error). The workflow turns red on a missing source, and
    GitHub mails the owner of a scheduled run that failed."""
    angebote = speicher.angebote(seit)
    zahl = Counter(a.quelle for a in angebote)
    for f in speicher.fluege(seit):
        zahl[f"fluege-{f.quelle}"] += 1
    geprueft = [a for a in angebote if a.geprueft_um and a.geprueft_um >= seit]
    zeilen = [f"{name}: {zahl[q]} Preise" for q, name in QUELLEN_DES_LAUFS.items() if zahl[q]]
    if geprueft:
        zeilen.append(f"einzeln geprüft: {len(geprueft)}, davon {sum(bool(a.verfuegbar) for a in geprueft)} noch frei")
    lage = kontingent.tageslage(speicher, bali_heute())
    if lage is not None and any(z >= seit for z, _, _ in speicher.kontostaende(1)):
        zeilen.append(f"SerpApi: {lage.uebrig} Suchen frei, {lage.text()}")
    return zeilen, [q for q in erwartet if not zahl[q]]


def kontingent_leer(speicher: Speicher, seit: datetime) -> bool:
    """Whether SerpApi's quota left this run's day nothing (a source of SerpApi missing is then no fault)."""
    lage = kontingent.tageslage(speicher, bali_heute())
    return lage is not None and lage.frei == 0 and any(z >= seit for z, _, _ in speicher.kontostaende(1))


FLUG_FENSTER = timedelta(days=15)  # calendars come in turn: an airport's single flights about once a week


def _fluege_bewerten(speicher: Speicher) -> tuple[list[fluege.FlugErgebnis], datetime | None]:
    """Rate the fares of the last flight run against the earlier ones; nothing when none were collected."""
    stand = speicher.letzter_fluglauf()
    if stand is None:
        return [], None
    # the airports come in turn (two calendars a day): the latest sighting of each fare of the last days
    alle = speicher.fluege(stand - timedelta(days=fluege.HISTORIE_TAGE))
    aktuell: dict[tuple, fluege.Flug] = {}
    for f in alle:
        schluessel = (f.reise, f.airline, f.umstiege, f.quelle)
        if (stand - f.abgefragt) <= FLUG_FENSTER and (schluessel not in aktuell
                                                      or f.abgefragt > aktuell[schluessel].abgefragt):
            aktuell[schluessel] = f
    gezeigt = {id(f) for f in aktuell.values()}
    frueher = [f for f in alle if id(f) not in gezeigt]
    ergebnisse = fluege.bewerte_fluege(list(aktuell.values()), frueher, stand)
    zaehlung = Counter(e.bewertung.stufe for e in ergebnisse)
    print(f"{len(ergebnisse)} Flugpreise bewertet: " +
          ", ".join(f"{fluege.STUFEN[s]} {zaehlung[s]}" for s in fluege.STUFEN if zaehlung[s]))
    return ergebnisse, stand


def _bewerten_und_bauen(speicher: Speicher, ausgabe: Path, demo_daten: bool, von_hand: Path | None = None,
                        straende: Path | None = None, getrennt: bool = False) -> None:
    m = markt_bewerten(speicher, von_hand, straende)
    zaehlung = Counter(e.bewertung.stufe for e in m.ergebnisse)
    print(f"{len(m.ergebnisse)} Angebote bewertet: " +
          ", ".join(f"{STUFEN[s]} {zaehlung[s]}" for s in STUFEN if zaehlung[s]))
    for zeile in zaehlen(m.ergebnisse):
        print("  " + zeile)
    ausgabe.mkdir(parents=True, exist_ok=True)
    datei = ausgabe / "index.html"
    # Booking.com partner id (repository variable); without it the links earn nothing
    aid = os.environ.get("FAIRSTAY_BOOKING_AID", "").strip() or None
    # Travelpayouts partner id (repository variable): turns the Aviasales links into partner links
    marker = os.environ.get("FAIRSTAY_TP_MARKER", "").strip() or None
    # address of the live gateway (live/worker.js on Cloudflare): live prices for the visitor's own dates
    live = os.environ.get("FAIRSTAY_LIVE_URL", "").strip()
    # the operator's name and address for the legal notice (repository variable, not in the public code)
    impressum = os.environ.get("FAIRSTAY_IMPRESSUM", "")
    # the page's public address (GitHub Pages): the price alarm feeds need absolute links
    adresse = seite.adresse_pruefen(os.environ.get("FAIRSTAY_ADRESSE", ""))
    flug_ergebnisse, flug_stand = _fluege_bewerten(speicher)
    # free photos of the areas (bilder.py), served from the page's own folder
    ordner = straende.with_name("bilder") if straende else None
    fotos = bilder.laden(ordner)
    if fotos:
        (ausgabe / "bilder").mkdir(exist_ok=True)
        for g in fotos:
            shutil.copyfile(ordner / f"{g}.jpg", ausgabe / "bilder" / f"{g}.jpg")
        print(f"Fotos der Gegenden: {len(fotos)}")
    saison = [[t.isoformat(), round(f, 3)] for t, f in m.saison.items()]
    if saison:
        print(f"Saisonverlauf: {len(saison)} Tage von {saison[0][0]} bis {saison[-1][0]}, "
              f"{min(f for _, f in saison):.2f} bis {max(f for _, f in saison):.2f}")
    html = (seite.bauen(m.ergebnisse, m.stand, demo_daten, aid, flug_ergebnisse, marker, flug_stand,
                                 strand.namensnennung(straende), strand.kueste_laden(straende),
                                 unterkuenfte=m.unterkuenfte, paare=m.paare, live_url=live, impressum=impressum,
                                 adresse=adresse, saison=saison,
                                 sterne_quelle=strand.NAMEN if m.osm_sterne else "",
                                 sehenswert=sehenswert.laden(straende and straende.with_name("sehenswert.json")),
                                 kurs=kurs.laden(straende and straende.with_name("kurs.json")),
                                 bilder=fotos))
    alt = ausgabe / "daten.json"
    if getrennt:
        # the published page: data in its own file, so head and search show while the prices load
        html, json_text = seite.aufteilen(html)
        alt.write_text(json_text, encoding="utf-8")
    elif alt.exists():
        alt.unlink()
    datei.write_text(html, encoding="utf-8")
    print(f"Seite geschrieben: {datei} ({datei.stat().st_size // 1024} KB"
          + (f", Daten {alt.stat().st_size // 1024} KB in {alt.name}" if getrennt else "")
          + (", mit Live-Preisen" if live else "") + ")")
    if adresse and not demo_daten:
        n = feed.schreiben(ausgabe, adresse, m.ergebnisse, flug_ergebnisse, m.stand, bali_heute())
        print(f"Preis-Alarm: {n} Einträge in {ausgabe / 'alarm.xml'}, dazu je Gegend alarm/<gegend>.xml")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="fairstay", description="Preisbewertung für Unterkünfte auf Bali")
    unter = p.add_subparsers(dest="befehl", required=True)

    d = unter.add_parser("demo", help="Erfundene Beispieldaten erzeugen und die Seite bauen")
    d.add_argument("--db", default="dist/fairstay-demo.sqlite")
    d.add_argument("--ausgabe", default="dist/fairstay")
    d.add_argument("--seed", type=int, default=7)

    s = unter.add_parser("sammeln", help="Preise über SerpApi holen (braucht SERPAPI_KEY)")
    s.add_argument("--db", default="fairstay.sqlite")
    s.add_argument("--gegenden", default=",".join(serpapi.GEGENDEN))
    s.add_argument("--hotel-gegenden", default="",
                   help="die Hotelsuche (eine Sterneklasse am Tag) geht in die dieser Gegenden, in der die meisten "
                        "Hotels mit Preis keine Klasse haben (alle: alle Gegenden); ohne Preise reihum")
    s.add_argument("--anreisetage", default=",".join(map(str, serpapi.ANREISE_TAGE)),
                   help="Tage bis zur Anreise, z. B. 0,3")
    s.add_argument("--suchen", default=",".join(serpapi.SUCHEN), help="hotels, villen")
    s.add_argument("--seiten", type=int, default=serpapi.SEITEN, help="Seiten je Suche, jede zählt als Suche")
    s.add_argument("--roh", help="Ordner für die Rohantworten (ohne Schlüssel, 14 Tage aufbewahrt)")
    s.add_argument("--probe", action="store_true", help="nur eine Suche, Aufbau der Antwort anzeigen")

    e = unter.add_parser("einlesen", help="Rohantworten mit dem aktuellen Leser neu einlesen (kostet keine Suche)")
    e.add_argument("--db", default="fairstay.sqlite")
    e.add_argument("--roh", required=True, help="Ordner mit den Rohantworten")

    r = unter.add_parser("pruefen", help="Die besten Angebote des letzten Laufs einzeln prüfen (je 1 Suche)")
    r.add_argument("--db", default="fairstay.sqlite")
    r.add_argument("--anzahl", type=int, default=4, help="so viele Angebote prüfen (jedes zählt als Suche)")
    r.add_argument("--roh", help="Ordner für die Rohantworten")
    r.add_argument("--kuratiert", default="kuratiert.json")

    f = unter.add_parser("fluege", help="Flugpreise nach Bali holen (Google Flights über SerpApi oder Aviasales)")
    f.add_argument("--db", default="fairstay.sqlite")
    f.add_argument("--quelle", choices=("google", "aviasales"), required=True,
                   help="google: Preiskalender, 1 Suche je Flughafen (SERPAPI_KEY); "
                        "aviasales: kostenlos (TRAVELPAYOUTS_TOKEN)")
    f.add_argument("--abflug", default=",".join(fluege.ABFLUG), help="Abflughäfen, z. B. FRA,MUC")
    f.add_argument("--anzahl", type=int, default=0,
                   help="nur so viele Flughäfen, die am längsten nicht gefragt wurden (0 = alle); für den "
                        "Preiskalender jeder 1 Suche, im Rahmen des SerpApi-Kontingents")
    f.add_argument("--roh", help="Ordner für die Rohantworten")
    f.add_argument("--vorziehen", action="store_true",
                   help="Suchen späterer Tage vorziehen (Lauf von Hand), jeder Tag behält mindestens "
                        f"{kontingent.MIN_TAG}")
    f.add_argument("--laenge", type=int, default=0,
                   help="nur Hin- und Rückflüge dieser Länge in Nächten statt des Plans (z. B. 28)")

    b = unter.add_parser("seite", help="Gespeicherte Preise bewerten und die Seite bauen")
    b.add_argument("--db", default="fairstay.sqlite")
    b.add_argument("--ausgabe", default="dist/fairstay")
    b.add_argument("--kuratiert", default="kuratiert.json", help="Angaben von Hand (fehlt die Datei, keine)")
    b.add_argument("--straende", help="Strände von OpenStreetMap (aus 'straende'), für die Gehminuten zum Strand")
    b.add_argument("--getrennt", action="store_true",
                   help="Daten als eigene Datei daten.json neben der Seite (für GitHub Pages: die Seite erscheint "
                        "sofort; geöffnet als Datei geht das nicht, dafür ohne diese Option bauen)")

    x = unter.add_parser("xotelo", help="Preise von Xotelo holen (TripAdvisors Preisvergleich, kostenlos)")
    x.add_argument("--db", default="fairstay.sqlite")
    x.add_argument("--gegenden", default="alle", help="Gegenden mit Komma, oder alle (Standard)")
    x.add_argument("--anreisetage", default="3", help="Tage bis zur Anreise, z. B. 1,3")
    x.add_argument("--reihum", action="store_true",
                   help="von den Anreisetagen nur einen je Tag, reihum (jeder Tag kostet bei Xotelo die volle Zeit)")
    x.add_argument("--anzahl", type=int, default=xotelo.PRO_LAUF,
                   help="Preise je Lauf und Anreisetag, verteilt nach der Größe der Gegenden (gelistet werden alle)")
    x.add_argument("--roh", help="Ordner für die Rohantworten")

    fr = unter.add_parser("frisch", help="Die Preise, die die Seite zuerst zeigt, bei Xotelo neu fragen (kostenlos)")
    fr.add_argument("--db", default="fairstay.sqlite")
    fr.add_argument("--kuratiert", default="kuratiert.json")
    fr.add_argument("--straende", help="Strände (wie bei 'seite', für dieselbe Bewertung)")
    fr.add_argument("--anzahl", type=int, default=xotelo.FRISCH_ANZAHL, help="höchstens so viele Preise")
    fr.add_argument("--minuten", type=float, default=7, help="höchstens so lange fragen")

    lp = unter.add_parser("lauf", help="Prüfen, ob jede erwartete Quelle im Lauf Preise gebracht hat")
    lp.add_argument("--db", default="fairstay.sqlite")
    lp.add_argument("--seit", required=True, help="Beginn des Laufs, z. B. 2026-12-20T22:23 (Zeit wie im Speicher)")
    lp.add_argument("--erwartet", default="", help="Quellen, die Preise bringen müssen: " + ", ".join(QUELLEN_DES_LAUFS))
    lp.add_argument("--nur-warnen", default="", help="Quellen, deren Fehlen nur eine Warnung ist")
    lp.add_argument("--zusammenfassung", help="Datei, an die eine Zusammenfassung in Markdown angehängt wird")

    st = unter.add_parser("straende", help="Strände Balis von OpenStreetMap holen (kostenlos, einmal im Monat)")
    st.add_argument("--ausgabe", default="straende.json")
    st.add_argument("--alter", type=int, default=0, help="nur holen, wenn die Datei älter ist als so viele Tage")
    st.add_argument("--nur-pruefen", action="store_true",
                    help="nichts holen; Exit-Code 0, wenn die Datei nach --alter aktuell ist, sonst 3")

    sr = unter.add_parser("sterne", help="Hotelklassen Balis von OpenStreetMap holen (kostenlos, einmal im Monat)")
    sr.add_argument("--ausgabe", default="sterne.json", help="neben der Datei der Strände, dort liest sie 'seite'")
    sr.add_argument("--alter", type=int, default=0, help="nur holen, wenn die Datei älter ist als so viele Tage")
    sr.add_argument("--nur-pruefen", action="store_true",
                    help="nichts holen; Exit-Code 0, wenn die Datei nach --alter aktuell ist, sonst 3")

    sw = unter.add_parser("sehenswert",
                          help="Sehenswertes auf Bali von OpenStreetMap holen (kostenlos, einmal im Monat)")
    sw.add_argument("--ausgabe", default="sehenswert.json", help="neben der Datei der Strände, dort liest sie 'seite'")
    sw.add_argument("--alter", type=int, default=0, help="nur holen, wenn die Datei älter ist als so viele Tage")
    sw.add_argument("--nur-pruefen", action="store_true",
                    help="nichts holen; Exit-Code 0, wenn die Datei nach --alter aktuell ist, sonst 3")

    bi = unter.add_parser("bilder", help="freie Fotos der Gegenden von Wikipedia/Wikimedia Commons holen (einmal im Monat)")
    bi.add_argument("--ordner", default="bilder", help="neben der Datei der Strände, dort liest sie 'seite'")
    bi.add_argument("--alter", type=int, default=0, help="nur holen, wenn die Fotos älter sind als so viele Tage")
    bi.add_argument("--nur-pruefen", action="store_true",
                    help="nichts holen; Exit-Code 0, wenn die Fotos nach --alter aktuell sind, sonst 3")

    ku = unter.add_parser("kurs", help="Referenzkurs Euro–Rupiah der EZB holen (kostenlos, einmal am Tag)")
    ku.add_argument("--ausgabe", default="kurs.json", help="neben der Datei der Strände, dort liest sie 'seite'")
    ku.add_argument("--nur-pruefen", action="store_true",
                    help="nichts holen; Exit-Code 0, wenn der Kurs heute schon geholt wurde, sonst 3")

    args = p.parse_args(argv)

    if args.befehl == "demo":
        pfad = Path(args.db)
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.unlink(missing_ok=True)
        speicher = Speicher(str(pfad))
        jetzt = datetime.now().replace(second=0, microsecond=0)
        demo.erzeugen(speicher, jetzt, args.seed)
        demo.fluege_erzeugen(speicher, jetzt, args.seed)
        _bewerten_und_bauen(speicher, Path(args.ausgabe), demo_daten=True)
        speicher.close()
        return

    if args.befehl == "seite":
        if not Path(args.db).exists():
            sys.exit(f"{args.db} gibt es nicht. Erst 'sammeln' ausführen.")
        speicher = Speicher(args.db)
        _bewerten_und_bauen(speicher, Path(args.ausgabe), demo_daten=False, von_hand=Path(args.kuratiert),
                            straende=Path(args.straende) if args.straende else None, getrennt=args.getrennt)
        speicher.close()
        return

    if args.befehl == "xotelo":
        speicher = Speicher(args.db)
        tage = tuple(int(t) for t in args.anreisetage.split(",") if t)
        # every run asks the next window of each list (xotelo.auswahl), and the next arrival day
        runde = lauf_nummer() if args.reihum else 0
        reihum = len(tage) if args.reihum else 1
        if args.reihum and tage:
            tage = (tage[lauf_nummer() % len(tage)],)
        gegenden = list(xotelo.ORTE) if args.gegenden.strip() in ("", "alle") else \
            [g for g in args.gegenden.split(",") if g]
        anzahl = xotelo.sammeln(speicher, gegenden, tage,
                                jetzt=datetime.now(timezone.utc).replace(tzinfo=None), anzahl=args.anzahl,
                                roh=Path(args.roh) if args.roh else None, heute=bali_heute(), runde=runde,
                                tage_reihum=reihum)
        print(f"{anzahl} Angebote von Xotelo gespeichert in {args.db}")
        speicher.close()
        return

    if args.befehl == "frisch":
        if not Path(args.db).exists():
            sys.exit(f"{args.db} gibt es nicht. Erst 'sammeln' ausführen.")
        speicher = Speicher(args.db)
        start = datetime.now(timezone.utc).replace(tzinfo=None)
        m = markt_bewerten(speicher, Path(args.kuratiert), Path(args.straende) if args.straende else None)
        xotelo.auffrischen(speicher, m.ergebnisse, args.anzahl, jetzt=start, heute=bali_heute(),
                           bis=start + timedelta(minutes=args.minuten))
        speicher.close()
        return

    if args.befehl == "lauf":
        erwartet = [q for q in args.erwartet.split(",") if q]
        warnen = [q for q in args.nur_warnen.split(",") if q]
        unbekannt = [q for q in erwartet + warnen if q not in QUELLEN_DES_LAUFS]
        if unbekannt:
            sys.exit(f"Unbekannte Quelle: {', '.join(unbekannt)}")
        speicher = Speicher(args.db)
        seit = datetime.fromisoformat(args.seit)
        zeilen, fehlen = lauf_pruefen(speicher, seit, erwartet + warnen)
        if kontingent_leer(speicher, seit):
            # spread to the renewal, the quota gives this day nothing: a warning, not a red run every day
            erwartet = [q for q in erwartet if q not in ("google", "fluege-google")]
            print("::warning::Das SerpApi-Kontingent gibt heute keine Suche mehr her (verteilt bis zur Erneuerung)")
        speicher.close()
        for z in zeilen:
            print(z)
        for q in fehlen:
            art = "error" if q in erwartet else "warning"
            print(f"::{art}::{QUELLEN_DES_LAUFS[q]} hat in diesem Lauf keine Preise gebracht (Meldungen im Schritt davor)")
        if args.zusammenfassung:
            with open(args.zusammenfassung, "a", encoding="utf-8") as datei:
                datei.write("### Ergebnis des Laufs\n\n" + "".join(f"- {z}\n" for z in zeilen)
                            + "".join(f"- **{QUELLEN_DES_LAUFS[q]}: nichts**\n" for q in fehlen))
        sys.exit(1 if set(fehlen) & set(erwartet) else 0)

    if args.befehl == "straende":
        if args.alter and strand.aktuell(Path(args.ausgabe), args.alter, bali_heute()):
            print(f"{args.ausgabe} ist aktuell")
            return
        if args.nur_pruefen:
            print(f"{args.ausgabe} fehlt oder ist älter als {args.alter} Tage")
            sys.exit(3)
        print(f"{strand.holen(Path(args.ausgabe), heute=bali_heute())} Strandpunkte gespeichert in {args.ausgabe}")
        return

    if args.befehl == "bilder":
        if args.alter and bilder.aktuell(Path(args.ordner), args.alter, bali_heute()):
            print(f"{args.ordner} ist aktuell")
            return
        if args.nur_pruefen:
            print(f"{args.ordner} fehlt oder ist älter als {args.alter} Tage")
            sys.exit(3)
        bilder.holen(Path(args.ordner), heute=bali_heute())
        return

    if args.befehl == "kurs":
        if kurs.aktuell(Path(args.ausgabe), bali_heute()):
            print(f"{args.ausgabe} ist von heute")
            return
        if args.nur_pruefen:
            print(f"{args.ausgabe} fehlt oder ist nicht von heute")
            sys.exit(3)
        kurs.holen(Path(args.ausgabe), heute=bali_heute())
        return

    if args.befehl == "sehenswert":
        if args.alter and sehenswert.aktuell(Path(args.ausgabe), args.alter, bali_heute()):
            print(f"{args.ausgabe} ist aktuell")
            return
        if args.nur_pruefen:
            print(f"{args.ausgabe} fehlt oder ist älter als {args.alter} Tage")
            sys.exit(3)
        anzahl = sehenswert.holen(Path(args.ausgabe), heute=bali_heute())
        print(f"{anzahl} Orte gespeichert in {args.ausgabe}")
        return

    if args.befehl == "sterne":
        if args.alter and sterne.aktuell(Path(args.ausgabe), args.alter, bali_heute()):
            print(f"{args.ausgabe} ist aktuell")
            return
        if args.nur_pruefen:
            print(f"{args.ausgabe} fehlt oder ist älter als {args.alter} Tage")
            sys.exit(3)
        anzahl = sterne.holen(Path(args.ausgabe), heute=bali_heute())
        print(f"{anzahl} Hotels mit Sternen gespeichert in {args.ausgabe}")
        return

    if args.befehl == "einlesen":
        if not Path(args.db).exists():
            sys.exit(f"{args.db} gibt es nicht. Erst 'sammeln' ausführen.")
        speicher = Speicher(args.db)
        print(f"{serpapi.einlesen(Path(args.roh), speicher)} Beschreibungen von Google neu eingelesen, "
              f"{xotelo.einlesen(Path(args.roh), speicher)} von Tripadvisor")
        speicher.close()
        return

    if args.befehl == "fluege":
        name = "SERPAPI_KEY" if args.quelle == "google" else "TRAVELPAYOUTS_TOKEN"
        schluessel = os.environ.get(name, "").strip()
        if not schluessel:
            sys.exit(f"{name} fehlt.")
        abflug = [x.strip().upper() for x in args.abflug.split(",") if x.strip()]
        speicher = Speicher(args.db)
        jetzt = datetime.now(timezone.utc).replace(tzinfo=None)  # stored times are UTC, like the stays on GitHub
        plan = None
        if args.quelle == "google":
            if args.laenge:
                # by hand: round trips of one length from the airports asked longest ago
                rund = [v for v, _, t in flugdaten.planen(abflug, 3 * len(abflug), speicher.flugsuchen(), bali_heute()) if t]
                plan = [(v, fluege.ZIEL, args.laenge) for v in rund][:args.anzahl or len(rund)]
            else:
                plan = flugdaten.planen(abflug, args.anzahl or 2 * len(abflug), speicher.flugsuchen(), bali_heute())
            plan = plan[:kontingent.erlaubt(speicher, schluessel, len(plan), bali_heute(), "für Flüge", jetzt,
                                            vorziehen=args.vorziehen)]
            print("Preiskalender heute: " + (", ".join(
                f"{v}–{z} {f'{t} Nächte' if t else 'einfach'}" for v, z, t in plan) or "keine"))
        anzahl = flugdaten.sammeln(speicher, abflug, args.quelle, schluessel, jetzt=jetzt,
                                   roh=Path(args.roh) if args.roh else None, heute=bali_heute(), aufgaben=plan)
        print(f"{anzahl} Flugpreise gespeichert in {args.db}")
        speicher.close()
        return

    schluessel = os.environ.get("SERPAPI_KEY", "")
    if not schluessel:
        sys.exit("SERPAPI_KEY fehlt (Schlüssel von serpapi.com als Umgebungsvariable setzen).")
    if args.befehl == "pruefen":
        if not Path(args.db).exists():
            sys.exit(f"{args.db} gibt es nicht. Erst 'sammeln' ausführen.")
        speicher = Speicher(args.db)
        ergebnisse, _, _ = _bewerten(speicher, Path(args.kuratiert))
        auswahl = auswahl_pruefen(ergebnisse, args.anzahl, bali_heute())
        auswahl = auswahl[:kontingent.erlaubt(speicher, schluessel, len(auswahl), bali_heute(), "zum Prüfen")]
        geprueft = serpapi.pruefen(schluessel, speicher, auswahl, roh=Path(args.roh) if args.roh else None)
        print(f"{geprueft} von {len(auswahl)} Angeboten geprüft")
        speicher.close()
        return

    gegenden = [g for g in args.gegenden.split(",") if g]
    roh = Path(args.roh) if args.roh else None
    if args.probe:
        jetzt = datetime.now()
        anreise = bali_heute() + timedelta(days=3)
        # two pages of the villa search: shows the format and checks that paging works (2 searches)
        weiter, props, antwort = None, [], {}
        for seite_nr in (1, 2):
            antwort = serpapi.http_abruf(serpapi.such_parameter(gegenden[0], anreise, serpapi.NAECHTE, "villen",
                                                                schluessel, weiter))
            if roh is not None:
                serpapi.roh_speichern(roh, jetzt, f"probe-{gegenden[0]}-{anreise}-villen-{seite_nr}", antwort, schluessel)
            neu = antwort.get("properties") or []
            print(f"Seite {seite_nr}: {len(neu)} Unterkünfte, Schlüssel der Antwort: {sorted(antwort)}")
            if antwort.get("error"):
                print("Fehler:", serpapi.entschaerfen(antwort["error"], schluessel))
            props += neu
            weiter = (antwort.get("serpapi_pagination") or {}).get("next_page_token")
            if not weiter:
                break
        print(f"Zusammen {len(props)} Unterkünfte, {len({p.get('property_token') for p in props})} verschiedene")
        if props:
            print(json.dumps(serpapi.entschaerfen(props[0], schluessel), ensure_ascii=False, indent=2)[:4000])
            u = serpapi.unterkunft_aus(props[0], gegenden[0])
            print("Gelesen:", u, serpapi.preise_aus(props[0], serpapi.NAECHTE))
        return
    speicher = Speicher(args.db)
    suchen = [x for x in args.suchen.split(",") if x]
    hotel_gegenden = [g for g in args.hotel_gegenden.split(",") if g]
    if hotel_gegenden == ["alle"]:
        hotel_gegenden = list(NACH_ID)
    ziel = None
    if hotel_gegenden and "hotels" in (suchen or serpapi.SUCHEN):
        offen = offene_hotels(speicher, datetime.now(), Path(args.db).with_name("sterne.json"))
        ziel = serpapi.hotel_ziel(offen, speicher.hotelsuchen(), bali_heute(), hotel_gegenden)
        meiste = ", ".join(f"{g} {n}" for g, n in sorted(offen.items(), key=lambda x: -x[1])[:5])
        print(f"Hotels ohne Klasse mit Preis: {sum(offen.values())} ({meiste or 'keine'}); Hotelsuche heute: "
              + (f"{ziel[0]}, Klasse {ziel[1]}, Sortierung {ziel[2] or 'Google'}" if ziel else "reihum"))
    anreise_tage = tuple(int(t) for t in args.anreisetage.split(",") if t)
    frei = kontingent.erlaubt(speicher, schluessel, serpapi.bedarf(gegenden, anreise_tage, suchen, args.seiten),
                              bali_heute(), "für Unterkünfte")
    anzahl = serpapi.sammeln(schluessel, speicher, gegenden=gegenden, anreise_tage=anreise_tage,
                             suchen=suchen, roh=roh, seiten=args.seiten,
                             hotel_gegenden=hotel_gegenden or None, heute=bali_heute(), ziel=ziel, max_suchen=frei)
    print(f"{anzahl} Angebote gespeichert in {args.db}")
    speicher.close()

if __name__ == "__main__":
    main()
