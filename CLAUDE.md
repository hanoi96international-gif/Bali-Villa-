# Hinweise für Claude-Sessions

- Mit dem Nutzer wird **Deutsch** gesprochen. Code-Kommentare auf Englisch.
- Das Repo ist öffentlich: keine Schlüssel, keine persönlichen Daten. Der SerpApi-Schlüssel liegt nur im
  GitHub-Secret `SERPAPI_KEY` (Travelpayouts: `TRAVELPAYOUTS_TOKEN`); `serpapi.entschaerfen` entfernt sie aus
  allem, was gedruckt oder gespeichert wird.
- Das Konzept (Segmente, fairer Preis, Deal-Regeln, Zahlen, Fahrplan) steht im Claude-Dokument
  „Geschäftskonzept: Last-Minute-Unterkünfte auf Bali“ des Nutzers.

## Aufbau

- `fairstay/modell.py`: Segmente, Vergleichsgruppe, fairer Preis (Stufe 1), Preisbewertung, Schwellen.
- `fairstay/speicher.py`: SQLite mit Preisgeschichte (Tabellen `unterkunft`, `angebot`, `flug`).
  `fairstay/serpapi.py`: Sammler (Google Hotels über SerpApi). `fairstay/xotelo.py`: Sammler (Tripadvisors
  Preisvergleich über Xotelo, kostenlos) und Abgleich mit Google. `fairstay/strand.py`: Strände und Klippen
  (OpenStreetMap über Overture Maps, sonst Overpass).
- `fairstay/fluege.py`: Bewertung von Flügen. `fairstay/flugdaten.py`: Sammler (Google Flights über SerpApi,
  Aviasales über Travelpayouts).
- `fairstay/seite.py`: die Website (eine statische Seite, Daten als JSON, Text nur per textContent; „<“ im JSON
  als \u003c). `fairstay/kuratiert.py` + `kuratiert.json`: Angaben von Hand. `fairstay/demo.py`: Beispieldaten.
- `.github/workflows/preise-sammeln.yml`: täglicher Lauf, Daten auf dem Branch `daten` (ein einzelner Commit, per
  force-push), danach Seite auf GitHub Pages. Modi: probe, klein, voll, pruefen, xotelo, fluege, seite (nur
  Seite, 0 Suchen; läuft auch bei jedem Push von Code oder `kuratiert.json` auf den Standard-Branch).

## Übergabe (20.12.2026 spätabends, zweiter Stand): hier anfangen

**Letzter Auftrag des Nutzers:** „Weiter“ (also die Liste unten der Reihe nach). Davor: „Es muss für alles eine
Lösung gefunden werden / Nicht anders zufrieden geben“.

**Achtung, parallele Arbeit:** Eine zweite Session (Commits mit `session_01WHEW6R2…`) pusht direkt auf den
Standard-Branch, zuletzt `67f7940` (14:07 UTC: Google-Flights-Links, Gegend alle 3 Tage, Gehminuten Luftlinie × 2,
echte Kalender-Fixture). Bis `a1024bf` ist sie in diesen Branch eingearbeitet (`b198db8`), `67f7940` noch nicht:
Es überschneidet sich mit dieser Session (Gegend-Rotation, Eichung der Gehminuten, Fixture). Vor einem Merge mit
dem Nutzer klären, welcher Stand gilt.

**Standard-Branch:** `claude/epic-knuth-66tt7j` stand zu Beginn auf `27c087c` (der Stand von `claude/awesome-feynman-ns267v`
mit Xotelo, Flügen, Stränden; dorthin gebracht von der Session davor, die auch den Flug-Lauf um 13:35 UTC
startete). **Die Arbeit dieser Session liegt nur auf `claude/cool-shannon-hxvpih`** (8 Commits ab `a004e23`); ob
sie auf den Standard-Branch darf, ist gefragt und noch offen. Erst dann nutzt der tägliche Lauf sie.

**Was diese Session gebaut hat (alles mit Tests, `python -m pytest -q tests`: 51 und 1 übersprungen ohne
pyarrow):**
- **Strände über Overture Maps** (`strand.overture_umrisse`): Overpass war vom GitHub-Runner aus zweimal nicht
  erreichbar (overpass-api.de „Network is unreachable“ bzw. 502, kumi und private.coffee ohne JSON). Overture
  liefert dieselben OSM-Strände als GeoParquet auf S3; gelesen mit HTTP-Ranges (`BereichsDatei`), nur Footer und
  Row-Groups um Bali: 108 MB in 55 s, 159 Strände, 165 Klippen (Ausgabe 2026-12-16.0). Braucht `pyarrow`; der
  Workflow installiert es nur, wenn die Datei fällig ist (`straende --nur-pruefen`, Exit 3). Overpass bleibt
  Ausweg und nennt Status und Anfang der Antwort. Umrisse auf 25 m verdichtet, dazu 2 Minuten Zugang
  (`ZUGANG_MINUTEN`: gegen Googles Gehzeiten von 7 Unterkünften in Canggu Fehler 2,1 statt 3,6 min). Kreuzt die
  Luftlinie zum Strand eine Klippe (`Klippen.kreuzt`), +5 min und „über Treppen“ (22 Unterkünfte in Uluwatu, z. B.
  Bvlgari, Alila, The Edge, Bombora Balangan). Aus der Cloud-Sandbox geht S3 (`*.amazonaws.com` erlaubt).
