"""Walking minutes to the nearest beach, from the beaches of OpenStreetMap.

Google's answers name a beach with walking time only for a few stays (4 of 109 in the run of 20.12.2026), so
the distance comes from the outlines of every beach on Bali (natural=beach). They are fetched once a month in
the GitHub workflow and kept next to the price data; the rating fills in the minutes where neither the
hand-made facts nor Google's answer have them. The estimate is the straight line to the nearest point of a
beach, times a detour factor, at walking speed, plus two minutes to get from the room onto the sand; the page
writes it as "ca.". Against Google's walking times of 7 stays in Canggu (20.12.2026: 4 to 10 minutes for 160 to
430 m) the two minutes halve the error (mean 2.1 instead of 3.6 minutes); the straight line alone was always too
short.

Two sources, both with the beaches of OpenStreetMap:
1. Overture Maps (base theme, type land, class "beach"): monthly GeoParquet files on a public S3 bucket, read
   with HTTP range requests, so only the footers and the row groups around Bali are downloaded (20.12.2026,
   release 2026-12-16.0: 64 files, 2 with Bali, 158 beaches, 54 s and 109 MB). Needs pyarrow; the workflow
   installs it only when the file is due.
2. The Overpass API (no extra package): the main server and public mirrors, each by POST and by GET. On the
   GitHub runner of 20.12.2026 it failed twice (overpass-api.de "Network is unreachable" or 502, the mirrors
   HTML instead of JSON) and worked once (14:02 UTC, 5233 points), so it is only the second choice.
3. ohsome (api.ohsome.org, Heidelberg University): the same OpenStreetMap data as GeoJSON, a few weeks old;
   beaches only.

Data: © OpenStreetMap contributors, ODbL (named on the page), through Overture Maps Foundation.
"""

from __future__ import annotations

import bisect
import io
import json
import math
import re
import struct
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Callable

from .modell import Unterkunft

AGENT = "FairStay-Bali/1.0 (+https://github.com/hanoi96international-gif/Bali-Villa-)"
# Overpass: the main server and public mirrors (wiki.openstreetmap.org/wiki/Overpass_API)
OVERPASS_URLS = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
                 "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
                 "https://overpass.kumi.systems/api/interpreter")
OHSOME_URL = "https://api.ohsome.org/v1/elements/geometry"
OVERTURE_URL = "https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/"
OVERTURE_TYP = "theme=base/type=land/"
# all of Bali; Nusa Penida and the Gilis are outside or far from every stay
BALI = (-8.90, 114.40, -8.05, 115.75)  # south, west, north, east
ABFRAGE = ('[out:json][timeout:120];(way["natural"="beach"]({b});relation["natural"="beach"]({b});'
           'node["natural"="beach"]({b});way["natural"="cliff"]({b}););out geom;')
# Streets are longer than the straight line. Calibrated on the 7 stays (Canggu) for which Google names a walking
# time to the beach (20.12.2026), with the outlines densified to DICHTE_M: 1.3 plus ZUGANG_MINUTEN missed by 2.1
# minutes on average (median -1), 2.0 without access minutes by 2.4 (median -1), 1.3 alone by 3.6 (median -3).
# Single stays still differ by up to 5 minutes: Google walks to a named beach, not the nearest sand.
UMWEG = 1.3
METER_PRO_MINUTE = 75
ZUGANG_MINUTEN = 2  # out of the property, across the road and the sand: Google's short walks need it
MAX_MINUTEN = 40  # farther than this, nobody walks to the beach: no value
DICHTE_M = 25  # outline points at most this far apart (the maps have edges of up to 650 m along a beach)
NAMEN = "© OpenStreetMap-Mitwirkende (ODbL)"
# The map on the page: the coast of all Bali and the islands off Sanur, from Overture's land polygons (made from
# OpenStreetMap's coastline), cut to this box and simplified to about 30 m. A file cut to another box is old.
KARTE = (-8.87, 114.42, -8.05, 115.73)  # south, west, north, east: all of Bali with Nusa Penida
KUESTE_TOLERANZ = 0.0003  # degrees, about 33 m
# Many beaches of the Bukit (Uluwatu, Bingin, Padang Padang, Nyang Nyang) lie below cliffs: from the stays on
# top the way down is a staircase or a steep path. When the straight line to the nearest beach crosses a
# mapped cliff (natural=cliff), the walk counts this much longer and the card says "über Treppen".
TREPPE_MINUTEN = 5

