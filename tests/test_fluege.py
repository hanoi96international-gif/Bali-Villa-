import json
from datetime import date, datetime, timedelta
from pathlib import Path

from fairstay import flugdaten, fluege, seite
from fairstay.fluege import Flug
from fairstay.speicher import Speicher

FIXTURES = Path(__file__).parent / "fixtures"
JETZT = datetime(2026, 12, 20, 22, 30)
HIN = date(2027, 1, 12)


def _flug(tag, preis, von="FRA", naechte=14, umstiege=1, airline="TK", dauer=None, abgefragt=JETZT, **kw):
    hin = HIN + timedelta(days=tag)
    return Flug(von, "DPS", hin, hin + timedelta(days=naechte), preis, abgefragt, airline, umstiege, dauer, **kw)


def _markt():
    """12 similar fares around a median of 800 EUR."""
    preise = [700, 720, 740, 760, 780, 790, 810, 820, 840, 860, 880, 900]
    return [_flug(i - 6, p, airline=f"X{i}") for i, p in enumerate(preise)]


def test_fairer_flugpreis_und_stufen():
    markt = _markt()
    ziel = _flug(0, 600, airline="QR")
    gruppe = fluege.vergleichsgruppe(ziel, markt + [ziel])
    assert len(gruppe) == 12 and ziel not in gruppe
    fair = fluege.fairer_preis(ziel, gruppe)
    assert fair.basis == 800 and fair.korrekturen == []
    # 25 % and 200 EUR below: very good; a top deal only if also below the usual price of this trip
    assert fluege.bewerten(ziel, fair, normal=None).stufe == "sehr_gut"
    assert fluege.bewerten(ziel, fair, normal=780).stufe == "top"
    assert fluege.bewerten(ziel, fair, normal=650).stufe == "sehr_gut"
    assert fluege.bewerten(_flug(0, 760), fair, None).stufe == "gut"
    assert fluege.bewerten(_flug(0, 820), fair, None).stufe == "fair"
    assert fluege.bewerten(_flug(0, 900), fair, None).stufe == "teuer"
    # far below everything: most likely a stale or broken fare
    zu_gut = fluege.bewerten(_flug(0, 400), fair, normal=800)
    assert zu_gut.stufe == "keine" and "veraltet" in zu_gut.hinweis


def test_vergleiche_nur_aehnliche_fluege():
    ziel = _flug(0, 600)
    andere = [
        _flug(11, 500),  # leaves 11 days later
        _flug(0, 500, von="MUC"),  # other airport
        _flug(0, 500, naechte=21),  # stays a week longer
        _flug(0, 500, umstiege=3),  # two stops more
        Flug("FRA", "DPS", HIN, None, 400, JETZT, "TK", 1),  # one way
        _flug(0, 600),  # the same fare seen again
    ]
    assert fluege.vergleichsgruppe(ziel, andere) == []
    passend = [_flug(9, 700), _flug(0, 700, naechte=17), _flug(0, 700, umstiege=2), _flug(0, 700, umstiege=None)]
    assert len(fluege.vergleichsgruppe(ziel, passend)) == 4
    # zu wenige Vergleiche
    assert fluege.fairer_preis(ziel, passend) is None
    assert fluege.bewerten(ziel, None, None).stufe == "keine"


def test_reisezeit_korrigiert_den_fairen_preis():
    markt = [_flug(i - 4, 800, airline=f"X{i}", dauer=20 * 60) for i in range(9)]
    schnell = _flug(0, 800, airline="SQ", dauer=16 * 60)
    fair = fluege.fairer_preis(schnell, fluege.vergleichsgruppe(schnell, markt))
    assert fair.korrekturen == [("4 Std. kürzer unterwegs als die Vergleiche", 0.06)]
    assert round(fair.wert) == 848


def test_ueblicher_preis_und_markt_der_letzten_tage():
    frueher = [_flug(d % 3, 900 - d, abgefragt=JETZT - timedelta(days=d)) for d in range(1, 9)]
    ziel = _flug(0, 640)
    normal, verlauf = fluege.normalpreis(ziel, frueher)
    assert len(verlauf) == 8 and normal == 895.5
    # the market: today's fares and the latest sighting of the others of the last 7 days
    # the market: today's fares and the latest sighting of every other fare of the last 7 days; the fare of
    # today's trip seen earlier is today's fare, so it is not there twice
    markt = fluege.markt([ziel], frueher, JETZT)
    assert markt[0] is ziel and sorted(f.preis for f in markt[1:]) == [898, 899]
    ergebnisse = fluege.bewerte_fluege([ziel] + _markt(), frueher, JETZT)
    ziel_ergebnis = next(e for e in ergebnisse if e.flug is ziel)
    assert ziel_ergebnis.bewertung.stufe == "top" and ziel_ergebnis.bewertung.normalpreis == 895.5


