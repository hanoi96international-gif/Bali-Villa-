# Hinweise für Claude-Sessions

- Mit dem Nutzer wird **Deutsch** gesprochen. Code-Kommentare auf Englisch.
- Das Repo ist öffentlich: keine Schlüssel, keine persönlichen Daten. Der SerpApi-Schlüssel liegt nur im
  GitHub-Secret `SERPAPI_KEY` (Travelpayouts: `TRAVELPAYOUTS_TOKEN`); `serpapi.entschaerfen` entfernt sie aus
  allem, was gedruckt oder gespeichert wird.
- Das Konzept (Segmente, fairer Preis, Deal-Regeln, Zahlen, Fahrplan) steht im Claude-Dokument
  „Geschäftskonzept: Last-Minute-Unterkünfte auf Bali“ des Nutzers.
- **Vorgabe des Nutzers (20.12.2026), gilt für alles:** „Nix verbotenes / Und es muss alles kostenlos ohne andere
  Accounts gehen“. Erlaubt sind nur GitHub (Repo, Actions, Pages) und der vorhandene Gratiszugang bei SerpApi,
  dazu Quellen ohne Konto, deren Bedingungen das Abfragen nicht verbieten (Xotelo, OpenStreetMap/Overture, der
  Referenzkurs der EZB, Fotos mit freier Lizenz von Wikimedia Commons, auf der eigenen Seite gespeichert).
  Nicht vorschlagen: neue Konten (Cloudflare, Travelpayouts, Partnerprogramme, Apify u. a.), bezahlte Dienste,
  Auslesen fremder Seiten (Airbnb, Booking.com, Google), fremde Fotos ohne geklärte Rechte.

## Aufbau

- `fairstay/modell.py`: Segmente, Vergleichsgruppe, fairer Preis (Stufe 1), Preisbewertung, Schwellen.
- `fairstay/speicher.py`: SQLite mit Preisgeschichte (Tabellen `unterkunft`, `angebot`, `flug`).
  `fairstay/serpapi.py`: Sammler (Google Hotels über SerpApi). `fairstay/xotelo.py`: Sammler (Tripadvisors
  Preisvergleich über Xotelo, kostenlos) und Abgleich mit Google. `fairstay/strand.py`: Strände und Klippen
  (OpenStreetMap über Overture Maps, sonst Overpass). `fairstay/sterne.py`: Hotelklassen aus OpenStreetMap
  (Overpass, einmal im Monat, `daten/sterne.json`). `fairstay/sehenswert.py`: Sehenswertes aus
  OpenStreetMap (Overpass, einmal im Monat, `daten/sehenswert.json`, Format mit `VERSION`).
  `fairstay/gegenden.py`: alle 37 Gegenden (Name, Inselteil, Text, Mitte, Tripadvisor-Orte, Nachbarn, Radius;
  dazu `RATGEBER`: Interessen, beste Monate, Hinweise); modell, xotelo, serpapi und seite lesen nur von dort.
- `fairstay/fluege.py`: Bewertung von Flügen. `fairstay/flugdaten.py`: Sammler (Google Flights über SerpApi,
  Aviasales über Travelpayouts) und Plan der Flugsuchen (`planen`). `fairstay/kontingent.py`: SerpApi-Kontingent
  vor jedem Schritt mit Suchen lesen und bis zur Erneuerung verteilen. `fairstay/kurs.py`: Referenzkurs
  Euro–Rupiah der EZB (einmal am Tag, `daten/kurs.json`). `fairstay/bilder.py`: freie Fotos der Gegenden
  (Wikipedia-Hauptbild, Lizenz geprüft, einmal im Monat, `daten/bilder/` und `daten/bilder.json`).
- `fairstay/seite.py`: die Website (eine statische Seite, Daten als JSON, Text nur per textContent; „<“ im JSON
  als \u003c; für Pages mit `--getrennt` in `daten.json`, das Skript der Seite wartet als `<script id="app"
  type="text/plain">` auf die Daten). Vorlage `fairstay/seite.html`; `fairstay/bewertung.js` (modell.py in JS, für Live-Preise) und
  `fairstay/links.js` (Links mit Daten und Gästen) werden eingefügt und dürfen kein „</“ enthalten.
  `live/worker.js`: Live-Vermittler auf Cloudflare (Xotelo und Travelpayouts für den Browser).
  `fairstay/kuratiert.py` + `kuratiert.json`: Angaben von Hand. `fairstay/demo.py`: Beispieldaten.
- `.github/workflows/preise-sammeln.yml`: täglicher Lauf, Daten auf dem Branch `daten` (ein einzelner Commit, per
  force-push), danach Seite auf GitHub Pages. Modi: probe, klein, voll, pruefen, xotelo, fluege, seite (nur
  Seite, 0 Suchen; läuft auch bei jedem Push von Code, `live/` oder `kuratiert.json` auf den Standard-Branch).
  Zeitpläne: 22:23 UTC `klein`, 03:53/09:53/15:53 UTC `xotelo`, alle 30 Minuten (:07, :37) `frisch` (MODUS und
  `run-name` hängen an `github.event.schedule`; Job `vorab` hält `frisch` und die anderen auseinander).

## Übergabe (22.12.2026 abends, neunter Stand): hier anfangen

