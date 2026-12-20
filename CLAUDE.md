# Hinweise für Claude-Sessions

- Mit dem Nutzer wird **Deutsch** gesprochen. Code-Kommentare auf Englisch.
- Das Repo ist öffentlich: keine Schlüssel, keine persönlichen Daten. Der SerpApi-Schlüssel liegt nur im
  GitHub-Secret `SERPAPI_KEY`; `serpapi.entschaerfen` entfernt ihn aus allem, was gedruckt oder gespeichert wird.
- Das Konzept (Segmente, fairer Preis, Deal-Regeln, Zahlen, Fahrplan) steht im Claude-Dokument
  „Geschäftskonzept: Last-Minute-Unterkünfte auf Bali“ des Nutzers.

## Aufbau

- `fairstay/modell.py`: Segmente, Vergleichsgruppe, fairer Preis (Stufe 1), Preisbewertung, Schwellen.
- `fairstay/speicher.py`: SQLite mit Preisgeschichte. `fairstay/serpapi.py`: Sammler (Google Hotels über SerpApi).
- `fairstay/seite.py`: die Website (eine statische Seite, Daten als JSON, Text nur per textContent; „<“ im JSON
  als \u003c). `fairstay/kuratiert.py` + `kuratiert.json`: Angaben von Hand. `fairstay/demo.py`: Beispieldaten.
- `.github/workflows/preise-sammeln.yml`: täglicher Lauf, Daten auf dem Branch `daten` (ein einzelner Commit, per
  force-push), danach Seite auf GitHub Pages. Modi: probe, klein, voll, seite (nur Seite, 0 Suchen; läuft auch
  bei jedem Push von Code oder `kuratiert.json` auf den Standard-Branch).

## Übergabe (20.12.2026): hier anfangen

**Letzter Auftrag des Nutzers:** „Erster Entwurf ist okay aber noch deutlich verbesserungsfähig / Manche Unterkünfte
sind bereits ausgebucht manche links führen nicht zur Unterkunft / Die Idee passt aber da fehlt noch viel / Alles
sichern und Übergabe mit offenen Punkten und dann weiter“.

**Stand:** Sammler, Bewertung und Website laufen (Prototyp). Täglicher Lauf im Modus „klein“ (8 Suchen), Daten auf
dem Branch `daten`, Website wird nach jedem Lauf gebaut. GitHub Pages ist noch **nicht eingeschaltet** (nur der
Nutzer: Settings → Pages → Source „GitHub Actions“); bis dahin scheitert der Job „veroeffentlichen“ (404). Danach
Modus `seite` starten (0 Suchen). Verbraucht bis 20.12.2026: 21 von 250 Gratis-Suchen des Monats.

**Offen, der Reihe nach:**
1. ~~Ausgebuchte Angebote~~ und ~~Links, die nicht zur Unterkunft führen~~ (Rückmeldung des Nutzers, 20.12.2026):
   umgesetzt, siehe Verlauf. Am nächsten täglichen Lauf prüfen, ob die 4 Prüfungen sinnvoll gewählt werden und
   wie viele ausgebucht sind. Offen bleibt: Google Hotels hat in der Liste oft nur Metasuchen (Bluepillow,
   freecancellations) als Preisquelle, auch in der Detail-Abfrage; deren Seiten leiten erst weiter.
2. Budget: 250 Suchen im Monat = 1 Anreisetag (4 Suchen) + 4 Prüfungen. Mit einem bezahlten Paket von SerpApi
   `FAIRSTAY_MODUS=voll`, mehr Anreisetage, mehr Prüfungen.
3. Anteil „sehr guter Preise“ zu hoch (17 % statt etwa 5 %): Schwellen nach einigen Wochen Daten nachstellen.
4. Was noch fehlt (Rückmeldung „da fehlt noch viel“): Fotos (rechtlich klären: Bilder gehören Gastgebern und
   Plattformen; die Antworten enthalten `images`), Karte bzw. Lage, weitere Gegenden (Uluwatu, Ubud, Seminyak;
   Budget), Strandentfernung aus OpenStreetMap, Luxusvillen in `kuratiert.json` (Nutzer oder Scout), englische
   Fassung (Frage im Konzept-Dokument offen), Preis-Alarm/Newsletter, Preismodell Stufe 2 nach etwa 3 Monaten.
5. Vor einem echten Start (nur der Nutzer): GitHub Pages einschalten (Settings → Pages → Source „GitHub
   Actions“, bis dahin scheitert der Job „veroeffentlichen“ mit 404), Impressum und Datenschutzerklärung,
   Partnerkonto bei Booking.com (ID als Variable `FAIRSTAY_BOOKING_AID`), ggf. weitere Partnerprogramme; Repo
   privat oder öffentlich (Pages für private Repos nur mit bezahltem GitHub-Konto).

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
