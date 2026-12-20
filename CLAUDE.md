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
  Preisvergleich über Xotelo, kostenlos) und Abgleich mit Google. `fairstay/strand.py`: Strände (OpenStreetMap).
- `fairstay/fluege.py`: Bewertung von Flügen. `fairstay/flugdaten.py`: Sammler (Google Flights über SerpApi,
  Aviasales über Travelpayouts).
- `fairstay/seite.py`: die Website (eine statische Seite, Daten als JSON, Text nur per textContent; „<“ im JSON
  als \u003c). `fairstay/kuratiert.py` + `kuratiert.json`: Angaben von Hand. `fairstay/demo.py`: Beispieldaten.
- `.github/workflows/preise-sammeln.yml`: täglicher Lauf, Daten auf dem Branch `daten` (ein einzelner Commit, per
  force-push), danach Seite auf GitHub Pages. Modi: probe, klein, voll, pruefen, xotelo, fluege, seite (nur
  Seite, 0 Suchen; läuft auch bei jedem Push von Code oder `kuratiert.json` auf den Standard-Branch).

## Übergabe (20.12.2026 nachts): hier anfangen

**Letzte Aufträge des Nutzers:** „Der Anfang war ganz okay aber das muss weiter durchgearbeitet werden“, dann
„Das selbe für Flüge“, „Finde eine kostenlose Lösung für die Daten Recherche“, **„Es muss für alles eine Lösung
gefunden werden / Nicht anders zufrieden geben“**, zuletzt „Übergabe anlegen und eine Liste mit allen offenen
Punkten und Verbesserungen“ (dieser Stand). Die Frage, ob der Branch auf den Standard-Branch darf, ist noch
**unbeantwortet**: ohne Zustimmung nichts auf `claude/epic-knuth-66tt7j` pushen und keinen Lauf starten.

**Stand (Branch `claude/awesome-feynman-ns267v`, Commits `6f13af6` und `2e7d330`, nicht auf dem Standard-Branch
`claude/epic-knuth-66tt7j`; der tägliche Lauf und die Daten auf `daten` laufen noch mit dem alten Code):**
- Unterkünfte kostenlos über **Xotelo** (`fairstay/xotelo.py`, Tripadvisors Preisvergleich, live geprüft),
  Preise nur innerhalb derselben Quelle verglichen (`Angebot.quelle`: Tripadvisor oft ohne Steuern), Abgleich mit
  Google über Name und Lage (`xotelo.abgleich`), eine Karte je Unterkunft (`doppelte_entfernen`). Ohne Bewertung
  und ohne Vergleich bleiben (`modell.ohne_vergleich`) Hotels ohne bekannte Sterne und Villen ohne Schlafzimmer im
  Namen (`Unterkunft.groesse_unbekannt`: Tripadvisors „Villa“ ist oft eine Anlage, Preis der günstigsten
  Einheit). Hostels und Unterkünfte unter 4,0 von 5 (`xotelo.MIN_NOTE`) holt der Sammler gar nicht; Namen wie
  „Guesthouse“, „Homestay“, „Bungalows“ machen eine Pension, auch wenn Tripadvisor „Villa“ sagt. Die
  Google-Hotelsuche fragt täglich eine andere Sterneklasse (`serpapi.KLASSEN`, `hotel_class` an der Doku geprüft).
  Probe 20.12.2026 (200 Unterkünfte Canggu/Uluwatu, nachgespielt): 125 Karten, 87 ohne Sterne, 15 Villen ohne
  Größe, 1 „sehr guter Preis“ (vorher 9, meist falsch).
