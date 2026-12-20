import json
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path

from fairstay import modell, seite, serpapi, strand, xotelo
from fairstay.modell import Angebot, Unterkunft, bewerte_markt
from fairstay.speicher import Speicher

FIXTURES = Path(__file__).parent / "fixtures"
JETZT = datetime(2026, 12, 20, 22, 30)
ANREISE = date(2026, 12, 23)


def _xotelo():
    return json.loads((FIXTURES / "xotelo-canggu.json").read_text())


def test_xotelo_liste_lesen():
    liste = _xotelo()["liste"]["result"]["list"]
    u = {e["accommodation_type"]: xotelo.unterkunft_aus(e, "canggu") for e in liste}
    villa, hotel, pension = u["Villa"], u["Hotel"], u["Guest house"]
    assert villa.art == "villa" and villa.pool == "eigener" and villa.segment == "villa"
    assert hotel.name == "Aston Canggu Beach Resort" and hotel.art == "hotel" and hotel.sterne is None
    assert hotel.bewertung == 8.4 and hotel.anzahl_bewertungen == 866 and hotel.fruehstueck
    assert hotel.id == "ta-g311298-d12169927" and hotel.quelle == "ta:g311298-d12169927"
    assert pension.art == "pension" and pension.segment == "einfach"
    # a hostel's rate is often a bed in a dormitory: left out
    assert u["Hostel"] is None
    # "My Villa Canggu": no bedrooms in the name, TripAdvisor's rate may be a room
    assert villa.groesse_unbekannt and villa.schlafzimmer == 1
    assert xotelo.unterkunft_aus({"name": "x", "key": "kaputt"}, "canggu") is None
    # the name wins over the type the owner chose at TripAdvisor
    for name in ("Serenity Eco Guesthouse and Yoga", "Oasis Bungalows at Bingin", "The Pande Hill Homestay"):
        assert xotelo.unterkunft_aus({"name": name, "key": "g1-d2", "accommodation_type": "Villa"}, "x").art == "pension"
    drei = xotelo.unterkunft_aus({"name": "Villa Sol 3BR Pererenan", "key": "g1-d3", "accommodation_type": "Villa"}, "x")
    assert drei.art == "villa" and drei.schlafzimmer == 3 and not drei.groesse_unbekannt


def test_xotelo_preise_lesen():
    preise = _xotelo()["preise"]["g311298-d12169927"]
    assert xotelo.preise_aus(preise) == {"Expedia.com": 60, "Hotels.com": 67, "Agoda.com": 45, "Booking.com": 49,
                                         "Algotels": 58, "Trip.com": 53, "StayForLong": 52, "ZenHotels.com": 52,
                                         "Priceline": 54}
    assert xotelo.preise_aus({"error": None, "result": {"rates": []}}) == {}


def test_xotelo_sammeln(tmp_path):
    daten = _xotelo()
    gefragt = []

    def abruf(pfad, params):
        gefragt.append(pfad)
        if pfad == "list":
            return daten["liste"]
        return daten["preise"].get(params["hotel_key"]) or {"error": "Hotel not found"}

    s = Speicher(str(tmp_path / "x.sqlite"))
    pausen = []
    anzahl = xotelo.sammeln(s, ["canggu", "atlantis"], (3,), jetzt=JETZT, abruf=abruf, protokoll=print,
                            roh=tmp_path / "roh", warten=pausen.append)
    # only Aston Canggu: the hostel is left out, "My Villa" (3.6 of 5) and "Double'D" (2.0) are rated too low
    assert anzahl == 1 and gefragt == ["list", "rates"] and pausen == [1.0] * 2
    angebote = s.angebote(JETZT - timedelta(hours=1))
    assert {a.quelle for a in angebote} == {"xotelo"} and {a.anreise for a in angebote} == {ANREISE}
    aston = next(a for a in angebote if a.unterkunft_id == "ta-g311298-d12169927")
    assert aston.bester == ("Agoda.com", 45) and aston.links["Tripadvisor"].startswith("https://www.tripadvisor.com/")
    assert (tmp_path / "roh" / "2026-12-20" / "xotelo-canggu-2026-12-23.json").exists()


def test_xotelo_bricht_nach_fehlern_ab(tmp_path):
    fragen = []

    def abruf(pfad, params):
        fragen.append(pfad)
        if pfad == "list":
            return _xotelo()["liste"]
        raise RuntimeError("HTTP 503")

    s = Speicher(str(tmp_path / "x.sqlite"))
    meldungen = []
    xotelo.sammeln(s, ["canggu", "ubud"], (1, 3, 5, 7, 10, 14), jetzt=JETZT, abruf=abruf, protokoll=meldungen.append,
                   warten=lambda _: None)
    assert fragen.count("rates") == xotelo.MAX_FEHLER and "abgebrochen" in " ".join(meldungen)


