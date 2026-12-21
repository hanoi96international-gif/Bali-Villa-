"""Price history in SQLite: every collected offer is kept, the history is the actual asset."""

from __future__ import annotations

import json
import re
import sqlite3
import statistics
from dataclasses import asdict, fields
from datetime import date, datetime, timedelta

from .fluege import Flug
from .modell import HISTORIE_TAGE, Angebot, Unterkunft

SCHEMA = """
CREATE TABLE IF NOT EXISTS unterkunft (id TEXT PRIMARY KEY, daten TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS angebot (
    unterkunft_id TEXT NOT NULL,
    abgefragt TEXT NOT NULL,
    anreise TEXT NOT NULL,
    naechte INTEGER NOT NULL,
    preise TEXT NOT NULL,
    links TEXT NOT NULL DEFAULT '{}',
    stornierbar INTEGER,
    verfuegbar INTEGER,
    geprueft_um TEXT,
    quelle TEXT NOT NULL DEFAULT 'google',
    PRIMARY KEY (unterkunft_id, abgefragt, anreise, naechte)
);
CREATE INDEX IF NOT EXISTS angebot_zeit ON angebot (abgefragt);
CREATE TABLE IF NOT EXISTS flug (
    von TEXT NOT NULL,
    nach TEXT NOT NULL,
    hin TEXT NOT NULL,
    zurueck TEXT NOT NULL DEFAULT '',
    airline TEXT NOT NULL DEFAULT '',
    umstiege INTEGER NOT NULL DEFAULT -1,
    quelle TEXT NOT NULL DEFAULT '',
    abgefragt TEXT NOT NULL,
    preis REAL NOT NULL,
    dauer INTEGER,
    link TEXT NOT NULL DEFAULT '',
    gefunden TEXT,
    PRIMARY KEY (von, nach, hin, zurueck, airline, umstiege, quelle, abgefragt)
);
CREATE INDEX IF NOT EXISTS flug_zeit ON flug (abgefragt);
CREATE TABLE IF NOT EXISTS hotelsuche (
    gegend TEXT NOT NULL,
    klasse TEXT NOT NULL,
    sortierung TEXT NOT NULL,
    tag TEXT NOT NULL,
    PRIMARY KEY (gegend, klasse, sortierung)
);
CREATE TABLE IF NOT EXISTS kontostand (
    zeit TEXT PRIMARY KEY,
    tag TEXT NOT NULL,
    uebrig INTEGER NOT NULL,
    genutzt INTEGER,
    monat INTEGER
);
CREATE TABLE IF NOT EXISTS flugsuche (
    von TEXT NOT NULL,
    nach TEXT NOT NULL,
    tage INTEGER NOT NULL,
    tag TEXT NOT NULL,
    preise INTEGER NOT NULL,
    PRIMARY KEY (von, nach, tage, tag)
);
"""


# details that some answers leave out; missing is not the same as changed
LUECKEN = ("bewertung", "anzahl_bewertungen", "sterne", "lat", "lon", "strand_minuten", "bild", "typ")


