"""The page's JavaScript against the Python it mirrors: the rating (bewertung.js vs modell.py), the links with the
visitor's dates and party (links.js vs seite.py), and the live gateway's own tests (live/worker.test.mjs).
Skipped where node is not installed."""

import json
import shutil
import subprocess
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from fairstay import fluege, modell, seite
from fairstay.__main__ import lauf_nummer, neueste
from fairstay.modell import Angebot, Unterkunft

WURZEL = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
braucht_node = pytest.mark.skipif(NODE is None, reason="node fehlt")
JETZT = datetime(2026, 12, 19, 8, 0)
ANREISE = date(2026, 12, 23)


def _node(code: str, tmp_path: Path) -> object:
    """Run a script with FairBewertung and FairLinks loaded; it prints one JSON value."""
    skript = tmp_path / "t.cjs"
    skript.write_text(
        f"const FairBewertung = require({json.dumps(str(WURZEL / 'fairstay' / 'bewertung.js'))});\n"
        f"const FairLinks = require({json.dumps(str(WURZEL / 'fairstay' / 'links.js'))});\n" + code,
        encoding="utf-8")
    aus = subprocess.run([NODE, str(skript)], capture_output=True, text=True, timeout=60)
    assert aus.returncode == 0, aus.stderr
    return json.loads(aus.stdout)


def _markt() -> tuple[dict[str, Unterkunft], list[Angebot]]:
    """A small market of TripAdvisor prices: villas of three sizes, hotels of two classes, guesthouses, areas with
    neighbours, a site far below the others, a stay that is too cheap to believe, one without a class."""
    unterkuenfte, angebote = {}, []

    def dazu(i, preise, **kw):
        werte = dict(id=f"ta-{i}", name=f"Stay {i}", gegend="canggu", art="villa", schlafzimmer=2, pool="eigener",
                     strand_minuten=5 + i % 17, bewertung=round(8.0 + (i % 10) / 5, 1), anzahl_bewertungen=5 + i * 3,
                     fruehstueck=i % 3 == 0, quelle=f"ta:g1-d{i}")
        werte.update(kw)
        u = Unterkunft(**werte)
        unterkuenfte[u.id] = u
        angebote.append(Angebot(u.id, ANREISE, 3, preise, JETZT, quelle="xotelo"))

    for i in range(24):  # villas: 1 to 3 bedrooms, Canggu and Pererenan
        sz = 1 + i % 3
        basis = 60 + 35 * sz + (i * 7) % 40
        dazu(i, {"Booking.com": basis, "Agoda.com": basis * 1.04, "Trip.com": basis * 0.98},
             schlafzimmer=sz, gegend="pererenan" if i % 4 == 0 else "canggu", personal=i % 5 == 0)
    dazu(30, {"Booking.com": 70, "Agoda.com": 72, "Vio.com": 31}, schlafzimmer=2)  # one site far below the others
    dazu(31, {"Booking.com": 35}, schlafzimmer=2)  # more than half below the market
    dazu(32, {"Booking.com": 40, "Agoda.com": 41, "Expedia": 42}, schlafzimmer=2, bewertung=9.4)  # three sites agree
    for i in range(40, 60):  # hotels of 3 and 4 stars
        sterne = 3 + i % 2
        basis = 30 + 20 * (sterne - 3) + (i * 5) % 25
        dazu(i, {"Booking.com": basis, "Hotels.com": basis + 3}, art="hotel", schlafzimmer=1, sterne=sterne,
             pool="gemeinsam", gegend="seminyak" if i % 3 else "canggu")
    dazu(61, {"Booking.com": 44}, art="hotel", schlafzimmer=1, sterne=None, pool="gemeinsam")  # class unknown
    for i in range(70, 82):  # guesthouses in Uluwatu and Bingin, some by the cliffs
        dazu(i, {"Agoda.com": 18 + (i * 3) % 20}, art="pension", schlafzimmer=1, pool="keiner",
             gegend="bingin" if i % 2 else "uluwatu", strand_minuten=3 + i % 30)
    dazu(90, {"Booking.com": 120}, schlafzimmer=2, groesse_unbekannt=True)  # size unknown
    return unterkuenfte, angebote