- **Flüge:** echte, gekürzte Kalender-Antworten als Fixtures (FRA mit `low_price`, MUC leer „Fully empty“);
  Reiselängen reihum 14/21/14 Tage (`flugdaten.reiselaenge`). SerpApi-Doku ist aus der Sandbox nicht erreichbar.
- **Datum:** Anreise und Flugkalender ab dem Datum auf Bali (`heute=bali_heute()`); der Lauf um 22:23 UTC ist dort
  schon der nächste Morgen. Xotelo fragt je Lauf einen Anreisetag reihum (`--reihum`, Variable
  `FAIRSTAY_XOTELO_ANREISE`, Standard 1,3,7).
- **Hotelklasse:** Google-Hotelsuche fragt Gegend und Klasse reihum (`serpapi.reihum`, Seminyak neu in
  `serpapi.GEGENDEN`, alle 12 Paare in 12 Tagen, weiter 4 Suchen am Tag). Hotels ohne Klasse bleiben auch bei
  Google unbewertet (`modell.ohne_vergleich`); Noten zählen erst ab 10 Bewertungen (`modell._note`).
- **Sehr guter Preis** (und Top-Deal) muss zusätzlich günstiger sein als 9 von 10 Vergleichen nach den
  Korrekturen (`MAX_BILLIGER`, `FairerPreis.billiger`); die Rechnung auf der Karte nennt es. Mit den echten Daten
  7 statt 22 von 93 bewerteten. Liegt die günstigste Seite über 30 % unter der nächsten, zählt der nächste Preis
  (`Angebot.ausreisser`, `AUSREISSER`), die Karte nennt den billigen. Xotelo-Karten zeigen den Preis mit 21 %.
- Der Lauf druckt Angebote je Quelle und die Gründe fehlender Bewertungen (`__main__.zaehlen`). Ein Test spielt
  den ganzen Ablauf mit Fixtures durch (`test_ganzer_ablauf_mit_fixtures`).

**Erster Xotelo-Lauf (13:38–13:56 UTC, Code `27c087c`):** 336 gefragt, 303 Preise (Canggu 79, Seminyak 73,
Uluwatu 59, Ubud 92), 17 min. Mit dem Code dieser Session: 290 Xotelo-Angebote, davon 270 unbewertet (256
Hotelklasse unbekannt, 36 Villen ohne Größe); Google 134 Angebote, 6 sehr gute Preise. Xotelos `tax` war immer
`null`. Daten: 560 KB SQLite, 2,8 MB Rohantworten am Tag (14 Tage aufbewahrt, etwa 40 MB).

## Offene Punkte und Verbesserungen (Stand 20.12.2026 spätabends)

Markierung: **[Nutzer]** kann nur der Nutzer, **[Session]** kann eine Session allein, **[Daten]** braucht erst
einige tägliche Läufe mit dem neuen Code. Nummern wie im ersten Stand; erledigte sind gestrichen.

### A. Inbetriebnahme

1. ~~Branch auf den Standard-Branch~~ (erledigt für `awesome-feynman`). **[Nutzer]** Zustimmung für
   `claude/cool-shannon-hxvpih` (vorher `git fetch origin claude/epic-knuth-66tt7j` und
   `git merge-base --is-ancestor origin/claude/epic-knuth-66tt7j HEAD`).
2. ~~Modus `xotelo` und `fluege` prüfen~~ (erledigt, siehe oben). Nach dem Merge: im nächsten Lauf prüfen, dass
   „Strände holen“ über Overture klappt (Log: „Overture …: 159 Strände“) und `straende.json` auf `daten` liegt.
3. **[Nutzer]** GitHub Pages einschalten (Settings → Pages → Source „GitHub Actions“); bis dahin scheitert der Job
   „veroeffentlichen“ mit 404 (auch heute zweimal).
