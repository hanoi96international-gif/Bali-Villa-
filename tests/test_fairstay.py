import json
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from fairstay import kuratiert, modell, serpapi
from fairstay.modell import Angebot, Unterkunft, bewerte_markt
from fairstay.speicher import Speicher

JETZT = datetime(2026, 12, 19, 8, 0)
ANREISE = date(2026, 12, 23)


def _villa(i, **kw):
    werte = dict(id=f"v{i}", name=f"Villa {i}", gegend="pererenan", art="villa", schlafzimmer=2, pool="eigener",
                 strand_minuten=16, bewertung=9.2, anzahl_bewertungen=80, fruehstueck=i % 2 == 0)
    werte.update(kw)
    return Unterkunft(**werte)


def _angebot(uid, preis, **kw):
    return Angebot(uid, ANREISE, 3, {"Agoda": preis}, JETZT, **kw)


def _beispiel():
    """The worked example of the concept: 16 comparables with a median of 150 EUR."""
    preise = [130, 135, 138, 140, 142, 145, 148, 149, 151, 152, 155, 158, 160, 162, 165, 170]
    andere = [(_villa(i), _angebot(f"v{i}", p)) for i, p in enumerate(preise)]
    villa = _villa(99, strand_minuten=8, fruehstueck=False)
    return villa, andere


def test_segment_folgt_der_ausstattung():
    assert _villa(1).segment == "villa"
    assert _villa(1, luxus=True).segment == "luxus"
    assert _villa(1, pool="gemeinsam").segment == "komfort"
    assert _villa(1, art="pension").segment == "einfach"
    assert _villa(1, art="hotel", pool="keiner").segment == "komfort"


def test_rechenbeispiel_aus_dem_konzept():
    villa, andere = _beispiel()
    fair = modell.fairer_preis(villa, modell.vergleichsgruppe(villa, andere))
    assert len(fair.vergleiche) == 16 and fair.basis == 150
    assert dict(fair.korrekturen) == {"näher am Strand als die Vergleiche": 0.05, "kein Frühstück": -0.03}
    assert round(fair.wert) == 153
    b = modell.bewerten(villa, _angebot("v99", 105), fair, normal=145)
    assert round(b.marktabschlag * 100) == 31 and round(b.eigenabschlag * 100) == 28
    assert b.stufe == "top" and b.stufe_name == "Top-Deal"


def test_ohne_eigenen_preisrueckgang_kein_top_deal():
    villa, andere = _beispiel()
    fair = modell.fairer_preis(villa, modell.vergleichsgruppe(villa, andere))
    # always this cheap: very good price, but no new discount
    assert modell.bewerten(villa, _angebot("v99", 105), fair, normal=110).stufe == "sehr_gut"
    # usually overpriced, now only at market level: no deal
    assert modell.bewerten(villa, _angebot("v99", 150), fair, normal=200).stufe == "fair"
    assert modell.bewerten(villa, _angebot("v99", 180), fair, normal=200).stufe == "teuer"
    assert modell.bewerten(villa, _angebot("v99", 140), fair, normal=None).stufe == "gut"


def test_sehr_gut_nur_vor_fast_allen_vergleichen():
    # a wide market: five of the 16 comparables cost 100 EUR, the median is still 148
    preise = [100, 100, 100, 100, 100, 140, 145, 148, 149, 151, 152, 155, 158, 160, 165, 170]
    andere = [(_villa(i), _angebot(f"v{i}", p)) for i, p in enumerate(preise)]
    villa = _villa(99)
    fair = modell.fairer_preis(villa, modell.vergleichsgruppe(villa, andere))
    assert fair.basis == 148.5 and fair.billiger(110) == 5
    # 26 % below the fair price, but a third of the comparables is cheaper still: a good price, no more
    b = modell.bewerten(villa, _angebot("v99", 110), fair, normal=None)
    assert b.marktabschlag > 0.2 and b.stufe == "gut"
    # below all of them it is very good
    assert modell.bewerten(villa, _angebot("v99", 95), fair, normal=None).stufe == "sehr_gut"


def test_einzelner_billigpreis_zaehlt_nicht():
    # real, Caroline Guest House on 23.12.2026: one site far below all others
    a = Angebot("c", ANREISE, 3, {"Vio.com": 8.0, "Trip.com": 15.0, "Agoda.com": 21.0}, JETZT, quelle="xotelo")
    assert a.ausreisser == ("Vio.com", 8.0) and a.bester == ("Trip.com", 15.0)
    nah = Angebot("d", ANREISE, 3, {"Agoda.com": 17.0, "Booking.com": 20.0}, JETZT, quelle="xotelo")
    assert nah.ausreisser is None and nah.bester == ("Agoda.com", 17.0)
    assert _angebot("e", 50).ausreisser is None and _angebot("e", 50).bester == ("Agoda", 50)


