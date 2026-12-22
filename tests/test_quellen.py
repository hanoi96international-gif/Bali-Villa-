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
    # 22:30 UTC is already the 21st on Bali: in 2 days is the 23rd there
    anzahl = xotelo.sammeln(s, ["canggu", "atlantis"], (2,), jetzt=JETZT, abruf=abruf, protokoll=print,
                            roh=tmp_path / "roh", warten=pausen.append, heute=date(2026, 12, 21))
    # only Aston Canggu: the hostel is left out, "My Villa" (3.6 of 5) and "Double'D" (2.0) are rated too low
    assert anzahl == 1 and gefragt == ["list", "rates"] and pausen == [1.0] * 2
    angebote = s.angebote(JETZT - timedelta(hours=1))
    assert {a.quelle for a in angebote} == {"xotelo"} and {a.anreise for a in angebote} == {ANREISE}
    aston = next(a for a in angebote if a.unterkunft_id == "ta-g311298-d12169927")
    assert aston.bester == ("Agoda.com", 45) and aston.links["Tripadvisor"].startswith("https://www.tripadvisor.com/")
    assert (tmp_path / "roh" / "2026-12-20" / "xotelo-canggu-2026-12-23.json").exists()


def test_xotelo_liste_ganz_holen():
    seiten = []

    def fragen(pfad, params):
        seiten.append(params["offset"])
        start = params["offset"]
        return {"result": {"total_count": 250, "list": [{"key": f"k{i}"} for i in range(start, min(start + 100, 250))]}}

    liste = xotelo.liste_holen(fragen, "g311298")
    assert seiten == [0, 100, 200] and [e["key"] for e in liste][:2] == ["k0", "k1"] and len(liste) == 250
    seiten.clear()
    assert len(xotelo.liste_holen(fragen, "g311298", max_liste=100)) == 100 and seiten == [0]


def test_xotelo_auswahl_reihum():
    zehn = list(range(10))
    # a quarter every run, the rest in turn: every listed place gets a price every few runs
    assert xotelo.auswahl(zehn, 4, 0) == [0, 1, 2, 3]
    assert xotelo.auswahl(zehn, 4, 1) == [0, 4, 5, 6]
    assert xotelo.auswahl(zehn, 4, 2) == [0, 7, 8, 9]
    assert xotelo.auswahl(zehn, 4, 3) == [0, 4, 5, 6]  # the next turn starts one window later
    for start in (0, 3, 6):  # each turn of 3 runs asks every place
        assert {i for r in range(start, start + 3) for i in xotelo.auswahl(zehn, 4, r)} == set(zehn)
    # the runs take 6 arrival days in turn: every window meets every day, with 7 windows and with 6
    hundert = list(range(100))
    for anzahl in (20, 21):  # 95 places in windows of 15 (7 windows) or 16 (6 windows)
        for fenster_start in (5, 20 if anzahl == 20 else 21):
            tage = {r % 6 for r in range(200) if xotelo.auswahl(hundert, anzahl, r, 6)[5] == fenster_start}
            assert tage == set(range(6)), (anzahl, fenster_start, tage)
    assert xotelo.auswahl([1, 2], 60, 7) == [1, 2] and xotelo.auswahl([], 60, 0) == []


