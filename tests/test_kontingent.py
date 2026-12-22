from datetime import date, datetime, timedelta

import pytest

from fairstay import kontingent, serpapi
from fairstay.kontingent import Stand
from fairstay.speicher import Speicher

JETZT = datetime(2026, 12, 21, 22, 30)
HEUTE = date(2026, 12, 22)  # on Bali


def _konto(uebrig, **mehr):
    """An answer of the Account API; it names the key and the e-mail too, which must go nowhere."""
    return lambda schluessel: dict({"account_email": "jemand@example.org", "api_key": schluessel,
                                    "plan_name": "Free Plan", "searches_per_month": 250, "plan_searches_left": uebrig,
                                    "extra_credits": 0, "total_searches_left": uebrig, "this_month_usage": 250 - uebrig,
                                    "last_hour_searches": 0, "account_rate_limit_per_hour": 50}, **mehr)


def test_kontostand_lesen():
    assert kontingent.lesen("k", _konto(212)) == Stand(212, 38, 250)
    # without the total: the plan's searches and the extra credits
    assert kontingent.lesen("k", lambda _: {"plan_searches_left": 40, "extra_credits": 5}).uebrig == 45
    with pytest.raises(ValueError):
        kontingent.lesen("k", lambda _: {"error": "Invalid API key. jemand@example.org"})
    with pytest.raises(ValueError):
        kontingent.lesen("k", lambda _: {"total_searches_left": "viele"})


def test_erneuerung_und_tage():
    # learned: the day the number left went up; else the day of the first search
    staende = [(JETZT, date(2026, 12, 30), 10), (JETZT, date(2026, 12, 31), 2), (JETZT, date(2027, 1, 19), 250)]
    assert kontingent.erneuerungstag(staende, date(2026, 12, 20)) == 19
    assert kontingent.erneuerungstag(staende[:2], date(2026, 12, 20)) == 20
    assert kontingent.erneuerungstag([], None) is None
    assert kontingent.tage_bis_erneuerung(date(2026, 12, 21), 20) == 30
    assert kontingent.tage_bis_erneuerung(date(2026, 12, 20), 20) == 31  # the renewal of today has begun
    assert kontingent.tage_bis_erneuerung(date(2026, 12, 19), 20) == 1
    assert kontingent.tage_bis_erneuerung(date(2027, 2, 10), 31) == 18  # February has no 31st
    assert kontingent.tage_bis_erneuerung(date(2027, 2, 10), None) == kontingent.OHNE_TAG


def test_zuteilen():
    # a full month: the plan of 8 a day
    assert kontingent.zuteilen(4, 250, 250, 31, 8) == (4, 8)
    # the day's steps one after the other: 4, 2, 2, then nothing for a manual run
    assert kontingent.zuteilen(2, 246, 250, 31, 8) == (2, 8)
    assert kontingent.zuteilen(2, 244, 250, 31, 8) == (2, 8)
    assert kontingent.zuteilen(2, 242, 250, 31, 8) == (0, 8)
    # short: each step gets its part of the day's share
    assert kontingent.zuteilen(4, 60, 60, 10, 8) == (3, 6)
    assert kontingent.zuteilen(2, 57, 60, 10, 8) == (2, 6)
    assert kontingent.zuteilen(2, 55, 60, 10, 8) == (1, 6)  # the last step takes what is left
    # never more than left, nothing when the day's share is gone
    assert kontingent.zuteilen(4, 3, 3, 1, None) == (3, 3)
    assert kontingent.zuteilen(4, 5, 5, 9, 8) == (0, 0)


def test_erlaubt_merkt_nur_zahlen(tmp_path):
    s = Speicher(str(tmp_path / "k.sqlite"))
    meldungen = []
    n = kontingent.erlaubt(s, "geheim123", 4, HEUTE, "für Unterkünfte", JETZT, _konto(220), meldungen.append, plan=8)
    assert n == 4 and s.kontostaende() == [(JETZT, HEUTE, 220)]
    assert "220 Suchen frei" in meldungen[0] and "4 von 4 Suchen für Unterkünfte" in meldungen[0]
    assert "Erneuerung unbekannt in 30 Tagen" in meldungen[0]
    zeilen = "\n".join(s.db.iterdump())
    assert "geheim123" not in zeilen and "example.org" not in zeilen and "Free Plan" not in zeilen
    assert not any("geheim123" in m or "example.org" in m for m in meldungen)
    # later the same day: what the day has used counts, the share stays that of the first reading
    n = kontingent.erlaubt(s, "geheim123", 6, HEUTE, "", JETZT + timedelta(minutes=5), _konto(216), print, plan=8)
    assert n == 3  # 220 // 30 = 7 a day, 4 used
    # unreadable: as planned (SerpApi itself refuses beyond the quota)
    def kaputt(schluessel):
        raise RuntimeError(f"URLError geheim123 {schluessel}")
    meldungen.clear()
    assert kontingent.erlaubt(s, "geheim123", 2, HEUTE, "für Flüge", abruf=kaputt, protokoll=meldungen.append) == 2
    assert "geheim123" not in meldungen[0] and "wie geplant" in meldungen[0]
    assert kontingent.erlaubt(s, "geheim123", 0, HEUTE, abruf=_konto(5)) == 0