def _u(i, **kw):
    werte = dict(id=f"ta-g1-d{i}", name=f"Hotel {i}", gegend="canggu", art="hotel", pool="gemeinsam",
                 bewertung=9.0, anzahl_bewertungen=100, sterne=4)
    werte.update(kw)
    return Unterkunft(**werte)


def test_nur_preise_derselben_quelle_und_hotels_ohne_klasse():
    # 10 Google hotels at 100 EUR (with taxes), 10 TripAdvisor hotels at 80 EUR (without)
    unterkuenfte, angebote = {}, []
    for i in range(10):
        g, t = _u(i, id=f"g{i}"), _u(i)
        unterkuenfte[g.id], unterkuenfte[t.id] = g, t
        angebote.append(Angebot(g.id, ANREISE, 3, {"Google": 100.0}, JETZT))
        angebote.append(Angebot(t.id, ANREISE, 3, {"Agoda.com": 80.0}, JETZT, quelle="xotelo"))
    ziel = _u(99)
    unbekannt = _u(98, sterne=None)
    unterkuenfte[ziel.id], unterkuenfte[unbekannt.id] = ziel, unbekannt
    angebote.append(Angebot(ziel.id, ANREISE, 3, {"Agoda.com": 79.0}, JETZT, quelle="xotelo"))
    angebote.append(Angebot(unbekannt.id, ANREISE, 3, {"Agoda.com": 40.0}, JETZT, quelle="xotelo"))
    ergebnisse = {e.unterkunft.id: e for e in bewerte_markt(unterkuenfte, angebote, {})}
    # against the other TripAdvisor prices it is fair, not 21 % below Google's prices with taxes
    b = ergebnisse[ziel.id].bewertung
    assert b.fair.basis == 80 and b.stufe == "fair" and len(b.fair.vergleiche) == 10
    # no class: no rating, and no comparable for the others
    assert ergebnisse[unbekannt.id].bewertung.stufe == "keine"
    assert "Hotelklasse" in ergebnisse[unbekannt.id].bewertung.hinweis
    assert unbekannt.id not in b.fair.vergleiche
    # a villa of unknown size neither: its 22 EUR may be a room of a villa resort
    villen = {}
    for i in range(10):
        v = _u(i, id=f"ta-g1-v{i}", art="villa", pool="eigener", sterne=None, schlafzimmer=2)
        villen[v.id] = v
        angebote.append(Angebot(v.id, ANREISE, 3, {"Agoda.com": 150.0}, JETZT, quelle="xotelo"))
    resort = _u(97, art="villa", pool="eigener", sterne=None, groesse_unbekannt=True)
    villen[resort.id] = resort
    angebote.append(Angebot(resort.id, ANREISE, 3, {"Agoda.com": 22.0}, JETZT, quelle="xotelo"))
    ergebnisse = {e.unterkunft.id: e for e in bewerte_markt(unterkuenfte | villen, angebote, {})}
    assert ergebnisse[resort.id].bewertung.stufe == "keine" and "Größe" in ergebnisse[resort.id].bewertung.hinweis
    assert ergebnisse["ta-g1-v0"].bewertung.stufe == "fair"
    assert resort.id not in ergebnisse["ta-g1-v0"].bewertung.fair.vergleiche


def test_abgleich_mit_google():
    ta = _u(1, name="Zin Canggu Resort & Villas", sterne=None, lat=-8.65977, lon=115.133575)
    google = Unterkunft("abc", "ZIN Canggu Resort & Villas", "canggu", "hotel", pool="gemeinsam", sterne=4,
                        lat=-8.6599, lon=115.1336, strand_minuten=4)
    fremd = Unterkunft("def", "Canggu Beach Villas", "canggu", "villa", lat=-8.6598, lon=115.1335)
    weit = Unterkunft("ghi", "Zin Canggu Resort", "canggu", "hotel", lat=-8.70, lon=115.13)
    unterkuenfte = {u.id: u for u in (ta, google, fremd, weit)}
    paare = xotelo.abgleich(unterkuenfte)
    assert paare == {ta.id: "abc"}
    neu = xotelo.anreichern(unterkuenfte, paare)[ta.id]
    assert neu.sterne == 4 and neu.strand_minuten == 4 and neu.art == "hotel"
    # a "villa" of unknown size that Google knows as a 4-star hotel is a villa resort: rated like a hotel
    resort = replace(ta, art="villa", pool="eigener", groesse_unbekannt=True)
    assert xotelo.anreichern({**unterkuenfte, ta.id: resort}, paare)[ta.id].art == "hotel"
    # Google's single villa does not tell the size of TripAdvisor's villa
    villa = replace(google, art="villa", sterne=None)
    assert xotelo.anreichern({**unterkuenfte, ta.id: resort, "abc": villa}, paare)[ta.id].groesse_unbekannt
    # the same property and arrival: one card stays, the rated one, Google's when both are rated
    e_ta = modell.Ergebnis(neu, Angebot(ta.id, ANREISE, 3, {"Agoda.com": 72.0}, JETZT, quelle="xotelo"),
                           modell.Bewertung("gut", "Agoda.com", 72, None, None, None, None), [])
    e_g = modell.Ergebnis(google, Angebot("abc", ANREISE, 3, {"Google": 89.0}, JETZT),
                          modell.Bewertung("keine", "Google", 89, None, None, None, None), [])
    assert xotelo.doppelte_entfernen([e_ta, e_g], paare) == [e_ta]
    e_g.bewertung.stufe = "fair"
    assert xotelo.doppelte_entfernen([e_ta, e_g], paare) == [e_g]