def test_xotelo_liste_einmal_am_tag(tmp_path):
    daten = _xotelo()
    gefragt = []

    def abruf(pfad, params):
        gefragt.append(pfad)
        if pfad == "list":
            return daten["liste"]
        return daten["preise"].get(params["hotel_key"]) or {"error": "Hotel not found"}

    s = Speicher(str(tmp_path / "x.sqlite"))
    for _ in range(2):
        xotelo.sammeln(s, ["canggu"], (2,), jetzt=JETZT, abruf=abruf, protokoll=print, roh=tmp_path / "roh",
                       warten=lambda _: None, heute=date(2026, 12, 21))
    # the second run of the day takes the list kept with the raw answers
    assert gefragt == ["list", "rates", "rates"]
    assert (tmp_path / "roh" / "2026-12-20" / "xotelo-liste-canggu.json").exists()
    assert "ta-g311298-d12169927" in s.unterkuenfte()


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
    html = seite.bauen([e], JETZT, demo=False)
    daten = json.loads(html.split('<script id="daten" type="application/json">', 1)[1].split("</script>", 1)[0])
    ort, angebot = daten["orte"][0], daten["angebote"][0]
    # TripAdvisor's key for the live search and its page; never a Google Hotels page built from that key
    assert ort["ta"] == "g311298-d12169927" and "g" not in ort
    assert ort["tal"] == "https://www.tripadvisor.com/Hotel_Review-g311298-d12169927.html"
    assert angebot["q"] == "xotelo" and angebot["p"] == [["Agoda.com", 45.0, ""], ["Booking.com", 49.0, ""]]
    assert daten["modell"]["STEUER"] == 0.21  # the page adds the tax TripAdvisor's sites leave out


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
    # the way's two corners 150 m apart get points in between (there and back, rounded to 10 m), the
    # repeated corner counts once
    assert len(punkte) == 11 and [-8.659, 115.1295] in punkte and [-8.6581, 115.1285] in punkte
    nah = strand.gehminuten(-8.6560, 115.1310, punkte)  # about 400 m inland of Batu Bolong
    assert 7 <= nah <= 10  # 400 m straight line, 1.3 times on the streets at 75 m a minute, 2 to get out
    assert strand.gehminuten(-8.5069, 115.2625, punkte) is None  # Ubud: no walk to the beach
    unterkuenfte = {"a": Unterkunft("a", "A", "canggu", "villa", lat=-8.6560, lon=115.1310),
                    "b": Unterkunft("b", "B", "canggu", "villa", lat=-8.6560, lon=115.1310, strand_minuten=3),
                    "c": Unterkunft("c", "C", "canggu", "villa")}
    neu = strand.anwenden(unterkuenfte, punkte)
    assert neu["a"].strand_geschaetzt and neu["a"].strand_minuten == nah
    assert neu["b"].strand_minuten == 3 and not neu["b"].strand_geschaetzt and neu["c"].strand_minuten is None
    assert any("ca. " in g for g in modell.gruende(neu["a"]))
    datei = tmp_path / "s.json"
    datei.write_text(json.dumps({"stand": "2026-12-01", "punkte": punkte, "klippen": [], "kueste": [],
                                 "rahmen": list(strand.KARTE)}))
    assert strand.laden(datei) == [tuple(p) for p in punkte]
    assert strand.aktuell(datei, 30, date(2026, 12, 20)) and not strand.aktuell(datei, 10, date(2026, 12, 20))
    # a coast cut to the old, smaller map is fetched again
    datei.write_text(json.dumps({"stand": "2026-12-01", "punkte": punkte, "klippen": [], "kueste": [],
                                 "rahmen": [-8.87, 115.03, -8.44, 115.36]}))
    assert not strand.aktuell(datei, 30, date(2026, 12, 20))
    assert not strand.aktuell(tmp_path / "fehlt.json", 30, date(2026, 12, 20))
    assert "natural" in strand.abfrage() and "114.4" in strand.abfrage()


def _wkb_polygon(ringe):
    import struct
    teile = [struct.pack("<BII", 1, 3, len(ringe))]
    for ring in ringe:
        teile.append(struct.pack("<I", len(ring)) + b"".join(struct.pack("<dd", lon, lat) for lat, lon in ring))
    return b"".join(teile)


def test_wkb_und_verdichten():
    import struct
    ring = [(-8.659, 115.1295), (-8.6581, 115.1285), (-8.659, 115.1295)]
    assert strand.wkb_umrisse(_wkb_polygon([ring])) == [ring]
    punkt = struct.pack("<BIdd", 1, 1, 115.12, -8.64)
    multi = struct.pack("<BII", 1, 6, 2) + _wkb_polygon([ring]) + _wkb_polygon([ring[:2]])
    assert strand.wkb_umrisse(punkt) == [[(-8.64, 115.12)]]
    assert strand.wkb_umrisse(multi) == [ring, ring[:2]]
    # big-endian, as WKB allows
    assert strand.wkb_umrisse(struct.pack(">BIdd", 0, 1, 115.12, -8.64)) == [[(-8.64, 115.12)]]
    dicht = strand.verdichten(ring[:2], 25)
    assert dicht[0] == ring[0] and dicht[-1] == ring[1] and len(dicht) == 7
    assert max(strand.meter(*a, *b) for a, b in zip(dicht, dicht[1:])) <= 25
    assert strand.verdichten([(1.0, 2.0)]) == [(1.0, 2.0)]


def test_straende_von_overture(tmp_path):
    pa = __import__("pytest").importorskip("pyarrow")
    import pyarrow.parquet as pq

    batu_bolong = [(-8.659, 115.1295), (-8.6581, 115.1285), (-8.659, 115.1295)]
    lombok = [(-8.60, 116.10), (-8.61, 116.11), (-8.60, 116.10)]  # outside Bali
    klippe = [(-8.8150, 115.0870), (-8.8160, 115.0890)]
    land = [(-8.70, 115.10), (-8.60, 115.10), (-8.60, 115.20), (-8.70, 115.20), (-8.70, 115.10)]
    zeilen = [("beach", batu_bolong), ("tree", batu_bolong), ("beach", lombok), ("cliff", klippe), ("land", land)]

    def bbox(r):
        return {"xmin": min(p[1] for p in r), "ymin": min(p[0] for p in r),
                "xmax": max(p[1] for p in r), "ymax": max(p[0] for p in r)}

    tabelle = pa.table({"class": [k for k, _ in zeilen], "bbox": [bbox(r) for _, r in zeilen],
                        "geometry": [_wkb_polygon([r]) for _, r in zeilen]})
    datei = tmp_path / "part-00000.zstd.parquet"
    pq.write_table(tabelle, datei, row_group_size=1)  # one row group each: the one near Lombok is skipped
    gelesen = []

    def liste(prefix, trenner=""):
        if prefix == "release/":
            return ["release/2026-11-18.0/", "release/2026-12-16.0/", "release/2027-01-20.0/"]
        # the newest release is still being uploaded: no land files yet
        return [] if "2027" in prefix else [prefix + "part-00000.zstd.parquet"]

    def oeffnen(url):
        gelesen.append(url)
        return open(datei, "rb", buffering=0)

    fund = strand.overture_umrisse(liste=liste, datei=oeffnen, protokoll=lambda _: None)
    assert fund.strand == [batu_bolong] and fund.klippen == [klippe] and fund.herkunft == "Overture Maps 2026-12-16.0" and fund.kueste == [land]
    assert gelesen == [strand.OVERTURE_URL + "release/2026-12-16.0/theme=base/type=land/part-00000.zstd.parquet"]