def test_qualitaet_und_euro_schwelle():
    villa, andere = _beispiel()
    schwach = _villa(98, strand_minuten=8, fruehstueck=False, anzahl_bewertungen=4)
    fair = modell.fairer_preis(schwach, modell.vergleichsgruppe(schwach, andere))
    # too few reviews for a top deal, unless the scout has checked it
    assert modell.bewerten(schwach, _angebot("v98", 105), fair, normal=145).stufe == "sehr_gut"
    schwach.geprueft = True
    assert modell.bewerten(schwach, _angebot("v98", 105), fair, normal=145).stufe == "top"
    # simple rooms: 25 % below a fair price of 16 EUR is only 4 EUR a night
    zimmer = [(Unterkunft(f"z{i}", "Zimmer", "ubud", "pension", bewertung=8.8, anzahl_bewertungen=50),
               _angebot(f"z{i}", 16)) for i in range(10)]
    ziel = Unterkunft("z99", "Zimmer", "ubud", "pension", bewertung=8.8, anzahl_bewertungen=50)
    fair = modell.fairer_preis(ziel, modell.vergleichsgruppe(ziel, zimmer))
    assert modell.bewerten(ziel, _angebot("z99", 12), fair, normal=16).stufe == "gut"


def test_vergleichsgruppe_grenzen():
    villa, andere = _beispiel()
    fremd = [(_villa(50 + i, gegend="ubud"), _angebot(f"v{50 + i}", 90)) for i in range(5)]
    gross = [(_villa(60 + i, schlafzimmer=4), _angebot(f"v{60 + i}", 300)) for i in range(5)]
    gruppe = modell.vergleichsgruppe(villa, andere + fremd + gross)
    assert {v.gegend for v, _ in gruppe} == {"pererenan"} and {v.schlafzimmer for v, _ in gruppe} == {2}
    assert modell.fairer_preis(villa, gruppe[:7]) is None  # fewer than 8 comparables
    b = modell.bewerten(villa, _angebot("v99", 105), None, normal=145)
    assert b.stufe == "keine" and b.hinweis.startswith("zu wenige ähnliche Unterkünfte")
    # refundable and non-refundable offers are compared separately
    nicht_erstattbar = [(v, _angebot(v.id, a.bester[1], stornierbar=False)) for v, a in andere]
    assert modell.vergleichsgruppe(villa, nicht_erstattbar, stornierbar=True) == []


def test_bewerte_markt_und_speicher(tmp_path):
    villa, andere = _beispiel()
    speicher = Speicher(str(tmp_path / "test.sqlite"))
    for u, a in andere + [(villa, _angebot("v99", 105))]:
        speicher.unterkunft(u)
        speicher.angebot(a)
    for tag in range(1, 8):  # the villa usually costs 145
        speicher.angebot(Angebot("v99", ANREISE, 3, {"Agoda": 145.0}, JETZT - timedelta(days=tag)))
    speicher.commit()
    ergebnisse = modell.bewerte_markt(speicher.unterkuenfte(), speicher.angebote(JETZT), speicher.historie(JETZT))
    stufe = {e.unterkunft.id: e.bewertung.stufe for e in ergebnisse}
    assert stufe["v99"] == "top" and len(ergebnisse) == 17
    assert speicher.letzter_lauf() == JETZT
    # an answer without a rating does not erase the rating seen before
    speicher.unterkunft(_villa(1, bewertung=None, anzahl_bewertungen=0, pool="gemeinsam"))
    gespeichert = speicher.unterkuenfte()["v1"]
    assert (gespeichert.bewertung, gespeichert.anzahl_bewertungen, gespeichert.pool) == (9.2, 80, "gemeinsam")
    # a field of a newer version in the stored data does not break loading
    speicher.db.execute("UPDATE unterkunft SET daten = json_set(daten, '$.neu', 1) WHERE id = 'v1'")
    assert speicher.unterkuenfte()["v1"].name == "Villa 1"


def test_angaben_von_hand(tmp_path):
    datei = tmp_path / "kuratiert.json"
    datei.write_text(json.dumps({"unterkuenfte": {
        "villa  3": {"luxus": True, "strand_minuten": 4, "_quelle": "Besuch 12/2026"},
        "Villa 7": {"geprueft": True, "pool": "gemeinsam"}}}))
    eintraege = kuratiert.laden(datei)
    neu = kuratiert.anwenden({v.id: v for v in (_villa(3), _villa(7), _villa(8))}, eintraege)
    assert (neu["v3"].segment, neu["v3"].strand_minuten) == ("luxus", 4)
    assert neu["v7"].geprueft and neu["v7"].segment == "komfort"
    assert neu["v8"] == _villa(8)
    assert kuratiert.laden(tmp_path / "fehlt.json") == {}
    for falsch in ({"Villa 1": {"luxus": "ja"}}, {"Villa 1": {"sterne": True}}, {"Villa 1": {"farbe": "rot"}},
                   {"Villa 1": {"pool": "privat"}}):
        datei.write_text(json.dumps({"unterkuenfte": falsch}))
        with pytest.raises(kuratiert.KuratiertFehler):
            kuratiert.laden(datei)


def test_zu_gut_um_wahr_zu_sein():
    villa, andere = _beispiel()
    fair = modell.fairer_preis(villa, modell.vergleichsgruppe(villa, andere))
    b = modell.bewerten(villa, _angebot("v99", 60), fair, None)
    assert b.stufe == "keine" and b.marktabschlag > 0.5 and "unsicher" in b.hinweis
    villa.geprueft = True  # after a scout check the price counts
    assert modell.bewerten(villa, _angebot("v99", 60), fair, None).stufe == "sehr_gut"


