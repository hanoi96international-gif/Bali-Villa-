"""The ECB's euro reference rate for the rupiah (fairstay/kurs.py).

The fixture has the shape of the ECB's daily file (eurofxref-daily.xml); its rates are made up."""

import json
from datetime import date
from pathlib import Path

import pytest

from fairstay import kurs

XML = (Path(__file__).parent / "fixtures" / "ezb-eurofxref-daily.xml").read_text(encoding="utf-8")


def test_lesen():
    assert kurs.lesen(XML) == ("2026-12-21", 17246.53)
    # double quotes and other spacing work as well
    assert kurs.lesen('<Cube time="2026-12-22"><Cube currency="IDR"  rate="17300"/></Cube>') == ("2026-12-22", 17300.0)
    with pytest.raises(ValueError):
        kurs.lesen(XML.replace("IDR", "XYZ"))
    with pytest.raises(ValueError):
        kurs.lesen(XML.replace("17246.53", "1.7"))  # a misread, not a rate
    with pytest.raises(ValueError):
        kurs.lesen(XML.replace("2026-12-21", "2026-13-41"))


def test_holen_aktuell_laden(tmp_path):
    ziel = tmp_path / "kurs.json"
    gefragt = []
    assert kurs.holen(ziel, heute=date(2026, 12, 22), abruf=lambda url: gefragt.append(url) or XML,
                      protokoll=lambda _: None) == 17246.53
    assert gefragt == [kurs.URL]
    assert kurs.aktuell(ziel, date(2026, 12, 22)) and not kurs.aktuell(ziel, date(2026, 12, 23))
    assert kurs.laden(ziel) == {"idr": 17246.53, "tag": "2026-12-21", "quelle": kurs.QUELLE}
    # a failed answer leaves the old file
    with pytest.raises(ValueError):
        kurs.holen(ziel, abruf=lambda url: "<html>Fehler</html>", protokoll=lambda _: None)
    assert kurs.laden(ziel)["idr"] == 17246.53
    # anything odd in the file: no rate rather than a wrong one
    for kaputt in ({"idr": 3, "tag": "2026-12-21"}, {"idr": "x", "tag": "2026-12-21"}, {"idr": 17000, "tag": "gestern"}, []):
        ziel.write_text(json.dumps(kaputt))
        assert kurs.laden(ziel) is None
    assert kurs.laden(None) is None and kurs.laden(tmp_path / "fehlt.json") is None


def test_kommando_und_seite(tmp_path, monkeypatch):
    from fairstay import __main__ as cli, seite
    ziel = tmp_path / "kurs.json"
    with pytest.raises(SystemExit) as e:
        cli.main(["kurs", "--ausgabe", str(ziel), "--nur-pruefen"])
    assert e.value.code == 3
    monkeypatch.setattr(kurs, "_abruf", lambda url: XML)
    cli.main(["kurs", "--ausgabe", str(ziel)])
    assert kurs.laden(ziel)["idr"] == 17246.53
    cli.main(["kurs", "--ausgabe", str(ziel), "--nur-pruefen"])  # fetched today: nothing to do
    html = seite.bauen([], None, demo=False, kurs=kurs.laden(ziel))
    teil = html.split('<script id="daten" type="application/json">', 1)[1].split("</script>", 1)[0]
    assert json.loads(teil)["kurs"] == {"idr": 17246.53, "tag": "2026-12-21", "quelle": kurs.QUELLE}