def test_kueste_fuer_die_karte(tmp_path):
    # a square island half outside the map: cut along the edge of the box
    insel = [(-8.90, 115.10), (-8.80, 115.10), (-8.80, 115.20), (-8.90, 115.20)]
    teil = strand.zuschneiden(insel)
    assert min(p[0] for p in teil) == strand.KARTE[0] and max(p[0] for p in teil) == -8.80 and len(teil) == 4
    assert strand.zuschneiden([(-8.0, 114.0), (-8.1, 114.0), (-8.1, 114.1)]) == []  # far outside
    # a straight coast with small wiggles keeps its ends, a bay deeper than the tolerance stays
    linie = [(-8.7, 115.10 + i / 1000) for i in range(11)]
    linie[3] = (-8.70002, 115.103)
    linie[7] = (-8.701, 115.107)
    assert strand.vereinfachen(linie) == [linie[0], linie[6], linie[7], linie[8], linie[10]]  # 3 is gone
    ringe = strand.kueste_aus([insel, [(-8.70, 115.10), (-8.70001, 115.10001), (-8.70, 115.10002)]])
    assert len(ringe) == 1 and all(len(p) == 2 for p in ringe[0])  # the speck is left out
    # holen stores it; a file without the coast counts as old
    def quelle(bbox, protokoll):
        return strand.Fund([[(-8.659, 115.1295), (-8.6581, 115.1285)]], "Test", [], [insel])
    ziel = tmp_path / "s.json"
    strand.holen(ziel, heute=date(2026, 12, 20), quellen=(("Test", quelle),), protokoll=lambda _: None)
    assert strand.kueste_laden(ziel) == ringe and strand.aktuell(ziel, 30, date(2026, 12, 20))
    alt = tmp_path / "alt.json"
    alt.write_text(json.dumps({"stand": "2026-12-20", "punkte": [[-8.6, 115.1]], "klippen": []}))
    assert not strand.aktuell(alt, 30, date(2026, 12, 20)) and strand.kueste_laden(alt) == []


def test_strand_unter_der_klippe():
    # Bingin (made up, shaped like it): the beach below, a cliff line along the coast, the stay on top
    strand_punkte = sorted(strand.punkte_aus_umrissen([[(-8.8060, 115.1000), (-8.8060, 115.1030)]]))
    klippen = strand.Klippen([[(-8.8055, 115.0990), (-8.8055, 115.1040)]])
    oben = strand.strandweg(-8.8046, 115.1015, strand_punkte, klippen)  # 155 m inland, behind the cliff
    eben = strand.strandweg(-8.8046, 115.1015, strand_punkte)
    assert oben[1] and not eben[1] and oben[0] == eben[0] + strand.TREPPE_MINUTEN
    # past the cliff's end the way does not cross it
    assert not strand.strandweg(-8.8040, 115.1080, strand_punkte, klippen)[1]
    u = strand.anwenden({"u": Unterkunft("u", "U", "uluwatu", "villa", lat=-8.8046, lon=115.1015)},
                        strand_punkte, klippen)["u"]
    assert u.strand_treppe and any("über Treppen" in g for g in modell.gruende(u))
    # the Overpass reader keeps beaches and cliffs apart
    antwort = {"elements": [{"type": "way", "tags": {"natural": "cliff"}, "geometry": [{"lat": 1, "lon": 2},
                                                                                         {"lat": 1, "lon": 3}]},
                            {"type": "node", "tags": {"natural": "beach"}, "lat": 4, "lon": 5}]}
    assert strand.overpass_umrisse_aus(antwort) == [[(4, 5)]]
    assert strand.overpass_umrisse_aus(antwort, klippen=True) == [[(1, 2), (1, 3)]]
    assert "cliff" in strand.abfrage()