def test_speicher_fluege(tmp_path):
    s = Speicher(str(tmp_path / "f.sqlite"))
    f = _flug(0, 712.5, dauer=1105, quelle="aviasales", link="https://www.aviasales.com/search/X",
              gefunden=JETZT - timedelta(hours=5))
    g = _flug(1, 700, umstiege=None, airline="", quelle="google")
    s.flug(f)
    s.flug(g)
    s.flug(g)  # the same fare in the same run is kept once
    s.commit()
    assert s.letzter_fluglauf() == JETZT
    gelesen = sorted(s.fluege(JETZT - timedelta(hours=1)), key=lambda x: x.hin)
    assert gelesen == [f, g]
    assert s.fluege(JETZT - timedelta(days=9), JETZT) == []


def test_google_preiskalender_lesen():
    antwort = json.loads((FIXTURES / "serpapi-flights-calendar.json").read_text())  # real, shortened
    fl = flugdaten.kalender_aus(antwort, "FRA", "DPS", JETZT)
    # real answer of 20.12.2026: Christmas departures at about 1,800 EUR, early January 728 (low_price)
    assert [(f.hin, f.zurueck, f.preis) for f in fl] == [
        (date(2026, 12, 21), date(2027, 1, 4), 1804), (date(2026, 12, 22), date(2027, 1, 5), 1818),
        (date(2026, 12, 23), date(2027, 1, 6), 1971), (date(2027, 1, 5), date(2027, 1, 19), 728)]
    assert all(f.quelle == "google" and f.umstiege is None for f in fl)
    kaputt = {"prices": [{"outbound_date": "2027-01-02", "return_date": "2027-01-16"},  # no price
                         {"outbound_date": "kein Datum", "price": 700},
                         {"outbound_date": "2027-01-03", "return_date": "2027-01-17", "price": True},
                         {"outbound_date": "2027-01-04", "return_date": "2027-01-18", "price": 0},
                         {"outbound_date": "2027-01-05", "return_date": "2027-01-19", "price": 700,
                          "has_no_flights": True}]}
    assert flugdaten.kalender_aus(kaputt, "FRA", "DPS", JETZT) == []
    leer = json.loads((FIXTURES / "serpapi-flights-calendar-leer.json").read_text())  # real: MUC, nothing
    assert flugdaten.kalender_aus(leer, "MUC", "DPS", JETZT) == [] and "results" in leer["error"]
    p = flugdaten.kalender_parameter("FRA", date(2026, 12, 21), "geheim")
    assert p["engine"] == "google_flights_calendar" and p["round_trip_days"] == 14 and p["type"] == 1


def test_aviasales_lesen():
    antwort = json.loads((FIXTURES / "aviasales-prices-for-dates.json").read_text())
    fl = flugdaten.aviasales_aus(antwort, JETZT)
    # one way, 74 nights and a price that is no number are left out
    assert [(f.hin, f.naechte, f.preis, f.airline, f.umstiege) for f in fl] == [
        (date(2027, 1, 12), 14, 712, "TK", 1), (date(2027, 1, 14), 16, 655, "QR", 2)]
    assert fl[0].dauer == 1105 and fl[0].link.startswith("https://www.aviasales.com/search/FRA1201DPS26011")
    assert flugdaten.aviasales_aus({"success": False, "error": "x"}, JETZT) == []
    assert flugdaten.aviasales_link("javascript:alert(1)") == ""


