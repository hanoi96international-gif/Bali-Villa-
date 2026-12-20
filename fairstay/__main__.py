"""Command line: python -m fairstay demo | sammeln | einlesen | seite."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from . import demo, kuratiert, seite, serpapi
from .modell import STUFEN, bewerte_markt
from .speicher import Speicher


def _bewerten_und_bauen(speicher: Speicher, ausgabe: Path, demo_daten: bool, von_hand: Path | None = None) -> None:
    stand = speicher.letzter_lauf()
    if stand is None:
        sys.exit("Keine Preise gespeichert. Erst 'sammeln' oder 'demo' ausführen.")
    lauf_start = stand.replace(second=0, microsecond=0) - timedelta(hours=6)
    angebote = speicher.angebote(lauf_start)
    unterkuenfte = speicher.unterkuenfte()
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
    ergebnisse = bewerte_markt(unterkuenfte, angebote, speicher.historie(lauf_start))
    zaehlung = Counter(e.bewertung.stufe for e in ergebnisse)
    print(f"{len(ergebnisse)} Angebote bewertet: " +
          ", ".join(f"{STUFEN[s]} {zaehlung[s]}" for s in STUFEN if zaehlung[s]))
    ausgabe.mkdir(parents=True, exist_ok=True)
    datei = ausgabe / "index.html"
    # Booking.com partner id (repository variable); without it the links earn nothing
    aid = os.environ.get("FAIRSTAY_BOOKING_AID", "").strip() or None
    datei.write_text(seite.bauen(ergebnisse, speicher.tagesverlauf(lauf_start), stand, demo_daten, aid),
                     encoding="utf-8")
    print(f"Seite geschrieben: {datei}")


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
    s.add_argument("--anreisetage", default=",".join(map(str, serpapi.ANREISE_TAGE)),
                   help="Tage bis zur Anreise, z. B. 0,3")
    s.add_argument("--suchen", default=",".join(serpapi.SUCHEN), help="hotels, villen")
    s.add_argument("--seiten", type=int, default=serpapi.SEITEN, help="Seiten je Suche, jede zählt als Suche")
    s.add_argument("--roh", help="Ordner für die Rohantworten (ohne Schlüssel, 14 Tage aufbewahrt)")
    s.add_argument("--probe", action="store_true", help="nur eine Suche, Aufbau der Antwort anzeigen")

    e = unter.add_parser("einlesen", help="Rohantworten mit dem aktuellen Leser neu einlesen (kostet keine Suche)")
    e.add_argument("--db", default="fairstay.sqlite")
    e.add_argument("--roh", required=True, help="Ordner mit den Rohantworten")

    b = unter.add_parser("seite", help="Gespeicherte Preise bewerten und die Seite bauen")
    b.add_argument("--db", default="fairstay.sqlite")
    b.add_argument("--ausgabe", default="dist/fairstay")
    b.add_argument("--kuratiert", default="kuratiert.json", help="Angaben von Hand (fehlt die Datei, keine)")

    args = p.parse_args(argv)

    if args.befehl == "demo":
        pfad = Path(args.db)
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.unlink(missing_ok=True)
        speicher = Speicher(str(pfad))
        demo.erzeugen(speicher, datetime.now().replace(second=0, microsecond=0), args.seed)
        _bewerten_und_bauen(speicher, Path(args.ausgabe), demo_daten=True)
        speicher.close()
        return

    if args.befehl == "seite":
        if not Path(args.db).exists():
            sys.exit(f"{args.db} gibt es nicht. Erst 'sammeln' ausführen.")
        speicher = Speicher(args.db)
        _bewerten_und_bauen(speicher, Path(args.ausgabe), demo_daten=False, von_hand=Path(args.kuratiert))
        speicher.close()
        return

    if args.befehl == "einlesen":
        if not Path(args.db).exists():
            sys.exit(f"{args.db} gibt es nicht. Erst 'sammeln' ausführen.")
        speicher = Speicher(args.db)
        print(f"{serpapi.einlesen(Path(args.roh), speicher)} Beschreibungen neu eingelesen")
        speicher.close()
        return

    schluessel = os.environ.get("SERPAPI_KEY", "")
    if not schluessel:
        sys.exit("SERPAPI_KEY fehlt (Schlüssel von serpapi.com als Umgebungsvariable setzen).")
    gegenden = [g for g in args.gegenden.split(",") if g]
    roh = Path(args.roh) if args.roh else None
    if args.probe:
        jetzt = datetime.now()
        anreise = jetzt.date() + timedelta(days=3)
        # two pages of the villa search: shows the format and checks that paging works (2 searches)
        weiter, props, antwort = None, [], {}
        for seite in (1, 2):
            antwort = serpapi.http_abruf(serpapi.such_parameter(gegenden[0], anreise, serpapi.NAECHTE, "villen",
                                                                schluessel, weiter))
            if roh is not None:
                serpapi.roh_speichern(roh, jetzt, f"probe-{gegenden[0]}-{anreise}-villen-{seite}", antwort, schluessel)
            neu = antwort.get("properties") or []
            print(f"Seite {seite}: {len(neu)} Unterkünfte, Schlüssel der Antwort: {sorted(antwort)}")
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
    anzahl = serpapi.sammeln(schluessel, speicher, gegenden=gegenden,
                             anreise_tage=tuple(int(t) for t in args.anreisetage.split(",") if t),
                             suchen=[x for x in args.suchen.split(",") if x], roh=roh, seiten=args.seiten)
    print(f"{anzahl} Angebote gespeichert in {args.db}")
    speicher.close()

if __name__ == "__main__":
    main()