def test_straende_zweite_quelle(tmp_path):
    def kaputt(bbox, protokoll):
        raise RuntimeError("overpass-api.de: HTTP 200, keine JSON-Antwort ('<html>')")

    def ohne_pyarrow(bbox, protokoll):
        raise ImportError("No module named 'pyarrow'")

    def gut(bbox, protokoll):
        return strand.Fund([[(-8.659, 115.1295)]], "Overpass test", [[(-8.8, 115.08), (-8.81, 115.09)], [(1, 2)]])

    ziel = tmp_path / "s.json"
    meldungen = []
    n = strand.holen(ziel, heute=date(2026, 12, 20), protokoll=meldungen.append,
                     quellen=(("A", ohne_pyarrow), ("B", kaputt), ("C", gut)))
    assert n == 1 and "keine JSON-Antwort" in meldungen[0]
    daten = json.loads(ziel.read_text())
    assert daten["herkunft"] == "Overpass test" and daten["stand"] == "2026-12-20"
    assert daten["klippen"] == [[[-8.8, 115.08], [-8.81, 115.09]]] and len(strand.klippen_laden(ziel)) == 1
    assert strand.namensnennung(ziel) == strand.NAMEN
    daten["herkunft"] = "Overture Maps 2026-12-16.0"
    ziel.write_text(json.dumps(daten))
    assert "Overture" in strand.namensnennung(ziel) and strand.namensnennung(tmp_path / "fehlt.json") == ""
    try:
        strand.holen(tmp_path / "x.json", quellen=(("A", ohne_pyarrow),), protokoll=lambda _: None)
    except RuntimeError as e:
        assert "pip install pyarrow" in str(e)
    else:
        raise AssertionError("keine Quelle: Fehler erwartet")
    assert not (tmp_path / "x.json").exists()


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


def test_ganzer_ablauf_mit_fixtures(tmp_path):
    """Collect from every source with recorded answers, then rate and build the page through the command line."""
    from fairstay import flugdaten
    from fairstay.__main__ import main

    db = tmp_path / "f.sqlite"
    s = Speicher(str(db))
    villen = json.loads((FIXTURES / "serpapi-villa-canggu.json").read_text())
    n_google = serpapi.sammeln("k", s, jetzt=JETZT, gegenden=["canggu"], abruf=lambda params: villen,
                               anreise_tage=(2,), suchen=["villen"], seiten=1, protokoll=lambda _: None,
                               heute=date(2026, 12, 21))
    daten = _xotelo()
    n_xotelo = xotelo.sammeln(s, ["canggu"], (2,), jetzt=JETZT, heute=date(2026, 12, 21), warten=lambda _: None,
                              protokoll=lambda _: None,
                              abruf=lambda pfad, p: daten["liste"] if pfad == "list" else daten["preise"].get(
                                  p["hotel_key"]) or {"error": "Hotel not found"})
    kalender = json.loads((FIXTURES / "serpapi-flights-calendar.json").read_text())
    n_fluege = flugdaten.sammeln(s, ["FRA"], "google", "k", jetzt=JETZT, abruf=lambda url, p: kalender,
                                 protokoll=lambda _: None, heute=date(2026, 12, 21))
    s.close()
    assert n_google > 10 and n_xotelo == 1 and n_fluege == 4
    osm = json.loads((FIXTURES / "osm-straende.json").read_text())
    straende = tmp_path / "straende.json"
    strand.holen(straende, heute=date(2026, 12, 21), protokoll=lambda _: None,
                 quellen=(("Test", lambda bbox, protokoll: strand.Fund(strand.overpass_umrisse_aus(osm), "Test")),))

    ausgabe = tmp_path / "seite"
    main(["seite", "--db", str(db), "--ausgabe", str(ausgabe), "--straende", str(straende),
          "--kuratiert", str(tmp_path / "keine.json")])
    html = (ausgabe / "index.html").read_text()
    teil = html.split('<script id="daten" type="application/json">', 1)[1].split("</script>", 1)[0]
    seite_daten = json.loads(teil)
    orte, angebote = seite_daten["orte"], seite_daten["angebote"]
    assert {a["q"] for a in angebote} == {"google", "xotelo"}
    assert len({o["id"] for o in orte}) == len(orte)  # one entry per property
    assert len({(a["o"], a["an"], a["n"]) for a in angebote}) == len(angebote)  # one offer per property and nights
    assert len(seite_daten["fluege"]) == 4 and "OpenStreetMap" in seite_daten["strand_quelle"]
    nr = next(i for i, o in enumerate(orte) if o["name"] == "Aston Canggu Beach Resort")
    aston = next(a for a in angebote if a["o"] == nr)
    assert aston["s"] == "keine" and "Hotelklasse" in seite_daten["hinweise"][aston["h"]]  # class unknown