**Arbeitsliste:** `AUFGABEN.md` (vom Nutzer am 21.12. verlangt, der Reihe nach; 1–21 erledigt, 22 Englisch offen,
23 `/heatmap`, 24 Betrieb). Jeder Punkt: Tests, Prüfung in Chromium, Push auf den Arbeits- und den Standard-Branch
(veröffentlicht). Der Nutzer schrieb zuletzt „Du hast alle Freigaben die du brauchst“ (nicht mehr nachfragen); die
Vorgabe „kostenlos, ohne andere Konten, nichts Verbotenes“ gilt weiter.

**Wünsche des Nutzers am 22.12. und Stand:**
- „Ein Land eingeben … günstigste Flüge aus allen Städten“: erledigt (AUFGABEN 14a, `fluege.LAENDER`/`LAND`).
- „Preise auf die Minute genau“: Modus `frisch` alle 30 Minuten (AUFGABEN 21a; erster Lauf 51104370682: 90
  gefragt, 89 neu, 7 Minuten). Karten zeigen „gesehen vor n Min.“ (`seit()`, zählt weiter).
- „Zwischenschritt muss wegfallen … direkt alle Preise“ (Bildschirmfotos vom Handy, Flug-Reiter): erledigt
  (14b): Flugliste zuerst, Sortierung und Filter, Anbieter-Knöpfe ans Ende.
- „Alle Quellen parallel … nicht weiterleiten … allerbesten Preise“ und „wirklich alle Preise, Google Flights ist
  nicht immer am günstigsten“: Unterkünfte vergleichen schon alle Buchungsseiten von Xotelo (Agoda, Booking.com,
  Expedia, Trip.com …) und Google. Bei Flügen gibt es ohne Konto nur Google Flights (SerpApi). Eine zweite
  Flugquelle ginge nur mit dem kostenlosen Travelpayouts-Konto (Code fertig, Secret `TRAVELPAYOUTS_TOKEN`), Live-
  Preise für beliebige Daten nur mit einem Vermittler (Cloudflare-Konto, `live/worker.js`). Beides dem Nutzer als
  seine Entscheidung genannt. Gebucht wird immer beim Anbieter (sonst wäre die Seite ein Reisebüro).
- **Offen:** prüfen, ob die Zeitpläne `7,37 * * * *` wirklich starten (`gh api …/runs`, Name „Preise auffrischen“);
  am Handy die Flugliste ansehen lassen; dann AUFGABEN 22 (Englisch, Plan im Abschnitt dort) und 23, 24.

## Übergabe (20.12.2026 nachts, achter Stand)

**Letzte Nachricht des Nutzers:** „Nix verbotenes / Und es muss alles kostenlos ohne andere Accounts gehen“ (Antwort
auf die Frage nach bezahlten Airbnb-Daten über Apify: nein). Umgesetzt:
- Vorgabe oben unter „Hinweise“, in README („Datenquellen“) und `ZIEL.md`. Gestrichen: L1 (Cloudflare), A4
  (Travelpayouts), F28 (Partnerprogramme), Airbnb-Daten. Der Code dafür bleibt und tut ohne Secrets nichts.
- **Fremde Fotos aus** (`seite.FREMDE_FOTOS = False`, `katalog(..., fotos=...)`): der Katalog hat kein `bild`, die
  Seite zeigt nur gezeichnete Bilder, kein Foto-Hinweis, kein Schalter im Fuß; FAQ „Warum keine Fotos der
  Unterkünfte?“ (`#frage-fotos`). Die Adressen bleiben in der Datenbank.
- **Impressum und Datenschutz** (`dlg-recht`, `rechtZeigen`, Knöpfe im Fuß): Impressum aus der Repository-Variable
  `FAIRSTAY_IMPRESSUM` (eine Angabe je Zeile, höchstens 15 zu 200 Zeichen; `seite.bauen(impressum=...)`,
  `__main__`, Workflow-env); ohne Variable „Die Angaben zum Anbieter folgen“. Datenschutz beschreibt, was die Seite
  tut (GitHub Pages, `localStorage`, geteilte Pläne, Live und Fotos nur, wenn an). Die Angaben trägt nur der
  Nutzer ein; nie in den Code.
- FAQ zum Geld: „Nein. Alle Links sind normale Links ohne Provision …“.
- Geprüft: `python -m pytest -q tests` 72, 1 übersprungen; Seite in Chromium mit Beispiel-Impressum: kein `<img>`,
  Fenster öffnet und springt zu Datenschutz, keine JS-Fehler; 710 KB.
- **Offen, zuerst:** (1) Xotelo-Lauf 50671611131 auswerten (siehe siebter Stand). (2) B6, B7 (Sterne und Größe
  ohne neue Quellen: `kuratiert.json`, OpenStreetMap). (3) E24 Preis-Alarm als RSS auf Pages, E23 Englisch, C20
  im SerpApi-Budget. **[Nutzer]** F29 (`FAIRSTAY_IMPRESSUM` eintragen), E35 (am Handy antippen).

## Übergabe (20.12.2026 nachts, siebter Stand)