- **Flüge** (`fairstay/fluege.py` Bewertung, `fairstay/flugdaten.py` Sammler, Abschnitt „Flüge nach Bali“ der
  Seite): Google-Flights-Preiskalender über SerpApi (Format an der Doku geprüft, 2 Suchen am Tag, Flughäfen
  reihum, Reisen zu 14 Tagen) und Travelpayouts/Aviasales (kostenlos; **Format ungeprüft**, braucht
  `TRAVELPAYOUTS_TOKEN` vom Nutzer). Ab FRA, MUC, BER, DUS, HAM, VIE, ZRH nach DPS, hin und zurück, 1 Person.
- **Strand**: Gehminuten aus Googles `nearby_places` (nur 4 von 109 Unterkünften) und aus OpenStreetMap
  (`fairstay/strand.py`, Overpass mit Ausweich-Servern, im GitHub-Lauf einmal im Monat; aus der Cloud-Sandbox
  brach die Verbindung ab, ungeprüft). Geschätzte Minuten zeigt die Seite mit „ca.“.
- Workflow: Schritte für Strände, Xotelo, Prüfung, Flüge; Modi `xotelo` und `fluege`; SerpApi-Budget 8 am Tag
  (4 Hotelsuche, 2 Prüfung, 2 Flüge).
- Tests: `python -m pytest -q tests` (43). Quellen, Grenzen und Verworfenes stehen in der README.
- Hilfen dieser Session lagen nur im Scratchpad (weg mit der Session): Abzug von `daten`, Probe-Datenbanken der
  Xotelo-Läufe mit Rohantworten, Playwright-Skripte für Screenshots der Seite.

## Offene Punkte und Verbesserungen (Stand 20.12.2026 nachts)

Markierung: **[Nutzer]** kann nur der Nutzer, **[Session]** kann eine Session allein, **[Daten]** braucht erst
einige tägliche Läufe mit dem neuen Code.

### A. Inbetriebnahme (blockiert alles Weitere)

1. **[Nutzer]** Zustimmung, `claude/awesome-feynman-ns267v` auf `claude/epic-knuth-66tt7j` zu bringen (vorher
   `git fetch` und prüfen, ob der Standard-Branch weitergelaufen ist). Erst danach landen Xotelo-Daten auf
   `daten`: Der alte Code würde sie mit Googles Preisen mischen.
2. **[Session]** Danach Modus `xotelo` und `fluege` von Hand starten (`gh api …/workflows/460708835/dispatches`)
   und die Rohantworten auf `daten` prüfen: Strände aus Overpass (Zahl der Punkte, Stichprobe der Minuten),
   Google-Flights-Kalender (Feldnamen `prices`, `outbound_date`, `return_date`, `price`), Laufzeit von Xotelo
   (4 Gegenden × 100 Unterkünfte, etwa 30 min; Grenze des Jobs 120 min).
3. **[Nutzer]** GitHub Pages einschalten (Settings → Pages → Source „GitHub Actions“); bis dahin scheitert der Job
   „veroeffentlichen“ mit 404.
4. **[Nutzer]** Travelpayouts-Konto, Secret `TRAVELPAYOUTS_TOKEN`, Variable `FAIRSTAY_TP_MARKER` (Schritte in der
   README). **[Session]** danach die erste echte Antwort von `aviasales/v3/prices_for_dates` gegen den Leser
   (`flugdaten.aviasales_aus`) prüfen und die erfundene Fixture `tests/fixtures/aviasales-prices-for-dates.json`
   durch eine echte (gekürzte) ersetzen.
5. **[Session]** SerpApi-Budget im Blick: 8 Suchen am Tag sind 248 im Monat bei 250 gratis. Jeder Lauf von Hand
   (Modus `probe`, `klein`, `pruefen`, `fluege`) geht darüber; dann `FAIRSTAY_PRUEFEN` oder
   `FAIRSTAY_FLUG_SUCHEN` für einige Tage senken. Verbrauch: serpapi.com → Account (nur der Nutzer).

### B. Unterkünfte: Datenqualität