Umriss = list[tuple[float, float]]  # (lat, lon) along a beach outline or a cliff, or one point


@dataclass
class Fund:
    """What a source found: beach outlines, cliff lines, and where it came from."""
    strand: list[Umriss]
    herkunft: str
    klippen: list[Umriss] = field(default_factory=list)
    kueste: list[Umriss] = field(default_factory=list)  # land polygons, for the map


def abfrage(bbox: tuple[float, float, float, float] = BALI) -> str:
    return ABFRAGE.format(b=",".join(f"{x:g}" for x in bbox))


def aktuell(pfad: Path, tage: int, heute: date) -> bool:
    """The file exists, has the cliffs and the coast of the map's box (files before them are fetched again) and
    was fetched at most `tage` days ago."""
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        stand = date.fromisoformat(daten.get("stand", ""))
    except (OSError, ValueError, AttributeError):
        return False
    return ("klippen" in daten and "kueste" in daten and daten.get("rahmen") == list(KARTE)
            and (heute - stand).days <= tage)


# ---------------------------------------------------------------- HTTP


def _oeffnen(anfrage: urllib.request.Request | str, timeout: int = 120, versuche: int = 3):
    """urlopen with two more tries for passing errors (timeouts, 5xx, 429)."""
    for versuch in range(versuche):
        try:
            return urllib.request.urlopen(anfrage, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or versuch == versuche - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if versuch == versuche - 1:
                raise
        time.sleep(2 + 4 * versuch)
    raise AssertionError("unreachable")


class BereichsDatei(io.RawIOBase):
    """A remote file read with HTTP range requests; seekable, for pyarrow's Parquet reader."""

    def __init__(self, url: str):
        super().__init__()
        self.url, self.pos = url, 0
        with _oeffnen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": AGENT})) as antwort:
            self.groesse = int(antwort.headers["Content-Length"])
        self.geladen = 0  # bytes downloaded, for the log

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, versatz: int, woher: int = io.SEEK_SET) -> int:
        self.pos = {io.SEEK_SET: 0, io.SEEK_CUR: self.pos, io.SEEK_END: self.groesse}[woher] + versatz
        return self.pos

    def readinto(self, puffer) -> int:
        n = min(len(puffer), self.groesse - self.pos)
        if n <= 0:
            return 0
        anfrage = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{self.pos + n - 1}",
                                                            "User-Agent": AGENT})
        with _oeffnen(anfrage) as antwort:
            daten = antwort.read()
        puffer[:len(daten)] = daten
        self.pos += len(daten)
        self.geladen += len(daten)
        return len(daten)


def s3_liste(prefix: str, trenner: str = "") -> list[str]:
    """Keys (or, with a delimiter, sub-prefixes) of the public Overture bucket under a prefix."""
    ergebnis, weiter = [], None
    while True:
        params = {"list-type": "2", "prefix": prefix}
        if trenner:
            params["delimiter"] = trenner
        if weiter:
            params["continuation-token"] = weiter
        with _oeffnen(urllib.request.Request(OVERTURE_URL + "?" + urllib.parse.urlencode(params),
                                             headers={"User-Agent": AGENT}), timeout=60) as antwort:
            text = antwort.read().decode()
        teile = re.findall(r"<Prefix>([^<]*)</Prefix>", text) if trenner else re.findall(r"<Key>([^<]*)</Key>", text)
        ergebnis += [t for t in teile if t != prefix]
        weiter_m = re.search(r"<NextContinuationToken>([^<]*)</NextContinuationToken>", text)
        if "<IsTruncated>true</IsTruncated>" not in text or not weiter_m:
            return ergebnis
        weiter = weiter_m.group(1)


# ---------------------------------------------------------------- Overture