def test_zu_gut_von_drei_seiten_bestaetigt():
    villa, andere = _beispiel()
    fair = modell.fairer_preis(villa, modell.vergleichsgruppe(villa, andere))
    drei = Angebot("v99", ANREISE, 3, {"Agoda": 60, "Booking.com": 64, "Expedia": 66, "Klook": 140}, JETZT)
    b = modell.bewerten(villa, drei, fair, None)
    # real at three sites and well reviewed: a good price with a warning, never a deal
    assert b.stufe == "gut" and "3 Buchungsseiten" in b.hinweis and "kleinste Zimmer" in b.hinweis
    zwei = Angebot("v99", ANREISE, 3, {"Agoda": 60, "Booking.com": 64, "Expedia": 90}, JETZT)
    b = modell.bewerten(villa, zwei, fair, None)
    assert b.stufe == "keine" and "2 Buchungsseiten nennen" in b.hinweis
    assert "nur eine Buchungsseite" in modell.bewerten(villa, _angebot("v99", 60), fair, None).hinweis
    neu = _villa(98, strand_minuten=8, fruehstueck=False, anzahl_bewertungen=2)
    b = modell.bewerten(neu, drei, fair, None)
    assert b.stufe == "keine" and "Bewertungen" in b.hinweis


def test_zu_gut_wird_geprueft(tmp_path):
    from fairstay.__main__ import auswahl_pruefen
    villa, andere = _beispiel()
    for u, _ in andere:
        u.quelle = f"tok{u.id}"
    villa.quelle = "tok99"
    unterkuenfte = {u.id: u for u, _ in andere} | {villa.id: villa}
    ergebnisse = modell.bewerte_markt(unterkuenfte, [a for _, a in andere] + [_angebot("v99", 60)], {})
    zu_gut = next(e for e in ergebnisse if e.unterkunft.id == "v99")
    assert zu_gut.bewertung.stufe == "keine"
    # a check names the prices of all sites: the offer too cheap to believe is chosen before good prices
    assert [u.id for u, _ in auswahl_pruefen(ergebnisse, 1, ANREISE)] == ["v99"]


def test_noten_erst_ab_zehn_bewertungen():
    preise = [130, 135, 138, 140, 142, 145, 148, 149, 151, 152]
    andere = [(_villa(i, bewertung=8.6), _angebot(f"v{i}", p)) for i, p in enumerate(preise)]
    viele = modell.fairer_preis(_villa(98, bewertung=10.0), modell.vergleichsgruppe(_villa(98), andere))
    wenige = modell.fairer_preis(_villa(99, bewertung=10.0, anzahl_bewertungen=3),
                                 modell.vergleichsgruppe(_villa(99), andere))
    assert any("bessere Bewertung" in k for k, _ in viele.korrekturen)
    assert not any("Bewertung" in k for k, _ in wenige.korrekturen)
    # comparables with three reviews do not count their 10 either
    neu = [(_villa(i, bewertung=10.0, anzahl_bewertungen=3), a) for (v, a), i in zip(andere, range(10))]
    assert not any("Bewertung" in k for k, _ in
                   modell.fairer_preis(_villa(97, bewertung=8.0), modell.vergleichsgruppe(_villa(97), neu)).korrekturen)


def test_hotels_nach_sternen():
    hotel = _villa(1, art="hotel", pool="gemeinsam", sterne=3, schlafzimmer=1)
    assert hotel.segment == "einfach"
    assert _villa(2, art="hotel", pool="gemeinsam", sterne=4).segment == "komfort"
    assert _villa(3, art="hotel", pool="gemeinsam").segment == "komfort"  # unknown class
    vier = _villa(4, art="hotel", pool="gemeinsam", sterne=4, schlafzimmer=1)
    andere = [(vier, _angebot("v4", 50)),
              (_villa(5, art="hotel", pool="gemeinsam", sterne=5, schlafzimmer=1, luxus=False), _angebot("v5", 90)),
              (_villa(6, art="hotel", pool="gemeinsam", schlafzimmer=1), _angebot("v6", 60))]
    # a 4-star hotel is compared with 5-star (one class apart), never with 2-star or a hotel of unknown class
    zwei = _villa(7, art="hotel", pool="gemeinsam", sterne=2, schlafzimmer=1)
    assert [v.id for v, _ in modell.vergleichsgruppe(vier, andere + [(zwei, _angebot("v7", 20))])] == ["v5"]
    assert "Hotelklasse" in modell.ohne_vergleich(_villa(3, art="hotel", pool="gemeinsam"), _angebot("v3", 60))


