"""Free photos of the areas (fairstay/bilder.py), with answers in the shape of the MediaWiki API (formatversion 2);
names, authors and pictures are made up."""

import json
from datetime import date

from fairstay import bilder, gegenden

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 2000


def _info(name, lizenz="CC BY-SA 4.0", autor='<a href="//commons.wikimedia.org/wiki/User:Ketut">Ketut &amp; Made</a>',
          breite=4000, mime="image/jpeg", daumen=None):
    return {"query": {"pages": [{"title": f"File:{name}", "imageinfo": [{
        "thumburl": daumen or f"https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/{name}/960px-{name}",
        "thumbwidth": 960, "thumbheight": 640, "width": breite, "height": 2667, "mime": mime,
        "descriptionurl": f"https://commons.wikimedia.org/wiki/File:{name}",
        "extmetadata": {"LicenseShortName": {"value": lizenz}, "Artist": {"value": autor},
                        "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0"},
                        "ObjectName": {"value": name.rsplit(".", 1)[0].replace("_", " ")}}}]}]}}


def _api(antworten):
    gefragt = []

    def api(params):
        gefragt.append(params)
        if params.get("prop") == "pageimages":
            name = antworten.get(params["titles"])
            return {"query": {"pages": [{"title": params["titles"], **({"pageimage": name} if name else {})}]}}
        return antworten.get(params["titles"]) or {"query": {"pages": [{"title": params["titles"], "missing": True}]}}
    return api, gefragt


def test_titel_fuer_jede_gegend():
    assert set(bilder.TITEL) == set(gegenden.NACH_ID)
    assert all(bilder.TITEL[g] for g in bilder.TITEL)


def test_lizenzen():
    for gut in ("CC BY-SA 4.0", "CC BY 2.0", "CC BY-SA 3.0 de", "CC0", "Public domain", "cc-by-sa-4.0"):
        assert bilder.lizenz_ok(gut), gut
    for schlecht in ("CC BY-NC 2.0", "CC BY-ND 4.0", "CC BY-NC-SA 3.0", "GFDL", "Fair use", "", "All rights reserved"):
        assert not bilder.lizenz_ok(schlecht), schlecht


def test_kandidat_und_holen(tmp_path):
    antworten = {
        "Ubud": "Ubud_Palace.jpg", "File:Ubud_Palace.jpg": _info("Ubud_Palace.jpg"),
        # a map is no photo, the second article is taken
        "Mount Batur": "Batur_locator_map.jpg", "Lake Batur": "Lake_Batur.jpg",
        # the thumbnails come from thumb.wikimedia.org now (seen on 22.12.2026), with a query after the name
        "File:Lake_Batur.jpg": _info("Lake_Batur.jpg", lizenz="CC0", autor="",
                                     daumen="https://thumb.wikimedia.org/wikipedia/commons/thumb/1/12/Lake_Batur.jpg/960px-Lake_Batur.jpg?utm_source=x"),
        # a non-commercial licence, a small picture, a PNG and a strange thumbnail host are left out
        "Canggu": "Canggu.jpg", "File:Canggu.jpg": _info("Canggu.jpg", lizenz="CC BY-NC 2.0"),
        "Seminyak": "Seminyak.jpg", "File:Seminyak.jpg": _info("Seminyak.jpg", breite=640),
        "Legian": "Legian.png",
        "Kerobokan": "Kerobokan.jpg", "File:Kerobokan.jpg": _info("Kerobokan.jpg", daumen="https://example.com/x.jpg"),
        # CC BY without an author and without an uploader cannot be credited
        "Jimbaran": "Jimbaran.jpg", "File:Jimbaran.jpg": _info("Jimbaran.jpg", lizenz="CC BY 2.0", autor=""),
    }
    api, gefragt = _api(antworten)
    log = []
    geladen = []
    n = bilder.holen(tmp_path / "bilder", heute=date(2026, 12, 22), api=api,
                     bild=lambda url: geladen.append(url) or JPEG, protokoll=log.append, pause=0)
    assert n == 2
    daten = json.loads((tmp_path / "bilder.json").read_text())
    assert daten["version"] == bilder.VERSION and daten["stand"] == "2026-12-22"
    ubud = daten["bilder"]["ubud"]
    assert ubud["autor"] == "Ketut & Made" and ubud["lizenz"] == "CC BY-SA 4.0" and ubud["titel"] == "Ubud Palace"
    assert ubud["quelle"] == "https://commons.wikimedia.org/wiki/File:Ubud_Palace.jpg" and "url" not in ubud
    assert daten["bilder"]["kintamani"]["artikel"] == "Lake Batur" and daten["bilder"]["kintamani"]["autor"] == "unbekannt"
    assert (tmp_path / "bilder" / "ubud.jpg").read_bytes() == JPEG
    assert all(u.split("/")[2] in bilder.HOSTS for u in geladen) and len(geladen) == 2
    assert any("Batur_locator_map.jpg ist kein Foto" in z for z in log) and any("CC BY-NC 2.0" in z for z in log)
    assert all(p["format"] if "format" in p else True for p in gefragt)
    # what the page gets: only areas with a file and a free licence
    geladen_seite = bilder.laden(tmp_path / "bilder")
    assert set(geladen_seite) == {"ubud", "kintamani"} and geladen_seite["ubud"]["b"] == 960
    assert bilder.aktuell(tmp_path / "bilder", 30, date(2027, 1, 10)) and not bilder.aktuell(tmp_path / "bilder", 30, date(2027, 2, 1))
    # a later run without a photo for Ubud removes it; a failing area keeps its old photo
    antworten["Ubud"] = None

    def api2(params):
        if params.get("titles") == "Mount Batur":
            raise TimeoutError("zu langsam")
        return api(params)
    bilder.holen(tmp_path / "bilder", api=api2, bild=lambda url: JPEG, protokoll=log.append, pause=0)
    assert set(bilder.laden(tmp_path / "bilder")) == {"kintamani"} and not (tmp_path / "bilder" / "ubud.jpg").exists()


