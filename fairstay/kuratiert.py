"""Facts about accommodations that no data source knows reliably, kept by hand in kuratiert.json.

Google's listings say nothing trustworthy about the luxury level of a villa or the walk to the beach,
and a scout check cannot come from a search. kuratiert.json holds such facts by the accommodation's name
as Google writes it; they are applied when rating, so a change counts at once, also for older prices.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from .modell import Unterkunft

# what may be set by hand, with the allowed types
FELDER = {
    "luxus": bool,
    "geprueft": bool,
    "strand_minuten": (int, float),
    "blick": bool,
    "personal": bool,
    "fruehstueck": bool,
    "kinderfreundlich": bool,
    "pool": str,
    "schlafzimmer": int,
    "art": str,
    "sterne": int,
}
ERLAUBT = {"pool": {"eigener", "gemeinsam", "keiner"}, "art": {"pension", "hotel", "villa"}}


class KuratiertFehler(ValueError):
    pass


def _schluessel(name: str) -> str:
    return " ".join(name.lower().split())


def laden(pfad: Path) -> dict[str, dict]:
    """Entries by normalised name; a missing file means no entries. Wrong entries stop the run."""
    if not pfad.exists():
        return {}
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    eintraege = {}
    for name, werte in (daten.get("unterkuenfte") or {}).items():
        if not isinstance(werte, dict):
            raise KuratiertFehler(f"{name}: erwartet wird ein Objekt mit Angaben")
        for feld, wert in werte.items():
            if feld.startswith("_"):
                continue  # comments
            typ = FELDER.get(feld)
            if typ is None:
                raise KuratiertFehler(f"{name}: unbekannte Angabe {feld!r} (erlaubt: {', '.join(FELDER)})")
            if isinstance(wert, bool) and typ is not bool or not isinstance(wert, typ):
                raise KuratiertFehler(f"{name}: {feld} hat den falschen Typ ({wert!r})")
            if feld in ERLAUBT and wert not in ERLAUBT[feld]:
                raise KuratiertFehler(f"{name}: {feld} muss eins von {sorted(ERLAUBT[feld])} sein")
        eintraege[_schluessel(name)] = {k: v for k, v in werte.items() if not k.startswith("_")}
    return eintraege


def anwenden(unterkuenfte: dict[str, Unterkunft], eintraege: dict[str, dict]) -> dict[str, Unterkunft]:
    if not eintraege:
        return unterkuenfte
    return {i: replace(u, **eintraege[_schluessel(u.name)]) if _schluessel(u.name) in eintraege else u
            for i, u in unterkuenfte.items()}