def wkb_umrisse(daten: bytes) -> list[Umriss]:
    """Points, lines and rings of a WKB geometry as (lat, lon) lists; WKB stores x = lon, y = lat."""
    pos = 0

    def lesen(format_: str):
        nonlocal pos
        werte = struct.unpack_from(format_, daten, pos)
        pos += struct.calcsize(format_)
        return werte

    def geometrie() -> list[Umriss]:
        (reihenfolge,) = lesen("B")
        e = "<" if reihenfolge == 1 else ">"
        (typ,) = lesen(e + "I")
        typ %= 1000  # ISO codes for Z and M; the extra values are not read, Overture writes 2D

        def folge() -> Umriss:
            (n,) = lesen(e + "I")
            return [(y, x) for x, y in (lesen(e + "dd") for _ in range(n))]

        if typ == 1:
            x, y = lesen(e + "dd")
            return [] if math.isnan(x) else [[(y, x)]]
        if typ == 2:
            return [folge()]
        if typ == 3:
            (n,) = lesen(e + "I")
            return [folge() for _ in range(n)]
        if typ in (4, 5, 6, 7):  # multi geometries and collections hold whole geometries
            (n,) = lesen(e + "I")
            teile: list[Umriss] = []
            for _ in range(n):
                teile += geometrie()
            return teile
        raise ValueError(f"WKB-Typ {typ} unbekannt")

    return geometrie()


def _ueberlappt(a: tuple[float, float, float, float], bbox: tuple[float, float, float, float]) -> bool:
    """a = (xmin, ymin, xmax, ymax) against bbox = (south, west, north, east)."""
    s, w, n, o = bbox
    return a[0] <= o and a[2] >= w and a[1] <= n and a[3] >= s


def overture_umrisse(bbox: tuple[float, float, float, float] = BALI, liste: Callable = s3_liste,
                     datei: Callable = BereichsDatei, protokoll: Callable[[str], None] = print
                     ) -> Fund:
    """Beaches (class "beach") and cliffs of the newest Overture release that has the land type."""
    import pyarrow as pa  # only this source needs pyarrow
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    ausgaben = sorted((p for p in liste("release/", "/") if re.fullmatch(r"release/[^/]+/", p)), reverse=True)
    for ausgabe in ausgaben[:3]:
        schluessel = [k for k in liste(ausgabe + OVERTURE_TYP) if k.endswith(".parquet")]
        if schluessel:
            break
    else:
        raise RuntimeError("keine Ausgabe mit Strand-Daten gefunden")
    name = ausgabe.split("/")[1]
    umrisse: dict[str, list[Umriss]] = {"beach": [], "cliff": [], "land": []}
    geladen = 0
    for k in schluessel:
        quelle = datei(OVERTURE_URL + k)
        f = pq.ParquetFile(io.BufferedReader(quelle, 1 << 20))
        md = f.metadata
        pfade = [md.schema.column(i).path for i in range(md.num_columns)]
        spalten = [pfade.index(f"bbox.{x}") for x in ("xmin", "ymin", "xmax", "ymax")]
        gruppen = []
        for g in range(md.num_row_groups):
            st = [md.row_group(g).column(i).statistics for i in spalten]
            if any(s is None or not s.has_min_max for s in st):
                gruppen.append(g)  # without statistics: read it to be sure
            elif _ueberlappt((st[0].min, st[1].min, st[2].max, st[3].max), bbox):
                gruppen.append(g)
        for g in gruppen:
            t = f.read_row_group(g, columns=["class", "bbox", "geometry"])
            t = t.filter(pc.is_in(t.column("class"), value_set=pa.array(list(umrisse))))
            for klasse, b, geo in zip(t.column("class").to_pylist(), t.column("bbox").to_pylist(),
                                      t.column("geometry").to_pylist()):
                rahmen = KARTE if klasse == "land" else bbox
                if b and geo and _ueberlappt((b["xmin"], b["ymin"], b["xmax"], b["ymax"]), rahmen):
                    umrisse[klasse] += wkb_umrisse(geo)
        geladen += getattr(quelle, "geladen", 0)
    protokoll(f"Overture {name}: {len(umrisse['beach'])} Strände und {len(umrisse['cliff'])} Klippen aus "
              f"{len(schluessel)} Dateien, {geladen / 1e6:.0f} MB geladen")
    return Fund(umrisse["beach"], f"Overture Maps {name}", umrisse["cliff"], umrisse["land"])