def test_seite_mit_xotelo_angebot():
    u = _u(1, name="Aston Canggu Beach Resort", quelle="ta:g311298-d12169927")
    a = Angebot(u.id, ANREISE, 3, {"Agoda.com": 45.0, "Booking.com": 49.0}, JETZT, quelle="xotelo",
                links={"Tripadvisor": "https://www.tripadvisor.com/Hotel_Review-g311298-d12169927.html"})
    e = modell.Ergebnis(u, a, modell.Bewertung("keine", "Agoda.com", 45, None, None, None, None, "x"), [])
    links = seite._links(e, None)
    assert links[0] == {"text": "Agoda.com 45 €", "link": "", "preis": True}
    assert links[2]["text"] == "Alle Preise bei Tripadvisor" and links[2]["link"].startswith("https://www.tripadvisor")
    # never a Google Hotels page built from TripAdvisor's key
    assert not any("travel/hotels/entity" in l["link"] for l in links)
    html = seite.bauen([e], {}, JETZT, demo=False)
    assert "Tripadvisor" in html and "oft ohne Steuern" in html


def test_strand_zu_fuss_aus_google():
    zin = {"nearby_places": [{"name": "Canggu Beach", "transportations": [{"type": "Walking", "duration": "4 min"}]},
                             {"name": "I Gusti Ngurah Rai International Airport",
                              "transportations": [{"type": "Taxi", "duration": "50 min"}]}]}
    como = {"nearby_places": [{"name": "Batu Bolong Beach", "transportations": [{"type": "Taxi", "duration": "7 min"}]},
                              {"name": "Smoke Bali. Canggu", "transportations": [{"type": "Walking", "duration": "6 min"}]}]}
    lang = {"nearby_places": [{"name": "Pantai Seseh", "transportations": [{"type": "Walking", "duration": "1 hr 5 min"}]}]}
    assert serpapi.strand_zu_fuss(zin) == 4
    assert serpapi.strand_zu_fuss(como) is None  # only by taxi: not a walk
    assert serpapi.strand_zu_fuss(lang) == 65
    u = serpapi.unterkunft_aus(dict(zin, name="ZIN Canggu Resort & Villas", type="hotel"), "canggu")
    assert u.strand_minuten == 4 and not u.strand_geschaetzt


def test_straende_von_openstreetmap(tmp_path):
    punkte = strand.punkte_aus(json.loads((FIXTURES / "osm-straende.json").read_text()))
    assert len(punkte) == 4  # the repeated point once
    nah = strand.gehminuten(-8.6560, 115.1310, punkte)  # about 400 m inland of Batu Bolong
    assert 8 <= nah <= 12  # 400 m straight line, twice as long on the streets, 75 m a minute
    assert strand.gehminuten(-8.5069, 115.2625, punkte) is None  # Ubud: no walk to the beach
    unterkuenfte = {"a": Unterkunft("a", "A", "canggu", "villa", lat=-8.6560, lon=115.1310),
                    "b": Unterkunft("b", "B", "canggu", "villa", lat=-8.6560, lon=115.1310, strand_minuten=3),
                    "c": Unterkunft("c", "C", "canggu", "villa")}
    neu = strand.anwenden(unterkuenfte, punkte)
    assert neu["a"].strand_geschaetzt and neu["a"].strand_minuten == nah
    assert neu["b"].strand_minuten == 3 and not neu["b"].strand_geschaetzt and neu["c"].strand_minuten is None
    assert any("ca. " in g for g in modell.gruende(neu["a"]))
    datei = tmp_path / "s.json"
    datei.write_text(json.dumps({"stand": "2026-12-01", "punkte": punkte}))
    assert strand.laden(datei) == [tuple(p) for p in punkte]
    assert strand.aktuell(datei, 30, date(2026, 12, 20)) and not strand.aktuell(datei, 10, date(2026, 12, 20))
    assert not strand.aktuell(tmp_path / "fehlt.json", 30, date(2026, 12, 20))
    assert "natural" in strand.abfrage() and "114.4" in strand.abfrage()