@braucht_node
def test_bewertung_im_browser_wie_in_python(tmp_path):
    unterkuenfte, angebote = _markt()
    ergebnisse = modell.bewerte_markt(unterkuenfte, angebote, {})
    k = seite.katalog(unterkuenfte, ergebnisse, {})
    preise = {a.unterkunft_id: sorted(a.preise.items(), key=lambda kv: kv[1]) for a in angebote}
    js = _node(f"""
const M = FairBewertung.erstellen({json.dumps(seite.modell_konstanten())});
const orte = {json.dumps(k.orte)};
const preise = new Map(Object.entries({json.dumps(preise)}));
const aus = {{}};
for (const [id, b] of M.alleBewerten(orte, preise)) aus[id] = [b.stufe, b.plattform, b.preis, b.fair ? b.fair.wert : null,
  b.markt, b.fair ? b.fair.vergleiche.slice().sort() : [], b.hinweis];
console.log(JSON.stringify(aus));
""", tmp_path)
    stufen = set()
    for e in ergebnisse:
        b = e.bewertung
        stufe, plattform, preis, fair, markt, vergleiche, hinweis = js[e.unterkunft.id]
        stufen.add(b.stufe)
        assert (stufe, plattform, preis) == (b.stufe, b.plattform, b.preis), e.unterkunft.id
        assert fair == pytest.approx(b.fair.wert if b.fair else None), e.unterkunft.id
        assert markt == pytest.approx(b.marktabschlag), e.unterkunft.id
        assert vergleiche == sorted(b.fair.vergleiche if b.fair else []), e.unterkunft.id
        assert (hinweis or "")[:15] == (b.hinweis or "")[:15], e.unterkunft.id  # the page words some shorter
    # the market reaches every level that matters, so the comparison means something
    assert {"sehr_gut", "gut", "fair", "teuer", "keine"} <= stufen
    assert js["ta-30"][1:3] == ["Booking.com", 70]  # the site far below the others is not the rated price
    assert js["ta-32"][0] == "gut" and js["ta-31"][0] == "keine"


def _flug(**kw):
    werte = dict(von="FRA", nach="DPS", hin="2027-01-05", zurueck="2027-01-19", erwachsene=1, kinder=[], babys=0,
                 klasse=1)
    werte.update(kw)
    return werte


