"""Free photos of the areas: the lead image of a Wikipedia article, with its licence and author.

The page has no photos of the stays (their rights are not ours, see seite.FREMDE_FOTOS). For the areas it shows
free photos instead: for each area a few Wikipedia articles (TITEL), the first whose lead image (the API
PageImages with pilicense=free, which leaves out non-free images) is a JPEG photo at least MIN_BREITE wide under
CC0, public domain, CC BY or CC BY-SA. Maps, logos and coats of arms are left out by their name. The run fetches
them once a month (python -m fairstay bilder) and stores a copy 960 pixels wide in daten/bilder/<area>.jpg with
daten/bilder.json (author, licence, source); the page serves them from its own address, so no visitor's
browser asks Wikimedia. Each photo names its author and licence where it is shown, all of them under
"Bildnachweise" in the footer.

Wikimedia asks automated clients for a User-Agent with a way to reach the operator (strand.AGENT names the
repository) and for few requests: here 2 per area and the photo, once a month.
"""

from __future__ import annotations

import html
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable

from . import strand
from .gegenden import NACH_ID

API = "https://en.wikipedia.org/w/api.php"
VERSION = 4  # 3: thumbnails from thumb.wikimedia.org, uploader without an author field; 4: no collages
MAX_AUTOR = 80
BREITE = 960  # one of Wikimedia's standard thumbnail widths
MIN_BREITE = 800
MAX_BYTES = 900_000
SCHLECHT = re.compile(r"map|karte|locator|location|logo|lambang|coat|seal|flag|emblem|panorama|collage", re.I)
LIZENZ = re.compile(r"(cc0|public domain|cc[ -]by(-sa)?[ -][0-9.]+(\s+\w+)?)", re.I)  # no NC, ND, GFDL only
HOSTS = ("upload.wikimedia.org", "thumb.wikimedia.org")  # thumbnails now come from thumb.

# Wikipedia articles (English) per area, the most typical first
TITEL = {
    "canggu": ("Canggu",),
    "pererenan": ("Pererenan", "Canggu"),
    "seseh": ("Pura Taman Ayun", "Taman Ayun", "Mengwi"),
    "kerobokan": ("Kerobokan", "Pura Petitenget"),
    "seminyak": ("Seminyak",),
    "legian": ("Legian",),
    "kuta": ("Kuta, Bali", "Kuta Beach"),
    "sanur": ("Sanur, Bali", "Sanur"),
    "denpasar": ("Denpasar", "Bali Museum"),
    "jimbaran": ("Jimbaran",),
    "uluwatu": ("Uluwatu Temple", "Pura Luhur Uluwatu", "Uluwatu"),
    "bingin": ("Bingin Beach", "Padang Padang Beach"),
    "ungasan": ("Garuda Wisnu Kencana Cultural Park", "Ungasan"),
    "nusadua": ("Nusa Dua",),
    "tanjungbenoa": ("Tanjung Benoa",),
    "ubud": ("Ubud",),
    "tegalalang": ("Tegallalang", "Tegallalang Rice Terrace"),
    "gianyar": ("Goa Gajah", "Gianyar Regency"),
    "kintamani": ("Mount Batur", "Lake Batur", "Kintamani"),
    "bedugul": ("Pura Ulun Danu Bratan", "Lake Bratan", "Bedugul"),
    "munduk": ("Munduk", "Lake Tamblingan"),
    "jatiluwih": ("Subak (irrigation)", "Jatiluwih"),  # the article Jatiluwih shows Lake Bratan's temple
    "sidemen": ("Sidemen", "Mount Agung"),
    "padangbai": ("Padang Bai",),
    "candidasa": ("Candidasa",),
    "amed": ("Amed, Bali", "Amed", "Mount Agung"),  # Agung stands over the coast of Amed
    "tulamben": ("USAT Liberty", "Tulamben"),
    "karangasem": ("Tirta Gangga", "Pura Lempuyang Luhur", "Karangasem Regency"),
    "lovina": ("Lovina Beach", "Lovina"),
    "singaraja": ("Singaraja",),
    "pemuteran": ("Menjangan Island", "Pemuteran"),
    "tanahlot": ("Tanah Lot",),
    "balian": ("Balian Beach",),
    "medewi": ("Medewi Beach", "Pura Rambut Siwi", "Jembrana Regency"),
    "nusapenida": ("Nusa Penida",),
    "lembongan": ("Nusa Lembongan",),
    "ceningan": ("Nusa Ceningan",),
}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.teile: list[str] = []

    def handle_data(self, data):
        self.teile.append(data)


