import json
from datetime import date

import pytest

from fairstay import sehenswert, strand


def _antwort():
    def e(lat, lon, **tags):
        return {"type": "node", "lat": lat, "lon": lon, "tags": tags}
    return {"elements": [
        e(-8.6212, 115.0868, amenity="place_of_worship", religion="hindu", name="Pura Tanah Lot",
          **{"name:en": "Tanah Lot Temple", "wikidata": "Q1137455", "wikipedia": "en:Tanah Lot",
             "tourism": "attraction"}),
        {"type": "way", "center": {"lat": -8.6213, "lon": 115.0870},  # the same temple as an outline
         "tags": {"amenity": "place_of_worship", "name": "Tanah Lot Temple", "wikidata": "Q1137455"}},
        e(-8.1872, 115.1046, natural="waterfall", name="Gitgit Waterfall", **{"name:de": "Gitgit-Wasserfall"}),
        e(-8.4320, 115.2789, tourism="viewpoint", name="Tegallalang Rice Terrace"),
        e(-8.5068, 115.2625, amenity="marketplace", name="Ubud Art Market", wikidata="Q7876925"),
        e(-8.5069, 115.2624, amenity="marketplace", name="Pasar Desa"),  # a village market: not asked, no link
        e(-8.6800, 115.2400, tourism="museum", name="Bali Museum", wikipedia="de:Bali-Museum\n<b>"),
        e(-8.7000, 115.2000, tourism="hotel", name="Kein Ort"),
        e(-8.4000, 114.4100, tourism="attraction", name="Banyuwangi"),  # Java, inside the box
        e(-8.5000, 115.3000, tourism="attraction"),  # no name
    ]}


def test_orte_lesen():
    orte = sehenswert.orte_aus(_antwort())
    namen = [o[0] for o in orte]
    assert namen[0] == "Tanah Lot Temple" and namen.count("Tanah Lot Temple") == 1
    assert {o[0]: o[1] for o in orte} == {"Tanah Lot Temple": "tempel", "Gitgit-Wasserfall": "wasserfall",
                                          "Tegallalang Rice Terrace": "aussicht", "Ubud Art Market": "markt",
                                          "Bali Museum": "museum", "Pasar Desa": "markt"}
    tanah = orte[0]
    assert tanah[5] == "en:Tanah Lot" and tanah[4] > orte[-1][4]
    assert dict((o[0], o[5]) for o in orte)["Bali Museum"] == ""  # a broken link is no link
    assert len(sehenswert.orte_aus(_antwort(), maximal=2)) == 2


def test_sehenswert_holen_und_laden(tmp_path):
    gefragt = []

    def anfragen(url, daten, methode):
        gefragt.append((url, methode))
        assert '"waterfall"' in daten["data"] and "out tags center" in daten["data"]
        if len(gefragt) < 2:
            raise RuntimeError("HTTP 502")
        return _antwort()

    ziel = tmp_path / "daten" / "sehenswert.json"
    meldungen = []
    assert sehenswert.holen(ziel, heute=date(2026, 12, 21), anfragen=anfragen, protokoll=meldungen.append) == 6
    assert gefragt == [(strand.OVERPASS_URLS[0], "POST"), (strand.OVERPASS_URLS[0], "GET")]
    assert "1 wasserfall" in meldungen[-1] and "2 markt" in meldungen[-1]
    daten = json.loads(ziel.read_text())
    assert daten["stand"] == "2026-12-21" and daten["quelle"] == strand.NAMEN
    assert sehenswert.aktuell(ziel, 30, date(2027, 1, 20)) and not sehenswert.aktuell(ziel, 30, date(2027, 1, 21))
    orte, quelle = sehenswert.laden(ziel)
    assert len(orte) == 6 and quelle == strand.NAMEN and sehenswert.laden(None) == ([], "")
    # a tampered file: wrong rows are left out
    daten["orte"] += [["<script>", "boese", 1, 2, 3, ""], ["X", "tempel", "a", 2, 3, ""],
                      ["Y", "tempel", 1, 2, 3, "javascript:alert(1)"]]
    ziel.write_text(json.dumps(daten))
    orte, _ = sehenswert.laden(ziel)
    assert len(orte) == 7 and orte[-1][5] == ""
    with pytest.raises(RuntimeError):
        sehenswert.holen(ziel, anfragen=lambda *a: {"elements": []}, protokoll=lambda _: None)