def test_serpapi_antwort_lesen():
    # trimmed real response, villa search for Canggu on 19.12.2026
    antwort = json.loads((Path(__file__).parent / "fixtures" / "serpapi-villa-canggu.json").read_text())
    props = {p["name"]: p for p in antwort["properties"]}
    assert len(props) == 18

    def lesen(teil):
        prop = next(p for n, p in props.items() if teil in n)
        return serpapi.unterkunft_aus(prop, "canggu"), serpapi.preise_aus(prop, 3)

    # the unit after " - " wins over Google's "1 bedroom"
    u, (preise, links) = lesen("Casa Alma")
    assert (u.art, u.schlafzimmer, u.pool, u.segment) == ("villa", 3, "eigener", "villa")
    u, _ = lesen("Luxury 2 Bedroom Villa in Canggu - One-Bedroom")
    assert u.schlafzimmer == 1
    u, _ = lesen("Las Casas 2 : 3BR")
    assert (u.schlafzimmer, u.pool) == (3, "eigener")
    # a bungalow room listed as "Entire villa" is no villa
    u, _ = lesen("Calmtree")
    assert (u.art, u.pool, u.segment) == ("hotel", "gemeinsam", "komfort")
    # "Sleeps 6" with "1 bedroom" and 350 sq m
    u, _ = lesen("Keyla")
    assert u.schlafzimmer == 3
    # rating on Google's scale of 5, one price source, link only where it is the same platform
    u, (preise, links) = lesen("Lalasa Villas Canggu - Two-Bedroom")
    assert (u.bewertung, u.anzahl_bewertungen, u.schlafzimmer, u.pool) == (9.9, 8, 2, "eigener")
    assert preise == {"Bluepillow.co.uk": 220.0} and list(links) == ["Bluepillow.co.uk"]
    u, (preise, links) = lesen("Lalasa Villas Canggu")
    assert preise == {"Booking.com": 200.0}
    assert links["Booking.com"].startswith("https://www.booking.com/hotel/id/") and "aid=" not in links["Booking.com"]
    _, (preise, links) = lesen("Villa Helene")
    assert preise == {"Bluepillow.co.uk": 264.0} and links == {}

    # Google's fallback when no source is listed
    prop = dict(props["The Clifton Villas Canggu"])
    del prop["prices"]
    assert serpapi.preise_aus(prop, 3)[0] == {"Google": 141.0}
    p = serpapi.such_parameter("ubud", ANREISE, 3, "villen", "geheim", "CBI=")
    assert p["check_out_date"] == "2026-12-26" and p["vacation_rentals"] == "true" and p["next_page_token"] == "CBI="
    assert "max_price" not in p  # no upper limit: overlapping price bands skewed the comparables
    assert "min_price" not in serpapi.such_parameter("ubud", ANREISE, 3, "hotels", "geheim")


def test_rohantworten_neu_einlesen(tmp_path):
    antwort = json.loads((Path(__file__).parent / "fixtures" / "serpapi-villa-canggu.json").read_text())
    prop = next(p for p in antwort["properties"] if "Casa Alma" in p["name"])
    speicher = Speicher(str(tmp_path / "s.sqlite"))
    alt = serpapi.unterkunft_aus(prop, "canggu")
    alt.schlafzimmer, alt.luxus = 1, True  # what an older parser stored
    speicher.unterkunft(alt)
    ordner = tmp_path / "roh" / "2026-12-20"
    ordner.mkdir(parents=True)
    (ordner / "canggu-2026-12-22-villa.json").write_text(json.dumps(antwort))
    (ordner / "notizen.json").write_text("{}")
    assert serpapi.einlesen(tmp_path / "roh", speicher) == 1  # only accommodations stored before
    u = speicher.unterkuenfte()[alt.id]
    assert (u.schlafzimmer, u.luxus, u.segment) == (3, False, "villa")


def test_echte_antwort_bewerten():
    antwort = json.loads((Path(__file__).parent / "fixtures" / "serpapi-villa-canggu.json").read_text())
    unterkuenfte, angebote = {}, []
    for prop in antwort["properties"]:
        u = serpapi.unterkunft_aus(prop, "canggu")
        preise, links = serpapi.preise_aus(prop, 3)
        unterkuenfte[u.id] = u
        angebote.append(Angebot(u.id, ANREISE, 3, preise, JETZT, links=links))
    ergebnisse = {e.unterkunft.name: e.bewertung for e in bewerte_markt(unterkuenfte, angebote, {})}
    assert len(ergebnisse) == 18
    # the bungalow at 75 EUR is no longer compared with whole villas
    assert ergebnisse["The Calmtree Bungalows - Deluxe Double Bungalow"].stufe == "keine"
    # without price history there is no top deal
    assert not any(b.stufe == "top" for b in ergebnisse.values())


def test_sammeln_ueberspringt_fehler(tmp_path):
    speicher = Speicher(str(tmp_path / "s.sqlite"))
    aufrufe = []

    def abruf(params):
        aufrufe.append(params)
        if len(aufrufe) == 1:
            raise TimeoutError()
        seite = 2 if params.get("next_page_token") else 1
        return {"properties": [{"name": f"Homestay Beispiel {seite}", "overall_rating": 4.5, "reviews": 30,
                                "rate_per_night": {"extracted_lowest": 20}}],
                "serpapi_pagination": {} if seite == 2 else {"next_page_token": "CBI="}}

    meldungen = []
    anzahl = serpapi.sammeln("k", speicher, JETZT, ["ubud"], abruf, meldungen.append)
    # the failed first page skips that search; every other search fetches both pages
    suchen = len(serpapi.ANREISE_TAGE) * len(serpapi.SUCHEN)
    assert len(aufrufe) == 2 * suchen - 1 and anzahl == len(aufrufe) - 1
    assert sum(1 for a in aufrufe if a.get("next_page_token") == "CBI=") == suchen - 1
    assert meldungen == [f"ubud-{JETZT.date()}-hotels-1: TimeoutError"]
    assert all("geheim" not in m for m in meldungen)


