# Hinweise für Claude-Sessions

- Mit dem Nutzer wird **Deutsch** gesprochen. Code-Kommentare auf Englisch.
- Das Repo ist öffentlich: keine Schlüssel, keine persönlichen Daten. Der SerpApi-Schlüssel liegt nur im
  GitHub-Secret `SERPAPI_KEY`; `serpapi.entschaerfen` entfernt ihn aus allem, was gedruckt oder gespeichert wird.
- Das Konzept (Segmente, fairer Preis, Deal-Regeln, Zahlen, Fahrplan) steht im Claude-Dokument
  „Geschäftskonzept: Last-Minute-Unterkünfte auf Bali“ des Nutzers.

## Aufbau

- `fairstay/modell.py`: Segmente, Vergleichsgruppe, fairer Preis (Stufe 1), Preisbewertung, Schwellen.
- `fairstay/speicher.py`: SQLite mit Preisgeschichte. `fairstay/serpapi.py`: Sammler (Google Hotels über SerpApi).
- `fairstay/seite.py`: statische Seite. `fairstay/demo.py`: erfundene Beispieldaten.
- `.github/workflows/preise-sammeln.yml`: täglicher Lauf, Daten auf dem Branch `daten` (ein einzelner Commit, per force-push).

## Stand (19.12.2026)

- Prototyp aus dem Repo „Test“ (Branch `claude/epic-knuth-66tt7j`) hierher umgezogen; 11 Tests grün.
- Der Schlüssel über die Netzwerk-Secrets der Cloud-Umgebung geht nicht: SerpApi antwortete zweimal mit 401,
  vermutlich weil es den Schlüssel nur als Parameter `api_key` liest, die Umgebung ihn aber als Kopfzeile schickt.
  Deshalb laufen echte Abfragen nur in GitHub Actions.
- Die Actions-API ist für Claude-Sessions gesperrt: Läufe startet und sieht nur der Nutzer. Ergebnisse liest man
  über `git fetch origin daten` (Rohantworten in `roh/<datum>/`).
- Die Actions-API ging am Abend doch (`gh api …/actions/workflows/<id>/dispatches`, `…/actions/runs`).
  Probelauf am 19.12.2026 grün; die Antwort liegt gekürzt in `tests/fixtures/serpapi-villa-canggu.json`.
  Befunde stehen im Kopf von `fairstay/serpapi.py` (Einheit nach „ - “ im Namen, eine Preisquelle je
  Ferienvilla, Link nur zur selben Plattform, Googles Tracking-Parameter entfernt).
- Täglicher Lauf im Modus „klein“ ab 19.12.2026 22:23 UTC (8 Suchen am Tag).
- Offen: Antworten der Segmente einfach, komfort und luxus am ersten Lauf „klein“ prüfen; mehr als eine
  Seite je Suche bzw. Detail-Abfragen für den Plattformvergleich (Budget von SerpApi); eigene Affiliate-IDs
  in die Links; Strandentfernung aus OpenStreetMap; Luxus-Kennzeichen von Hand; Preismodell Stufe 2 nach
  etwa 3 Monaten Daten; GitHub Pages für die Seite.