def test_straende_ausweichen_und_geojson(tmp_path):
    geojson = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[115.131, -8.656], [115.132, -8.657],
                                                                              [115.131, -8.656]]]}},
        {"type": "Feature", "geometry": {"type": "MultiPolygon",
                                         "coordinates": [[[[115.0861, -8.8150], [115.0862, -8.8151]]]]}},
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [115.2625, -8.7]}},
        {"type": "Feature", "geometry": None}]}
    assert strand.geojson_umrisse(geojson) == [[(-8.656, 115.131), (-8.657, 115.132), (-8.656, 115.131)],
                                               [(-8.815, 115.0861), (-8.8151, 115.0862)], [(-8.7, 115.2625)]]
    # the edges of 145 m get points in between, like every other source
    assert len(strand.punkte_aus_geojson(geojson)) > 5
    gefragt = []

    def anfragen(url, daten, methode="POST"):
        gefragt.append((url, methode))
        if "ohsome" in url:
            assert daten["bboxes"] == "114.4,-8.9,115.75,-8.05" and daten["filter"] == "natural=beach"
            return geojson
        if "private.coffee" in url:
            return {"elements": []}  # an answer without beaches: the next server
        raise RuntimeError("HTTP 429 text/html: rate limited")

    def ohne_pyarrow(bbox, protokoll):
        raise ImportError("No module named 'pyarrow'")

    ziel = tmp_path / "s.json"
    meldungen = []
    quellen = (("Overture", ohne_pyarrow),
               ("Overpass", lambda bbox, protokoll: strand.overpass_umrisse(bbox, protokoll, anfragen)),
               ("ohsome", lambda bbox, protokoll: strand.ohsome_umrisse(bbox, protokoll, anfragen)))
    assert strand.holen(ziel, heute=date(2026, 12, 20), quellen=quellen, protokoll=meldungen.append) > 5
    # POST and GET at every Overpass server (private.coffee: twice without beaches), then ohsome by POST
    assert len(gefragt) == 2 * len(strand.OVERPASS_URLS) + 1 and gefragt[:2] == [
        (strand.OVERPASS_URLS[0], "POST"), (strand.OVERPASS_URLS[0], "GET")]
    assert any("rate limited" in m for m in meldungen)
    gespeichert = json.loads(ziel.read_text())
    assert gespeichert["herkunft"] == "ohsome" and gespeichert["stand"] == "2026-12-20"
    assert gespeichert["klippen"] == [] and "OpenStreetMap" in gespeichert["quelle"]
    html = b'<html><head><title>Error: rate limited</title><style>p{}</style></head><body><p>Too many</p></body>'
    assert strand._text(html) == "„Error: rate limited“ Error: rate limited Too many"
    # a file of before the cliffs counts as old
    alt = tmp_path / "alt.json"
    alt.write_text(json.dumps({"stand": "2026-12-20", "server": "overpass-api.de", "punkte": [[-8.6, 115.1]]}))
    assert not strand.aktuell(alt, 30, date(2026, 12, 20)) and strand.aktuell(ziel, 30, date(2026, 12, 20))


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
    # the day counts on Bali: the run at 22:23 UTC asks the area and the arrival of the next day
    gefragt.clear()
    bali = JETZT.date() + timedelta(days=1)
    serpapi.sammeln("k", s, jetzt=JETZT, gegenden=["canggu"], abruf=abruf, anreise_tage=(3,), seiten=1,
                    hotel_gegenden=gegenden, protokoll=lambda _: None, heute=bali)
    assert gefragt[0][0] == f"{serpapi.klassen_gegend(gegenden, bali).title()}, Bali"
    assert serpapi.such_parameter("seminyak", ANREISE, 3, "villen", "k")["q"] == "Seminyak, Bali"



def test_hotelsuche_geht_wo_die_klassen_fehlen():
    """The hotel search goes to the area with the most hotels without a class, there to the class and order
    asked longest ago; one asked within SPERRE_TAGE days waits."""
    heute = date(2026, 12, 21)
    offen = {"ubud": 91, "seminyak": 55, "canggu": 0}
    kandidaten = ["canggu", "seminyak", "ubud", "amed"]
    assert serpapi.hotel_ziel(offen, {}, heute, kandidaten) == ("ubud", "2,3", "")
    gefragt, folge = {}, []
    for i in range(10):
        tag = heute + timedelta(days=i)
        ziel = serpapi.hotel_ziel(offen, gefragt, tag, kandidaten)
        folge.append(ziel)
        gefragt[ziel] = tag
    # all classes in Google's order, then the most reviewed, then the cheapest: nine in Ubud, then Seminyak
    assert folge[:3] == [("ubud", k, "") for k in serpapi.KLASSEN]
    assert folge[3:6] == [("ubud", k, "13") for k in serpapi.KLASSEN]
    assert len(set(folge[:9])) == 9 and {z[0] for z in folge[:9]} == {"ubud"} and folge[9][0] == "seminyak"
    # after the pause the oldest comes back; areas outside the candidates and without open hotels never
    spaeter = heute + timedelta(days=serpapi.SPERRE_TAGE)
    assert serpapi.hotel_ziel(offen, gefragt, spaeter, kandidaten) == ("ubud", "2,3", "")
    assert serpapi.hotel_ziel({"canggu": 0, "kuta": 9}, gefragt, heute, kandidaten) is None

    # the run asks it and notes it; the villa search stays as it was
    params = []
    s = Speicher(":memory:")
    serpapi.sammeln("k", s, jetzt=JETZT, gegenden=["canggu"], abruf=lambda p: params.append(p) or {"properties": []},
                    anreise_tage=(3,), seiten=1, hotel_gegenden=kandidaten, protokoll=lambda _: None, heute=heute,
                    ziel=("ubud", "4", "13"))
    hotel, villa = params
    assert hotel["q"] == "Ubud, Bali" and hotel["hotel_class"] == "4" and hotel["sort_by"] == "13"
    assert villa["q"] == "Canggu, Bali" and "hotel_class" not in villa and "sort_by" not in villa
    assert s.hotelsuchen() == {("ubud", "4", "13"): heute}
    # Google's own order: no sort_by
    assert "sort_by" not in serpapi.such_parameter("ubud", ANREISE, 3, "hotels", "k", klasse="5")