# ---------------------------------------------------------------- Overpass


def overpass_umrisse_aus(antwort: dict, klippen: bool = False) -> list[Umriss]:
    """Beach outlines of an Overpass answer with 'out geom' (ways, the ways of relations, single nodes); with
    klippen the cliff lines instead."""
    umrisse: list[Umriss] = []

    def folge(geometrie) -> Umriss:
        return [(p["lat"], p["lon"]) for p in geometrie or []
                if isinstance(p.get("lat"), (int, float)) and isinstance(p.get("lon"), (int, float))]

    for e in antwort.get("elements") or []:
        if ((e.get("tags") or {}).get("natural") == "cliff") != klippen:
            continue
        if e.get("type") == "node":
            umrisse.append(folge([e]))
        if e.get("geometry"):
            umrisse.append(folge(e["geometry"]))
        for m in e.get("members") or []:  # relations: outlines of their ways
            umrisse.append(folge(m.get("geometry")))
    return [u for u in umrisse if u]


def _text(roh: bytes) -> str:
    """Title and the start of the visible text of an HTML answer, for the log."""
    html = roh[:20000].decode("utf-8", "replace")
    titel = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", html, flags=re.S | re.I)
    text = " ".join(text.split())
    return (f"„{' '.join(titel.group(1).split())}“ " if titel else "") + text[:200]


def _anfragen(url: str, daten: dict, methode: str = "POST") -> dict:
    """Ask by POST (form) or GET (query), return the JSON answer; anything else raises with status, type, the
    address after redirects (urllib turns a redirected POST into a GET without the form) and the text."""
    kopf = {"User-Agent": AGENT, "Accept": "application/json"}
    form = urllib.parse.urlencode(daten)
    if methode == "GET":
        anfrage = urllib.request.Request(url + "?" + form, headers=kopf)
    else:
        anfrage = urllib.request.Request(url, data=form.encode(), headers=kopf)
    try:
        with urllib.request.urlopen(anfrage, timeout=180) as antwort:
            status, typ, roh, ziel = antwort.status, antwort.headers.get("Content-Type", ""), antwort.read(), \
                antwort.geturl()
    except urllib.error.HTTPError as e:
        status, typ, roh, ziel = e.code, e.headers.get("Content-Type", "") if e.headers else "", e.read() or b"", url
    try:
        if status == 200:
            return json.loads(roh)
    except ValueError:
        pass
    weiter = f" nach {ziel.split('?')[0]}" if ziel.split("?")[0] != url else ""
    raise RuntimeError(f"{methode} HTTP {status} {typ.split(';')[0]}{weiter}: {_text(roh)}")


def overpass_umrisse(bbox: tuple[float, float, float, float] = BALI, protokoll: Callable[[str], None] = print,
                     anfragen: Callable = _anfragen) -> Fund:
    """Every Overpass server by POST, then by GET (some redirect a POST and lose the query)."""
    fehler: list[str] = []
    for url in OVERPASS_URLS:
        host = urllib.parse.urlsplit(url).hostname
        for methode in ("POST", "GET"):
            try:
                antwort = anfragen(url, {"data": abfrage(bbox)}, methode)
                umrisse = overpass_umrisse_aus(antwort)
            except Exception as e:  # the other method, then the next server
                fehler.append(f"{host}: {type(e).__name__} {e}")
                protokoll(f"Strände: {fehler[-1]}")
                continue
            if umrisse:
                return Fund(umrisse, "Overpass " + str(host), overpass_umrisse_aus(antwort, klippen=True))
            fehler.append(f"{host}: {methode} keine Strände")
    raise RuntimeError(f"kein Overpass-Server ({len(fehler)} Versuche)")