def text(wert: str) -> str:
    """Plain text of a field of extmetadata (the author is often a link)."""
    p = _Text()
    p.feed(str(wert or ""))
    return re.sub(r"\s+", " ", html.unescape("".join(p.teile))).strip()[:160]


def _api_abruf(params: dict) -> dict:
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json", "formatversion": "2"})
    anfrage = urllib.request.Request(url, headers={"User-Agent": strand.AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(anfrage, timeout=60) as antwort:
        return json.loads(antwort.read(2_000_000))


def _bild_abruf(url: str) -> bytes:
    anfrage = urllib.request.Request(url, headers={"User-Agent": strand.AGENT})
    with urllib.request.urlopen(anfrage, timeout=60) as antwort:
        return antwort.read(MAX_BYTES + 1)


def _seite(antwort: dict) -> dict:
    seiten = (antwort.get("query") or {}).get("pages") or []
    return seiten[0] if seiten and isinstance(seiten[0], dict) else {}


def lizenz_ok(name: str) -> bool:
    return bool(LIZENZ.fullmatch(name.strip()))


def vorschau(original: str) -> str:
    """The thumbnail address of a file on upload.wikimedia.org at BREITE pixels (the scheme MediaWiki uses for
    its thumbnails), for an answer without thumburl; '' for anything else."""
    teile = urllib.parse.urlsplit(original)
    pfad = teile.path.split("/")  # ['', 'wikipedia', 'commons', 'a', 'ab', 'Name.jpg']
    if teile.scheme != "https" or teile.hostname not in HOSTS or len(pfad) != 6 or pfad[1] != "wikipedia":
        return ""
    return f"https://{teile.hostname}/wikipedia/{pfad[2]}/thumb/{pfad[3]}/{pfad[4]}/{pfad[5]}/{BREITE}px-{pfad[5]}"


def kandidat(titel: str, api: Callable[[dict], dict], protokoll: Callable[[str], None]) -> dict | None:
    """The free lead photo of one article with its credit, or None (with the reason in the log)."""
    seite = _seite(api({"action": "query", "prop": "pageimages", "piprop": "name", "pilicense": "free",
                        "redirects": "1", "titles": titel}))
    name = seite.get("pageimage") or ""
    if not name:
        protokoll(f"  {titel}: kein freies Bild")
        return None
    if not name.lower().endswith((".jpg", ".jpeg")) or SCHLECHT.search(name):
        protokoll(f"  {titel}: {name} ist kein Foto")
        return None
    info = _seite(api({"action": "query", "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata|user",
                       "iiurlwidth": str(BREITE), "titles": f"File:{name}"}))
    ii = (info.get("imageinfo") or [{}])[0]
    meta = ii.get("extmetadata") or {}
    wert = lambda k: (meta.get(k) or {}).get("value") or ""
    lizenz = text(wert("LicenseShortName"))
    autor = text(wert("Artist")) or text(wert("Credit"))
    if not autor and str(ii.get("user") or "").strip():
        # no author field: the uploader, said as such (how Commons credits a file without one)
        autor = "hochgeladen von " + text(str(ii["user"]))
    daumen = str(ii.get("thumburl") or "") or vorschau(str(ii.get("url") or ""))
    if ii.get("mime") != "image/jpeg" or int(ii.get("width") or 0) < MIN_BREITE:
        protokoll(f"  {titel}: {name} zu klein oder kein JPEG")
        return None
    if not lizenz_ok(lizenz):
        protokoll(f"  {titel}: {name} mit Lizenz {lizenz or 'unbekannt'} nicht genutzt")
        return None
    if not autor and lizenz.lower().startswith("cc by"):
        protokoll(f"  {titel}: {name} ohne Urheber")
        return None
    if len(autor) > MAX_AUTOR:  # a list of names or pasted text, not a credit one can print
        protokoll(f"  {titel}: {name} mit unklarem Urheber ({autor[:40]} …)")
        return None
    if urllib.parse.urlsplit(daumen).hostname not in HOSTS or urllib.parse.urlsplit(daumen).scheme != "https":
        protokoll(f"  {titel}: {name} ohne Vorschaubild ({daumen[:90] or 'leer'}, {ii.get('thumberror') or ''})")
        return None
    quelle = str(ii.get("descriptionurl") or "")
    if not quelle.startswith("https://"):
        quelle = "https://commons.wikimedia.org/wiki/File:" + urllib.parse.quote(name)
    lizenz_url = text(wert("LicenseUrl"))
    return {"titel": text(wert("ObjectName")) or name.rsplit(".", 1)[0].replace("_", " "), "autor": autor or "unbekannt",
            "lizenz": lizenz, "lizenz_url": lizenz_url if lizenz_url.startswith("https://") else "",
            "quelle": quelle, "artikel": titel, "url": daumen,
            "breite": int(ii.get("thumbwidth") or BREITE),
            "hoehe": int(ii.get("thumbheight") or round(int(ii.get("height") or 0) * BREITE / int(ii["width"])))}


def holen(ordner: Path, heute: date | None = None, api: Callable[[dict], dict] | None = None,
          bild: Callable[[str], bytes] | None = None, protokoll: Callable[[str], None] = print,
          pause: float = 0.5) -> int:
    """Look for a photo for every area and store the photos and bilder.json next to the folder; returns how many
    areas have one. An area whose search fails keeps its photo of the last time."""
    roh_api, bild = api or _api_abruf, bild or _bild_abruf

    def api(params: dict) -> dict:  # slowly: Wikimedia asks for few requests
        time.sleep(pause)
        return roh_api(params)

    ordner.mkdir(parents=True, exist_ok=True)
    alt = {}
    try:
        alt = json.loads(ordner.with_suffix(".json").read_text(encoding="utf-8")).get("bilder") or {}
    except (OSError, ValueError, AttributeError):
        pass
    neu: dict[str, dict] = {}
    for id, titel in TITEL.items():
        if id not in NACH_ID:
            continue
        gefunden = None
        try:
            for t in titel:
                gefunden = kandidat(t, api, protokoll)
                if gefunden:
                    break
            if gefunden:
                daten = bild(gefunden.pop("url"))
                if len(daten) > MAX_BYTES or not daten.startswith(b"\xff\xd8"):
                    protokoll(f"  {id}: Bild zu groß oder kein JPEG")
                    gefunden = None
                else:
                    (ordner / f"{id}.jpg").write_bytes(daten)
        except Exception as e:  # one area, not the run
            protokoll(f"  {id}: {type(e).__name__} {e}")
            gefunden = alt.get(id) if (ordner / f"{id}.jpg").exists() else None
        if gefunden:
            neu[id] = gefunden
            protokoll(f"Bild {id}: {gefunden['titel']} ({gefunden['autor']}, {gefunden['lizenz']})")
        elif (ordner / f"{id}.jpg").exists():
            (ordner / f"{id}.jpg").unlink()
    ordner.with_suffix(".json").write_text(json.dumps({"version": VERSION, "stand": (heute or date.today()).isoformat(),
                                                       "bilder": neu}, ensure_ascii=False, indent=0), encoding="utf-8")
    protokoll(f"Bilder: {len(neu)} von {len(TITEL)} Gegenden")
    return len(neu)


def aktuell(ordner: Path, tage: int, heute: date) -> bool:
    try:
        daten = json.loads(ordner.with_suffix(".json").read_text(encoding="utf-8"))
        return daten.get("version") == VERSION and (heute - date.fromisoformat(daten.get("stand", ""))).days <= tage
    except (OSError, ValueError, AttributeError, TypeError):
        return False


def laden(ordner: Path | None) -> dict[str, dict]:
    """The checked credits of the photos that are there: {area: {titel, autor, lizenz, lizenz_url, quelle, b, h}}."""
    if ordner is None:
        return {}
    try:
        bilder = json.loads(ordner.with_suffix(".json").read_text(encoding="utf-8")).get("bilder") or {}
    except (OSError, ValueError, AttributeError):
        return {}
    aus = {}
    for id, b in bilder.items() if isinstance(bilder, dict) else ():
        if id not in NACH_ID or not isinstance(b, dict) or not (ordner / f"{id}.jpg").is_file():
            continue
        felder = {k: str(b.get(k) or "")[:200] for k in ("titel", "autor", "lizenz", "lizenz_url", "quelle")}
        if not lizenz_ok(felder["lizenz"]) or not felder["quelle"].startswith("https://"):
            continue
        if felder["lizenz_url"] and not felder["lizenz_url"].startswith("https://"):
            felder["lizenz_url"] = ""
        aus[id] = felder | {"b": int(b.get("breite") or 0), "h": int(b.get("hoehe") or 0)}
    return aus