def test_hotelklasse_reihum():
    p1 = serpapi.such_parameter("canggu", ANREISE, 3, "hotels", "k", heute=date(2026, 12, 20))
    p2 = serpapi.such_parameter("canggu", ANREISE, 3, "hotels", "k", heute=date(2026, 12, 21))
    assert p1["hotel_class"] != p2["hotel_class"] and {p1["hotel_class"], p2["hotel_class"]} <= set(serpapi.KLASSEN)
    assert "hotel_class" not in serpapi.such_parameter("canggu", ANREISE, 3, "villen", "k", heute=date(2026, 12, 20))


def test_alte_datenbank_bekommt_quelle(tmp_path):
    import sqlite3
    pfad = tmp_path / "alt.sqlite"
    db = sqlite3.connect(pfad)
    db.executescript("CREATE TABLE angebot (unterkunft_id TEXT NOT NULL, abgefragt TEXT NOT NULL, anreise TEXT NOT "
                     "NULL, naechte INTEGER NOT NULL, preise TEXT NOT NULL, links TEXT NOT NULL DEFAULT '{}', "
                     "stornierbar INTEGER, PRIMARY KEY (unterkunft_id, abgefragt, anreise, naechte));"
                     "INSERT INTO angebot VALUES ('x', '2026-12-20T08:00', '2026-12-23', 3, '{\"Google\": 90}', '{}', "
                     "NULL);")
    db.commit()
    db.close()
    s = Speicher(str(pfad))
    assert s.angebote(datetime(2026, 12, 20))[0].quelle == "google"


def test_straende_ausweichen_und_geojson(tmp_path):
    geojson = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[115.131, -8.656], [115.132, -8.657],
                                                                              [115.131, -8.656]]]}},
        {"type": "Feature", "geometry": {"type": "MultiPolygon",
                                         "coordinates": [[[[115.0861, -8.8150], [115.0862, -8.8151]]]]}},
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [115.2625, -8.7]}},
        {"type": "Feature", "geometry": None}]}
    assert strand.punkte_aus_geojson(geojson) == [[-8.8151, 115.0862], [-8.815, 115.0861], [-8.7, 115.2625],
                                                   [-8.657, 115.132], [-8.656, 115.131]]
    gefragt = []

    def anfragen(url, daten, methode="POST"):
        gefragt.append(url)
        if "ohsome" in url:
            assert daten["bboxes"] == "114.4,-8.9,115.75,-8.05" and daten["filter"] == "natural=beach"
            return geojson
        if "private.coffee" in url:
            return {"elements": []}  # an answer without beaches: the next server
        raise RuntimeError("HTTP 429 text/html: rate limited")

    ziel = tmp_path / "s.json"
    assert strand.holen(ziel, heute=date(2026, 12, 20), anfragen=anfragen) == 5
    # POST and GET at every Overpass server (private.coffee: twice without beaches), then ohsome by POST
    assert len(gefragt) == 2 * len(strand.OVERPASS_URLS) + 1
    gespeichert = json.loads(ziel.read_text())
    assert gespeichert["server"] == "api.ohsome.org" and gespeichert["stand"] == "2026-12-20"
    assert "OpenStreetMap" in gespeichert["quelle"]
    html = b'<html><head><title>Error: rate limited</title><style>p{}</style></head><body><p>Too many</p></body>'
    assert strand._text(html) == "„Error: rate limited“ Error: rate limited Too many"


def test_hotelsuche_wechselt_die_gegend():
    gegenden = ["canggu", "seminyak", "uluwatu", "ubud"]
    tage = [date(2026, 12, 20) + timedelta(days=i) for i in range(12)]
    paare = {(serpapi.klassen_gegend(gegenden, t),
              serpapi.such_parameter("x", ANREISE, 3, "hotels", "k", heute=t)["hotel_class"]) for t in tage}
    assert len(paare) == 12  # every area with every class in 12 days

    gefragt = []

    def abruf(params):
        gefragt.append((params["q"], params.get("vacation_rentals")))
        return {"properties": []}

    s = Speicher(":memory:")
    serpapi.sammeln("k", s, jetzt=JETZT, gegenden=["canggu"], abruf=abruf, anreise_tage=(3,), seiten=1,
                    hotel_gegenden=gegenden, protokoll=lambda _: None)
    heute = serpapi.klassen_gegend(gegenden, JETZT.date())
    assert gefragt == [(f"{heute.title()}, Bali", None), ("Canggu, Bali", "true")]
