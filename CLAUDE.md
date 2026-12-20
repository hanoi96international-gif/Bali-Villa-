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

## Stand (19.12.2026)

- Prototyp aus dem Repo „Test“ (Branch `claude/epic-knuth-66tt7j`) hierher umgezogen.
- Der Schlüssel über die Netzwerk-Secrets der Cloud-Umgebung geht nicht: SerpApi antwortete zweimal mit 401,
  vermutlich weil es den Schlüssel nur als Parameter `api_key` liest, die Umgebung ihn aber als Kopfzeile schickt.
  Deshalb laufen echte Abfragen nur in GitHub Actions.
- Läufe starten und prüfen geht über `gh api …/actions/workflows/<id>/dispatches` und `…/actions/runs` (in einer
  früheren Session war die Actions-API gesperrt). Ergebnisse liest man über `git fetch origin daten`
  (Rohantworten in `roh/<datum>/`).
  Probelauf am 19.12.2026 grün; die Antwort liegt gekürzt in `tests/fixtures/serpapi-villa-canggu.json`.
  Befunde stehen im Kopf von `fairstay/serpapi.py` (Einheit nach „ - “ im Namen, eine Preisquelle je
  Ferienvilla, Link nur zur selben Plattform, Googles Tracking-Parameter entfernt).
- Täglicher Lauf im Modus „klein“ seit 20.12.2026 (der erste kam um 01:12 UTC statt 22:23; GitHub verschiebt).
- 20.12.2026, Befund am ersten Lauf (vier Suchen mit Preisbändern, 132 Angebote):
  - Hotels haben in der Liste keine Preisquellen (`prices` leer), nur Googles günstigsten Preis („Google“).
  - Viele „sehr gute Preise“ waren falsch: Zimmer als ganze Villa gelistet (bis −84 %), 3-Sterne-Hotels
    gegen 4-Sterne verglichen, Luxus nach Preis (die Luxus-Suche filtert ab 250 €), und vor allem eine
    verzerrte Stichprobe (teure Villen aus der Luxus-Suche überrepräsentiert → fairer Preis zu hoch).
  - Geändert: zwei Suchen ohne Obergrenze (hotels; villen ab 50 €, ohne Untergrenze fast nur Zimmer: Probe
    mit 2 Seiten am 20.12., 6 Poolvillen unter 36) mit 2 Seiten (`next_page_token`, geprüft); Hotels bis
    3 Sterne → einfach (`Unterkunft.sterne`), Vergleiche nur bis 1 Stern Abstand; über 50 % unter dem
    fairen Preis → „keine“ mit Hinweis (`ZU_GUT`), außer geprüft; Luxus nur 5 Sterne oder `kuratiert.json`
    (Angaben von Hand, beim Bewerten angewendet, Speicher hält nichts mehr fest); `einlesen` liest die
    Rohantworten mit dem aktuellen Leser neu ein (läuft im Workflow nach jedem Sammeln).
- 20.12.2026: erster Lauf mit dem neuen Aufbau (von Hand, 08:29 UTC): 134 Angebote, faire Preise realistisch
  (2-SZ-Villa ≈ 93–121 €), aber noch 23 „sehr gute Preise“ (17 %, Ziel laut Konzept etwa 5 % Top-Deals:
  Schwellen nach einigen Wochen nachstellen). Website gebaut (Prototyp).
- GitHub Pages lässt sich über die API nicht einschalten (Proxy: 403); der Nutzer stellt Settings → Pages →
  Source auf „GitHub Actions“. Bis dahin scheitert der Job „veroeffentlichen“.
- Offen: Detail-Abfragen für den
  Plattformvergleich (Budget); eigene Affiliate-IDs in die Links; Strandentfernung aus OpenStreetMap;
  Luxusvillen in `kuratiert.json` (nur der Nutzer oder ein Scout); Preismodell Stufe 2 nach etwa 3 Monaten
  Daten; GitHub Pages für die Seite.
