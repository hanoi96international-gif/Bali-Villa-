"""The euro reference rate of the European Central Bank for the Indonesian rupiah, for the costs on the page.

The ECB publishes its reference rates every working day around 16:00 CET as a small XML file, free and without
an account; reuse is allowed with the source named ("Quelle: EZB"). The rates are for information only: banks,
cards and money changers on Bali use their own (the page says so). The run asks once a day and keeps the last
rate in daten/kurs.json; without an answer the old file stays, and without any file the page shows euros only.
"""

from __future__ import annotations

import json
import re
import urllib.request
from datetime import date
from pathlib import Path
from typing import Callable

from . import strand

URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
QUELLE = "Referenzkurs der Europäischen Zentralbank"
GRENZEN = (5000.0, 60000.0)  # rupiah per euro: anything outside is a misread, not a rate
_TAG = re.compile(r"""time\s*=\s*["'](\d{4}-\d{2}-\d{2})["']""")
_IDR = re.compile(r"""currency\s*=\s*["']IDR["']\s+rate\s*=\s*["']([0-9]+(?:\.[0-9]+)?)["']""")


def lesen(xml: str) -> tuple[str, float]:
    """(day, rupiah per euro) of the ECB's daily file; raises when either is missing or implausible."""
    tag, idr = _TAG.search(xml), _IDR.search(xml)
    if not tag or not idr:
        raise ValueError("kein Kurs für IDR in der Antwort")
    wert = float(idr.group(1))
    date.fromisoformat(tag.group(1))
    if not GRENZEN[0] <= wert <= GRENZEN[1]:
        raise ValueError(f"unplausibler Kurs {wert}")
    return tag.group(1), wert


def _abruf(url: str) -> str:
    anfrage = urllib.request.Request(url, headers={"User-Agent": strand.AGENT, "Accept": "application/xml"})
    with urllib.request.urlopen(anfrage, timeout=60) as antwort:
        return antwort.read(200_000).decode("utf-8", "replace")


def holen(ziel: Path, heute: date | None = None, abruf: Callable[[str], str] | None = None,
          protokoll: Callable[[str], None] = print) -> float:
    """Fetch the rate and write it to ziel; raises without one (the old file stays)."""
    tag, wert = lesen((abruf or _abruf)(URL))
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(json.dumps({"idr": wert, "tag": tag, "geholt": (heute or date.today()).isoformat(),
                                "quelle": QUELLE}, ensure_ascii=False), encoding="utf-8")
    protokoll(f"Kurs: 1 € = {wert:,.2f} IDR (EZB, {tag})".replace(",", " "))
    return wert


def aktuell(pfad: Path, heute: date) -> bool:
    """Fetched today already."""
    try:
        return json.loads(pfad.read_text(encoding="utf-8")).get("geholt") == heute.isoformat()
    except (OSError, ValueError, AttributeError):
        return False


def laden(pfad: Path | None) -> dict | None:
    """{"idr": rupiah per euro, "tag": day of the rate, "quelle"} of the file, checked; None without one."""
    if pfad is None or not pfad.exists():
        return None
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        wert, tag = float(daten["idr"]), str(daten["tag"])
        date.fromisoformat(tag)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not GRENZEN[0] <= wert <= GRENZEN[1]:
        return None
    return {"idr": round(wert, 2), "tag": tag, "quelle": QUELLE}
