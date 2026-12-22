"""SerpApi's monthly quota: read what is left before every step that searches, and spread it to the renewal.

The free plan has 250 searches a month (the daily run plans 8). SerpApi's Account API
(https://serpapi.com/account.json?api_key=..., free, does not count as a search) returns, among others,
`total_searches_left`, `plan_searches_left`, `searches_per_month` and `this_month_usage`, and also the
account's e-mail and key: only the numbers are read, nothing of the answer is printed or stored.

The answer does not say when the quota renews. The renewal day is learned: the day the number left went up
(the quota came back); until then the day of month of the first search in the store (free accounts renew
monthly from sign-up, and the first search is on or after it, so the guess has more days to go than there are:
it spends less, not more). Each day gets what is left at its first reading, divided by the days to the renewal;
a manual run on the same day gets only what the day's runs have not used. When a day's share is below the
plan, every step gets its part of it (FAIRSTAY_SERPAPI_TAG: the searches the day's run plans)."""

from __future__ import annotations

import calendar
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Callable

from .serpapi import entschaerfen

KONTO_URL = "https://serpapi.com/account.json"
OHNE_TAG = 30  # days to the renewal while neither a renewal nor a first search is known


@dataclass(frozen=True)
class Stand:
    uebrig: int  # searches left until the renewal (plan and extra credits)
    genutzt: int | None = None  # used this month
    monat: int | None = None  # searches per month of the plan


def _zahl(wert) -> int | None:
    return int(wert) if isinstance(wert, (int, float)) and not isinstance(wert, bool) and wert >= 0 else None


def konto_abruf(schluessel: str) -> dict:
    """The Account API's answer; errors without the key in their text."""
    try:
        url = KONTO_URL + "?" + urllib.parse.urlencode({"api_key": schluessel})
        with urllib.request.urlopen(url, timeout=30) as antwort:
            return json.load(antwort)
    except urllib.error.HTTPError as fehler:
        raise RuntimeError(f"HTTP {fehler.code}") from None
    except Exception as fehler:
        raise RuntimeError(entschaerfen(f"{type(fehler).__name__} {fehler}", schluessel)) from None


def lesen(schluessel: str, abruf: Callable[[str], dict] | None = None) -> Stand:
    antwort = (abruf or konto_abruf)(schluessel)
    if not isinstance(antwort, dict):
        raise ValueError("keine JSON-Antwort")
    uebrig = _zahl(antwort.get("total_searches_left"))
    if uebrig is None:
        plan, extra = _zahl(antwort.get("plan_searches_left")), _zahl(antwort.get("extra_credits")) or 0
        uebrig = None if plan is None else plan + extra
    if uebrig is None:
        # an error answer names the problem in "error"; never echo anything else of it
        raise ValueError("kein Kontostand" + (" (Fehler von SerpApi)" if antwort.get("error") else ""))
    return Stand(uebrig, _zahl(antwort.get("this_month_usage")), _zahl(antwort.get("searches_per_month")))


def erneuerungstag(staende: list[tuple[datetime, date, int]], erste_suche: date | None) -> int | None:
    """The day of month the quota renews: the last day the number left went up, else the first search's day."""
    tag = None
    for (_, _, vorher), (_, heute, jetzt) in zip(staende, staende[1:]):
        if jetzt > vorher:
            tag = heute.day
    if tag is None and erste_suche is not None:
        tag = erste_suche.day
    return tag


def _am(jahr: int, monat: int, tag: int) -> date:
    return date(jahr, monat, min(tag, calendar.monthrange(jahr, monat)[1]))


def tage_bis_erneuerung(heute: date, tag: int | None) -> int:
    """Days from today (counted) to the next renewal on that day of month; today's renewal counts as begun."""
    if tag is None:
        return OHNE_TAG
    naechste = _am(heute.year, heute.month, tag)
    if naechste <= heute:
        jahr, monat = (heute.year + 1, 1) if heute.month == 12 else (heute.year, heute.month + 1)
        naechste = _am(jahr, monat, tag)
    return (naechste - heute).days