def test_offene_hotels_je_gegend(tmp_path):
    from fairstay.__main__ import offene_hotels
    s = Speicher(str(tmp_path / "db.sqlite"))
    stays = [_u(1, sterne=None, gegend="ubud"), _u(2, sterne=None, gegend="ubud"), _u(3, sterne=4, gegend="ubud"),
             _u(4, sterne=None, gegend="ubud", art="villa", groesse_unbekannt=True),
             _u(5, sterne=None, gegend="ubud", art="pension"), _u(6, sterne=None, gegend="sanur"),
             _u(7, sterne=None, gegend="ubud", luxus=True)]
    for u in stays:
        s.unterkunft(u)
        if u.id != "ta-g1-d6":  # Sanur's hotel has no price: it does not count
            s.angebot(Angebot(u.id, ANREISE, 3, {"Agoda": 50}, JETZT, quelle="xotelo"))
    s.commit()
    assert offene_hotels(s, JETZT) == {"ubud": 3}


def test_art_von_tripadvisor(tmp_path):
    liste = _xotelo()["liste"]["result"]["list"]
    hotel = xotelo.unterkunft_aus(next(e for e in liste if e["accommodation_type"] == "Hotel"), "canggu")
    assert hotel.typ == "Hotel" and seite.typ_wort(hotel) == ""
    resort = replace(hotel, typ="Resort")
    assert seite.typ_wort(resort) == "Resort" and seite.typ_wort(replace(resort, luxus=True)) == ""
    # only where it agrees with our kind: a "Villa" named a guesthouse stays a guesthouse
    assert seite.typ_wort(replace(hotel, art="pension", typ="Bed and Breakfast")) == "B&B"
    assert seite.typ_wort(replace(hotel, art="pension", typ="Villa")) == ""
    # an answer without the type keeps the known one
    s = Speicher(str(tmp_path / "db.sqlite"))
    s.unterkunft(resort)
    s.unterkunft(replace(resort, typ=""))
    assert s.unterkuenfte()[resort.id].typ == "Resort"



def test_villenanlage_am_namen():
    """A TripAdvisor "villa" of unknown size named like a group of villas is shown and explained as one."""
    anlage = _u(1, name="Asa Bali Luxury Villas & Spa", art="villa", groesse_unbekannt=True, sterne=None)
    haus = _u(2, name="Villa Teresa", art="villa", groesse_unbekannt=True, sterne=None)
    assert modell.villenanlage(anlage) and not modell.villenanlage(haus)
    assert not modell.villenanlage(replace(anlage, groesse_unbekannt=False, schlafzimmer=2))
    assert seite.typ_wort(anlage) == "Villenanlage" and seite.typ_wort(haus) == ""
    a = Angebot(anlage.id, ANREISE, 3, {"Agoda": 80}, JETZT, quelle="xotelo")
    assert modell.ohne_vergleich(anlage, a).startswith("Villenanlage")
    assert modell.ohne_vergleich(haus, a).startswith("Zahl der Schlafzimmer unbekannt")


def test_gleicher_name_etwas_weiter_weg():
    ta = _u(1, name="The Kayuan Lumbur Resort Ubud", sterne=None, lat=-8.5000, lon=115.2600)
    google = Unterkunft("g1", "The Kayuan Lumbur Resort Ubud", "ubud", "hotel", sterne=3, lat=-8.5028, lon=115.2600)
    assert 250 < xotelo._meter(ta, google) < 1000 and xotelo.gleich(ta, google)
    # beyond 250 m only the same words, at least two of them
    assert xotelo.gleich(replace(ta, name="Kayuan Lumbur Hotel & Spa Ubud"), google)  # general words do not count
    assert not xotelo.gleich(replace(ta, name="Kayuan Lumbur Garden"), google)
    assert not xotelo.gleich(replace(ta, name="Kayuan Resort"), replace(google, name="Kayuan Hotel"))
    assert not xotelo.gleich(ta, replace(google, lat=-8.5100))


