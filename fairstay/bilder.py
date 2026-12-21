"""Free photos of Bali's areas from Wikimedia Commons, kept on the page itself.

The photos of the stays belong to their hosts, guests and booking sites, so the page shows none of them
(seite.FREMDE_FOTOS). What it may show are photos under a free licence, with their author and licence named: the
choice in bilder.json next to kuratiert.json lists, per area, Commons files picked by hand among the quality
images taken near it (21.12.2026). This module asks Commons for each file's licence and author (one request for
up to 50 files), keeps only CC0, public domain, CC BY and CC BY-SA, and stores two of Commons' own thumbnails
(500 and 960 pixels wide) under daten/bilder/; the page links nothing outside, the visitor's browser loads them
from GitHub Pages. Commons asks for a User-Agent naming the client and slows down busy addresses with HTTP 429
and Retry-After, which is waited out.

Data: Wikimedia Commons, each photo under its own licence (named on the page next to it and in the credits).
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path
from typing import Callable

from .strand import AGENT

API = "https://commons.wikimedia.org/w/api.php"
BREITEN = (500, 960)
MIN_BREITE = 1280  # originals smaller than this look poor at 960 pixels on a phone
QUELLE = "Wikimedia Commons"
# free licences whose terms the page meets by naming author, licence and source
LIZENZ = re.compile(r"(CC0( 1\.0)?|Public domain|PD|CC BY(-SA)? [1-4]\.0( [A-Za-z]{2,3})?)")
DATEI = re.compile(r"[^/\\<>\n]{1,200}\.jpe?g", re.I)
STAMM = re.compile(r"[0-9a-f]{16}")
VERSUCHE = 6


def _abruf(url: str, binaer: bool = False, warten: Callable[[float], None] = time.sleep) -> bytes | dict:
    """GET with the client's name; on 429 wait as long as Retry-After says (at most 2 minutes), then again."""
    for _ in range(VERSUCHE):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=60) as a:
                roh = a.read()
            return roh if binaer else json.loads(roh)
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise RuntimeError(f"HTTP {e.code} für {url.split('?')[0]}") from None
            try:
                sekunden = float(e.headers.get("Retry-After") or 30)
            except ValueError:
                sekunden = 30
            warten(min(max(sekunden, 1), 120) + 1)
    raise RuntimeError(f"Wikimedia bremst weiter (HTTP 429) für {url.split('?')[0]}")


def auswahl_laden(pfad: Path) -> dict[str, list[str]]:
    """The hand-picked files per area: {area: ["File name.jpg", ...]}; wrong entries are left out."""
    from .gegenden import NACH_ID
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    return {g: [d for d in dateien if isinstance(d, str) and DATEI.fullmatch(d)]
            for g, dateien in daten.items() if g in NACH_ID and isinstance(dateien, list)}


def text(wert: str) -> str:
    """Commons' HTML (author with links) as plain text."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(wert or "")))).strip()[:120]


def stamm(datei: str) -> str:
    """The name of the stored thumbnails: the same for the same file, without its own characters."""
    return hashlib.sha1(datei.encode("utf-8")).hexdigest()[:16]


def info(dateien: list[str], abruf: Callable = _abruf) -> dict[str, dict]:
    """Licence, author, source page and thumbnail address of Commons files, 50 per request; files missing on
    Commons are left out."""
    ergebnis: dict[str, dict] = {}
    for i in range(0, len(dateien), 50):
        teil = dateien[i:i + 50]
        antwort = abruf(API + "?" + urllib.parse.urlencode({
            "action": "query", "format": "json", "formatversion": 2, "titles": "|".join(f"File:{d}" for d in teil),
            "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": BREITEN[-1],
            "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|ObjectName"}))
        namen = {n.get("to"): n.get("from") for n in (antwort.get("query") or {}).get("normalized") or []}
        for seite in (antwort.get("query") or {}).get("pages") or []:
            ii = (seite.get("imageinfo") or [{}])[0]
            if not ii:
                continue
            titel = seite.get("title", "")
            datei = (namen.get(titel) or titel).removeprefix("File:")
            em = ii.get("extmetadata") or {}
            wert = lambda k: (em.get(k) or {}).get("value") or ""
            ergebnis[datei.replace("_", " ")] = {
                "breite": ii.get("width") or 0, "hoehe": ii.get("height") or 0, "mime": ii.get("mime") or "",
                "thumb": ii.get("thumburl") or "", "seite": ii.get("descriptionurl") or "",
                "lizenz": text(wert("LicenseShortName")), "lizenz_url": wert("LicenseUrl"),
                "autor": text(wert("Artist")), "titel": text(wert("ObjectName")) or datei.rsplit(".", 1)[0]}
    return ergebnis


def tauglich(i: dict) -> str:
    """Why a file cannot be used; empty when it can."""
    if not LIZENZ.fullmatch(i["lizenz"]):
        return f"Lizenz {i['lizenz'] or 'unbekannt'}"
    if i["mime"] != "image/jpeg":
        return f"kein Foto ({i['mime']})"
    if i["breite"] < MIN_BREITE or i["breite"] < i["hoehe"] * 1.2:
        return f"zu klein oder hochkant ({i['breite']}×{i['hoehe']})"
    if not i["autor"] and not i["lizenz"].startswith(("CC0", "Public", "PD")):
        return "ohne Urheber"
    if not re.match(r"https://(upload|thumb)\.wikimedia\.org/wikipedia/commons/thumb/", i["thumb"]):
        return "ohne Vorschau"
    if not i["seite"].startswith("https://commons.wikimedia.org/wiki/File:"):
        return "ohne Quellseite"
    return ""


def thumb_adresse(thumb: str, breite: int) -> str:
    """Commons' thumbnail of another width, from the upload server (the same files as thumb.wikimedia.org)."""
    adresse = thumb.split("?")[0].replace("https://thumb.wikimedia.org/", "https://upload.wikimedia.org/")
    return re.sub(r"/\d+px-([^/]+)$", rf"/{breite}px-\1", adresse)