**Letzte Aufträge des Nutzers:** „Alles soweit sichern und alles was offen ist der Reihe nach arbeiten / … Die
Seite muss mehr können / Flüge finden bis zur Buchung / Die Unterkünfte sind bei weitem nicht vollständig / … den
Urlaub von a-z zu planen / … eigener Kalender mit hin und Rückflug wo wirklich die besten Flüge anzeigt werden /
Bitte analysiere was die Seite alles können muss und setze das der Reihe nach um“, dazwischen „Alle regionen in
Bali in den Filter aufnehmen / … Wirklich alle Regionen / Ubud?“ und „Was ist mit Airbnb? / Es muss wirklich
vollständig sein …“. „Sichern“ als Zustimmung genommen: der sechste Stand ist auf dem Standard-Branch und
veröffentlicht (Lauf `seite` 50667995294). Dieser Stand (Branch `claude/hopeful-gates-6w8ti8`, dann
Standard-Branch):
- **Analyse** in `ZIEL.md` (Weg des Gastes in acht Schritten, je Fähigkeit da/geplant/Nutzer).
- **Alle Regionen:** `fairstay/gegenden.py`, 37 Gegenden in 7 Inselteilen. Tripadvisor-Schlüssel per
  Diagnose-Läufen (50669801799, 50670159648; Workflow danach gelöscht). Befund: Listen sind verschachtelt
  (Denpasar ⊃ Sanur, Karangasem ⊃ Amed/Sidemen/Candidasa, Canggu ⊃ Pererenan, Ubud ⊃ Dörfer, Kediri ⊃
  Belalang/Kedungu, Mengwi ⊃ Munggu/Cemagi/Seseh), der `key` trägt den Ort der Liste, den eigenen Ort nur die URL
  (`Hotel_Review-g<ort>-d<nr>`); Tabanan g608496 ist leer, Bingin hat keinen Ort. Deshalb `xotelo.zuordnen` (jedes
  Hotel genau einmal, eigene Gegend sonst kleinste Liste), `speicher.ta_vereinen` (alte Doppelte mit anderem
  Ort zusammenführen), `xotelo.verteilen` (500 Preise je Lauf nach Größe, mindestens 5), ganze Listen einmal am
  Tag (`roh/<datum>/xotelo-liste-<gegend>.json`, `MAX_LISTE` 3000). Workflow: `FAIRSTAY_XOTELO_GEGENDEN` Standard
  `alle`, `FAIRSTAY_XOTELO_ANZAHL` 500, neu `FAIRSTAY_HOTEL_GEGENDEN` (Google-Sterne, 9 Gegenden reihum).
  Karte: `strand.KARTE` ganz Bali mit Nusa Penida; eine Küste mit altem `rahmen` gilt als alt (nächster Lauf holt
  sie über Overture neu). Seite: Gegenden nach Inselteilen (Knöpfe mit Anzahl, Kacheln, leere mit „folgen mit
  der nächsten Abfrage“), Auswahl mit `<optgroup>`, Katalog schlank (`seite._schlank`: leere Felder weg; Test mit
  5.674 Orten: 1,4 s am Handy mit CPU ×4, gzip 470 KB).
- **Airbnb:** weiterhin keine erlaubte Preisquelle. Neu: Kasten „Auch bei Airbnb suchen“ nach der 4. Karte
  (`links.airbnbSuche`: Gegend, Daten, Erwachsene/Kinder/Babys, ganze Unterkünfte, `min_bedrooms`, Pool
  `amenities[]=7`, `price_max`) und Filter Schlafzimmer (ab 2–5, Villen mit bekannter Größe). **Frage an den
  Nutzer offen:** bezahlte Airbnb-Daten über einen Scraper-Dienst (Apify u. a.), trotz Airbnbs Bedingungen?
- **Flüge:** Tabelle Hinflug × Rückflug (7 × 7, `flugMatrix`, `paarPreis`) und günstigste Termine
  (`flugTermine`); live über den Worker-Endpunkt `/matrix` (Travelpayouts week-matrix plus prices_for_dates).
- **Reiseplaner „Meine Reise“** (dritter Reiter, README „Website“): Herz auf Karten und Flugkarten, „Merken“ in
  Detailansicht und Flugtabelle; Zeitstrahl mit Flug, Fahrten (`fahrt`: Richtwerte aus `gegenden.mitte`, die jetzt
  als fünftes Feld in `D.gegenden` stehen; Nusa-Inseln über Sanur), Aufenthalten, Lücken (`lueckeSuchen`),
  Überschneidungen, Nyepi (`NYEPI`, 8.3.2027 „voraussichtlich“); Kosten, Reisezeit (`MONATE_BALI`), Checkliste
  (`CHECKLISTE`, nur amtliche Links, keine Beträge), Teilen (`#reise=` Base64, `reiseGueltig` prüft jedes Feld),
  `.ics`. Neue Links in `links.js`: `mapsRoute`, `mapsSuche`, `touren` (getestet). Dabei behoben: der
  Flugkalender ragte bei 320 px heraus (`.monate` mit `min(290px, 100%)`).
- Geprüft: `python -m pytest -q tests` 72, 1 übersprungen; `node --test live/worker.test.mjs` 7; Seite in
  Chromium (iPhone 13, 320/360/390/820/1366 px): keine JS-Fehler, nichts ragt heraus; Flugtabelle mit und ohne
  Live; Reiseplan mit Merken, Lücke suchen, Teilen in neuem Browser, kaputtem Link, `.ics`, Tagesbudget.