6. **[Daten]** Hotelsterne: In der Probe hatten 87 von 125 Xotelo-Karten keine Klasse und blieben unbewertet.
   Zählen, wie schnell die tägliche Klassen-Suche (`serpapi.KLASSEN`) sie füllt. Falls zu langsam: Sterne aus
   OpenStreetMap (Tag `stars` an `tourism=hotel`, in denselben Overpass-Abruf wie die Strände; Abdeckung auf Bali
   ungeprüft) oder von Hand in `kuratiert.json` für die größten Hotels.
7. **[Session]** Villen ohne Größe (15 von 125): Schlafzimmer aus Googles Ferienvillen derselben Anlage übernehmen
   geht nicht (Google zeigt eine bestimmte Villa, Tripadvisor die günstigste Einheit). Möglich: `kuratiert.json`
   (`schlafzimmer`) für häufige Anlagen, oder solche Anlagen als Hotel führen, sobald Google ihre Sterne kennt
   (eingebaut in `xotelo.anreichern`, an echten Daten noch nicht gesehen).
8. **[Daten]** Abgleich Tripadvisor ↔ Google (`xotelo.gleich`: ≤ 250 m und gleiche Namenswörter) an echten Paaren
   stichprobenartig prüfen; falsche Paare würden Sterne falsch übertragen.
9. **[Session]** Pensionen sind sehr gemischt (Uluwatu 16–175 € je Nacht, Note 8–10): Der faire Preis korrigiert
   die Note nur um ±6 %. Verbesserung: Note und Zahl der Bewertungen stärker in die Vergleichsgruppe
   (`modell._distanz`), Vergleiche mit sehr wenigen Bewertungen (z. B. 1) nicht als Vergleich nehmen (Ausreißer
   wie 268 € mit einer Bewertung).
10. **[Session]** Echte Schnäppchen gehen in „keine“ unter (mehr als 50 % unter dem fairen Preis, `ZU_GUT`), z. B.
    ein Gästehaus für 8 € mit Note 8,4. Die Prüfung (`pruefen`) gilt nur für Google-Angebote. Verbesserung: solche
    Xotelo-Angebote über das passende Google-Angebot (Abgleich) oder ein zweites Xotelo-Angebot gegenprüfen und
    dann freigeben.
11. **[Session]** Steuern: Xotelo-Preise meist ohne die 21 % (die Antwort hat ein Feld `tax`, in der Probe immer
    leer). Prüfen, ob es bei manchen Plattformen gefüllt ist; sonst auf der Karte zusätzlich „ca. … € mit Steuern“
    zeigen, damit Besucher nicht an der Kasse überrascht werden.
12. **[Session]** Xotelo-Karten haben keine Buchungslinks je Plattform (nur Tripadvisor und Google-Suche).
    Verbesserung: Suche bei Booking.com mit Partner-ID (`booking_aid`, sobald es eine gibt), Agoda-Suche nach Namen.
13. **[Daten]** Eigene Preisgeschichte fehlt anfangs (Stufe „top“ braucht 5 Beobachtungen). Xotelos
    `/heatmap` (günstige und teure Tage je Unterkunft) als Ersatz prüfen.
14. **[Session]** Xotelo fragt nur eine Anreise (in 3 Tagen). Weitere Tage verdoppeln die Laufzeit; besser
    reihum je Tag eine andere Anreise (wie die Klassen bei Google), damit Last-Minute und „in einer Woche“ beide
    vorkommen.
15. **[Session]** Seminyak und Ubud sind im Code, aber nur Canggu und Uluwatu an echten Xotelo-Daten angesehen.

### C. Flüge

16. **[Daten]** Erste echte Antworten prüfen (Punkt 2 und 4), dann die Schwellen nachstellen (Anteil sehr guter
    Preise ≈ 5 %); die Preisgeschichte je Reise wächst erst über Wochen.
17. **[Session]** Der Kalender fragt nur Reisen zu 14 Tagen (`flugdaten.REISETAGE`). Reihum 10, 14 und 21 Tage
    fragen, damit die Vergleiche nicht nur eine Reiselänge kennen.