def test_erneuerung_aus_der_ersten_suche(tmp_path):
    from fairstay.modell import Angebot
    s = Speicher(str(tmp_path / "k.sqlite"))
    s.angebot(Angebot("x", date(2026, 12, 25), 3, {"Agoda": 90}, datetime(2026, 12, 19, 8, 0)))
    s.angebot(Angebot("y", date(2026, 12, 25), 3, {"Agoda": 90}, datetime(2026, 12, 1, 8, 0), quelle="xotelo"))
    s.commit()
    assert s.erste_serpapi_suche() == date(2026, 12, 19)
    meldungen = []
    # 28 days to the 19th of January: 140 // 28 = 5 a day, of a plan of 8 the hotel search gets 3 (2.5)
    assert kontingent.erlaubt(s, "k", 4, HEUTE, "", JETZT, _konto(140), meldungen.append, plan=8) == 3
    assert "Erneuerung am 19. in 28 Tagen, heute 5" in meldungen[0]


def test_sammeln_nur_so_viele_suchen(tmp_path):
    s = Speicher(str(tmp_path / "k.sqlite"))
    gefragt = []

    def abruf(params):
        gefragt.append((params["q"], params.get("next_page_token")))
        return {"properties": [], "serpapi_pagination": {"next_page_token": "weiter"}}

    serpapi.sammeln("k", s, JETZT, ["canggu"], abruf, lambda _: None, (3,), ["hotels", "villen"], seiten=2,
                    heute=HEUTE)
    assert len(gefragt) == 4 == serpapi.bedarf(["canggu"], (3,), ["hotels", "villen"], 2)
    # below the plan: first pages first
    gefragt.clear()
    serpapi.sammeln("k", s, JETZT, ["canggu"], abruf, lambda _: None, (3,), ["hotels", "villen"], seiten=2,
                    heute=HEUTE, max_suchen=3)
    assert len(gefragt) == 2 and all(t is None for _, t in gefragt)
    gefragt.clear()
    serpapi.sammeln("k", s, JETZT, ["canggu"], abruf, lambda _: None, (3,), ["hotels", "villen"], seiten=2,
                    heute=HEUTE, max_suchen=1)
    assert len(gefragt) == 1
    gefragt.clear()
    serpapi.sammeln("k", s, JETZT, ["canggu"], abruf, lambda _: None, (3,), ["hotels", "villen"], seiten=2,
                    heute=HEUTE, max_suchen=0)
    assert gefragt == []


def test_lauf_mit_leerem_kontingent_nur_warnung(tmp_path, monkeypatch, capsys):
    from fairstay import __main__ as haupt
    pfad = tmp_path / "k.sqlite"
    s = Speicher(str(pfad))
    s.kontostand_merken(JETZT, HEUTE, Stand(20))  # 20 left, 30 days to go: nothing today
    s.commit()
    s.close()
    monkeypatch.setattr(haupt, "bali_heute", lambda: HEUTE)
    with pytest.raises(SystemExit) as ende:
        haupt.main(["lauf", "--db", str(pfad), "--seit", (JETZT - timedelta(minutes=10)).isoformat(timespec="minutes"),
                    "--erwartet", "google", "--nur-warnen", "fluege-google"])
    assert ende.value.code == 0  # only a warning
    aus = capsys.readouterr().out
    assert "::warning::Das SerpApi-Kontingent" in aus and "SerpApi: 20 Suchen frei" in aus and "::error::" not in aus
    # with searches left a missing source stays an error
    s = Speicher(str(pfad))
    s.kontostand_merken(JETZT + timedelta(minutes=1), HEUTE, Stand(250))
    s.commit()
    s.close()
    with pytest.raises(SystemExit) as ende:
        haupt.main(["lauf", "--db", str(pfad), "--seit", (JETZT - timedelta(minutes=10)).isoformat(timespec="minutes"),
                    "--erwartet", "google"])
    assert ende.value.code == 1


def test_vorziehen_laesst_jedem_tag_genug(tmp_path):
    """A run by hand may take searches of later days, each of them keeps MIN_TAG."""
    s = Speicher(str(tmp_path / "k.sqlite"))
    kontingent.erlaubt(s, "k", 4, HEUTE, "", JETZT, _konto(205), print, plan=8)
    # 205 left in 30 days: the day's share (6) is used up by 4 + what follows
    spaeter = JETZT + timedelta(minutes=5)
    assert kontingent.erlaubt(s, "k", 20, HEUTE, "", spaeter, _konto(201), print, plan=8) == 2
    assert kontingent.erlaubt(s, "k", 20, HEUTE, "", spaeter, _konto(201), print, plan=8, vorziehen=True) == 20
    # never below MIN_TAG for each later day
    assert kontingent.erlaubt(s, "k", 99, HEUTE, "", spaeter, _konto(201), print, plan=8, vorziehen=True) == \
        201 - kontingent.MIN_TAG * 29