- **Offen, zuerst:** (1) Xotelo-Lauf mit allen Gegenden ansehen (Lauf 50671611131, gestartet 19:47 UTC; Laufzeit
  unter 120 min? Protokoll „n gelistet, m in der Gegend, k ab 4,0 gespeichert“, zusammengeführte Doppelte). Die
  Küste für ganz Bali ist schon neu (Lauf `seite` 50671563453: 20 Ringe, 2.459 Punkte). (2) B6: Sterne für Hotels
  der kleinen Gegenden. (3) Reiseplan am Handy prüfen lassen (E35). Dann L1, A4, E26, F29 (Nutzer).

## Übergabe (20.12.2026 nachts, sechster Stand)

**Letzter Auftrag des Nutzers:** „Weiter / Das Projekt muss endlich Form annehmen / So wie es jetzt ist kann man
das niemanden als Prototyp zeigen“. Umgesetzt auf dem Branch `claude/hopeful-gates-6w8ti8` (README „Website“):
- **Seite neu gestaltet** (`fairstay/seite.html` komplett neu, Daten und Logik wie im fünften Stand): Kopf mit
  Suchleiste, vier Zahlen, Fotohinweis, beste Preise zum Wischen, Gegenden als Kacheln, Raster aus Karten (Foto,
  Stufe, Note, Merkmale, ein Satz zum Preis, Skala, Gesamtpreis, ein Knopf), **Detailansicht** als Blatt
  (Barometer in HTML, alle Preise, Links, kleine Karte, Rechnung; Zurück schließt sie), **eigener Kalender**
  (`dlg-datum`, auch für Flüge mit Preisen je Tag), Fenster für Gäste, Reisende und **Filter** (`dlg-filter`),
  Karte mit Blasen je Gegend (`lagekarte`, Ansicht bleibt im Rahmen der Küste `D.rahmen`, Blasen weichen
  einander aus) und Preisschildern in einer Gegend, Flugkarten. Am Handy sind alle Fenster Blätter von unten.
- Hauptknopf (`hauptziel`): direkter Link nur, wenn er zum gezeigten Preis passt; sonst Google Hotels (Preise von
  Google) bzw. Tripadvisor (Preise von Xotelo, `info.q`), Booking.com nur ohne beides.
- **Fotos**: `Unterkunft.bild` (nur https auf `googleusercontent.com` oder `tripadvisor.com`, `modell.bild_link`),
  aus `images[].thumbnail` (Google) und `image` (Xotelo-Liste); `xotelo.einlesen` liest sie aus den Rohantworten
  nach (`python -m fairstay einlesen`; mit den Daten vom 20.12.: 493 von 495 Unterkünften mit Foto). Die Seite
  lädt Fotos **nur nach Zustimmung** (localStorage `fairstay-fotos`), ohne Referrer, sonst gezeichnete Bilder
  je Gegend. Rechtsfrage offen (E26).
- Behoben dabei: Kalendertage standen unter dem falschen Wochentag (Klasse `leer` doppelt belegt, jetzt `luecke`).
- Geprüft: `python -m pytest -q tests` 65, 1 übersprungen; Seite aus den Daten vom Branch `daten` (759 KB) in
  Chromium (iPhone 13, 360 px, 820 px, 1366 px): keine JS-Fehler, nichts ragt seitlich heraus; Abläufe mit
  Playwright (Fotos an, Detail, Zurück, Kalender, Gäste, Filter, Karte, Gegend, Vorschau, Flüge, Flugkalender,
  Reisende). Echte Fotos geprüft: die Cloud-Umgebung „Bali-Villa-“ (persönlich, für dieses Repo) erlaubt
  zusätzlich `lh3.googleusercontent.com` und `dynamic-media-cdn.tripadvisor.com`; am Rechner luden 34 von 35
  Fotos, die Umschreibung der Größen (`bildAdresse`) funktioniert.
- ~~Zustimmung, den Stand auf den Standard-Branch zu bringen~~ (erledigt, siebter Stand), dann L1, E35, E26, A2, F29.

## Übergabe (20.12.2026 nachts, fünfter Stand)

**Letzter Auftrag des Nutzers:** „Weiter / Das Design ist Schrott / Für Kunde total unübersichtlich / Preise
müssen immer aktuell gehalten werden die Preise können sich jederzeit ändern / Man kann keine Anzahl Personen
auswählen, keinen Zeitraum etc / Bei Flügen genau so“. Umgesetzt auf dem Branch `claude/epic-euler-4fzqkj`
(README „Website“ und „Live-Preise“):
- **Neue Seite** (`seite.html` komplett neu, `seite.py` liefert Rohdaten: `orte` = Katalog aller
  Tripadvisor-Unterkünfte plus Google-Unterkünfte mit Angebot, `angebote` = gespeicherte Angebote mit Bewertung,
  `modell` = Konstanten für `bewertung.js`). Suche mit Gegend, Anreise, Abreise, Gäste-Fenster (Erwachsene,
  Kinder mit Alter, Zimmer); Flugsuche mit Abflughafen, Daten, nur Hinflug, Reisende (Kinder, Babys), Klasse;
  Suche in der Adresse. Karten mit Gesamtpreis für Nächte und Zimmer, Barometer, Hauptknopf zum günstigsten
  Angebot (sonst Booking.com mit Daten, Gästen, Kinderalter, Zimmern), Filter, Karte, Preiskalender für Flüge.