def geojson_umrisse(antwort: dict) -> list[Umriss]:
    """Rings, lines and points of a GeoJSON answer (ohsome), as (lat, lon); GeoJSON stores [lon, lat]."""
    umrisse: list[Umriss] = []

    def punkt(k) -> bool:
        return (isinstance(k, list) and len(k) >= 2
                and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in k[:2]))

    def durch(k):
        if punkt(k):
            umrisse.append([(k[1], k[0])])
        elif isinstance(k, list) and k and all(punkt(x) for x in k):
            umrisse.append([(x[1], x[0]) for x in k])
        elif isinstance(k, list):
            for teil in k:
                durch(teil)

    for f in antwort.get("features") or []:
        g = (f or {}).get("geometry") or {}
        for teil in (g.get("geometries") or []) if g.get("type") == "GeometryCollection" else [g]:
            durch((teil or {}).get("coordinates"))
    return umrisse


def punkte_aus_geojson(antwort: dict) -> list[list[float]]:
    """The points of a GeoJSON answer."""
    return punkte_aus_umrissen(geojson_umrisse(antwort))


def ohsome_umrisse(bbox: tuple[float, float, float, float] = BALI, protokoll: Callable[[str], None] = print,
                   anfragen: Callable = _anfragen) -> Fund:
    sued, west, nord, ost = bbox
    antwort = anfragen(OHSOME_URL, {"bboxes": f"{west:g},{sued:g},{ost:g},{nord:g}", "filter": "natural=beach"},
                       "POST")
    return Fund(geojson_umrisse(antwort), "ohsome")


QUELLEN: tuple[tuple[str, Callable], ...] = (("Overture", overture_umrisse), ("Overpass", overpass_umrisse),
                                              ("ohsome", ohsome_umrisse))


# ---------------------------------------------------------------- points


def verdichten(umriss: Umriss, abstand_m: float = DICHTE_M) -> Umriss:
    """Extra points along each edge, so that no two neighbours are more than `abstand_m` apart."""
    if len(umriss) < 2:
        return list(umriss)
    neu = [umriss[0]]
    for (lat1, lon1), (lat2, lon2) in zip(umriss, umriss[1:]):
        schritte = max(1, math.ceil(meter(lat1, lon1, lat2, lon2) / abstand_m))
        neu += [(lat1 + (lat2 - lat1) * i / schritte, lon1 + (lon2 - lon1) * i / schritte)
                for i in range(1, schritte + 1)]
    return neu


def punkte_aus_umrissen(umrisse: list[Umriss]) -> list[list[float]]:
    """Every point of every outline, densified, rounded to about 10 m, without repeats."""
    gesehen: set[tuple[float, float]] = set()
    for umriss in umrisse:
        for lat, lon in verdichten(umriss):
            gesehen.add((round(lat, 4), round(lon, 4)))
    return [list(p) for p in sorted(gesehen)]


def punkte_aus(antwort: dict) -> list[list[float]]:
    """The points of an Overpass answer."""
    return punkte_aus_umrissen(overpass_umrisse_aus(antwort))


def holen(ziel: Path, bbox: tuple[float, float, float, float] = BALI, heute: date | None = None,
          quellen: tuple[tuple[str, Callable], ...] | None = None, protokoll: Callable[[str], None] = print) -> int:
    """Download the beaches (and cliffs) from the first source that has them and keep their points. Returns
    the number of beach points."""
    fehler: list[str] = []
    for name, abruf in quellen or QUELLEN:
        try:
            fund = abruf(bbox, protokoll=protokoll)
        except ImportError as e:
            fehler.append(f"{name}: {e} (pip install pyarrow)")
            continue
        except Exception as e:  # the next source
            fehler.append(f"{name}: {type(e).__name__} {e}")
            protokoll(fehler[-1])
            continue
        punkte = punkte_aus_umrissen(fund.strand)
        if punkte:
            break
        fehler.append(f"{name}: keine Strände")
    else:
        raise RuntimeError("Strände nicht geladen: " + "; ".join(fehler))
    # cliffs to about a metre: only whether a line crosses them counts
    klippen = [[[round(lat, 5), round(lon, 5)] for lat, lon in k] for k in fund.klippen if len(k) >= 2]
    ziel.parent.mkdir(parents=True, exist_ok=True)
    stand = (heute or date.today()).isoformat()
    kueste = kueste_aus(fund.kueste)
    ziel.write_text(json.dumps({"quelle": NAMEN, "herkunft": fund.herkunft, "stand": stand, "punkte": punkte,
                                "klippen": klippen, "kueste": kueste, "rahmen": list(KARTE)},
                               separators=(",", ":")), encoding="utf-8")
    return len(punkte)