@braucht_node
def test_links_mit_reisedaten_und_gaesten(tmp_path):
    f_hin = fluege.Flug("FRA", "DPS", date(2027, 1, 5), date(2027, 1, 19), 728, JETZT, quelle="google")
    f_einfach = fluege.Flug("MUC", "DPS", date(2027, 2, 1), None, 500, JETZT, quelle="google")
    reise = {"an": "2026-12-23", "ab": "2026-12-26", "erwachsene": 3, "kinder": [1, 7], "zimmer": 2}
    villa = {"sz": 3, "unbek": False, "lat": -8.6431, "lon": 115.1286}
    links = _node(f"""
const L = FairLinks, r = {json.dumps(reise)};
console.log(JSON.stringify({{
  gfHin: L.googleFlights({json.dumps(_flug())}), gfHinOhne: L.googleFlights({json.dumps(_flug())}, false),
  gfEinfach: L.googleFlights({json.dumps(_flug(von="MUC", hin="2027-02-01", zurueck=""))}),
  gfFamilie: L.googleFlights({json.dumps(_flug(erwachsene=2, kinder=[5], babys=1, klasse=3))}),
  booking: L.booking('Villa Pererenan - Three-Bedroom Villa', r, '123456'),
  agoda: L.seitenSuche('Agoda.com', 'Villa Pererenan - Three-Bedroom Villa', r),
  expedia: L.seitenSuche('Expedia.co.uk', 'Villa Pererenan', r),
  hotelsCom: L.seitenSuche('Hotels.com', 'Villa Pererenan', r),
  trip: L.seitenSuche('Trip.com', 'Villa Pererenan', r),
  bookingSuche: L.seitenSuche('Booking.com', 'Villa Pererenan', r, '123456'),
  andere: L.seitenSuche('Priceline', 'Villa Pererenan', r),
  agodaOhneKinder: L.agoda('Hotel X', {{ ...r, kinder: [], erwachsene: 2, zimmer: 1 }}),
  airbnb: L.airbnb({json.dumps(villa)}, 'Pererenan', r),
  airbnbSuche: L.airbnbSuche('Nusa Penida', r, {{schlafzimmer: 2, pool: true, budget: 150}}),
  airbnbSucheLeer: L.airbnbSuche('Ubud', r),
  sky: L.skyscanner({json.dumps(_flug(erwachsene=2, kinder=[5], babys=1, klasse=3))}),
  avia: L.aviasales({json.dumps(_flug(erwachsene=2, kinder=[5], babys=1))}, 'm1'),
  aviaEinfach: L.aviasales({json.dumps(_flug(zurueck=""))}, ''),
  marker: L.mitMarker('/search/FRA0501DPS19011?t=x&marker=alt', '777'),
  markerJs: L.mitMarker('javascript:alert(1)', '777'),
  google: L.googleHotels('ChkQ/x'),
  route: L.mapsRoute([-8.748, 115.167], [-8.5069, 115.2625]),
  karte: L.mapsSuche('Restaurants Ubud, Bali'),
  touren: L.touren('Nusa Penida, Bali'),
  wiki: L.wikipedia('de:Pura Tanah Lot'),
  wikiFremd: L.wikipedia('javascript:alert(1)'),
  wikiLeer: L.wikipedia(''),
}}));
""", tmp_path)
    # Google Flights byte for byte as in Python (the address without dates is SerpApi's real one)
    assert links["gfHin"] == seite.google_flights(f_hin)
    assert links["gfHinOhne"] == seite.google_flights(f_hin, mit_daten=False)
    assert links["gfEinfach"] == seite.google_flights(f_einfach)
    import base64
    tfs = parse_qs(urlsplit(links["gfFamilie"]).query)["tfs"][0]
    roh = base64.urlsafe_b64decode(tfs + "=" * (-len(tfs) % 4))
    assert roh.count(b"\x40\x01") == 2 and b"\x40\x02" in roh and b"\x40\x04" in roh and b"\x48\x03" in roh
    # Booking.com: the property (not the unit), the dates, everyone, the children's ages, the rooms, the partner
    q = parse_qs(urlsplit(links["booking"]).query)
    assert q["ss"] == ["Villa Pererenan, Bali"] and q["checkin"] == ["2026-12-23"] and q["checkout"] == ["2026-12-26"]
    assert q["group_adults"] == ["3"] and q["group_children"] == ["2"] and q["age"] == ["1", "7"]
    assert q["no_rooms"] == ["2"] and q["aid"] == ["123456"]
    # the other sites' searches: the property, the dates, the party per room, the children's ages
    teile = urlsplit(links["agoda"])
    q = parse_qs(teile.query)
    assert teile.netloc == "www.agoda.com" and teile.path == "/de-de/search"
    assert q["textToSearch"] == ["Villa Pererenan, Bali"] and q["checkIn"] == ["2026-12-23"]
    assert q["checkOut"] == ["2026-12-26"] and q["rooms"] == ["2"] and q["adults"] == ["3"]
    assert q["children"] == ["2"] and q["childAges"] == ["1,7"]
    assert "childAges" not in parse_qs(urlsplit(links["agodaOhneKinder"]).query)
    for schluessel, host in (("expedia", "www.expedia.de"), ("hotelsCom", "de.hotels.com")):
        teile = urlsplit(links[schluessel])
        q = parse_qs(teile.query)
        assert teile.netloc == host and teile.path == "/Hotel-Search"
        assert q["destination"] == ["Villa Pererenan, Bali"] and q["startDate"] == ["2026-12-23"]
        assert q["endDate"] == ["2026-12-26"] and q["rooms"] == ["2"] and q["adults"] == ["2,1"]
        assert q["children"] == ["1_1,1_7"]
    teile = urlsplit(links["trip"])
    q = parse_qs(teile.query)
    assert teile.netloc == "de.trip.com" and teile.path == "/hotels/list"
    assert q["keyword"] == ["Villa Pererenan, Bali"] and q["checkin"] == ["2026-12-23"] and q["adult"] == ["3"]
    assert q["crn"] == ["2"] and q["ages"] == ["1,7"]
    assert parse_qs(urlsplit(links["bookingSuche"]).query)["aid"] == ["123456"] and links["andere"] == ""
    # Airbnb: whole homes around the villa, at least its bedrooms; a child under 2 is an infant there
    teile = urlsplit(links["airbnb"])
    q = parse_qs(teile.query)
    assert teile.netloc == "www.airbnb.de" and teile.path == "/s/Pererenan--Bali--Indonesia/homes"
    assert q["checkin"] == ["2026-12-23"] and q["adults"] == ["3"] and q["children"] == ["1"] and q["infants"] == ["1"]
    assert q["min_bedrooms"] == ["3"] and q["room_types[]"] == ["Entire home/apt"]
    assert float(q["ne_lat"][0]) > -8.6431 > float(q["sw_lat"][0])
    # Airbnb's search for an area with the wishes of the filter
    teile = urlsplit(links["airbnbSuche"])
    q = parse_qs(teile.query)
    assert teile.netloc == "www.airbnb.de" and teile.path == "/s/Nusa-Penida--Bali--Indonesia/homes"
    assert q["min_bedrooms"] == ["2"] and q["amenities[]"] == ["7"] and q["price_max"] == ["150"]
    assert q["checkout"] == ["2026-12-26"] and q["adults"] == ["3"] and q["room_types[]"] == ["Entire home/apt"]
    q = parse_qs(urlsplit(links["airbnbSucheLeer"]).query)
    assert "min_bedrooms" not in q and "amenities[]" not in q and "price_max" not in q
    # Skyscanner and Aviasales with the party
    teile = urlsplit(links["sky"])
    q = parse_qs(teile.query)
    assert teile.path == "/transport/fluge/fra/dps/270105/270119/"
    assert q["adultsv2"] == ["2"] and q["childrenv2"] == ["5|1"] and q["cabinclass"] == ["business"] and q["rtn"] == ["1"]
    assert links["avia"] == "https://www.aviasales.com/search/FRA0501DPS1901211?marker=m1"
    assert links["aviaEinfach"] == "https://www.aviasales.com/search/FRA0501DPS1"
    assert links["marker"] == "https://www.aviasales.com/search/FRA0501DPS19011?t=x&marker=777"
    assert links["markerJs"] == ""
    assert links["google"] == "https://www.google.com/travel/hotels/entity/ChkQ%2Fx?hl=de&gl=de"
    # trip planner: Google Maps URLs (api=1) and GetYourGuide's search
    teile = urlsplit(links["route"])
    q = parse_qs(teile.query)
    assert teile.netloc == "www.google.com" and teile.path == "/maps/dir/"
    assert q == {"api": ["1"], "origin": ["-8.7480,115.1670"], "destination": ["-8.5069,115.2625"], "travelmode": ["driving"]}
    q = parse_qs(urlsplit(links["karte"]).query)
    assert urlsplit(links["karte"]).path == "/maps/search/" and q == {"api": ["1"], "query": ["Restaurants Ubud, Bali"]}
    teile = urlsplit(links["touren"])
    assert teile.netloc == "www.getyourguide.de" and parse_qs(teile.query) == {"q": ["Nusa Penida, Bali"]}
    # Wikipedia from OpenStreetMap's tag, nothing for anything else
    assert links["wiki"] == "https://de.wikipedia.org/wiki/Pura_Tanah_Lot"
    assert links["wikiFremd"] == "" and links["wikiLeer"] == ""