def test_demo_seite_baut(tmp_path):
    from fairstay.__main__ import main
    main(["demo", "--db", str(tmp_path / "d.sqlite"), "--ausgabe", str(tmp_path / "seite")])
    html = (tmp_path / "seite" / "index.html").read_text(encoding="utf-8")
    daten = _seiten_daten(html)
    assert daten["demo"] is True and daten["angebote"] and "Top-Deal" in html and "</script>" in html
    assert any(a["s"] == "top" for a in daten["angebote"])


def _seiten_daten(html):
    teil = html.split('<script id="daten" type="application/json">', 1)[1].split("</script>", 1)[0]
    return json.loads(teil)


def _seiten_angebote(daten):
    """The stored offers of the page by property id."""
    return {daten["orte"][a["o"]]["id"]: a for a in daten["angebote"]}


def test_webseite_daten_und_sicherheit():
    from fairstay import seite
    villa, andere = _beispiel()
    villa.name = "Villa </script><img src=x onerror=alert(1)> - Two-Bedroom Villa"
    angebote = [a for _, a in andere] + [
        Angebot("v99", ANREISE, 3, {"Booking.com": 105.0, "Agoda": 110.0}, JETZT,
                links={"Agoda": "javascript:alert(1)", "Booking.com": "https://www.booking.com/searchresults.html?ss=x"})]
    ergebnisse = modell.bewerte_markt({u.id: u for u, _ in andere} | {"v99": villa}, angebote, {})
    html = seite.bauen(ergebnisse, JETZT, demo=False, booking_aid="123456", live_url="https://live.example.test/")
    assert "<" not in html.split('<script id="daten" type="application/json">', 1)[1].split("</script>", 1)[0]
    daten = _seiten_daten(html)
    assert daten["live"] == "https://live.example.test" and daten["partner"] == {"booking": "123456", "tp": ""}
    assert daten["stand"] == "2026-12-19T08:00" and daten["demo"] is False
    # every area with its island part and centre (the trip planner's transfer guide needs it)
    gg = {g[0]: g for g in daten["gegenden"]}
    assert len(gg) >= 35 and all(len(g) == 5 and g[3] and len(g[4]) == 2 for g in gg.values())
    assert gg["ubud"][4] == [-8.507, 115.263]
    # the guide for every area: interests from the fixed list, best months, a hint and a text
    assert daten["interessen"][0] == "surfen" and set(daten["ratgeber"]) == set(gg)
    for passt, monate, wann, text in daten["ratgeber"].values():
        assert passt and set(passt) <= set(daten["interessen"]) and len(set(passt)) == len(passt)
        assert monate and all(1 <= m <= 12 for m in monate) and len(wann) > 30 and len(text) > 60
    assert daten["ratgeber"]["kintamani"][1] == [5, 6, 7, 8, 9] and "surfen" in daten["ratgeber"]["uluwatu"][0]
    ort = next(o for o in daten["orte"] if o["id"] == "v99")
    assert ort["name"] == villa.name and ort["sz"] == 2 and ort["pool"] == "eigener" and ort["seg"] == "villa"
    a = _seiten_angebote(daten)["v99"]
    assert a["s"] == "sehr_gut" and a["preis"] == 105 and a["an"] == "2026-12-23" and a["n"] == 3
    # a javascript: link is dropped, a search page is no link to the property
    assert a["p"] == [["Booking.com", 105.0, ""], ["Agoda", 110.0, ""]]
    # comparables are numbers into the catalog, sorted by price
    namen = [daten["orte"][nr]["name"] for nr, _ in a["vg"]]
    assert len(namen) == 16 and namen[0] == "Villa 0" and [p for _, p in a["vg"]] == sorted(p for _, p in a["vg"])
    assert a["fair"] and a["korr"] and a["billiger"] == 0
    assert "sponsored noopener" in html
    assert daten["impressum"] == []
    mit = _seiten_daten(seite.bauen(ergebnisse, JETZT, demo=False, impressum="Erika Muster\n\n Musterweg 1 \n<b>12345 Ort</b>\n"))
    assert mit["impressum"] == ["Erika Muster", "Musterweg 1", "<b>12345 Ort</b>"]  # text only, "<" escaped in the JSON
    ohne = seite.bauen(ergebnisse, JETZT, demo=False, live_url="http://unsicher.example")
    assert "aid=" not in ohne and "nofollow noopener" in ohne
    assert _seiten_daten(ohne)["live"] == "" and _seiten_daten(ohne)["partner"]["booking"] == ""  # only https
    # the scripts are inlined and the markers replaced
    assert "{{" not in ohne.replace("{{DATEN}}", "") and "const FairBewertung" in ohne and "const FairLinks" in ohne


def test_schluessel_landet_nirgends(tmp_path):
    antwort = {"search_parameters": {"engine": "google_hotels", "api_key": "geheim123"},
               "search_metadata": {"json_endpoint": "https://serpapi.com/x.json?api_key=geheim123"},
               "properties": [{"name": "Villa geheim123"}]}
    sauber = serpapi.entschaerfen(antwort, "geheim123")
    assert "geheim123" not in str(sauber) and "api_key" not in sauber["search_parameters"]
    serpapi.roh_speichern(tmp_path, JETZT, "probe", antwort, "geheim123")
    datei = tmp_path / "2026-12-19" / "probe.json"
    assert "geheim123" not in datei.read_text(encoding="utf-8")