def test_fluege_sammeln_ohne_schluessel_in_daten(tmp_path):
    kalender = json.loads((FIXTURES / "serpapi-flights-calendar.json").read_text())
    leer = json.loads((FIXTURES / "serpapi-flights-calendar-leer.json").read_text())
    gefragt = []

    def abruf(url, params):
        gefragt.append((url, dict(params)))
        if params["departure_id"] == "MUC":
            raise RuntimeError("kaputt geheim123")
        if params["departure_id"] == "HAM":
            return dict(leer, search_parameters=dict(params))
        return dict(kalender, search_parameters=dict(params))

    s = Speicher(str(tmp_path / "f.sqlite"))
    meldungen = []
    anzahl = flugdaten.sammeln(s, ["FRA", "MUC", "HAM"], "google", "geheim123", jetzt=JETZT, abruf=abruf,
                               protokoll=meldungen.append, roh=tmp_path / "roh", laengen={"FRA": 10})
    assert anzahl == 4 and len(gefragt) == 3
    assert any("MUC" in m and "***" in m for m in meldungen)
    assert any(m.startswith("flug-google-HAM-DPS") and "results" in m for m in meldungen)
    tage = {p["departure_id"]: p["round_trip_days"] for _, p in gefragt}
    assert tage == {"FRA": 10, "MUC": flugdaten.REISETAGE, "HAM": flugdaten.REISETAGE}
    # the store notes each calendar that was answered, an empty one too; a failed request is no answer
    assert [(v, t, p) for v, _, t, _, p in s.flugsuchen()] == [("FRA", 10, 4), ("HAM", 14, 0)]
    for datei in (tmp_path / "roh").rglob("*.json"):
        assert "geheim123" not in datei.read_text()


def test_flugsuchen_planen():
    heute = date(2026, 12, 24)
    # never asked first: per airport the single flights there and back (every pair of days), in the order given
    assert flugdaten.planen(["FRA", "BER"], 3, [], heute) == [("FRA", "DPS", 0), ("DPS", "FRA", 0), ("BER", "DPS", 0)]
    # then the one asked longest ago; round trips count as half as old (single flights come twice as often)
    suchen = [("FRA", "DPS", 0, date(2026, 12, 20), 60), ("DPS", "FRA", 0, date(2026, 12, 20), 60),
              ("FRA", "DPS", 14, date(2026, 12, 16), 40)]
    assert flugdaten.planen(["FRA"], 3, suchen, heute) == [("FRA", "DPS", 0), ("DPS", "FRA", 0), ("FRA", "DPS", 10)]
    frisch = [("FRA", "DPS", 0, date(2026, 12, 22), 60), ("DPS", "FRA", 0, date(2026, 12, 22), 60),
              ("FRA", "DPS", 14, date(2026, 12, 10), 40)]
    assert flugdaten.planen(["FRA"], 1, frisch, heute) == [("FRA", "DPS", 10)]
    # every length of the round, 14 nights twice
    verlauf, plan = [], []
    for i in range(len(flugdaten.ZYKLUS)):
        tag = heute + timedelta(days=i)
        for von, nach, tage in flugdaten.planen(["FRA"], 3, verlauf, tag):
            verlauf.append((von, nach, tage, tag, 30))
            if tage:
                plan.append(tage)
    assert plan == list(flugdaten.ZYKLUS) and plan.count(14) == 2 and set(plan) == {7, 10, 12, 14, 17, 21, 28}
    # not twice a day, and other destinations do not count
    assert flugdaten.planen(["FRA"], 3, verlauf, tag) == []
    assert flugdaten.planen(["FRA"], 1, [("FRA", "SIN", 14, heute, 9)], heute) == [("FRA", "DPS", 0)]
    # two empty calendars in a row: that one rests three weeks, then it is asked again
    leer = [("MUC", "DPS", 0, date(2026, 12, 20), 0), ("MUC", "DPS", 0, date(2026, 12, 23), 0)]
    assert flugdaten.planen(["MUC"], 3, leer, heute) == [("DPS", "MUC", 0), ("MUC", "DPS", 14)]
    assert flugdaten.planen(["MUC"], 1, leer, date(2027, 1, 13)) == [("DPS", "MUC", 0)]
    assert ("MUC", "DPS", 0) in flugdaten.planen(["MUC"], 3, leer, date(2027, 1, 13))