- **Aktuelle Preise:** Xotelo jetzt viermal am Tag (Zeitpläne oben, 0 SerpApi-Suchen), die Seite nimmt je
  Unterkunft und Reise das neueste Angebot der letzten 26 Stunden (`__main__.FENSTER`, `neueste`), Anreise reihum
  nach 6-Stunden-Abschnitten ab 03 Uhr Bali-Zeit (`lauf_nummer`). **Live:** Xotelo sendet kein CORS (Diagnose-Lauf
  50644923800: kein `Access-Control-Allow-Origin`; `adults` ändert die Preise, Preis gilt pro Zimmer,
  `age_of_children` liefert leere Preise, `children` wird ignoriert, `/heatmap` geht). Deshalb `live/worker.js`
  (Endpunkte `/hotels`, `/fluege`, `/kalender`, `/`; nur Herkunft `ORIGINS`; 30 min Cache; Tests
  `node --test live/worker.test.mjs`). Der Workflow verteilt ihn mit `wrangler@4`, sobald die Secrets
  `CLOUDFLARE_API_TOKEN` und `CLOUDFLARE_ACCOUNT_ID` da sind (Adresse in `daten/live.txt`, neu nur bei Änderung),
  und gibt die Adresse als `FAIRSTAY_LIVE_URL` an „Seite bauen“. **Noch nie echt gelaufen** (keine Secrets).
  Die Seite fragt bis 160 Unterkünfte (Auswahl plus Vergleiche) in Paketen zu 20, Villen mit rooms=1, Hotels
  mit der gewählten Zimmerzahl, adults = alle Personen (Kinder als Erwachsene, weil Alter leere Preise gibt).
- Tests: `tests/test_seite.py` prüft `bewertung.js` gegen `modell.py` (Markt mit allen Stufen, gleiche Stufe,
  Preis, fairer Preis, Vergleiche), `links.js` gegen `seite.google_flights` (Byte für Byte) und die Linkformate,
  startet die Worker-Tests (braucht node, sonst übersprungen). `python -m pytest -q tests`: 64, 1 übersprungen.
- Geprüft mit echten Daten vom Branch `daten` in Chromium (iPhone 13 und 1280 px, auch Live-Modus mit
  nachgestelltem Vermittler und das Gäste-Fenster): keine JS-Fehler. Seite 631 KB.
- `.github/workflows/diagnose.yml` (nur für den CORS-Test) wieder gelöscht.
- **Offen, zuerst:** L1 (Cloudflare einrichten, Nutzer), E35 (am Handy prüfen, jetzt mit den neuen Links), dann A2
  und F29. Der Stand liegt nur auf `claude/epic-euler-4fzqkj`, bis der Nutzer zustimmt, ihn auf den
  Standard-Branch zu bringen (veröffentlicht die Seite).

## Übergabe (20.12.2026 spätabends, vierter Stand)

**Letzte Aufträge des Nutzers (dieser Stand):** „Airbnb muss auch mit in die Ressourcen“, „Alles muss maximal
kundenfreundlich sein und eine deutliche Verbesserung zu anderen Apps darstellen“, „Baue die Seite optimal auf,
damit Kunden sich auf der Plattform direkt wohlfühlen“, „Das bisherige Design gefällt mir gar nicht / Analysieren
und optimieren / Alles allgemein optimieren, damit wir uns abheben“. Umgesetzt (Commit `9f965e9`, README
„Website“ und „Airbnb“):
- Neue Seite (Vorlage `fairstay/seite.html`, `seite.SEITE` liest sie): Einstieg mit drei Versprechen und
  Lesehilfe, besten Preise zum Wischen, **Preis-Barometer** je Karte (Vergleiche als Striche, fairer Preis,
  dieser Preis), Ersparnis für den Aufenthalt, Gesamtpreis mit Steuern (`_gesamt_text`), ein Hauptknopf,
  übrige Preise eingeklappt, Filter Budget/Strand/eigener Pool, **Karte** (Küste aus Overture `kueste` in
  `straende.json`, `strand.KARTE`, `zuschneiden`, `vereinfachen`; am Rechner neben der Liste).
- Airbnb: keine erlaubte Preisquelle (keine API, AGB verbieten Auslesen, nicht bei Google Hotels); Link
  „Ähnliche Villen bei Airbnb“ je Villa (`seite.airbnb_vergleich`, im Browser nicht geöffnet: airbnb.de ist aus
  der Sandbox gesperrt). Bezahlte Scraper (Apify u. a.) nur auf ausdrückliche Entscheidung des Nutzers.
- Koordinaten mehr als 15 km von der Gegend werden verworfen (`modell.lage_plausibel`, `GEGEND_MITTE`).
- Danach (Fragen „Und dann?“, „Was muss ich bei Pages auswählen?“, „Alles sichern“) hat der Nutzer GitHub Pages
  eingeschaltet (Source „GitHub Actions“, sonst nichts auszuwählen, die Vorschläge wie Jekyll nicht nötig). Lauf
  `seite` von Hand (50642942408): die Seite ist seit 20.12.2026 15:20 UTC öffentlich unter
  https://hanoi96international-gif.github.io/Bali-Villa-/ (aus der Sandbox gesperrt; Stand über
  `gh api repos/…/deployments?environment=github-pages`, `environment_url`).