class Speicher:
    def __init__(self, pfad: str):
        self.db = sqlite3.connect(pfad)
        self.db.executescript(SCHEMA)
        # databases of the first days lack the columns of the detail check
        spalten = {r[1] for r in self.db.execute("PRAGMA table_info(angebot)")}
        for spalte, typ in (("verfuegbar", "INTEGER"), ("geprueft_um", "TEXT"),
                            ("quelle", "TEXT NOT NULL DEFAULT 'google'")):
            if spalte not in spalten:
                self.db.execute(f"ALTER TABLE angebot ADD COLUMN {spalte} {typ}")
        # calendars stored before the table existed count as searches of their day
        if self.db.execute("SELECT COUNT(*) FROM flugsuche").fetchone()[0] == 0:
            self.db.execute(
                "INSERT OR IGNORE INTO flugsuche SELECT von, nach, "
                "CAST(julianday(zurueck) - julianday(hin) AS INTEGER), substr(abgefragt, 1, 10), COUNT(*) "
                "FROM flug WHERE quelle = 'google' AND zurueck != '' GROUP BY 1, 2, 3, 4")

    def close(self) -> None:
        self.db.close()

    def unterkunft(self, u: Unterkunft) -> None:
        """Insert or update with what the source says now; a detail that one answer leaves out (rating, hotel
        class, position) keeps its earlier value. Hand-made facts (scout check, luxury level of a villa,
        distance to the beach) live in kuratiert.json and are applied when rating."""
        daten = asdict(u)
        alt = self.db.execute("SELECT daten FROM unterkunft WHERE id = ?", (u.id,)).fetchone()
        if alt:
            frueher = json.loads(alt[0])
            for feld in LUECKEN:
                if daten.get(feld) in (None, 0, "") and frueher.get(feld) not in (None, 0, ""):
                    daten[feld] = frueher[feld]
        self.db.execute("INSERT OR REPLACE INTO unterkunft VALUES (?, ?)", (u.id, json.dumps(daten)))

    def angebot(self, a: Angebot) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO angebot (unterkunft_id, abgefragt, anreise, naechte, preise, links, stornierbar, "
            "verfuegbar, geprueft_um, quelle) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (a.unterkunft_id, a.abgefragt.isoformat(timespec="minutes"), a.anreise.isoformat(), a.naechte,
             json.dumps(a.preise), json.dumps(a.links), None if a.stornierbar is None else int(a.stornierbar),
             None if a.verfuegbar is None else int(a.verfuegbar),
             a.geprueft_um.isoformat(timespec="minutes") if a.geprueft_um else None, a.quelle))

    def flug(self, f: Flug) -> None:
        """Keep a fare; the same fare seen again in the same run replaces the earlier one."""
        self.db.execute(
            "INSERT OR REPLACE INTO flug (von, nach, hin, zurueck, airline, umstiege, quelle, abgefragt, preis, dauer, "
            "link, gefunden) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (f.von, f.nach, f.hin.isoformat(), f.zurueck.isoformat() if f.zurueck else "", f.airline,
             -1 if f.umstiege is None else f.umstiege,
             f.quelle, f.abgefragt.isoformat(timespec="minutes"), f.preis, f.dauer, f.link,
             f.gefunden.isoformat(timespec="minutes") if f.gefunden else None))

    def fluege(self, ab: datetime, bis: datetime | None = None) -> list[Flug]:
        """Fares collected from `ab` on, and before `bis` if given."""
        sql = ("SELECT von, nach, hin, zurueck, airline, umstiege, quelle, abgefragt, preis, dauer, link, gefunden "
               "FROM flug WHERE abgefragt >= ?")
        werte = [ab.isoformat(timespec="minutes")]
        if bis is not None:
            sql += " AND abgefragt < ?"
            werte.append(bis.isoformat(timespec="minutes"))
        # stops are part of the key, so "unknown" is stored as -1
        return [Flug(von, nach, date.fromisoformat(hin), date.fromisoformat(zu) if zu else None, preis,
                     datetime.fromisoformat(ab_), airline, None if umstiege < 0 else umstiege, dauer, quelle, link,
                     datetime.fromisoformat(gef) if gef else None)
                for von, nach, hin, zu, airline, umstiege, quelle, ab_, preis, dauer, link, gef
                in self.db.execute(sql, werte)]

    def letzter_fluglauf(self) -> datetime | None:
        row = self.db.execute("SELECT MAX(abgefragt) FROM flug").fetchone()
        return datetime.fromisoformat(row[0]) if row and row[0] else None

    def commit(self) -> None:
        self.db.commit()

    def ta_vereinen(self, kanonisch) -> int:
        """One entry per TripAdvisor property. TripAdvisor's lists nest (Denpasar holds Sanur), and the key of a
        list entry carries the place of the list, so earlier runs may have kept a property under another key:
        those entries go, their offers move to the key of `kanonisch`. Returns the number of entries removed."""
        nach_nummer = {}
        for k in kanonisch:
            m = re.fullmatch(r"ta-g\d+-d(\d+)", k)
            if m:
                nach_nummer[m.group(1)] = k
        weg = 0
        for (i,) in list(self.db.execute("SELECT id FROM unterkunft WHERE id LIKE 'ta-g%'")):
            m = re.fullmatch(r"ta-g\d+-d(\d+)", i)
            ziel = nach_nummer.get(m.group(1)) if m else None
            if ziel is None or ziel == i:
                continue
            self.db.execute("UPDATE OR IGNORE angebot SET unterkunft_id = ? WHERE unterkunft_id = ?", (ziel, i))
            self.db.execute("DELETE FROM angebot WHERE unterkunft_id = ?", (i,))
            self.db.execute("DELETE FROM unterkunft WHERE id = ?", (i,))
            weg += 1
        return weg

    def unterkuenfte(self) -> dict[str, Unterkunft]:
        felder = {f.name for f in fields(Unterkunft)}
        ergebnis = {}
        for i, d in self.db.execute("SELECT id, daten FROM unterkunft"):
            # fields of an older or newer version are skipped instead of breaking the load
            ergebnis[i] = Unterkunft(**{k: v for k, v in json.loads(d).items() if k in felder})
        return ergebnis

    def hotelsuche_merken(self, gegend: str, klasse: str, sortierung: str, tag: date) -> None:
        """The day a Google hotel search of this area, class and order was last asked (serpapi.hotel_ziel)."""
        self.db.execute("INSERT OR REPLACE INTO hotelsuche VALUES (?, ?, ?, ?)",
                        (gegend, klasse, sortierung, tag.isoformat()))

    def hotelsuchen(self) -> dict[tuple[str, str, str], date]:
        return {(g, k, s): date.fromisoformat(t)
                for g, k, s, t in self.db.execute("SELECT gegend, klasse, sortierung, tag FROM hotelsuche")}

    def kontostand_merken(self, zeit: datetime, tag: date, stand) -> None:
        """SerpApi's quota at this time (kontingent.Stand), `tag` the date on Bali."""
        self.db.execute("INSERT OR REPLACE INTO kontostand VALUES (?, ?, ?, ?, ?)",
                        (zeit.isoformat(timespec="seconds"), tag.isoformat(), stand.uebrig, stand.genutzt,
                         stand.monat))

    def kontostaende(self, tage: int = 100) -> list[tuple[datetime, date, int]]:
        """(time, day on Bali, searches left) of the last `tage` days, oldest first."""
        rows = self.db.execute("SELECT zeit, tag, uebrig FROM kontostand ORDER BY zeit").fetchall()
        staende = [(datetime.fromisoformat(z), date.fromisoformat(t), u) for z, t, u in rows]
        return [s for s in staende if staende and (staende[-1][1] - s[1]).days <= tage]

    def erste_serpapi_suche(self) -> date | None:
        """The day of the first stored answer of SerpApi (Google Hotels or Google Flights)."""
        werte = [r[0] for r in (
            self.db.execute("SELECT MIN(abgefragt) FROM angebot WHERE quelle = 'google'").fetchone(),
            self.db.execute("SELECT MIN(abgefragt) FROM flug WHERE quelle = 'google'").fetchone()) if r and r[0]]
        return datetime.fromisoformat(min(werte)).date() if werte else None

    def flugsuche_merken(self, von: str, nach: str, tage: int, tag: date, preise: int) -> None:
        """One price calendar asked on this day (Bali), with the number of prices it had (0: empty)."""
        self.db.execute("INSERT OR REPLACE INTO flugsuche VALUES (?, ?, ?, ?, ?)",
                        (von, nach, tage, tag.isoformat(), max(0, int(preise))))

    def flugsuchen(self) -> list[tuple[str, str, int, date, int]]:
        """(from, to, trip length, day, prices) of every price calendar asked, oldest first."""
        return [(v, n, t, date.fromisoformat(d), p) for v, n, t, d, p in
                self.db.execute("SELECT von, nach, tage, tag, preise FROM flugsuche ORDER BY tag, von, tage")]

    def letzter_lauf(self) -> datetime | None:
        row = self.db.execute("SELECT MAX(abgefragt) FROM angebot").fetchone()
        return datetime.fromisoformat(row[0]) if row and row[0] else None

    def angebote(self, abgefragt_ab: datetime) -> list[Angebot]:
        rows = self.db.execute(
            "SELECT unterkunft_id, abgefragt, anreise, naechte, preise, links, stornierbar, verfuegbar, geprueft_um, "
            "quelle FROM angebot WHERE abgefragt >= ?", (abgefragt_ab.isoformat(timespec="minutes"),))
        return [Angebot(uid, date.fromisoformat(an), n, json.loads(p), datetime.fromisoformat(ab),
                        None if s is None else bool(s), json.loads(l), None if v is None else bool(v),
                        datetime.fromisoformat(g) if g else None, q)
                for uid, ab, an, n, p, l, s, v, g, q in rows]

    def historie(self, bis: datetime, tage: int = HISTORIE_TAGE) -> dict[tuple[str, int], list[float]]:
        """Best nightly price of every observation in the window before `bis` (exclusive)."""
        von = (bis - timedelta(days=tage)).isoformat(timespec="minutes")
        rows = self.db.execute(
            "SELECT unterkunft_id, naechte, preise FROM angebot WHERE abgefragt >= ? AND abgefragt < ? "
            "ORDER BY abgefragt, anreise", (von, bis.isoformat(timespec="minutes")))
        verlauf: dict[tuple[str, int], list[float]] = {}
        for uid, n, preise in rows:
            werte = json.loads(preise).values()
            if werte:
                verlauf.setdefault((uid, n), []).append(min(werte))
        return verlauf

    def tagesverlauf(self, bis: datetime, tage: int = HISTORIE_TAGE) -> dict[tuple[str, int], list[tuple[str, float]]]:
        """Median best nightly price per collection day, for the small price chart."""
        von = (bis - timedelta(days=tage)).isoformat(timespec="minutes")
        rows = self.db.execute(
            "SELECT unterkunft_id, naechte, substr(abgefragt, 1, 10), preise FROM angebot "
            "WHERE abgefragt >= ? AND abgefragt < ? ORDER BY abgefragt", (von, bis.isoformat(timespec="minutes")))
        tage_werte: dict[tuple[str, int], dict[str, list[float]]] = {}
        for uid, n, tag, preise in rows:
            werte = json.loads(preise).values()
            if werte:
                tage_werte.setdefault((uid, n), {}).setdefault(tag, []).append(min(werte))
        return {k: [(tag, statistics.median(w)) for tag, w in v.items()] for k, v in tage_werte.items()}