@braucht_node
def test_live_vermittler(tmp_path):
    aus = subprocess.run([NODE, "--test", str(WURZEL / "live" / "worker.test.mjs")], capture_output=True, text=True,
                         timeout=120, cwd=WURZEL)
    assert aus.returncode == 0, aus.stdout + aus.stderr


def test_fenster_inhalt_ohne_nullbasis():
    """Safari collapsed the scrolling body of sheets without a fixed height to nothing with 'flex: 1' (0% basis):
    the guests' sheet showed only its title and button."""
    import re
    css = (WURZEL / "fairstay" / "seite.html").read_text(encoding="utf-8")
    for klasse in ("dlg-inhalt", "blatt-scroll"):
        regel = re.search(r"^\." + klasse + r" \{([^}]*)\}", css, re.M)
        assert regel and "flex: 1 1 auto" in regel.group(1) and "min-height: 0" in regel.group(1), klasse


def test_skripte_ohne_schliessendes_tag():
    # both scripts are inlined into the page: "</" would end the script element
    for name in ("bewertung.js", "links.js"):
        assert "</" not in (WURZEL / "fairstay" / name).read_text(encoding="utf-8")
    assert "{{BEWERTUNG_JS}}" in seite.SEITE and "{{LINKS_JS}}" in seite.SEITE and "{{DATEN}}" in seite.SEITE


