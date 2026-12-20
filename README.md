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
| Keine Bewertung | weniger als 8 Vergleiche, oder mehr als 50 % unter dem fairen Preis (in echten Daten war das fast immer ein Zimmer, das als ganze Villa gelistet war); nach einer Prüfung von Hand zählt der Preis |

| Segment | Was dazu gehört | Schwelle |
|---|---|---|
| Einfach | Homestay, Pension, Gästehaus, Hotel bis 3 Sterne | 25 %, mindestens 5 € pro Nacht |
| Komfort | Hotel ab 4 Sterne oder ohne Angabe, Villa ohne eigenen Pool | 20 %, mindestens 10 € |
| Villa | ganze Villa mit eigenem Pool | 20 %, mindestens 20 € |
| Luxus | 5-Sterne-Hotel, Villen nach Prüfung (`kuratiert.json`) | 15 %, mindestens 60 € |

Der faire Preis ist der Median von 8 bis 20 ähnlichen Unterkünften für dieselben Nächte, korrigiert um
Unterschiede (Schlafzimmer, Strandnähe, Frühstück, Personal, Blick, Bewertung), siehe `fairstay/modell.py`.
Hotels werden nur mit Hotels verglichen, die höchstens einen Stern auseinanderliegen.

### Angaben von Hand

Ob eine Villa Luxus ist, wie weit der Strand ist oder ob jemand sie besucht hat, steht in keiner
Datenquelle verlässlich. Das kommt in `kuratiert.json`, mit dem Namen genau wie bei Google Hotels:

```json
{"unterkuenfte": {"Villa Beispiel Canggu": {"luxus": true, "strand_minuten": 6, "geprueft": true}}}
```

Erlaubt sind `luxus`, `geprueft`, `strand_minuten`, `blick`, `personal`, `fruehstueck`, `pool`,
`schlafzimmer`, `art` und `sterne`. Die Angaben gelten beim nächsten Bauen der Seite, auch für ältere Preise.

## Website

`python -m fairstay seite` baut eine einzelne statische Seite (`index.html`, Daten als JSON darin): Einstieg mit
den Zahlen des Tages, „Die besten Preise gerade“, alle Angebote mit Filtern (Klasse, Gegend, Anreise,
Sortierung), auf jeder Karte die Rechnung des fairen Preises mit den Vergleichsunterkünften, dazu „So bewerten
wir“ und Fragen. Sie ist vorerst mit `noindex` vor Suchmaschinen verborgen.

Veröffentlicht wird sie mit **GitHub Pages**: einmal unter *Settings → Pages → Build and deployment → Source*
„GitHub Actions“ wählen. Danach stellt jeder Lauf von „Preise sammeln“ die Seite neu online, ebenso jede
Änderung am Code oder an `kuratiert.json` (Modus **seite**, kostet keine Suche). Adresse:
https://hanoi96international-gif.github.io/Bali-Villa-/

Verfügbarkeit und Links: Die Liste von Google sagt nicht, ob eine Unterkunft noch frei ist, und ihre Links
sind oft nur Suchseiten. Deshalb prüft jeder Lauf die besten Angebote einzeln (`python -m fairstay pruefen`,
eine Detail-Abfrage je Angebot): Ausgebuchte verschwinden von der Seite, freie bekommen „Noch frei, geprüft
…“ und die Preise jeder Plattform mit Googles Link zur Unterkunft. Jede Karte hat außerdem „Bei Google Hotels
ansehen“, die Seite der Unterkunft bei Google Hotels (die Reisedaten wählt man dort). Angebote mit Anreise in
der Vergangenheit blendet die Seite aus. Mit einer Partner-ID von Booking.com als Repository-Variable
`FAIRSTAY_BOOKING_AID` (*Settings → Secrets and variables → Actions → Variables*) kommen Partnerlinks zu
Booking.com dazu, und die Seite kennzeichnet sie. Vor einem echten Start fehlen noch ein Impressum und eine
Datenschutzerklärung.

## Preise sammeln mit GitHub Actions

Der Workflow **Preise sammeln** holt Preise aus Google Hotels über [SerpApi](https://serpapi.com)
und legt sie auf dem Branch `daten` ab: `fairstay.sqlite` (Preisgeschichte), `roh/` (Rohantworten der
letzten 14 Tage, ohne Schlüssel) und `seite/index.html` (die bewertete Seite).

1. Unter *Settings → Secrets and variables → Actions* das Secret `SERPAPI_KEY` anlegen.
2. *Actions → Preise sammeln → Run workflow* mit Modus **probe**: zwei Suchen, um Antwortformat und Seitenwechsel zu prüfen.
3. Danach läuft er jeden Morgen (Bali-Zeit) im Modus **klein**: Canggu, Anreise in 3 Tagen, je eine Suche
   nach Hotels und nach Villen mit 2 Seiten (4 Suchen), dann die 4 besten Angebote einzeln prüfen
   (4 Suchen) = 8 Suchen am Tag, rund 250 im Monat. Das passt in das Gratis-Paket von SerpApi; jeder Lauf
   von Hand zählt mit. Ändern lässt sich das mit den Variablen `FAIRSTAY_ANREISETAGE` (z. B. `1,3`, jeder Tag
   kostet 4 Suchen) und `FAIRSTAY_PRUEFEN` (Anzahl der Prüfungen).
4. Mit einem bezahlten Paket die Variable `FAIRSTAY_MODUS` auf `voll` setzen
   (3 Gegenden × 8 Anreisetage × 2 Suchen × 2 Seiten = 96 Suchen am Tag, dazu die Prüfungen).
5. Von Hand: Modus **pruefen** prüft nur die besten Angebote des letzten Laufs, Modus **seite** baut nur die
   Seite neu (keine Suche).

Die Suchen haben bewusst **keine Obergrenze beim Preis**. Im ersten Lauf gab es vier Suchen mit sich
überlappenden Preisbändern; die Luxus-Suche ab 250 € brachte 18 von 60 teuren Villen, die Villen-Suche 18 von
259. Teure Villen waren unter den Vergleichen dadurch viel zu häufig, und jede normale Villa sah wie ein
Schnäppchen aus. Die Villen-Suche beginnt bei 50 €: ohne Untergrenze kamen fast nur Zimmer und Gästehäuser
(6 Poolvillen unter 36 Treffern). Nach jedem Lauf
liest `python -m fairstay einlesen` die Rohantworten der letzten 14 Tage mit dem aktuellen Leser neu ein
(kostet keine Suche), damit Verbesserungen am Leser auch für die schon gespeicherten Unterkünfte gelten.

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