def test_kleiner_lauf_rohdaten_und_fehlerantwort(tmp_path):
    speicher = Speicher(str(tmp_path / "k.sqlite"))
    alt = tmp_path / "roh" / "2026-11-01"
    alt.mkdir(parents=True)
    (alt / "x.json").write_text("{}")

    def abruf(params):
        if params["check_in_date"] == "2026-12-22":
            return {"error": "Your account has run out of searches."}
        return {"properties": [{"name": "Homestay Beispiel", "rate_per_night": {"extracted_lowest": 20}}]}

    meldungen = []
    anzahl = serpapi.sammeln("k", speicher, JETZT, ["canggu"], abruf, meldungen.append,
                             anreise_tage=(0, 3), roh=tmp_path / "roh")
    assert anzahl == 2  # one page each: the answers have no next page
    assert meldungen == [f"canggu-2026-12-22-{s}-1: Your account has run out of searches." for s in ("hotels", "villen")]
    assert len(list((tmp_path / "roh" / "2026-12-19").iterdir())) == 4
    assert not alt.exists()  # raw answers older than 14 days are deleted


def test_details_lesen():
    antwort = {"featured_prices": [{"source": "Agoda", "link": "https://www.google.com/travel/clk?pc=1",
                                    "rate_per_night": {"extracted_lowest": 120}}],
               "prices": [{"source": "Agoda", "link": "https://www.google.com/travel/clk?pc=2",
                           "rate_per_night": {"extracted_lowest": 110}},
                          {"source": "Booking.com", "link": "javascript:alert(1)", "total_rate": {"extracted_lowest": 360}},
                          {"source": "Ohne Preis"}]}
    verfuegbar, preise, links = serpapi.details_aus(antwort, 3)
    assert verfuegbar and preise == {"Agoda": 110.0, "Booking.com": 120.0}
    assert links == {"Agoda": "https://www.google.com/travel/clk?pc=2"}  # Google's link kept whole, javascript: dropped
    assert serpapi.details_aus({"prices": []}, 3) == (False, {}, {})
    assert serpapi.details_aus({"error": "Google Hotels hasn't returned any results."}, 3)[0] is None


def test_pruefen_und_auswahl(tmp_path):
    from fairstay.__main__ import auswahl_pruefen
    villa, andere = _beispiel()
    villa.quelle = "tok99"
    for u, _ in andere:
        u.quelle = f"tok{u.id}"
    speicher = Speicher(str(tmp_path / "p.sqlite"))
    angebote = [a for _, a in andere] + [_angebot("v99", 105), _angebot("v1", 80)]
    for u, _ in andere + [(villa, None)]:
        speicher.unterkunft(u)
    for a in angebote:
        speicher.angebot(a)
    speicher.commit()
    ergebnisse = modell.bewerte_markt(speicher.unterkuenfte(), speicher.angebote(JETZT), {})
    # best first, one per accommodation, nothing with arrival in the past
    auswahl = auswahl_pruefen(ergebnisse, 5, ANREISE)
    assert [u.id for u, _ in auswahl][:2] == ["v1", "v99"] and len({u.id for u, _ in auswahl}) == len(auswahl)
    assert auswahl_pruefen(ergebnisse, 5, ANREISE + timedelta(days=1)) == []

    def abruf(params):
        assert params["property_token"] in ("tokv1", "tok99") and params["check_in_date"] == "2026-12-23"
        if params["property_token"] == "tokv1":
            return {"prices": []}  # sold out
        return {"prices": [{"source": "Agoda", "link": "https://www.google.com/travel/clk?x=1",
                            "rate_per_night": {"extracted_lowest": 99}}]}

    meldungen = []
    assert serpapi.pruefen("geheim", speicher, auswahl[:2], JETZT, abruf, meldungen.append, tmp_path / "roh") == 2
    neu = {a.unterkunft_id: a for a in speicher.angebote(JETZT)}
    assert neu["v99"].verfuegbar and neu["v99"].preise == {"Agoda": 99.0} and neu["v99"].geprueft_um == JETZT
    assert neu["v1"].verfuegbar is False and neu["v1"].preise == {"Agoda": 80}  # the list price stays as history
    assert len(list((tmp_path / "roh" / "2026-12-19").glob("details-*.json"))) == 2
    # checked offers are not chosen again
    ergebnisse = modell.bewerte_markt(speicher.unterkuenfte(), speicher.angebote(JETZT), {})
    assert {u.id for u, _ in auswahl_pruefen(ergebnisse, 5, ANREISE)} & {"v1", "v99"} == set()

    from fairstay import seite
    daten = _seiten_daten(seite.bauen(ergebnisse, JETZT, demo=False))
    angebote = _seiten_angebote(daten)
    assert angebote["v1"]["v"] is False  # sold out: the page hides it for these dates
    assert angebote["v99"]["v"] is True and angebote["v99"]["vt"] == "2026-12-19T08:00"
    # a checked offer keeps Google's link to the property per site
    assert angebote["v99"]["p"] == [["Agoda", 99.0, "https://www.google.com/travel/clk?x=1"]]
    assert next(o for o in daten["orte"] if o["id"] == "v99")["g"] == "tok99"  # its page at Google Hotels