def test_fotos_nur_von_den_bildservern_der_quellen(tmp_path):
    # TripAdvisor's list and Google's answer name a photo; only https on their own image servers is kept
    hotel = next(e for e in _xotelo()["liste"]["result"]["list"] if e["accommodation_type"] == "Hotel")
    assert xotelo.unterkunft_aus(hotel, "canggu").bild.startswith("https://dynamic-media-cdn.tripadvisor.com/")
    for falsch in ("http://dynamic-media-cdn.tripadvisor.com/a.jpg", "https://googleusercontent.com.evil.org/a.jpg",
                   "javascript:alert(1)", "https://example.com/a.jpg", None, 7):
        assert modell.bild_link(falsch) == ""
    prop = {"name": "Villa Foto 2BR", "type": "vacation rental", "property_token": "T1",
            "images": [{"thumbnail": "https://example.com/x.jpg"},
                       {"thumbnail": "https://lh3.googleusercontent.com/p/abc=s287-w287-h192-n-k-no-v1"}]}
    u = serpapi.unterkunft_aus(prop, "canggu")
    assert u.bild == "https://lh3.googleusercontent.com/p/abc=s287-w287-h192-n-k-no-v1"
    # an answer without a photo keeps the one known; the stored list of TripAdvisor is read again
    speicher = Speicher(str(tmp_path / "s.sqlite"))
    speicher.unterkunft(u)
    speicher.unterkunft(replace(u, bild=""))
    assert speicher.unterkuenfte()[u.id].bild == u.bild
    ohne = xotelo.unterkunft_aus({**hotel, "image": ""}, "canggu")
    speicher.unterkunft(ohne)
    ordner = tmp_path / "roh" / "2026-12-20"
    ordner.mkdir(parents=True)
    (ordner / "xotelo-canggu-2026-12-23.json").write_text(json.dumps({"liste": [hotel], "preise": {}}))
    (ordner / "xotelo-kaputt.json").write_text("nicht json")
    assert xotelo.einlesen(tmp_path / "roh", speicher) == 1
    assert speicher.unterkuenfte()[ohne.id].bild.endswith("aston-canggu-beach-resort.jpg")
    k = seite.katalog(speicher.unterkuenfte(), [], {}, fotos=True)
    assert {o["id"]: o["bild"] for o in k.orte}[ohne.id].endswith("aston-canggu-beach-resort.jpg")
    # the page shows no foreign photos while their rights are not cleared
    assert seite.FREMDE_FOTOS is False
    assert not any("bild" in o for o in seite.katalog(speicher.unterkuenfte(), [], {}).orte)


def _eintrag(liste_ort, ort, nummer, name="Hotel", note=4.5):
    return {"key": f"{liste_ort}-d{nummer}", "name": f"{name} {nummer}", "accommodation_type": "Hotel",
            "review_summary": {"rating": note, "count": 50}, "geo": {"latitude": -8.69, "longitude": 115.26},
            "url": f"https://www.tripadvisor.com/Hotel_Review-{ort}-d{nummer}-Reviews-X-Y.html"}


def test_xotelo_verschachtelte_listen_zuordnen():
    # Denpasar's list holds Sanur's hotels (TripAdvisor nests its places), with the key of Denpasar's list
    denpasar = [_eintrag("g297694", "g297700", 1), _eintrag("g297694", "g297694", 2),
                _eintrag("g297694", "g19515105", 3)]  # Sanur Kauh: a place of no area of ours
    sanur = [_eintrag("g297700", "g297700", 1), _eintrag("g297700", "g19515105", 3)]
    z = xotelo.zuordnen({"denpasar": denpasar, "sanur": sanur})
    assert [e["key"] for e in z["sanur"]] == ["g297700-d1", "g19515105-d3"]  # own place, then the smaller list
    assert [e["key"] for e in z["denpasar"]] == ["g297694-d2"]
    # also when Sanur's list is not asked: a hotel goes to the area of its own place
    z = xotelo.zuordnen({"denpasar": denpasar})
    assert [e["key"] for e in z["sanur"]] == ["g297700-d1"]
    assert [e["key"] for e in z["denpasar"]] == ["g297694-d2", "g19515105-d3"]


def test_xotelo_verteilen():
    assert xotelo.verteilen({"ubud": 1700, "canggu": 800, "bedugul": 12}, 250) == {"ubud": 169, "canggu": 80,
                                                                                   "bedugul": 5}
    assert xotelo.verteilen({"a": 3, "b": 4}, 500) == {"a": 3, "b": 4}


def test_xotelo_doppelte_aus_frueheren_laeufen(tmp_path):
    s = Speicher(str(tmp_path / "x.sqlite"))
    alt = xotelo.unterkunft_aus(_eintrag("g311298", "g5323528", 7), "canggu")  # Pererenan, kept under Canggu
    s.unterkunft(alt)
    s.angebot(Angebot(alt.id, ANREISE, 3, {"Agoda": 50}, JETZT, quelle="xotelo"))
    s.commit()
    neu = xotelo.zuordnen({"canggu": [_eintrag("g311298", "g5323528", 7)]})
    u = xotelo.unterkunft_aus(neu["pererenan"][0], "pererenan")
    s.unterkunft(u)
    assert u.id == "ta-g5323528-d7" and s.ta_vereinen([u.id]) == 1
    assert set(s.unterkuenfte()) == {"ta-g5323528-d7"}
    assert [a.unterkunft_id for a in s.angebote(JETZT - timedelta(hours=1))] == ["ta-g5323528-d7"]