def test_einfache_fluege_sammeln(tmp_path):
    """Single flights there and back: SerpApi type 2 with a long window, stored with from and to."""
    gefragt = []

    def abruf(url, params):
        gefragt.append(dict(params))
        tag = date(2026, 12, 25) if params["departure_id"] == "FRA" else date(2027, 1, 20)
        return {"prices": [{"outbound_date": tag.isoformat(), "return_date": "", "price": 455},
                           {"outbound_date": (tag + timedelta(days=1)).isoformat(), "price": 470}]}

    s = Speicher(str(tmp_path / "f.sqlite"))
    n = flugdaten.sammeln(s, [], "google", "k", jetzt=JETZT, abruf=abruf, protokoll=print, heute=date(2026, 12, 22),
                          aufgaben=[("FRA", "DPS", 0), ("DPS", "FRA", 0), ("FRA", "DPS", 21)])
    assert n == 6 and [p["type"] for p in gefragt] == [2, 2, 1]
    assert "round_trip_days" not in gefragt[0] and gefragt[2]["round_trip_days"] == 21
    assert gefragt[0]["date_range_start"] == "2026-12-23"
    assert gefragt[0]["date_range_end"] == (date(2026, 12, 23) + timedelta(days=flugdaten.KALENDER_TAGE)).isoformat()
    weg = {(f.von, f.nach, f.hin, f.zurueck) for f in s.fluege(JETZT - timedelta(hours=1))}
    assert ("FRA", "DPS", date(2026, 12, 25), None) in weg and ("DPS", "FRA", date(2027, 1, 20), None) in weg
    assert [(v, z, t) for v, z, t, _, _ in s.flugsuchen()] == [("DPS", "FRA", 0), ("FRA", "DPS", 0), ("FRA", "DPS", 21)]
    # an engine that does not take the window: asked again without it
    fragen = []

    def ohne_ende(url, params):
        fragen.append(dict(params))
        if "date_range_end" in params:
            return {"error": "Invalid date_range_end"}
        return {"prices": [{"outbound_date": "2027-01-02", "price": 500}]}

    assert flugdaten.sammeln(s, [], "google", "k", jetzt=JETZT, abruf=ohne_ende, protokoll=print,
                             heute=date(2026, 12, 22), aufgaben=[("VIE", "DPS", 0)]) == 1
    assert len(fragen) == 2 and "date_range_end" not in fragen[1]


def test_alte_flugkalender_zaehlen_als_suchen(tmp_path):
    """A store from before the table: its calendars count, so the plan goes on instead of starting again."""
    s = Speicher(str(tmp_path / "f.sqlite"))
    for i in range(3):
        s.flug(_flug(i, 800 + i, quelle="google"))
    s.flug(_flug(0, 700, quelle="aviasales"))
    s.commit()
    s.db.execute("DELETE FROM flugsuche")
    s.close()
    s = Speicher(str(tmp_path / "f.sqlite"))
    assert s.flugsuchen() == [("FRA", "DPS", 14, JETZT.date(), 3)]


def test_aviasales_sammeln_monate(tmp_path):
    antwort = json.loads((FIXTURES / "aviasales-prices-for-dates.json").read_text())
    monate = []

    def abruf(url, params):
        monate.append((params["departure_at"], params["origin"], params["destination"], params["one_way"]))
        assert params["token"] == "tok" and url == flugdaten.AVIASALES_URL
        return antwort

    s = Speicher(str(tmp_path / "f.sqlite"))
    flugdaten.sammeln(s, ["FRA"], "aviasales", "tok", jetzt=datetime(2026, 11, 20), abruf=abruf, protokoll=print,
                      warten=lambda _: None)
    # per month the round trips and the single flights there and back
    assert [m for m, *_ in monate[::3]] == ["2026-11", "2026-12", "2027-01", "2027-02"]
    assert monate[:3] == [("2026-11", "FRA", "DPS", "false"), ("2026-11", "FRA", "DPS", "true"),
                          ("2026-11", "DPS", "FRA", "true")]
    # the fixture has two round trips and one single flight; the same answer stands for every request
    weg = {(f.von, f.nach, f.hin, f.zurueck) for f in s.fluege(datetime(2026, 11, 19))}
    assert sum(1 for *_, z in weg if z) == 2 and sum(1 for *_, z in weg if z is None) >= 1


def test_flugkarten_auf_der_seite():
    markt = _markt()
    ziel = _flug(0, 600, airline="QR", quelle="aviasales", link="https://www.aviasales.com/search/FRA1201DPS26011?marker=alt")
    teurer = _flug(0, 640, airline="EK", quelle="aviasales")
    ergebnisse = fluege.bewerte_fluege([ziel, teurer] + markt, [], JETZT)
    karten = seite.flugkarten(ergebnisse, marker="12345")
    # one card per trip: the cheaper airline of the same dates
    reise = [k for k in karten if k["hin"] == HIN.isoformat()]
    assert len(reise) == 1 and reise[0]["airline"] == "Qatar Airways" and reise[0]["stufe"] == "sehr_gut"
    # the source's link with the partner id; links with the visitor's party are made by the page (links.js)
    assert reise[0]["link"].endswith("marker=12345") and "marker=alt" not in reise[0]["link"]
    assert reise[0]["quelle"] == "Aviasales" and reise[0]["preis"] == 600 and reise[0]["fair"]
    assert reise[0]["vg"] and all(len(v) == 4 for v in reise[0]["vg"])  # day, nights, airline, price
    assert [k["hin"] for k in karten] == sorted(k["hin"] for k in karten)  # by date: the page finds nearby trips