- Geprüft: Tests, Seite mit echten Daten in Chromium (iPhone 13 und 1280 px), keine JS-Fehler; der Lauf 50639910503
  hat die Strände mit Küste neu geholt (Overture 159 Strände, 166 Klippen; `kueste` 2 Ringe, 679 Punkte) und die
  Seite mit Karte gebaut. **Offen:** die Punkte unten, zuerst A2 (erster täglicher Lauf mit dem neuen Code),
  E35 (Nutzer am Handy) und F29 (Impressum und Datenschutz, jetzt dringender, weil die Seite öffentlich ist).
  Ein Push nur von `CLAUDE.md` startet keinen Lauf (Pfadfilter des Workflows).
- Vorher in dieser Session: B10 (Schnäppchen über 50 % mit 3 Seiten bestätigt → „gut“ mit Hinweis), F30
  (Schritt „Lauf prüfen“, `python -m fairstay lauf`), Zusammenführung mit der anderen Session.

## Übergabe (20.12.2026 spätabends, dritter Stand)

**Letzter Auftrag des Nutzers:** „Weiter“ (die Liste unten der Reihe nach), dann auf die Frage, ob dieser Branch
mit dem neuesten Stand der anderen Session zusammengeführt und auf den Standard-Branch gebracht werden soll:
**„Ja weiter“**. Davor: „Es muss für alles eine Lösung gefunden werden / Nicht anders zufrieden geben“.

**Zwei Sessions am 20.12.2026:** `session_01WHEW6R2…` (pushte direkt auf den Standard-Branch, zuletzt `67f7940`)
und `session_01JoK9c4…` (Branch `claude/cool-shannon-hxvpih`). Beide Stände sind zusammengeführt und liegen auf
dem Standard-Branch `claude/epic-knuth-66tt7j`; der tägliche Lauf (22:23 UTC, Modus `klein`) nutzt sie. Vor jedem
Push auf den Standard-Branch: `git fetch origin claude/epic-knuth-66tt7j` und
`git merge-base --is-ancestor origin/claude/epic-knuth-66tt7j HEAD`.

**Stand des Codes** (`python -m pytest -q tests`: 54, ohne `pyarrow` 53 und 1 übersprungen):
- Unterkünfte kostenlos über **Xotelo** (`fairstay/xotelo.py`, Tripadvisors Preisvergleich), Preise nur innerhalb
  derselben Quelle verglichen (`Angebot.quelle`: Tripadvisor meist ohne Steuern, die Karte nennt den Preis mit
  21 %), Abgleich mit Google über Name und Lage (`xotelo.abgleich`), eine Karte je Unterkunft
  (`doppelte_entfernen`). Hostels und Unterkünfte unter 4,0 von 5 (`xotelo.MIN_NOTE`) holt der Sammler nicht;
  „Guesthouse“, „Homestay“, „Bungalows“ im Namen machen eine Pension. Xotelo fragt je Lauf einen Anreisetag
  reihum (`--reihum`, Variable `FAIRSTAY_XOTELO_ANREISE`, Standard 1,3,7).
- Ohne Bewertung bleiben (`modell.ohne_vergleich`) Hotels ohne bekannte Sterne (auch aus Google) und
  Xotelo-Villen ohne Schlafzimmer im Namen. Noten zählen erst ab 10 Bewertungen (`modell._note`).
- **Sehr guter Preis** (und Top-Deal) muss zusätzlich günstiger sein als 9 von 10 Vergleichen nach den
  Korrekturen (`MAX_BILLIGER`, `FairerPreis.billiger`); liegt die günstigste Seite über 30 % unter der nächsten,
  zählt der nächste Preis (`Angebot.ausreisser`). Mit den echten Daten vom 20.12. 7 statt 22 sehr gute Preise.
- Google-Hotelsuche: täglich eine andere Sterneklasse (`serpapi.KLASSEN`), alle drei Tage eine andere Gegend
  (`serpapi.klassen_gegend`, Option `--hotel-gegenden`, im Workflow die Xotelo-Gegenden; Seminyak neu in
  `GEGENDEN`); die Villensuche bleibt in Canggu. Alle Tage (Anreise, Klasse, Gegend, Flugkalender) zählen nach
  dem Datum auf Bali (`bali_heute()`): der Lauf um 22:23 UTC ist dort schon der nächste Morgen.
- **Flüge** (`fairstay/fluege.py`, `fairstay/flugdaten.py`): Google-Flights-Preiskalender über SerpApi (2 Suchen am
  Tag, Flughäfen reihum, Reisen zu 14/21/14 Tagen reihum, `flugdaten.reiselaenge`) und Travelpayouts/Aviasales
  (Format ungeprüft, braucht `TRAVELPAYOUTS_TOKEN`). Links zu Google Flights baut `seite.google_flights` als
  Protobuf (`tfs`); ohne Datum Byte für Byte gleich der echten Adresse von SerpApi (Test), das Datum je Strecke
  als Feld 2 wie in der Bibliothek fast-flights (im Browser nicht geöffnet: google.com ist aus der Sandbox gesperrt).