4. **[Nutzer]** Travelpayouts-Konto, Secret `TRAVELPAYOUTS_TOKEN`, Variable `FAIRSTAY_TP_MARKER`. **[Session]**
   danach die erste echte Antwort gegen `flugdaten.aviasales_aus` prüfen, erfundene Fixture ersetzen.
5. **[Session]** SerpApi-Budget: 8 am Tag; am 20.12. liefen von Hand schon probe, klein, pruefen und fluege.

### B. Unterkünfte: Datenqualität

6. **[Daten]** Hotelsterne: Rotation über Gegend und Klasse ist gebaut; nach 12 Tagen zählen, wie viele der etwa
   260 Xotelo-Hotels eine Klasse haben (`zaehlen` im Log: „Hotelklasse noch unbekannt“). Overture-Places haben
   keine Sterne; Overpass (`stars`) war vom Runner nicht erreichbar. Sonst `kuratiert.json` für die größten.
7. **[Session]** Villen ohne Größe (36 von 290): offen wie zuvor.
8. ~~Abgleich prüfen~~ (21 Paare in Canggu, alle richtig). Für die anderen Gegenden nach der Rotation wieder.
9. ~~Noten mit wenigen Bewertungen~~ (erledigt: `_note`).
10. **[Session]** Schnäppchen über 50 % (`ZU_GUT`): am 20.12. zehn, davon drei Xotelo-Pensionen mit 1–2
    Bewertungen und ein Ausreißer (jetzt `ausreisser`), sieben Google-Angebote (4-Sterne-Hotels für 18–30 €,
    vermutlich Schlafsaal oder Zimmer ohne Fenster). Offen: gegenprüfen statt verwerfen.
11. ~~Steuern~~ (Karte nennt den Preis mit 21 %; `tax` immer leer).
12. **[Session]** Xotelo-Karten ohne Buchungslinks je Plattform (offen).
13. **[Daten]** Xotelos `/heatmap` als Ersatz für die fehlende Preisgeschichte prüfen (offen).
14. ~~Anreise reihum~~ (erledigt).
15. ~~Seminyak und Ubud ansehen~~ (im Lauf: 73 bzw. 92 Preise; Ubud hat keinen Strand, richtig ohne Minuten).
34. **[Daten]** Nach ein paar Läufen den Anteil sehr guter Preise je Segment zählen (Ziel etwa 5 %), dann
    `MAX_BILLIGER` und die Schwellen nachstellen.

### C. Flüge

16. **[Daten]** Schwellen nachstellen, wenn Wochen an Preisen da sind (heute 42 Preise FRA: 4 gut, 0 sehr gut).
17. ~~Reiselängen reihum~~ (erledigt: 14/21/14).
18. **[Session]** Link „Bei Google Flights suchen“ ungeprüft (google.com aus der Sandbox gesperrt). Die
    Kalender-Antwort hat `search_metadata.google_flights_calendar_url`, einen echten Link zur Strecke.
19. **[Session]** Aviasales-Preise bis 48 h alt; Gepäck und Umsteigezeiten fehlen.
20. **[Session]** Weitere Abflughäfen und Ziele nur mit Budget. MUC lieferte am 20.12. nichts („Fully empty“).

### D. Strand und Lage

21. ~~Strände im Lauf, Treppen an Klippen~~ (erledigt über Overture). Offen: echte Wege statt Luftlinie.
22. **[Session]** Karte mit der Lage der Unterkünfte (offen).

### E. Website

23.–25. **[Session]** Englische Fassung, Preis-Alarm als RSS, Prüfung am Handy und für Suchmaschinen (offen).
26. **[Nutzer]** Fotos nur mit geklärten Rechten.

### F. Betrieb und Recht

27.–29. **[Nutzer]** Xotelo fragen, Partnerprogramme, Impressum und Datenschutz (offen).
30. Zählzeile ist gebaut (`zaehlen`); offen: Benachrichtigung bei gescheitertem Lauf.
31. **[Session]** Größe von `daten` beobachten (heute gut 4 MB mit Rohantworten).

### G. Code und Tests

32. ~~Echte Kalender-Fixture~~ (erledigt); Aviasales folgt mit dem Token.
33. ~~Test des ganzen Ablaufs~~ (erledigt).

## Verlauf

- 19.12.2026: Prototyp aus dem Repo „Test“ (Branch `claude/epic-knuth-66tt7j`) hierher umgezogen.
- Der Schlüssel über die Netzwerk-Secrets der Cloud-Umgebung geht nicht: SerpApi antwortete zweimal mit 401,
  vermutlich weil es den Schlüssel nur als Parameter `api_key` liest, die Umgebung ihn aber als Kopfzeile schickt.
  Deshalb laufen echte Abfragen nur in GitHub Actions.