def laden(pfad: Path | None) -> list[tuple[float, float]]:
    if pfad is None or not pfad.exists():
        return []
    return sorted(tuple(p) for p in json.loads(pfad.read_text(encoding="utf-8")).get("punkte") or [])


def klippen_laden(pfad: Path | None) -> "Klippen":
    if pfad is None or not pfad.exists():
        return Klippen([])
    return Klippen([[tuple(p) for p in k] for k in json.loads(pfad.read_text(encoding="utf-8")).get("klippen") or []])


def kueste_laden(pfad: Path | None) -> list[list[list[float]]]:
    """The coast for the map: rings of [lat, lon], empty without a file or from a source without it."""
    if pfad is None or not pfad.exists():
        return []
    return json.loads(pfad.read_text(encoding="utf-8")).get("kueste") or []


def zuschneiden(ring: Umriss, rahmen: tuple[float, float, float, float] = KARTE) -> Umriss:
    """The part of a closed ring inside the box (Sutherland-Hodgman): the cut edges run along the box."""
    sued, west, nord, ost = rahmen
    kanten = ((0, sued, True), (0, nord, False), (1, west, True), (1, ost, False))  # axis, value, keep above
    punkte = list(ring)
    for achse, wert, oben in kanten:
        if not punkte:
            break
        innen = (lambda p: p[achse] >= wert) if oben else (lambda p: p[achse] <= wert)
        neu: Umriss = []
        for i, b in enumerate(punkte):
            a = punkte[i - 1]
            if innen(b) != innen(a):
                anteil = (wert - a[achse]) / (b[achse] - a[achse])
                neu.append((a[0] + (b[0] - a[0]) * anteil, a[1] + (b[1] - a[1]) * anteil))
            if innen(b):
                neu.append(b)
        punkte = neu
    return punkte


def vereinfachen(linie: Umriss, toleranz: float = KUESTE_TOLERANZ) -> Umriss:
    """Douglas-Peucker in degrees: the points that keep the line within `toleranz`."""
    if len(linie) < 3:
        return list(linie)
    behalten = [False] * len(linie)
    behalten[0] = behalten[-1] = True
    stapel = [(0, len(linie) - 1)]
    while stapel:
        anfang, ende = stapel.pop()
        (y1, x1), (y2, x2) = linie[anfang], linie[ende]
        laenge = math.hypot(x2 - x1, y2 - y1)
        weiteste, abstand = None, toleranz
        for i in range(anfang + 1, ende):
            y, x = linie[i]
            d = (abs((x2 - x1) * (y1 - y) - (x1 - x) * (y2 - y1)) / laenge if laenge
                 else math.hypot(x - x1, y - y1))
            if d > abstand:
                weiteste, abstand = i, d
        if weiteste is not None:
            behalten[weiteste] = True
            stapel += [(anfang, weiteste), (weiteste, ende)]
    return [p for p, b in zip(linie, behalten) if b]


def kueste_aus(polygone: list[Umriss], rahmen: tuple[float, float, float, float] = KARTE,
               toleranz: float = KUESTE_TOLERANZ) -> list[list[list[float]]]:
    """Land rings for the map: cut to the box, simplified, rounded to about a metre; tiny pieces left out."""
    ringe = []
    for ring in polygone:
        teil = vereinfachen(zuschneiden(ring, rahmen), toleranz)
        if len(teil) >= 3 and abs(_flaeche(teil)) >= toleranz ** 2 * 4:
            ringe.append([[round(lat, 5), round(lon, 5)] for lat, lon in teil])
    return ringe


def _flaeche(ring: Umriss) -> float:
    return sum(a[1] * b[0] - b[1] * a[0] for a, b in zip(ring, ring[1:] + ring[:1])) / 2