- **Strand** (`fairstay/strand.py`): OpenStreetMap über **Overture Maps** (GeoParquet auf S3, gelesen mit
  HTTP-Ranges, nur Footer und Row-Groups um Bali: 108 MB in 55 s, 159 Strände, 165 Klippen; braucht `pyarrow`, der
  Workflow installiert es nur, wenn die Datei fällig ist: `straende --nur-pruefen`, Exit 3), sonst Overpass
  (Hauptserver, drei Spiegel, je POST und GET; vom Runner zweimal gescheitert, einmal um 14:02 erfolgreich), dann
  ohsome. Gehminuten = 2 + Luftlinie × 1,3 / 75 m je Minute (Umrisse auf 25 m verdichtet); geeicht an 7 Gehzeiten
  von Google in Canggu: im Mittel 2,1 Minuten daneben (× 2 ohne die 2 Minuten, wie es die andere Session gewählt
  hatte: 2,4; × 1,3 allein 3,6). Kreuzt die Luftlinie eine Klippe (`Klippen.kreuzt`), +5 min und „über Treppen“
  (22 Unterkünfte in Uluwatu). Eine Datei ohne Klippen (der Overpass-Abruf von 14:02 auf `daten`) gilt als alt:
  der nächste Lauf holt die Strände neu.
- Workflow: Pushes anderer Branches haben eine eigene Warteschlange (`concurrency.group`). GitHub hält je Gruppe
  nur **einen** wartenden Lauf: Läufe von Hand nacheinander starten.
- Der Lauf druckt Angebote je Quelle und die Gründe fehlender Bewertungen (`__main__.zaehlen`); ein Test spielt
  den ganzen Ablauf mit Fixtures durch (`test_ganzer_ablauf_mit_fixtures`).

**Echte Läufe am 20.12.2026 (alle „sammeln“ grün; „veroeffentlichen“ scheiterte mit 404, bis Pages um 15:19 UTC an war):**
- `fluege` (13:35 UTC): FRA–DPS 42 Preise (21.12.–31.1., 713–2.050 €, Weihnachten „teuer“, 5.1. für 728 € „gut“);
  MUC–DPS leer (`flights_results_state: Fully empty`). Beide Antworten gekürzt als Fixtures.
- `xotelo` (13:38–13:56, Code `27c087c`): Canggu 79, Seminyak 73, Uluwatu 59, Ubud 92 Preise, zusammen 303 in 17
  Minuten. Mit dem heutigen Code: 290 Xotelo-Angebote, davon 270 unbewertet (256 Hotelklasse unbekannt, 36 Villen
  ohne Größe); Google 134 Angebote, 6 sehr gute Preise. Xotelos `tax` war immer `null`. TA↔Google-Abgleich in
  Canggu: 21 Paare, alle richtig.
- Daten: 560 KB SQLite, 2,8 MB Rohantworten am Tag (14 Tage aufbewahrt, etwa 40 MB).
- Hilfen der Sessions lagen nur im Scratchpad (weg mit der Session).

## Offene Punkte und Verbesserungen (Stand 20.12.2026 spätabends)

Markierung: **[Nutzer]** kann nur der Nutzer, **[Session]** kann eine Session allein, **[Daten]** braucht erst
einige tägliche Läufe mit dem neuen Code. Nummern wie im ersten Stand; erledigte sind gestrichen.

### L. Live-Preise (neu, fünfter Stand)

L1.–L3. ~~Cloudflare-Vermittler einrichten und prüfen~~ (gestrichen am 20.12.2026: braucht ein Konto, siehe
    Vorgabe oben). `live/worker.js` bleibt im Code; ohne die Secrets überspringt der Workflow ihn.

### A. Inbetriebnahme

1. ~~Auf den Standard-Branch bringen~~ (erledigt, beide Sessions).
2. ~~Modus `xotelo` und `fluege` prüfen~~, ~~Strände über Overture im Lauf~~ (erledigt, siehe oben).
   **[Session]** Im ersten täglichen Lauf mit dem neuen Code (Modus `klein`, 20.12.2026 22:23 UTC) prüfen:
   Zusammenfassung „Lauf prüfen“ (F30), Gegend und Klasse der Hotelsuche, wie viele Xotelo-Hotels dadurch Sterne
   bekommen (Zählzeile), Laufzeit, ob die Seite veröffentlicht wurde. Bleibt MUC–DPS leer, München aus `ABFLUG`
   nehmen oder den Kalender mit `date_range_end` fragen.
3. ~~GitHub Pages einschalten~~ (erledigt vom Nutzer am 20.12.2026, Source „GitHub Actions“; erste
   Veröffentlichung 15:20 UTC, Lauf 50642942408). Die Seite: https://hanoi96international-gif.github.io/Bali-Villa-/
   (aus der Sandbox gesperrt; Stand über `gh api repos/…/deployments?environment=github-pages`).
4. ~~Travelpayouts~~ (gestrichen am 20.12.2026: braucht ein Konto). Die Fixture
   `tests/fixtures/aviasales-prices-for-dates.json` bleibt erfunden.
5. **[Session]** SerpApi-Budget: 8 Suchen am Tag sind 248 im Monat bei 250 gratis; jeder Lauf von Hand geht
   darüber (am 20.12. probe, klein, pruefen, fluege). Dann `FAIRSTAY_PRUEFEN` oder `FAIRSTAY_FLUG_SUCHEN` senken.

### B. Unterkünfte: Datenqualität

6. **[Daten]** Hotelsterne: nach 12 Tagen zählen, wie viele der etwa 260 Xotelo-Hotels eine Klasse haben. Falls
   zu langsam: `stars` aus OpenStreetMap (Overture-Places haben keine Sterne; Overpass ist unzuverlässig) oder
   `kuratiert.json` für die größten.