def test_neuestes_angebot_je_reise():
    alt = Angebot("v1", ANREISE, 3, {"Agoda": 90}, JETZT - timedelta(hours=6), quelle="xotelo")
    neu = Angebot("v1", ANREISE, 3, {"Agoda": 99}, JETZT, quelle="xotelo")
    anders = Angebot("v1", ANREISE + timedelta(days=1), 3, {"Agoda": 80}, JETZT - timedelta(hours=6), quelle="xotelo")
    assert sorted((a.anreise, a.preise["Agoda"]) for a in neueste([neu, alt, anders])) == [
        (ANREISE, 99), (ANREISE + timedelta(days=1), 80)]


def test_lauf_nummer_folgt_den_zeitplaenen():
    # the four schedules (22:23, 03:53, 09:53, 15:53 UTC) take the arrivals in turn, also when GitHub starts late
    plan = ["2026-12-20T22:23", "2026-12-21T03:53", "2026-12-21T09:53", "2026-12-21T15:53", "2026-12-21T22:23"]
    nummern = [lauf_nummer(datetime.fromisoformat(t)) for t in plan]
    assert [n - nummern[0] for n in nummern] == [0, 1, 2, 3, 4]
    spaet = [lauf_nummer(datetime.fromisoformat(t) + timedelta(hours=2, minutes=30)) for t in plan]
    assert spaet == nummern


def test_seite_mit_eigener_datendatei(tmp_path):
    from fairstay.__main__ import main
    main(["demo", "--db", str(tmp_path / "d.sqlite"), "--ausgabe", str(tmp_path / "ganz")])
    ganz = (tmp_path / "ganz" / "index.html").read_text()
    anfang = '<script id="daten" type="application/json">'
    daten = ganz.split(anfang, 1)[1].split("</script>", 1)[0]
    html, json_text = seite.aufteilen(ganz)
    assert json_text == daten and json.loads(json_text)["orte"]
    name = html.split('data-src="', 1)[1].split('"', 1)[0]
    assert name.startswith("daten.json?v=") and len(name) == len("daten.json?v=") + 12
    assert f'<link rel="preload" href="{name}" as="fetch" crossorigin="anonymous">' in html.split("</head>", 1)[0]
    assert html.split(f'data-src="{name}">', 1)[1].startswith("</script>")  # no data left in the page
    # the app runs only after the data is there: it waits as text in its own script element
    assert '<script id="app" type="text/plain">' in html and "fetch(tag.dataset.src)" in html
    # other data, other name: a browser cache never pairs a new page with old data
    assert seite.aufteilen(ganz.replace('"demo":true', '"demo":false'))[0] != html
    # the command writes both files and removes a stale daten.json when built whole again
    from fairstay.__main__ import _bewerten_und_bauen
    from fairstay.speicher import Speicher
    s = Speicher(tmp_path / "d.sqlite")
    _bewerten_und_bauen(s, tmp_path / "pages", demo_daten=True, getrennt=True)
    assert (tmp_path / "pages" / "daten.json").exists() and 'data-src="daten.json?v=' in (tmp_path / "pages" / "index.html").read_text()
    _bewerten_und_bauen(s, tmp_path / "pages", demo_daten=True)
    s.close()
    assert not (tmp_path / "pages" / "daten.json").exists()