def holen(auswahl: Path, ziel: Path, heute: date | None = None, abruf: Callable = _abruf,
          protokoll: Callable[[str], None] = print) -> int:
    """Fetch licence and author of every chosen file, store the thumbnails not yet there in ziel's folder
    'bilder' and write ziel (the credits per area). Returns the number of photos; raises when none is usable
    (the old file stays)."""
    wahl = auswahl_laden(auswahl)
    alle = sorted({d for dateien in wahl.values() for d in dateien})
    infos = info(alle, abruf)
    ordner = ziel.with_name("bilder")
    ordner.mkdir(parents=True, exist_ok=True)
    bilder: dict[str, list[list[str]]] = {}
    for gegend, dateien in wahl.items():
        for d in dateien:
            i = infos.get(d.replace("_", " "))
            grund = "nicht auf Commons" if i is None else tauglich(i)
            if grund:
                protokoll(f"Bilder: {d} ({gegend}) ausgelassen: {grund}")
                continue
            s = stamm(d)
            for b in BREITEN:
                datei = ordner / f"{s}-{b}.jpg"
                if not datei.exists():
                    roh = abruf(thumb_adresse(i["thumb"], b), binaer=True)
                    if not roh.startswith(b"\xff\xd8"):
                        raise RuntimeError(f"Kein JPEG für {d} ({b} px)")
                    datei.write_bytes(roh)
            bilder.setdefault(gegend, []).append([s, i["titel"], i["autor"], i["lizenz"], i["lizenz_url"], i["seite"]])
    if not bilder:
        raise RuntimeError("Keine verwendbaren Bilder")
    benutzt = {f"{b[0]}-{w}.jpg" for liste in bilder.values() for b in liste for w in BREITEN}
    for alt in ordner.glob("*.jpg"):
        if alt.name not in benutzt:
            alt.unlink()
    # every file of the choice that was asked, used or not: a changed choice is noticed (aktuell)
    geprueft = sorted({stamm(d) for d in alle})
    ziel.write_text(json.dumps({"quelle": QUELLE, "stand": (heute or date.today()).isoformat(), "bilder": bilder,
                                "geprueft": geprueft}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    anzahl = sum(len(v) for v in bilder.values())
    protokoll(f"Bilder: {anzahl} Fotos für {len(bilder)} Gegenden")
    return anzahl


def aktuell(pfad: Path, tage: int, heute: date, auswahl: Path | None = None) -> bool:
    """The file is younger than `tage` and holds every file of the choice (a new choice is fetched at once)."""
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        if (heute - date.fromisoformat(daten.get("stand", ""))).days > tage:
            return False
        if auswahl is not None:
            da = set(daten.get("geprueft") or [])
            if any(stamm(d) not in da for dateien in auswahl_laden(auswahl).values() for d in dateien):
                return False
        return bool(daten.get("bilder"))
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        return False


def _https(wert: str, hosts: tuple[str, ...]) -> str:
    teile = urllib.parse.urlsplit(str(wert or ""))
    return wert if teile.scheme == "https" and teile.hostname in hosts and "<" not in wert else ""


def laden(pfad: Path | None) -> tuple[dict[str, list[list[str]]], str]:
    """The photos per area of the file, checked, whose thumbnails exist, and the source's name; none without."""
    if pfad is None or not pfad.exists():
        return {}, ""
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}, ""
    from .gegenden import NACH_ID
    ordner = pfad.with_name("bilder")
    bilder: dict[str, list[list[str]]] = {}
    for gegend, liste in (daten.get("bilder") or {}).items():
        if gegend not in NACH_ID or not isinstance(liste, list):
            continue
        for b in liste:
            if not (isinstance(b, list) and len(b) == 6 and all(isinstance(x, str) for x in b)
                    and STAMM.fullmatch(b[0]) and LIZENZ.fullmatch(b[3])
                    and all((ordner / f"{b[0]}-{w}.jpg").exists() for w in BREITEN)):
                continue
            seite = _https(b[5], ("commons.wikimedia.org",))
            if not seite:
                continue
            bilder.setdefault(gegend, []).append([b[0], b[1][:120], b[2][:120], b[3],
                                                  _https(b[4], ("creativecommons.org",)), seite])
    return bilder, QUELLE if bilder else ""


def kopieren(pfad: Path | None, bilder: dict[str, list[list[str]]], ausgabe: Path) -> int:
    """Put the thumbnails the page uses next to it (ausgabe/bilder/); returns how many files."""
    if pfad is None or not bilder:
        return 0
    ordner, ziel = pfad.with_name("bilder"), ausgabe / "bilder"
    ziel.mkdir(parents=True, exist_ok=True)
    n = 0
    for liste in bilder.values():
        for b in liste:
            for w in BREITEN:
                (ziel / f"{b[0]}-{w}.jpg").write_bytes((ordner / f"{b[0]}-{w}.jpg").read_bytes())
                n += 1
    return n