18. **[Session]** Link „Bei Google Flights suchen“ (`seite.google_flights`, Format `?q=Flights to DPS from …`)
    ist nicht geprüft; einmal im Browser öffnen.
19. **[Session]** Aviasales-Preise sind bis 48 h alt (Cache) und ohne Verfügbarkeit; auf der Karte deutlicher
    sagen. Gepäck und Umsteigezeiten fehlen in der Bewertung.
20. **[Session]** Weitere Abflughäfen (z. B. Stuttgart, Köln, Amsterdam stehen schon in `fluege.FLUGHAEFEN`, aber
    nicht in `ABFLUG`) und Ziele (Lombok, Jakarta) nur, wenn das Budget reicht.

### D. Strand und Lage

21. **[Daten]** Overpass im GitHub-Lauf bestätigen (Punkt 2). Die Minuten sind Luftlinie × 1,3 bei 75 m je Minute;
    an den Klippen von Uluwatu führen oft nur Treppen hinunter: dort Minuten als „bis zur Treppe“ kennzeichnen
    oder mit echten Wegen (OSM `highway=footway/steps`) rechnen.
22. **[Session]** Karte bzw. Lage der Unterkünfte auf der Seite (aus dem ersten Entwurf offen; Koordinaten sind da,
    Kartenkacheln von OpenStreetMap mit Namensnennung).

### E. Website

23. **[Session]** Englische Fassung (aus dem ersten Entwurf offen).
24. **[Session]** Preis-Alarm (aus dem ersten Entwurf offen): ohne Server z. B. als RSS/Atom-Feed der neuen
    sehr guten Preise, den GitHub Pages mit ausliefert.
25. **[Session]** Seite am Handy prüfen (bisher nur Chromium mit Screenshots), Ladezeit mit allen Karten,
    Barrierefreiheit (Kontraste, Tastatur), Suchmaschinen (Titel, Beschreibung, Sitemap).
26. **[Nutzer]** Fotos der Unterkünfte nur mit geklärten Rechten (Google und Tripadvisor erlauben das Übernehmen
    nicht).

### F. Betrieb und Recht (vor einem echten Start)

27. **[Nutzer]** Xotelo um Erlaubnis fragen oder dessen bezahlten Zugang nutzen; Xotelo ist kein offizieller
    Dienst von Tripadvisor.
28. **[Nutzer]** Partnerprogramme: Agoda (Lite API mit Echtzeitpreisen, nach Aufnahme mit fertiger Website),
    Booking.com (Partner-ID für Links), Travelpayouts-Marker für Flüge.
29. **[Nutzer]** Impressum und Datenschutzerklärung (Deutschland: Pflicht für eine geschäftliche Seite).
30. **[Session]** Benachrichtigung, wenn der tägliche Lauf scheitert (heute nur in GitHub sichtbar), und eine
    Zeile im Lauf, die zählt: Angebote je Quelle, Karten ohne Bewertung je Grund, SerpApi-Suchen.
31. **[Session]** Der Branch `daten` hält einen einzigen Commit mit der wachsenden SQLite-Datei; Größe
    beobachten, alte Rohantworten werden nach 14 Tagen gelöscht (`serpapi.ROH_TAGE`).

### G. Code und Tests

32. **[Session]** Die Fixture für den Google-Flights-Kalender folgt der Doku (Werte geändert), die für Aviasales
    ist erfunden: beide nach dem ersten echten Lauf durch echte, gekürzte Antworten ersetzen.
33. **[Session]** Ein Test, der den ganzen Ablauf mit Fixtures durchspielt (sammeln → bewerten → Seite bauen),
    statt nur der einzelnen Teile.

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
  Bungalows); danach die Regeln aus dem Stand oben. Nichts davon ist auf dem Standard-Branch oder gelaufen.