def plan_tag() -> int | None:
    try:
        wert = int(os.environ.get("FAIRSTAY_SERPAPI_TAG", "") or 0)
    except ValueError:
        return None
    return wert if wert > 0 else None


def zuteilen(bedarf: int, uebrig: int, morgens: int, tage: int, plan: int | None) -> tuple[int, int]:
    """(searches this step may make, the day's share): never more than left, than the day's share minus what
    the day has used, nor, when the share is below the plan, more than this step's part of it."""
    lage = Tageslage(uebrig, morgens, None, tage)
    if plan and lage.anteil < plan:
        bedarf = (2 * bedarf * lage.anteil + plan) // (2 * plan)  # rounded: the last step takes what is left
    return max(0, min(bedarf, lage.frei)), lage.anteil


MIN_TAG = 6  # a run by hand that takes searches of later days leaves at least this many for each of them


def erlaubt(speicher, schluessel: str, bedarf: int, heute: date, zweck: str = "", jetzt: datetime | None = None,
            abruf: Callable[[str], dict] | None = None, protokoll: Callable[[str], None] = print,
            plan: int | None = None, vorziehen: bool = False) -> int:
    """How many of `bedarf` searches this step may make; reads and stores the quota (free). If the quota
    cannot be read, the step searches as planned: SerpApi itself refuses searches beyond the quota. With
    vorziehen (a run by hand) it may take searches of later days, as long as each keeps MIN_TAG."""
    if bedarf <= 0:
        return 0
    jetzt = jetzt or datetime.now(timezone.utc).replace(tzinfo=None)  # stored times are UTC
    plan = plan if plan is not None else plan_tag()
    try:
        stand = lesen(schluessel, abruf or konto_abruf)
    except Exception as fehler:
        protokoll(f"SerpApi-Kontingent nicht lesbar ({entschaerfen(str(fehler), schluessel)}): "
                  f"{bedarf} Suchen {zweck} wie geplant".replace("  ", " "))
        return bedarf
    speicher.kontostand_merken(jetzt, heute, stand)
    speicher.commit()
    t = tageslage(speicher, heute)
    n, _ = zuteilen(bedarf, t.uebrig, t.morgens, t.tage, plan)
    if vorziehen:
        n = max(n, min(bedarf, t.uebrig - MIN_TAG * max(0, t.tage - 1)))
    protokoll(f"SerpApi: {t.uebrig} Suchen frei" + (f" (von {stand.monat} im Monat)" if stand.monat else "")
              + f", {t.text()}: {n} von {bedarf} Suchen {zweck}".rstrip())
    return n


@dataclass(frozen=True)
class Tageslage:
    uebrig: int  # left at the last reading
    morgens: int  # left at the day's first reading
    tag: int | None  # day of month of the renewal
    tage: int  # days to the renewal, today counted

    @property
    def anteil(self) -> int:
        return self.morgens // max(1, self.tage)

    @property
    def frei(self) -> int:
        """What the day may still use."""
        return max(0, min(self.uebrig, self.anteil - max(0, self.morgens - self.uebrig)))

    def text(self) -> str:
        return (f"Erneuerung {'am ' + str(self.tag) + '.' if self.tag else 'unbekannt'} in {self.tage} Tagen, "
                f"heute {self.anteil}, davon genutzt {max(0, self.morgens - self.uebrig)}")


def tageslage(speicher, heute: date) -> Tageslage | None:
    """Today's quota from the stored readings; None without a reading today."""
    staende = speicher.kontostaende()
    heutige = [u for _, t, u in staende if t == heute]
    if not heutige:
        return None
    # the day starts with its first reading, or with the quota renewed during the day
    beginn = max([0] + [i for i in range(1, len(heutige)) if heutige[i] > heutige[i - 1]])
    tag = erneuerungstag(staende, speicher.erste_serpapi_suche())
    return Tageslage(heutige[-1], heutige[beginn], tag, tage_bis_erneuerung(heute, tag))