7. **[Session]** Villen ohne Größe (36 von 290): Googles Villen derselben Anlage taugen nicht (andere Einheit).
   Möglich: `kuratiert.json` (`schlafzimmer`) für häufige Anlagen, oder sie als Hotel führen, sobald Google ihre
   Sterne kennt (`xotelo.anreichern`, an echten Daten noch nicht gesehen).
8. ~~Abgleich prüfen~~ (Canggu: 21 Paare, alle richtig). Für die anderen Gegenden nach der Rotation wieder.
9. ~~Noten mit wenigen Bewertungen~~ (erledigt: `_note`).
10. ~~Schnäppchen über 50 % gegenprüfen~~ (gebaut: ab `BESTAETIGT` = 3 Seiten innerhalb 15 % und guter
    Bewertung „gut“ mit Hinweis; Google-Angebote dieser Art prüft `pruefen` nach den Deals, `_pruefen_rang`).
    **[Daten]** ansehen, was die Prüfung bei den vier Google-Hotels von 18–30 € zeigt (Rhythm & Rumble, The Lebak,
    Leafy Home, My Villa and Resort, alle laut Google 4 Sterne).
11. ~~Steuern~~ (Karte nennt den Preis mit 21 %; `tax` immer leer).
12. **[Session]** Xotelo-Karten ohne Buchungslinks je Plattform (nur Tripadvisor und Google-Suche).
13. **[Daten]** Xotelos `/heatmap` als Ersatz für die fehlende Preisgeschichte prüfen.
14. ~~Anreise reihum~~ (erledigt).
15. ~~Seminyak und Ubud ansehen~~ (73 bzw. 92 Preise; Ubud hat keinen Strand, richtig ohne Minuten).
34. **[Daten]** Nach ein paar Läufen den Anteil sehr guter Preise je Segment zählen (Ziel etwa 5 %), dann
    `MAX_BILLIGER` und die Schwellen nachstellen.

### C. Flüge

16. **[Daten]** Schwellen nachstellen, wenn Wochen an Preisen da sind (42 Preise FRA: 4 gut, 0 sehr gut).
17. ~~Reiselängen reihum~~ (erledigt: 14/21/14).
18. ~~Link zu Google Flights~~ (gebaut als Protobuf); **[Nutzer]** einmal am Handy öffnen: zeigt er die Reise mit
    den Daten?
19. **[Session]** Aviasales-Preise bis 48 h alt und ohne Verfügbarkeit; Gepäck und Umsteigezeiten fehlen.
20. **[Session]** Weitere Abflughäfen (Stuttgart, Köln, Amsterdam stehen in `fluege.FLUGHAEFEN`, nicht in
    `ABFLUG`) und Ziele nur mit Budget.

### D. Strand und Lage

21. ~~Strände im Lauf, Treppen an Klippen~~ (erledigt über Overture). Offen: echte Wege statt Luftlinie.
22. ~~Karte mit der Lage der Unterkünfte~~ (gebaut, eigene Küste statt Kacheln, keine fremden Anfragen).

### E. Website

23.–25. **[Session]** Englische Fassung, Preis-Alarm als RSS, Prüfung für Suchmaschinen (offen).
26. ~~Fotos~~: abgeschaltet (`seite.FREMDE_FOTOS = False`, achter Stand), weil die Rechte nicht geklärt sind.
    Erlaubt wären nur Bilder mit freier Lizenz und Namensnennung (etwa Wikimedia Commons je Gegend).
35. **[Nutzer]** Die neue Seite (fünfter Stand) am echten Handy ansehen: Suche mit Daten und Gästen, Flugsuche mit
    Reisenden und Klasse, und je einmal Booking.com, Airbnb, Google Flights, Skyscanner und Aviasales antippen:
    stehen dort die richtigen Daten und Personen? (Aus der Sandbox sind alle diese Seiten gesperrt.)

### F. Betrieb und Recht

27. **[Nutzer]** Xotelo fragen (vor einem kommerziellen Start). 28. ~~Partnerprogramme~~ (gestrichen: Konten).
29. Impressum und Datenschutz: auf der Seite (achter Stand). **[Nutzer]** trägt Name, Anschrift und Kontakt als
    Repository-Variable `FAIRSTAY_IMPRESSUM` ein; nie in den Code (öffentliches Repo).
30. ~~Zählzeile und Meldung bei gescheitertem Lauf~~ (`zaehlen`; Schritt „Lauf prüfen“ mit `python -m fairstay
    lauf`: fehlt Google Hotels oder Xotelo, wird der Lauf rot und GitHub mailt; Flüge nur Warnung). **[Session]**
    im nächsten täglichen Lauf ansehen, ob die Zusammenfassung stimmt.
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
  Bungalows); danach die Regeln aus dem Stand oben. Am Nachmittag (UTC) mit Zustimmung auf den
  Standard-Branch gebracht (`27c087c`) und die Läufe `fluege` und `xotelo` gestartet.
- 20.12.2026 spätabends (Branch `claude/cool-shannon-hxvpih`): erster Xotelo-Lauf auf GitHub ausgewertet, Strände
  über Overture, Klippen, Xotelo-Anreise reihum, Regel „9 von 10 Vergleichen“, Ausreißer-Preise, Datum
  auf Bali. Parallel (`session_01WHEW6R2…`, direkt auf dem Standard-Branch): Links zu Google Flights,
  Gegend der Hotelsuche alle 3 Tage, Overpass mit POST und GET. Abends beides zusammengeführt (Übergabe oben).