def test_laden_prueft(tmp_path):
    ordner = tmp_path / "bilder"
    ordner.mkdir()
    (ordner / "ubud.jpg").write_bytes(JPEG)
    (ordner / "canggu.jpg").write_bytes(JPEG)
    eintrag = {"titel": "x", "autor": "y", "lizenz": "CC BY 4.0", "lizenz_url": "javascript:alert(1)",
               "quelle": "https://commons.wikimedia.org/wiki/File:x.jpg"}
    (tmp_path / "bilder.json").write_text(json.dumps({"version": 1, "bilder": {
        "ubud": eintrag, "canggu": eintrag | {"lizenz": "CC BY-NC 4.0"}, "atlantis": eintrag, "sanur": eintrag}}))
    aus = bilder.laden(ordner)
    assert set(aus) == {"ubud"} and aus["ubud"]["lizenz_url"] == ""
    assert bilder.laden(None) == {} and bilder.laden(tmp_path / "fehlt") == {}


def test_seite_bekommt_nachweise():
    from fairstay import seite
    b = {"titel": "Ubud Palace", "autor": "Ketut", "lizenz": "CC BY-SA 4.0", "lizenz_url": "", "b": 960, "h": 640,
         "quelle": "https://commons.wikimedia.org/wiki/File:Ubud_Palace.jpg"}
    html = seite.bauen([], None, demo=False, bilder={"ubud": b, "</script>": b})
    teil = html.split('<script id="daten" type="application/json">', 1)[1].split("</script>", 1)[0]
    assert json.loads(teil)["bilder"] == {"ubud": b}


def test_vorschau_aus_dem_original():
    assert bilder.vorschau("https://upload.wikimedia.org/wikipedia/commons/a/ab/Ubud_Palace.jpg") == \
        "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Ubud_Palace.jpg/960px-Ubud_Palace.jpg"
    for falsch in ("http://upload.wikimedia.org/wikipedia/commons/a/ab/x.jpg", "https://example.com/wikipedia/commons/a/ab/x.jpg",
                   "https://upload.wikimedia.org/x.jpg", ""):
        assert bilder.vorschau(falsch) == ""
    # an answer without thumburl takes the thumbnail built from the original
    info = _info("Ubud_Palace.jpg")
    ii = info["query"]["pages"][0]["imageinfo"][0]
    del ii["thumburl"], ii["thumbwidth"], ii["thumbheight"]
    ii["url"] = "https://upload.wikimedia.org/wikipedia/commons/a/ab/Ubud_Palace.jpg"
    api, _ = _api({"Ubud": "Ubud_Palace.jpg", "File:Ubud_Palace.jpg": info})
    k = bilder.kandidat("Ubud", api, lambda _: None)
    assert k["url"].endswith("/thumb/a/ab/Ubud_Palace.jpg/960px-Ubud_Palace.jpg") and (k["breite"], k["hoehe"]) == (960, 640)


def test_urheber_fehlt_dann_hochgeladen_von():
    info = _info("Lovina.jpg", lizenz="CC BY 2.5", autor="")
    info["query"]["pages"][0]["imageinfo"][0]["user"] = "Made Wirawan"
    api, _ = _api({"Lovina": "Lovina.jpg", "File:Lovina.jpg": info})
    assert bilder.kandidat("Lovina", api, lambda _: None)["autor"] == "hochgeladen von Made Wirawan"


def test_collage_und_unklarer_urheber():
    api, _ = _api({"Sidemen": "Sidemen_collage_5.jpg",
                   "Mount Agung": "Gunung_Agung.jpg", "File:Gunung_Agung.jpg": _info("Gunung_Agung.jpg", autor="x" * 120)})
    log = []
    assert bilder.kandidat("Sidemen", api, log.append) is None and bilder.kandidat("Mount Agung", api, log.append) is None
    assert "ist kein Foto" in log[0] and "unklarem Urheber" in log[1]