def test_alte_datenbank_bekommt_neue_spalten(tmp_path):
    import sqlite3
    pfad = tmp_path / "alt.sqlite"
    db = sqlite3.connect(pfad)
    db.executescript("""CREATE TABLE angebot (unterkunft_id TEXT NOT NULL, abgefragt TEXT NOT NULL, anreise TEXT NOT NULL,
        naechte INTEGER NOT NULL, preise TEXT NOT NULL, links TEXT NOT NULL DEFAULT '{}', stornierbar INTEGER,
        PRIMARY KEY (unterkunft_id, abgefragt, anreise, naechte));
        INSERT INTO angebot VALUES ('v1', '2026-12-19T08:00', '2026-12-23', 3, '{"Agoda": 80}', '{}', NULL);""")
    db.commit()
    db.close()
    a = Speicher(str(pfad)).angebote(JETZT)[0]
    assert a.preise == {"Agoda": 80} and a.verfuegbar is None and a.geprueft_um is None


def test_links_aus_der_liste_nur_zur_unterkunft():
    from fairstay import seite
    assert seite.unterkunftslink("https://www.bluepillow.com/search/5943?dest=bali") == ""
    assert seite.unterkunftslink("https://www.booking.com/hotel/id/aberu-villas.en-gb.html").startswith("https://")
    assert seite.unterkunftslink("javascript:alert(1)") == ""


def test_lauf_pruefen_meldet_fehlende_quellen(tmp_path, capsys):
    from fairstay.__main__ import lauf_pruefen, main
    pfad = tmp_path / "l.sqlite"
    s = Speicher(str(pfad))
    villa, andere = _beispiel()
    for u, a in andere[:3]:
        s.unterkunft(u)
        s.angebot(a)
    s.angebot(Angebot("v1", ANREISE, 3, {"Agoda": 90}, JETZT - timedelta(days=1)))  # an earlier run
    s.commit()
    zeilen, fehlen = lauf_pruefen(s, JETZT - timedelta(minutes=30), ["google", "xotelo"])
    s.close()
    assert zeilen == ["Google Hotels: 3 Preise"] and fehlen == ["xotelo"]
    bericht = tmp_path / "summary.md"
    seit = (JETZT - timedelta(minutes=30)).isoformat(timespec="minutes")
    with pytest.raises(SystemExit) as ende:
        main(["lauf", "--db", str(pfad), "--seit", seit, "--erwartet", "google,xotelo", "--zusammenfassung",
              str(bericht)])
    assert ende.value.code == 1 and "::error::Xotelo" in capsys.readouterr().out
    assert "**Xotelo: nichts**" in bericht.read_text()
    # a source that only warns does not fail the run
    with pytest.raises(SystemExit) as ende:
        main(["lauf", "--db", str(pfad), "--seit", seit, "--erwartet", "google", "--nur-warnen", "fluege-google"])
    assert ende.value.code == 0 and "::warning::Google Flights" in capsys.readouterr().out


def test_seite_mit_karte_und_barometer():
    from fairstay import seite
    villa, andere = _beispiel()
    villa = Unterkunft(**{**villa.__dict__, "lat": -8.6431, "lon": 115.1286})
    weit = _villa(98, lat=-6.93, lon=107.62)  # TripAdvisor put a Canggu stay into Java
    unterkuenfte = {u.id: u for u, _ in andere} | {villa.id: villa, weit.id: weit}
    ergebnisse = bewerte_markt(unterkuenfte, [a for _, a in andere] + [_angebot("v99", 105), _angebot("v98", 140)], {})
    kueste = [[[-8.70, 115.10], [-8.60, 115.10], [-8.60, 115.20]]]
    html = seite.bauen(ergebnisse, JETZT, demo=False, kueste=kueste)
    daten = _seiten_daten(html)
    orte = {o["id"]: o for o in daten["orte"]}
    assert daten["kueste"] == kueste and daten["rahmen"] == list(seite.KARTE)
    assert orte["v99"]["lat"] == -8.6431 and "lat" not in orte["v98"]  # outside the map: not drawn
    assert orte["v99"]["strand"] == 8 and "fr" not in orte["v99"]
    # the page draws the search, the barometer and the map from these fields
    for teil in ("function barometer(", "function lagekarte(", 'id="h-budget"', 'id="h-strand"', 'id="dlg-datum"', 'id="dlg-detail"', 'id="dlg-filter"',
                 'id="dlg-gaeste"', 'id="dlg-reisende"', 'id="f-klasse"'):
        assert teil in html
    # a stay far outside its area loses its coordinates before the beach and the match
    from fairstay import modell as m
    assert not m.lage_plausibel(weit) and m.lage_plausibel(villa) and m.lage_plausibel(_villa(1))