def namensnennung(pfad: Path | None) -> str:
    """The credit for the page: OpenStreetMap, and Overture Maps when the beaches came from there."""
    if pfad is None or not pfad.exists():
        return ""
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except ValueError:
        return ""
    if not daten.get("punkte"):
        return ""
    herkunft = str(daten.get("herkunft") or "")
    return NAMEN + (", über Overture Maps Foundation" if herkunft.startswith("Overture") else "")


def meter(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance on the earth; flat is exact enough over a few kilometres."""
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2))
    y = math.radians(lat2 - lat1)
    return 6_371_000 * math.hypot(x, y)


FENSTER = MAX_MINUTEN * METER_PRO_MINUTE / UMWEG / 111_000  # degrees of latitude that can still be walked


class Klippen:
    """Cliff lines, for the question whether the straight way to the beach goes over one."""

    def __init__(self, linien: list[Umriss]):
        self.segmente = []
        for linie in linien:
            for a, b in zip(linie, linie[1:]):
                self.segmente.append((min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]), a, b))
        self.segmente.sort()

    def __len__(self) -> int:
        return len(self.segmente)

    def kreuzt(self, a: tuple[float, float], b: tuple[float, float]) -> bool:
        """Does the segment a-b (lat, lon) cross a cliff line?"""
        lat_min, lat_max = min(a[0], b[0]), max(a[0], b[0])
        lon_min, lon_max = min(a[1], b[1]), max(a[1], b[1])
        # segments are sorted by their lowest latitude: none after lat_max can reach the line
        bis = bisect.bisect_right(self.segmente, (lat_max, math.inf))
        for s_min, s_max, o_min, o_max, c, d in self.segmente[:bis]:
            if s_max >= lat_min and o_min <= lon_max and o_max >= lon_min and _schneiden(a, b, c, d):
                return True
        return False


def _schneiden(a, b, c, d) -> bool:
    """Proper crossing of the segments a-b and c-d; flat, longitudes scaled to metres like latitudes."""
    k = math.cos(math.radians(a[0]))

    def seite(p, q, r) -> float:
        return (q[1] - p[1]) * k * (r[0] - p[0]) - (q[0] - p[0]) * (r[1] - p[1]) * k

    return seite(a, b, c) * seite(a, b, d) < 0 and seite(c, d, a) * seite(c, d, b) < 0


def strandweg(lat: float, lon: float, punkte: list[tuple[float, float]],
              klippen: Klippen | None = None) -> tuple[float, bool] | None:
    """Minutes to the nearest beach point and whether the way goes down a cliff; None beyond a walk.
    `punkte` sorted by latitude (as laden and punkte_aus give them)."""
    von = bisect.bisect_left(punkte, lat - FENSTER, key=lambda p: p[0])
    bis = bisect.bisect_right(punkte, lat + FENSTER, key=lambda p: p[0])
    if von >= bis:
        return None
    abstand, naechster = min((meter(lat, lon, p[0], p[1]), p) for p in punkte[von:bis])
    treppe = bool(klippen) and klippen.kreuzt((lat, lon), tuple(naechster))
    minuten = float(round(ZUGANG_MINUTEN + abstand * UMWEG / METER_PRO_MINUTE + (TREPPE_MINUTEN if treppe else 0)))
    return (minuten, treppe) if minuten <= MAX_MINUTEN else None


def gehminuten(lat: float, lon: float, punkte: list[tuple[float, float]],
               klippen: Klippen | None = None) -> float | None:
    """Minutes to the nearest beach point."""
    weg = strandweg(lat, lon, punkte, klippen)
    return weg[0] if weg else None


def anwenden(unterkuenfte: dict[str, Unterkunft], punkte: list[tuple[float, float]],
             klippen: Klippen | None = None) -> dict[str, Unterkunft]:
    """Fill in the walk to the beach where nothing better is known; such values are marked as estimates."""
    if not punkte:
        return unterkuenfte
    ergebnis = {}
    for i, u in unterkuenfte.items():
        if u.strand_minuten is None and u.lat is not None and u.lon is not None:
            weg = strandweg(u.lat, u.lon, punkte, klippen)
            if weg is not None:
                u = replace(u, strand_minuten=weg[0], strand_geschaetzt=True, strand_treppe=weg[1])
        ergebnis[i] = u
    return ergebnis
