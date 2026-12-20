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

## Übergabe (20.12.2026 abends): hier anfangen

**Letzte Aufträge des Nutzers:** „Der Anfang war ganz okay aber das muss weiter durchgearbeitet werden“, dann
„Das selbe für Flüge“, „Finde eine kostenlose Lösung für die Daten Recherche“ und **„Es muss für alles eine Lösung
gefunden werden / Nicht anders zufrieden geben“**.

**Stand (Branch `claude/awesome-feynman-ns267v`, noch nicht auf dem Standard-Branch `claude/epic-knuth-66tt7j`):**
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
  reihum) und Travelpayouts/Aviasales (kostenlos; **Format ungeprüft**, braucht `TRAVELPAYOUTS_TOKEN` vom Nutzer).
- **Strand**: Gehminuten aus Googles `nearby_places` (selten) und aus OpenStreetMap (`fairstay/strand.py`,
  Overpass im GitHub-Lauf; aus der Cloud-Sandbox brach die Verbindung zu overpass-api.de ab, ungeprüft).
- Workflow: Schritte für Strände, Xotelo, Prüfung, Flüge; Modi `xotelo` und `fluege`; SerpApi-Budget 8 am Tag.
- Tests: `python -m pytest -q tests` (43). Quellen, Grenzen und Verworfenes stehen in der README.

**Offen, der Reihe nach:**
1. Auf den Standard-Branch bringen (Nutzer fragen), dann Modus `xotelo` und `fluege` von Hand starten und die
   Rohantworten prüfen (Strände, Google-Flights-Kalender; Aviasales erst mit Token).
2. Nur der Nutzer: Travelpayouts-Konto, Secret `TRAVELPAYOUTS_TOKEN`, Variable `FAIRSTAY_TP_MARKER`; GitHub
   Pages einschalten (Settings → Pages → Source „GitHub Actions“, bis dahin scheitert „veroeffentlichen“ mit 404).
3. Nach einigen Läufen: Schwellen für Unterkünfte und Flüge nachstellen (Anteil sehr guter Preise ≈ 5 %),
   Xotelo-Hotels ohne Sterne zählen (wie schnell füllt die Klassen-Suche sie? Probe: 87 von 125 ohne; falls zu
   langsam: Sterne aus OpenStreetMap, Tag `stars` an `tourism=hotel`, Abdeckung auf Bali ungeprüft), Xotelos Heatmap
   (`/heatmap`: günstige und teure Tage je Unterkunft) als Ersatz für fehlende Preisgeschichte prüfen.
4. Vor einem echten Start: Xotelo um Erlaubnis fragen oder dessen bezahlten Zugang nutzen; Partnerprogramme
   (Agoda Lite API mit Echtzeitpreisen, Booking.com), Impressum, Datenschutz; Fotos (Rechte klären).
5. Weiter offen aus dem ersten Entwurf: Karte bzw. Lage, englische Fassung, Preis-Alarm.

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