def test_alle_gegenden_vollstaendig():
    from fairstay import gegenden
    ids = {g.id for g in gegenden.GEGENDEN}
    orte = [o for g in gegenden.GEGENDEN for o in g.ta]
    assert len(ids) == len(gegenden.GEGENDEN) >= 35 and len(orte) == len(set(orte))
    for g in gegenden.GEGENDEN:
        assert g.teil in gegenden.TEILE and g.name and g.text
        assert all(n in ids and g.id in gegenden.NACH_ID[n].nachbarn for n in g.nachbarn), g.id
        s_, w, n_, o = strand.KARTE
        assert s_ <= g.mitte[0] <= n_ and w <= g.mitte[1] <= o, g.id
    assert set(xotelo.ORTE) == {g.id for g in gegenden.GEGENDEN if g.ta}
    assert set(modell.GEGEND_NAMEN) == ids and set(seite.GEGEND_TEXT) == ids


def test_xotelo_frisch_fragt_die_sichtbaren_preise_neu(tmp_path):
    """Between the big runs the prices the page shows first are asked again: deals first, then the cheapest of an
    area, the oldest first; one per property, for the same dates, each stored with the minute it was seen."""
    from types import SimpleNamespace as NS

    def erg(nr, stufe, preis, gegend, alter_min, anreise=date(2026, 12, 25), quelle="xotelo"):
        u = Unterkunft(id=f"ta-g1-d{nr}", name=f"Haus {nr}", gegend=gegend, art="hotel", quelle=f"ta:g1-d{nr}")
        a = Angebot(u.id, anreise, 3, {"Agoda.com": preis}, JETZT - timedelta(minutes=alter_min), quelle=quelle,
                    links={"Tripadvisor": "https://www.tripadvisor.com/x"})
        return NS(unterkunft=u, angebot=a, bewertung=NS(stufe=stufe, preis=preis))

    ergebnisse = [
        erg(1, "fair", 90, "canggu", 300), erg(2, "gut", 80, "canggu", 100), erg(3, "top", 60, "ubud", 50),
        erg(4, "sehr_gut", 70, "ubud", 400), erg(5, "fair", 20, "amed", 200), erg(6, "top", 50, "ubud", 10),
        erg(7, "top", 40, "ubud", 600, anreise=date(2026, 12, 19)), erg(8, "top", 40, "ubud", 600, quelle="google"),
        erg(9, "teuer", 300, "canggu", 900), erg(10, "fair", 95, "canggu", 900), erg(11, "fair", 99, "canggu", 900),
        erg(12, "fair", 98, "canggu", 900),
    ]
    heute = date(2026, 12, 20)
    wahl = [e.unterkunft.id.split("d")[-1] for e in xotelo.frisch_auswahl(ergebnisse, 20, JETZT, heute)]
    # deals (one seen 10 min ago is too new; a past arrival and Google left out), then the 3 cheapest of each
    # area (Canggu: 2 is a deal already, 1 and 10), the oldest first
    assert wahl == ["3", "4", "2", "10", "1", "5"]
    assert len(xotelo.frisch_auswahl(ergebnisse, 2, JETZT, heute)) == 2

    gefragt, uhr = [], iter(JETZT + timedelta(minutes=m) for m in range(100))

    def abruf(pfad, params):
        gefragt.append((params["hotel_key"], params["chk_in"], params["chk_out"]))
        return {"error": None, "result": {"rates": [{"name": "Agoda.com", "code": "Agoda", "rate": 55, "tax": 0}]}}

    s = Speicher(str(tmp_path / "f.sqlite"))
    n = xotelo.auffrischen(s, ergebnisse, 3, jetzt=JETZT, abruf=abruf, warten=lambda _: None, heute=heute,
                           uhr=lambda: next(uhr), protokoll=print)
    assert n == 3 and gefragt[0] == ("g1-d3", "2026-12-25", "2026-12-28")
    neu = s.angebote(JETZT - timedelta(hours=1))
    assert {a.unterkunft_id for a in neu} == {"ta-g1-d3", "ta-g1-d4", "ta-g1-d2"}
    assert sorted(a.abgefragt for a in neu) == [JETZT + timedelta(minutes=m) for m in range(3)]
    assert all(a.quelle == "xotelo" and a.links for a in neu)
    # the time is up: nothing more is asked
    gefragt.clear()
    assert xotelo.auffrischen(s, ergebnisse, 5, jetzt=JETZT, abruf=abruf, warten=lambda _: None, heute=heute,
                              bis=JETZT, uhr=lambda: JETZT) == 0 and not gefragt
