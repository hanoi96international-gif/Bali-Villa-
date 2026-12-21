import json
from datetime import date

import pytest

from fairstay import sterne, strand
from fairstay.modell import Unterkunft


def _antwort():
    return {"elements": [
        {"type": "node", "lat": -8.7214, "lon": 115.1711, "tags": {"tourism": "hotel", "name": "Hard Rock Hotel Bali",
                                                                   "stars": "5"}},
        {"type": "way", "center": {"lat": -8.7180, "lon": 115.1690},
         "tags": {"tourism": "hotel", "name": "Padma Resort Legian", "stars": "5"}},
        {"type": "way", "center": {"lat": -8.6758, "lon": 115.4918},
         "tags": {"tourism": "hotel", "name": "Hotel Arsa Santhi Nusa Penida", "stars": "3.5"}},
        {"type": "node", "lat": -8.7, "lon": 115.2, "tags": {"tourism": "hotel", "name": "Ohne Klasse", "stars": "0"}},
        {"type": "node", "lat": -8.7, "lon": 115.2, "tags": {"tourism": "hotel", "stars": "4"}},  # no name
    ]}


def test_sterne_lesen():
    assert [sterne.wert(w) for w in ("5", "3.5", "4,5", "4S", " 2 ", "0", "6", "", None, "***")] == \
        [5, 3, 4, 4, 2, None, None, None, None, None]
    assert sterne.hotels_aus(_antwort()) == [["Hard Rock Hotel Bali", 5, -8.7214, 115.1711],
                                             ["Hotel Arsa Santhi Nusa Penida", 3, -8.6758, 115.4918],
                                             ["Padma Resort Legian", 5, -8.718, 115.169]]


def test_sterne_holen_vom_naechsten_server(tmp_path):
    gefragt = []

    def anfragen(url, daten, methode):
        gefragt.append((url, methode))
        assert '["stars"]' in daten["data"] and "out tags center" in daten["data"]
        if len(gefragt) < 3:
            raise RuntimeError("HTTP 502")
        return _antwort()

    ziel = tmp_path / "daten" / "sterne.json"
    assert sterne.holen(ziel, heute=date(2026, 12, 21), anfragen=anfragen, protokoll=lambda _: None) == 3
    assert gefragt[:2] == [(strand.OVERPASS_URLS[0], "POST"), (strand.OVERPASS_URLS[0], "GET")]
    daten = json.loads(ziel.read_text())
    assert daten["stand"] == "2026-12-21" and daten["quelle"] == strand.NAMEN and len(daten["hotels"]) == 3
    assert sterne.aktuell(ziel, 30, date(2027, 1, 20)) and not sterne.aktuell(ziel, 30, date(2027, 1, 21))
    assert not sterne.aktuell(tmp_path / "fehlt.json", 30, date(2026, 12, 21))
    assert [o.name for o in sterne.laden(ziel)][0] == "Hard Rock Hotel Bali" and sterne.laden(None) == []
    # no server with hotels: an error, the old file stays
    with pytest.raises(RuntimeError):
        sterne.holen(ziel, anfragen=lambda *a: {"elements": []}, protokoll=lambda _: None)
    assert json.loads(ziel.read_text())["hotels"] == daten["hotels"]


def test_sterne_nur_fuer_dasselbe_hotel(tmp_path):
    ziel = tmp_path / "sterne.json"
    ziel.write_text(json.dumps({"stand": "2026-12-21", "hotels": sterne.hotels_aus(_antwort())}))
    osm = sterne.laden(ziel)

    def u(i, name, lat, lon, **kw):
        return Unterkunft(id=f"ta-{i}", name=name, gegend="kuta", art=kw.pop("art", "hotel"), lat=lat, lon=lon, **kw)

    stays = {x.id: x for x in (
        u(1, "Hard Rock Hotel Bali", -8.7216, 115.1713),
        u(2, "Rama Residence Padma", -8.7182, 115.1692),  # the neighbour of Padma Resort: one word is not enough
        u(3, "Padma Resort Legian", -8.7200, 115.1690),
        u(4, "Padma Resort Legian", -8.7265, 115.1690),  # same name, 950 m away: one distinctive word only
        u(5, "Hard Rock Hotel Bali", -8.7216, 115.1713, sterne=4),  # a class from Google stays
        u(6, "Arsa Santhi Villas", -8.6758, 115.4918, art="villa", groesse_unbekannt=True),  # 2 of 3 words
        u(7, "Hotel Arsa Santhi Nusa Penida", -8.6758, 115.4918, art="pension"),
        u(8, "Hard Rock Hotel Bali", None, None),
    )}
    neu, anzahl = sterne.anwenden(stays, osm)
    assert {i: x.sterne for i, x in neu.items() if x.sterne != stays[i].sterne} == {"ta-1": 5, "ta-3": 5, "ta-6": 3}
    assert anzahl == 3 and neu["ta-5"].sterne == 4 and neu["ta-7"].art == "pension"
    # a villa resort of the same hotel becomes a hotel with the class (like xotelo.anreichern)
    assert neu["ta-6"].art == "hotel"
    assert sterne.anwenden(stays, []) == (stays, 0)


def test_befehl_sterne_prueft_das_alter(tmp_path, monkeypatch):
    from fairstay.__main__ import main
    ziel = tmp_path / "sterne.json"
    with pytest.raises(SystemExit) as fehlt:
        main(["sterne", "--ausgabe", str(ziel), "--alter", "30", "--nur-pruefen"])
    assert fehlt.value.code == 3
    monkeypatch.setattr(sterne, "holen", lambda pfad, heute=None: pfad.write_text(
        json.dumps({"stand": heute.isoformat(), "hotels": [["X", 4, -8.7, 115.2]]})) and 1)
    main(["sterne", "--ausgabe", str(ziel)])
    main(["sterne", "--ausgabe", str(ziel), "--alter", "30", "--nur-pruefen"])  # now up to date: no exit