def test_eigen_bewerten_mit_eigenen_frueheren_preisen():
    """Without a fair price, an offer is rated against its own earlier prices, the season taken out."""
    hotel = Unterkunft(id="ta-1", name="Hotel ohne Sterne", gegend="ubud", art="hotel")
    tage = [date(2027, 1, 5) + timedelta(days=7 * i) for i in range(4)]
    saison = {tage[0]: 1.0, tage[1]: 1.2, tage[2]: 1.0, tage[3]: 0.8}
    # 50 EUR usual price, seen at three arrivals and scaled by the season
    frueher = [Angebot("ta-1", t, 3, {"Agoda": 50 * saison[t]}, JETZT - timedelta(days=d), quelle="xotelo")
               for d in (1, 2) for t in tage[:3]]

    def ergebnis(preis, tag=tage[3], **kw):
        b = modell.Bewertung("keine", "Agoda", preis, None, None, None, None, "Hotelklasse noch unbekannt")
        return modell.Ergebnis(hotel, Angebot("ta-1", tag, 3, {"Agoda": preis}, JETZT, quelle="xotelo", **kw), b, [])

    # usual price at the last arrival: 50 x 0.8 = 40 EUR
    gut = modell.eigen_bewerten(ergebnis(30), frueher, saison).bewertung
    assert gut.stufe == "gut" and gut.normalpreis == pytest.approx(40) and gut.eigenabschlag == pytest.approx(0.25)
    assert gut.fair is None and gut.marktabschlag is None and "6 früheren Preisen" in gut.hinweis
    assert modell.eigen_bewerten(ergebnis(39), frueher, saison).bewertung.stufe == "fair"
    assert modell.eigen_bewerten(ergebnis(50), frueher, saison).bewertung.stufe == "teuer"
    # between fair and good: still unrated, but the usual price is kept
    mitte = modell.eigen_bewerten(ergebnis(34), frueher, saison).bewertung
    assert mitte.stufe == "keine" and mitte.eigenabschlag == pytest.approx(0.15)
    # too little history: five prices, but at two arrival days only
    zwei_tage = [a for a in frueher if a.anreise != tage[2]] + [replace(frueher[0], abgefragt=JETZT - timedelta(days=3))]
    assert len(zwei_tage) == 5
    assert modell.eigen_bewerten(ergebnis(30), zwei_tage, saison).bewertung.stufe == "keine"
    assert modell.eigen_bewerten(ergebnis(30), frueher[:4], saison).bewertung.stufe == "keine"
    # other nights do not count, and an arrival outside the season index is not rated
    anders = [Angebot(a.unterkunft_id, a.anreise, 5, a.preise, a.abgefragt) for a in frueher]
    assert modell.eigen_bewerten(ergebnis(30), anders, saison).bewertung.stufe == "keine"
    assert modell.eigen_bewerten(ergebnis(30, tag=tage[3] + timedelta(days=10)), frueher, saison).bewertung.stufe == "keine"
    # a rating against comparables stays as it is
    e = ergebnis(30)
    e.bewertung = modell.Bewertung("fair", "Agoda", 30, object(), 31, 0.03, None)
    assert modell.eigen_bewerten(e, frueher, saison) is e


def test_lage_klaeren():
    """A point far outside the stay's area: the name decides, then the point, else the point is dropped."""
    def u(name, gegend, lat, lon):
        return Unterkunft(id="ta-1", name=name, gegend=gegend, art="hotel", lat=lat, lon=lon)

    # in its area: unchanged
    ok = u("Hotel Canggu", "canggu", -8.65, 115.14)
    assert modell.lage_klaeren(ok) is ok
    # overlapping lists: the list of Tanah Lot holds a hotel at Jatiluwih, the point decides
    assert modell.gegend_aus_lage(-8.40, 115.13) == "jatiluwih"
    assert modell.lage_klaeren(u("Hotel Batukaru", "tanahlot", -8.40, 115.13)).gegend == "jatiluwih"
    # the name names an area and the point lies there
    neu = modell.lage_klaeren(u("Secret Garden Bingin", "karangasem", -8.8083, 115.1154))
    assert neu.gegend == "bingin" and neu.lat == -8.8083
    # the name names the list's area, the point is elsewhere: the point is wrong
    neu = modell.lage_klaeren(u("Villa Shanti Canggu", "canggu", -8.1272, 115.0905))
    assert neu.gegend == "canggu" and neu.lat is None and neu.lon is None
    # far off Bali without a name: the list's area, without the point
    neu = modell.lage_klaeren(u("Batan Nyuh", "gianyar", -8.4443, 0.0))
    assert neu.gegend == "gianyar" and neu.lat is None
    # Kuta on Lombok in the list of Kuta on Bali: left out
    assert modell.lage_klaeren(u("Cocoon Reserve", "kuta", -8.8839, 116.2668)) is None
    assert modell.lage_klaeren(u("Kumbara Oasis Lombok", "kuta", -7.0, 110.0)) is None
    # a stay without a point stays
    assert modell.lage_klaeren(u("Gili Villa", "canggu", None, None)).gegend == "canggu"


def test_ratgeber_fuer_jede_gegend():
    from fairstay import gegenden
    assert set(gegenden.RATGEBER) == set(gegenden.NACH_ID)
    for id, r in gegenden.RATGEBER.items():
        assert r.passt and set(r.passt) <= set(gegenden.INTERESSEN), id
        assert r.monate == tuple(sorted(set(r.monate))) and all(1 <= m <= 12 for m in r.monate), id
        # plain text for textContent, short enough for a card
        for s in (r.wann, r.text):
            assert "<" not in s and "\n" not in s and len(s) <= 320, id
    # every interest leads somewhere
    assert {i for r in gegenden.RATGEBER.values() for i in r.passt} == set(gegenden.INTERESSEN)