- Läufe starten und prüfen geht über `gh api …/actions/workflows/460708835/dispatches` (Feld `inputs[modus]`) und
  `…/actions/runs`; Fehlermeldungen eines Jobs über `…/check-runs/<job-id>/annotations`. Ergebnisse liest man über
  `git fetch origin daten` (Rohantworten in `roh/<datum>/`). Pages-API und Repo-Einstellungen: 403.
- Probelauf 19.12.2026: Antwort gekürzt in `tests/fixtures/serpapi-villa-canggu.json`. Befunde im Kopf von
  `fairstay/serpapi.py` (Einheit nach „ - “ im Namen, eine Preisquelle je Ferienvilla, Link nur zur selben
  Plattform, Googles Tracking-Parameter entfernt).
- 20.12.2026, erster täglicher Lauf (vier Suchen mit Preisbändern, 132 Angebote): Hotels haben in der Liste keine
  Preisquellen (`prices` leer), nur Googles günstigsten Preis. Viele „sehr gute Preise“ waren falsch: Zimmer als
  ganze Villa (bis −84 %), 3- gegen 4-Sterne-Hotels, Luxus nach Preis, verzerrte Stichprobe (Luxus-Suche ab
  250 € überrepräsentiert). Geändert: zwei Suchen (hotels; villen ab 50 €, ohne Untergrenze fast nur Zimmer) mit
  2 Seiten (`next_page_token`, geprüft); Hotels bis 3 Sterne → einfach (`Unterkunft.sterne`), Vergleiche bis 1 Stern
  Abstand; über 50 % unter dem fairen Preis → „keine“ (`ZU_GUT`), außer geprüft; Luxus nur 5 Sterne oder
  `kuratiert.json`; `einlesen` liest Rohantworten mit dem aktuellen Leser neu ein; fehlende Angaben einer Antwort
  überschreiben bekannte nicht (`LUECKEN` im Speicher).
- 20.12.2026, Lauf mit neuem Aufbau (08:29 UTC): 134 Angebote, faire Preise realistisch (2-SZ-Villa ≈ 93–121 €),
  23 „sehr gute Preise“. Website gebaut (`fairstay/seite.py`), Workflow mit Modus `seite` und Pages-Job.
- 20.12.2026, nach der Rückmeldung (ausgebucht, falsche Links): Befehl `pruefen` (Detail-Abfrage mit
  `property_token` für die besten ungeprüften Angebote des letzten Laufs, Anreise ab heute, je Unterkunft eins;
  `Angebot.verfuegbar`/`geprueft_um`, neue Spalten im Speicher). Probe mit 2 Angeboten: beide frei; die Antwort
  hat `prices` mit `source`, `rate_per_night`, `link` (Googles Weiterleitung `google.com/travel/lodging/clk?…`,
  Parameter nicht kürzen), kein `featured_prices`. `search_metadata.google_hotels_url` ist
  `google.com/travel/hotels/entity/<property_token>`: daraus der Link „Bei Google Hotels ansehen“ für jede
  Karte (ohne Suche). Seite: ausgebuchte ausgeblendet, vergangene Anreisen ausgeblendet (Bali-Datum im Browser),
  Uhrzeiten in Bali-Zeit, Links aus der Liste nur ohne „search“ im Pfad, Suche nach Namen nur noch bei
  Booking.com mit Partner-ID. Täglicher Lauf: `FAIRSTAY_ANREISETAGE` (Standard 3) und `FAIRSTAY_PRUEFEN`
  (Standard 4), Modus `pruefen` mit Eingabe `anzahl`.
- 20.12.2026 abends und nachts (Branch `claude/awesome-feynman-ns267v`): kostenlose Quellen gesucht (Ergebnis und
  Verworfenes in der README), Xotelo als Preisquelle für Unterkünfte, Flüge nach Bali (Modell, Sammler, Abschnitt
  der Seite), Gehminuten zum Strand aus Google und OpenStreetMap. Ein Lauf mit 200 Unterkünften aus Xotelo zeigte
  9 „sehr gute Preise“, die meisten falsch (Zimmer von Villen-Anlagen als Villa, Hostels, schwach bewertete
  Bungalows); danach die Regeln aus dem Stand oben. Später am Abend auf den Standard-Branch gebracht (`27c087c`).
- 20.12.2026 spätabends (Branch `claude/cool-shannon-hxvpih`): erster Xotelo-Lauf auf GitHub ausgewertet, Strände
  über Overture, Klippen, Gegend- und Klassen-Rotation, Regel „9 von 10 Vergleichen“, Ausreißer-Preise, Datum
  auf Bali; Einzelheiten in der Übergabe oben.