def test_familien_und_fruehstueck_aus_beiden_quellen():
    from fairstay import serpapi
    daten = json.loads((WURZEL / "tests" / "fixtures" / "serpapi-villa-canggu.json").read_text())
    props = daten["properties"]
    kinder = [p for p in props if "Kid-friendly" in (p.get("amenities") or [])]
    assert kinder and all(serpapi.unterkunft_aus(p, "canggu").kinderfreundlich for p in kinder)
    assert not any(serpapi.unterkunft_aus(p, "canggu").kinderfreundlich for p in props if p not in kinder)
    # a TripAdvisor entry stands for its Google pair and takes over what only Google says
    ta = Unterkunft(id="ta-g1-d2", name="Villa Sari", gegend="canggu", art="villa", schlafzimmer=2, quelle="g1-d2")
    g = Unterkunft(id="g-villa-sari", name="Villa Sari", gegend="canggu", art="villa", schlafzimmer=2,
                   fruehstueck=True, kinderfreundlich=True)
    o = seite.katalog({ta.id: ta, g.id: g}, [], {ta.id: g.id}).orte
    eintrag = next(x for x in o if x["id"] == ta.id)
    assert eintrag["fr"] is True and eintrag["kf"] is True


@braucht_node
def test_flugsuche_ab_einem_land(tmp_path):
    """From a whole country: Google Flights gets every airport on both legs, Skyscanner the country, Aviasales the
    first airport (the cheapest one seen); the page data carry the countries with their airports."""
    land = {**_flug(), "von": ["MUC", "FRA", "BER"], "land": "de"}
    links = _node(f"""
const L = FairLinks;
console.log(JSON.stringify({{ gf: L.googleFlights({json.dumps(land)}), sky: L.skyscanner({json.dumps(land)}),
  avia: L.aviasales({json.dumps(land)}, '') }}));
""", tmp_path)
    import base64
    tfs = parse_qs(urlsplit(links["gf"]).query)["tfs"][0]
    roh = base64.urlsafe_b64decode(tfs + "=" * (-len(tfs) % 4))
    for code in (b"MUC", b"FRA", b"BER"):
        assert roh.count(code) == 2  # once from, once back to
    assert roh.count(b"DPS") == 2
    assert urlsplit(links["sky"]).path.startswith("/transport/fluge/de/dps/")
    assert urlsplit(links["avia"]).path.startswith("/search/MUC")
    from fairstay.__main__ import main
    main(["demo", "--db", str(tmp_path / "d.sqlite"), "--ausgabe", str(tmp_path / "seite")])
    text = (tmp_path / "seite" / "index.html").read_text()
    daten = json.loads(text.split('<script id="daten" type="application/json">')[1].split("</script>")[0])
    laender = {l: (n, c) for l, n, c in daten["laender"]}
    assert laender["DE"][0] == "Deutschland" and laender["DE"][1][:2] == ["FRA", "MUC"] and "GVA" in laender["CH"][1]
    assert all(len(f) == 3 and f[2] in laender for f in daten["flughaefen"])