def test_demo_mit_fluegen(tmp_path):
    from fairstay.__main__ import main
    main(["demo", "--db", str(tmp_path / "d.sqlite"), "--ausgabe", str(tmp_path / "seite")])
    text = (tmp_path / "seite" / "index.html").read_text()
    daten = json.loads(text.split('<script id="daten" type="application/json">')[1].split("</script>")[0])
    assert daten["fluege"] and daten["flughaefen"] and daten["flug_stand"] and daten["flug_regeln"]["TAGE_FENSTER"]


def test_google_flights_link():
    from urllib.parse import parse_qs, urlsplit
    from fairstay import seite
    kalender = json.loads((FIXTURES / "serpapi-flights-calendar.json").read_text())
    echt = parse_qs(urlsplit(kalender["search_metadata"]["google_flights_calendar_url"]).query)["tfs"][0]
    f = fluege.Flug("FRA", "DPS", date(2027, 1, 5), date(2027, 1, 19), 728, JETZT, quelle="google")
    # without dates exactly the address of SerpApi's real answer
    assert parse_qs(urlsplit(seite.google_flights(f, mit_daten=False)).query)["tfs"][0] == echt
    import base64
    tfs = parse_qs(urlsplit(seite.google_flights(f)).query)["tfs"][0]
    roh = base64.urlsafe_b64decode(tfs + "=" * (-len(tfs) % 4))
    assert b"\x12\n2027-01-05" in roh and b"\x12\n2027-01-19" in roh
    # a calendar flight has no link of its own: the page links the same trip at Google Flights (links.js)
    karte = seite._flugkarte(fluege.FlugErgebnis(f, fluege.bewerten(f, None, None), []), None)
    assert karte["link"] == "" and karte["quelle"] == "Google Flights" and karte["hin"] == "2027-01-05"


def test_befehl_fluege_wie_im_lauf(tmp_path, monkeypatch):
    """The command as the workflow calls it: on 21.12.2026 it broke on an argument meant for Xotelo."""
    from fairstay.__main__ import main
    gesehen = {}

    def sammeln(speicher, abflug, quelle, schluessel, **kw):
        gesehen.update(abflug=abflug, quelle=quelle, **kw)
        return 0

    monkeypatch.setattr(flugdaten, "sammeln", sammeln)
    monkeypatch.setenv("SERPAPI_KEY", "test")
    main(["fluege", "--quelle", "google", "--db", str(tmp_path / "d.sqlite"), "--roh", str(tmp_path / "roh"),
          "--abflug", "FRA,MUC,BER", "--anzahl", "2"])
    assert gesehen["quelle"] == "google" and "runde" not in gesehen
    # never asked: single flights there and back of the first airport
    assert gesehen["aufgaben"] == [("FRA", "DPS", 0), ("DPS", "FRA", 0)]


def test_einzelfluege_fuer_die_seite():
    """Single flights go to the page short, the cheapest per way and day; round trips stay cards."""
    hin1 = Flug("FRA", "DPS", date(2027, 1, 5), None, 455, JETZT, quelle="google")
    hin2 = Flug("FRA", "DPS", date(2027, 1, 5), None, 430, JETZT, airline="QR", umstiege=1, quelle="aviasales",
                link="https://www.aviasales.com/search/FRA0501DPS1")
    zurueck = Flug("DPS", "FRA", date(2027, 1, 19), None, 380, JETZT, quelle="google")
    rund = Flug("FRA", "DPS", date(2027, 1, 5), date(2027, 1, 19), 700, JETZT, quelle="google")
    erg = [fluege.FlugErgebnis(f, fluege.bewerten(f, None, None), []) for f in (hin1, hin2, zurueck, rund)]
    e = seite.einzelfluege(erg, "m1")
    assert [x[:4] for x in e] == [["FRA", "DPS", "2027-01-05", 430], ["DPS", "FRA", "2027-01-19", 380]]
    assert e[0][7] == "Aviasales" and e[0][8].endswith("marker=m1") and e[0][10] == 1 and e[1][8] == ""
