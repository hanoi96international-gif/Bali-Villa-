import json
from datetime import date

import pytest

from fairstay import bilder

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100


def _seite(datei, lizenz="CC BY-SA 4.0", breite=4000, hoehe=2600, autor='<a href="//commons.wikimedia.org/wiki/User:X">Jakub Ha&#322;un</a>',
           mime="image/jpeg"):
    name = datei.replace("_", " ")
    return {"title": f"File:{name}", "imageinfo": [{
        "width": breite, "height": hoehe, "mime": mime,
        "thumburl": f"https://thumb.wikimedia.org/wikipedia/commons/thumb/7/70/{datei}/960px-{datei}?utm_source=x",
        "descriptionurl": f"https://commons.wikimedia.org/wiki/File:{datei}",
        "extmetadata": {"LicenseShortName": {"value": lizenz}, "Artist": {"value": autor},
                        "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0"},
                        "ObjectName": {"value": name.rsplit(".", 1)[0]}}}]}


def test_bilder_holen_und_laden(tmp_path):
    auswahl = tmp_path / "bilder.json"
    auswahl.write_text(json.dumps({"kuta": ["Kuta_Beach,_Bali.jpg", "Karte.jpg", "Klein.jpg"],
                                   "ubud": ["Rice_Ubud.jpg", "<script>.jpg"], "atlantis": ["X.jpg"]}))
    geladen = []

    def abruf(url, binaer=False):
        if binaer:
            geladen.append(url)
            return JPEG
        assert "commons.wikimedia.org/w/api.php" in url and "iiurlwidth=960" in url
        return {"query": {"normalized": [{"from": "File:Kuta_Beach,_Bali.jpg", "to": "File:Kuta Beach, Bali.jpg"}],
                          "pages": [_seite("Kuta_Beach,_Bali.jpg"), _seite("Karte.jpg", lizenz="GFDL"),
                                    _seite("Klein.jpg", breite=800, hoehe=600), _seite("Rice_Ubud.jpg", lizenz="CC0")]}}

    ziel = tmp_path / "daten" / "bilder.json"
    meldungen = []
    assert bilder.holen(auswahl, ziel, heute=date(2026, 12, 21), abruf=abruf, protokoll=meldungen.append) == 2
    assert any("Karte.jpg" in m and "GFDL" in m for m in meldungen)
    assert any("Klein.jpg" in m and "zu klein" in m for m in meldungen)
    # Commons' thumbnails from the upload server, 500 and 960 pixels
    assert len(geladen) == 4 and all(u.startswith("https://upload.wikimedia.org/wikipedia/commons/thumb/") for u in geladen)
    assert {u.rsplit("/", 1)[1].split("px-")[0] for u in geladen} == {"500", "960"}
    daten = json.loads(ziel.read_text())
    kuta = daten["bilder"]["kuta"][0]
    assert kuta[0] == bilder.stamm("Kuta_Beach,_Bali.jpg") and kuta[2] == "Jakub Hałun" and kuta[3] == "CC BY-SA 4.0"
    assert (ziel.with_name("bilder") / f"{kuta[0]}-500.jpg").exists()
    # a second run downloads nothing again
    geladen.clear()
    bilder.holen(auswahl, ziel, abruf=abruf, protokoll=lambda _: None)
    assert geladen == []
    assert bilder.aktuell(ziel, 30, date(2027, 1, 10), auswahl)
    auswahl.write_text(json.dumps({"kuta": ["Kuta_Beach,_Bali.jpg", "Neu.jpg"]}))
    assert not bilder.aktuell(ziel, 30, date(2027, 1, 10), auswahl)  # a new choice is fetched at once
    # what the page gets: checked rows whose files exist, copied next to the page
    fotos, quelle = bilder.laden(ziel)
    assert quelle == "Wikimedia Commons" and set(fotos) == {"kuta", "ubud"}
    daten["bilder"]["kuta"].append(["../../etc", "t", "a", "CC BY 4.0", "", "https://commons.wikimedia.org/wiki/File:A.jpg"])
    daten["bilder"]["ubud"][0][5] = "javascript:alert(1)"
    ziel.write_text(json.dumps(daten))
    fotos, _ = bilder.laden(ziel)
    assert len(fotos["kuta"]) == 1 and "ubud" not in fotos
    assert bilder.kopieren(ziel, fotos, tmp_path / "seite") == 2
    assert (tmp_path / "seite" / "bilder" / f"{kuta[0]}-960.jpg").read_bytes() == JPEG
    assert bilder.laden(None) == ({}, "")


def test_ohne_brauchbare_bilder(tmp_path):
    auswahl = tmp_path / "bilder.json"
    auswahl.write_text(json.dumps({"kuta": ["Karte.jpg"]}))
    with pytest.raises(RuntimeError):
        bilder.holen(auswahl, tmp_path / "b.json", abruf=lambda url, binaer=False: {"query": {"pages": [
            _seite("Karte.jpg", lizenz="GFDL")]}}, protokoll=lambda _: None)


def test_warten_bei_429(monkeypatch):
    import io
    import urllib.error
    versuche, gewartet = [], []

    class Antwort(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def oeffnen(anfrage, timeout):
        versuche.append(anfrage.get_header("User-agent"))
        if len(versuche) == 1:
            raise urllib.error.HTTPError(anfrage.full_url, 429, "Too Many", {"Retry-After": "7"}, None)
        return Antwort(b'{"ok": 1}')

    monkeypatch.setattr(bilder.urllib.request, "urlopen", oeffnen)
    assert bilder._abruf("https://commons.wikimedia.org/w/api.php?x=1", warten=gewartet.append) == {"ok": 1}
    assert gewartet == [8] and versuche[0].startswith("FairStay-Bali")
