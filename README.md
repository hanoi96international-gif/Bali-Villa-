# 🏝️ FairStay Bali

Bewertet Preise von Unterkünften auf Bali, von der einfachen Pension bis zur Luxusvilla:
**Ist der Preis gut?** Verglichen wird mit ähnlichen Unterkünften (gleiches Segment, gleiche Gegend,
ähnliche Größe, Pool, Strandnähe, Bewertung, Service) und mit dem üblichen Preis derselben Unterkunft.
Ein **Top-Deal** muss beides schaffen: deutlich unter dem fairen Preis und deutlich unter dem eigenen Normalpreis.

## Preisbewertung

| Stufe | Regel (Startwerte) |
|---|---|
| Top-Deal | unter dem fairen Preis um die Schwelle des Segments **und** mindestens 15 % unter dem eigenen üblichen Preis, gute Bewertung |
| Sehr guter Preis | unter dem fairen Preis um die Schwelle des Segments |
| Guter Preis | 5 % unter dem fairen Preis bis zur Schwelle |
| Fairer Preis | bis 5 % darunter oder darüber |
| Teuer | mehr als 5 % über dem fairen Preis |

| Segment | Was dazu gehört | Schwelle |
|---|---|---|
| Einfach | Homestay, Pension, Gästehaus | 25 %, mindestens 5 € pro Nacht |
| Komfort | Boutique-Hotel, Villa ohne eigenen Pool | 20 %, mindestens 10 € |
| Villa | ganze Villa mit eigenem Pool | 20 %, mindestens 20 € |
| Luxus | Design- oder Resort-Villa, 5-Sterne | 15 %, mindestens 60 € |

Der faire Preis ist der Median von 8 bis 20 ähnlichen Unterkünften für dieselben Nächte, korrigiert um
Unterschiede (Schlafzimmer, Strandnähe, Frühstück, Personal, Blick, Bewertung), siehe `fairstay/modell.py`.

## Preise sammeln mit GitHub Actions

Der Workflow **Preise sammeln** holt Preise aus Google Hotels über [SerpApi](https://serpapi.com)
und legt sie auf dem Branch `daten` ab: `fairstay.sqlite` (Preisgeschichte), `roh/` (Rohantworten der
letzten 14 Tage, ohne Schlüssel) und `seite/index.html` (die bewertete Seite).

1. Unter *Settings → Secrets and variables → Actions* das Secret `SERPAPI_KEY` anlegen.
2. *Actions → Preise sammeln → Run workflow* mit Modus **probe**: eine einzige Suche, um das Antwortformat zu prüfen.
3. Danach läuft er jeden Morgen (Bali-Zeit) im Modus **klein**: Canggu, Anreise heute und in 3 Tagen,
   4 Segmente = 8 Suchen am Tag, rund 250 im Monat. Das passt in das Gratis-Paket von SerpApi;
   jeder Lauf von Hand zählt mit.
4. Mit einem bezahlten Paket die Variable `FAIRSTAY_MODUS` auf `voll` setzen
   (3 Gegenden × 8 Anreisetage × 4 Segmente = 96 Suchen am Tag).

Scheitert das Speichern mit „Permission denied“: *Settings → Actions → General → Workflow permissions*
auf „Read and write permissions“ stellen.

## Lokal

```bash
python -m fairstay demo          # erfundene Beispieldaten, schreibt dist/fairstay/index.html
python -m pytest -q tests
SERPAPI_KEY=... python -m fairstay sammeln --probe --gegenden canggu
```

## Ehrlich

Das ist ein Prototyp. Das Antwortformat von SerpApi ist am ersten echten Lauf (19.12.2026) geprüft.
Was die echten Daten zeigen:

- Je Suche kommen 18 Unterkünfte (eine Seite). Bei Ferienvillen nennt Google nur **eine** Buchungsseite
  mit Preis; einen Vergleich mehrerer Plattformen gibt es erst mit einer Detail-Abfrage je Unterkunft
  (kostet je eine Suche).
- Googles Angaben sind oft falsch („Three-Bedroom Villa“ mit „1 bedroom“, ein Bungalow-Zimmer als „Entire
  villa“). Der Sammler glaubt deshalb zuerst dem Namen der gebuchten Einheit.
- Es fehlt die Entfernung zum Strand (kommt später aus OpenStreetMap), und das Kennzeichen „Luxus“ ist vorläufig. Die Bewertung wird erst nach einigen Wochen
gesammelter Preise gut, weil der eigene Normalpreis eine Preisgeschichte braucht.
