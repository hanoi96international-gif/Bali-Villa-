# 🏝️ FairStay Bali

Bewertet Preise von Unterkünften auf Bali, von der einfachen Pension bis zur Luxusvilla:
**Ist der Preis gut?** Verglichen wird mit ähnlichen Unterkünften (gleiches Segment, gleiche Gegend,
ähnliche Größe, Pool, Strandnähe, Bewertung, Service) und mit dem üblichen Preis derselben Unterkunft.
Ein **Top-Deal** muss beides schaffen: deutlich unter dem fairen Preis und deutlich unter dem eigenen Normalpreis.
Seit 20.12.2026 genauso für **Flüge nach Bali** (Abflug in Deutschland, Wien, Zürich).

## Datenquellen: alle kostenlos

| Quelle | Wofür | Kosten, Grenzen | Was es braucht |
|---|---|---|---|
| [Xotelo](https://xotelo.com) | Unterkünfte: Liste je Gegend aus Tripadvisor, Echtzeitpreise aller Buchungsseiten (Agoda, Booking.com, Expedia, Trip.com …) | kostenlos, ohne Schlüssel und Suchlimit; etwa 4 s je Unterkunft, der Lauf fragt langsam | nichts |
| SerpApi (Google Hotels) | Ferienvillen (bei Tripadvisor selten), Hotelsterne, Prüfung der besten Angebote | 250 Suchen im Monat gratis | Secret `SERPAPI_KEY` (da) |
| SerpApi (Google Flights) | Preiskalender: 1 Suche = Preis für jeden Abflugtag bis Ende nächsten Monats | aus denselben 250 Suchen, 2 am Tag | Secret `SERPAPI_KEY` (da) |
| Travelpayouts (Aviasales) | Flüge: günstigste Preise der letzten 48 Stunden, mit Airline, Umstiegen, Reisezeit | kostenlos für Partner, ohne Suchlimit; Partnerlinks bringen Provision | Anmeldung (siehe unten) |
| OpenStreetMap (über [Overture Maps](https://overturemaps.org), sonst Overpass oder ohsome) | Gehminuten zum Strand für jede Unterkunft | kostenlos, einmal im Monat, © OpenStreetMap-Mitwirkende (ODbL) | nichts (im Lauf wird dafür `pyarrow` installiert) |

**Geprüft am 20.12.2026:** Xotelo live (Canggu: 1.237 Unterkünfte, Preise für 38 von 40 gefragten;
Uluwatu, Seminyak, Ubud über ihre Tripadvisor-Orte), das Format des Google-Flights-Kalenders an der Doku von
SerpApi, eine echte Antwort des Kalenders (FRA, 42 Abflugtage; MUC am selben Tag leer, „Fully empty“), die
Strände über Overture Maps (159 Strände, 108 MB in 55 s). **Noch nicht geprüft:** eine echte Antwort von
Travelpayouts (braucht einen Token; der Leser folgt den öffentlichen Client-Bibliotheken und nimmt nur, was da
ist). Overpass war vom GitHub-Runner aus zweimal nicht erreichbar (overpass-api.de ohne Netz oder 502, die
Spiegel mit HTML statt JSON) und antwortete einmal (14:02 UTC); es ist deshalb nur der Ausweg, mit allen Servern
je per POST und GET, danach ohsome (Uni Heidelberg, nur Strände).

**Steuern:** Tripadvisor zeigt Preise oft ohne Steuern und Service (auf Bali 21 %), Google Hotels mit. Beispiel
23.12.2026: ZIN Canggu 72 € bei Agoda über Xotelo, 89 € bei Google. Deshalb vergleicht die Bewertung einen
Preis nur mit Preisen derselben Quelle, und die Karten sagen es dazu, mit dem Preis samt 21 %. Xotelos Feld
`tax` war im ersten Lauf (303 Preise) immer leer.

**Einzelne Billigpreise:** Liegt die günstigste Buchungsseite mehr als 30 % unter der nächsten (13 von 298
Xotelo-Angeboten, z. B. Vio.com 8 €, Trip.com 15 €, Agoda 21 €), ist das oft ein Tarif für Mitglieder, ein
anderes Zimmer oder schon vergeben. Bewertet wird dann der nächste Preis; die Karte nennt den billigen.

**Hotelsterne:** Tripadvisors Liste nennt keine Sterne (Xotelo auch nicht). Ein Hotel wird deshalb erst bewertet,
wenn Google (dieselbe Unterkunft, erkannt an Name und Lage) oder `kuratiert.json` seine Klasse kennt; vorher
zeigt die Seite nur seine Preise je Buchungsseite. Das gilt seit 20.12.2026 auch für Hotels aus Google ohne
Klasse: Unter 23 „sehr guten Preisen“ waren drei solche gegen 4-Sterne-Hotels („Canggu Beach Inn - Loft“ für
28 €). Die Google-Hotelsuche fragt jeden Tag eine andere Klasse ab (2–3, 4, 5 Sterne) und alle drei Tage eine
andere Gegend (Canggu, Seminyak, Uluwatu, Ubud); so kommen täglich rund 20 bis 40 Hotels mit Sternen dazu, und
nach 12 Tagen war jede Gegend mit jeder Klasse dran. Einmal bekannte Sterne bleiben gespeichert. Im ersten
Xotelo-Lauf (20.12.2026) kannte Google in Canggu 21 von 63 Hotels aus Tripadvisors Liste (alle 21 Paare
richtig), in den anderen Gegenden noch keins; 225 bis 256 von 290 Angeboten (je nach Regel) warteten auf eine
Klasse.

**Noten** zählen erst ab 10 Bewertungen, für die Vergleichsgruppe wie für die Korrektur des fairen Preises: Eine
10 von drei Gästen hob sonst den fairen Preis so wie eine 10 von dreihundert.

**Was aus Tripadvisors Liste nicht bewertet wird** (gefunden an einem Lauf mit 200 Unterkünften in Canggu und
Uluwatu, 20.12.2026; vorher waren 9 von 162 Karten „sehr gute Preise“, die meisten davon falsch):
- **Villen ohne Größe:** Tripadvisors „Villa“ ist oft eine Villen-Anlage, der Preis gilt für die günstigste
  Einheit. „Kubudiuma Villas“ für 22 € ist ein Zimmer, „Villa Teresa“ für 863 € ein ganzes Haus. Eine Villa wird
  nur bewertet, wenn der Name die Schlafzimmer nennt („3BR“); kennt Google sie als Hotel mit Sternen, zählt sie
  als Hotel.
- **Der Name gilt vor der Art:** „Serenity Eco Guesthouse“, „Oasis Bungalows“ oder „The Pande Hill Homestay“
  stehen bei Tripadvisor als Villa, die Seite führt sie als Pension.
- **Hostels** fehlen ganz: Ihr Preis gilt oft für ein Bett im Schlafsaal.
- **Schwach bewertete Unterkünfte** (unter 4,0 von 5) fehlen wie bei der Google-Suche. Ein Bungalow mit 2,8 von 5
  lag sonst 43 % unter den Pensionen ringsum und sah wie ein Schnäppchen aus.

**Airbnb (Stand 20.12.2026):** Airbnb hat keine offene Schnittstelle für Preise (das Partnerprogramm endete
2021), listet nicht bei Google Hotels (keiner der 1.430 Preise vom 20.12.2026 kam von Airbnb, auch Tripadvisors
Preisvergleich führt Airbnb nicht) und verbietet in seinen Nutzungsbedingungen das automatische Auslesen seiner
Seiten. Dienste, die Airbnb trotzdem auslesen (etwa Scraper bei Apify), kosten Geld und verlagern nur das Problem;
für eine öffentliche Seite wäre das ein rechtliches Risiko. Deshalb hat jede Villenkarte den Link „Ähnliche
Villen bei Airbnb“: Airbnbs eigene Suche um die Villa herum (etwa 1,3 km), für dieselben Nächte, ganze
Unterkünfte mit mindestens so vielen Schlafzimmern (`seite.airbnb_vergleich`). So vergleicht man in einem
Fingertipp, ohne dass FairStay Airbnbs Preise speichert. Bluepillow, eine Metasuche, die auch Airbnb-Inserate
führt, kommt über Google Hotels schon vor (101 Preise am 20.12.2026); ob ein Bluepillow-Preis ein Airbnb-Inserat
ist, verrät die Antwort nicht (die erkennbaren waren Booking.com).

**Verworfen, mit Grund (Stand 20.12.2026):** Amadeus Self-Service (am 17.7.2026 eingestellt), Hotellook von
Travelpayouts (20.10.2025 eingestellt), Kiwi.com Tequila (seit 2024 nur auf Einladung), liteAPI/Nuitée (Suchen nur
gratis, solange auch gebucht wird), Booking.com Demand API (nur für Managed Affiliate Partner mit Vertrag), Agoda
Lite API (nach Aufnahme ins Partnerprogramm, mit fertiger Website möglich: der nächste Schritt für den Start),
Google oder Booking.com selbst auslesen (verstößt gegen deren Bedingungen). Xotelo ist kein offizieller Dienst
von Tripadvisor: Vor einem kommerziellen Start den Betreiber fragen oder dessen bezahlten Zugang nutzen.

### Flüge kostenlos über Travelpayouts (einmalig, nur du)

1. Auf travelpayouts.com ein Partnerkonto anlegen und das Programm **Aviasales** verbinden.
2. Im Profil unter „API token“ den Token kopieren und im Repository unter *Settings → Secrets and variables →
   Actions → Secrets* als `TRAVELPAYOUTS_TOKEN` speichern.
3. Optional die Partner-ID („marker“) als Variable `FAIRSTAY_TP_MARKER` speichern: Dann sind die Links zu
   Aviasales Partnerlinks und die Seite kennzeichnet sie.
4. *Actions → Preise sammeln → Run workflow* mit Modus **fluege**: holt nur Flüge (Travelpayouts kostenlos, dazu
   2 Kalender-Suchen bei SerpApi).

## Flugpreise bewerten

Ein Flug (Hin und zurück, Preis pro Person) wird mit ähnlichen Flügen verglichen: gleicher Abflughafen, Abflug
höchstens 10 Tage früher oder später, ähnlich lange Reise, höchstens ein Umstieg Unterschied, gesehen in den
letzten 7 Tagen. Der Median ihrer Preise, korrigiert um die Reisezeit (oder die Umstiege), ist der faire Preis.
**Sehr guter Preis:** mindestens 20 % und 80 € darunter. **Top-Deal:** dazu mindestens 15 % unter dem üblichen
Preis derselben Reise (Abflug ±3 Tage, gleiche Umstiege) aus den letzten 8 Wochen. Mehr als 45 % unter ähnlichen
Flügen: keine Bewertung (meist ein veralteter Preis aus dem Speicher von Aviasales). Die Karte zeigt, wann der
Preis gesehen wurde, und verlinkt Google Flights mit denselben Daten zum Vergleich. Siehe `fairstay/fluege.py`.

## Preisbewertung

| Stufe | Regel (Startwerte) |
|---|---|
| Top-Deal | wie „Sehr guter Preis“ **und** mindestens 15 % unter dem eigenen üblichen Preis, gute Bewertung |
| Sehr guter Preis | unter dem fairen Preis um die Schwelle des Segments **und** günstiger als 9 von 10 Vergleichen (nach den Korrekturen; seit 20.12.2026, vorher hatten 15 von 22 „sehr guten Preisen“ ein Fünftel bis zwei Fünftel ihrer Vergleiche noch unter sich) |
| Guter Preis | 5 % unter dem fairen Preis bis zur Schwelle |
| Fairer Preis | bis 5 % darunter oder darüber |
| Teuer | mehr als 5 % über dem fairen Preis |
| Keine Bewertung | weniger als 8 Vergleiche, oder mehr als 50 % unter dem fairen Preis (in echten Daten war das fast immer ein Zimmer, das als ganze Villa gelistet war, ein Schlafsaal oder ein alter Preis); nach einer Prüfung von Hand zählt der Preis. Nennen mindestens 3 Buchungsseiten den Preis (bis 15 % auseinander) und ist die Unterkunft gut bewertet, gilt er als „Guter Preis“ mit Hinweis, nie als Deal. Solche Google-Angebote prüft der Lauf nach den Deals einzeln, die Prüfung nennt die Preise aller Seiten. Am 20.12.2026 erfüllte keins der zehn die Regel (sieben nur von einer Seite, drei mit 1–2 Bewertungen oder einem einzelnen Billigpreis) |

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
Bei Unterkünften aus Tripadvisor steht der Name wie dort (zum Beispiel „Aston Canggu Beach Resort“).

Die Gehminuten zum Strand kommen, wenn nicht von Hand angegeben, aus Googles Antwort (Gehzeit zu einem Strand in
der Nähe, gibt es selten) oder werden aus OpenStreetMap geschätzt: Luftlinie zum nächsten Strand × 1,3 bei
75 m pro Minute plus 2 Minuten vom Zimmer auf den Sand, auf der Seite mit „ca.“. Geeicht an den 7 Unterkünften in
Canggu, für die Google eine Gehzeit nennt: Die Luftlinie × 1,3 allein lag im Mittel 3,6 Minuten daneben (fast immer
zu kurz), × 2 ohne Zugang 2,4 Minuten, × 1,3 mit den 2 Minuten 2,1 Minuten.

## Website

`python -m fairstay seite` baut eine einzelne statische Seite (`index.html`; Vorlage mit CSS und Skript in
`fairstay/seite.html`, dazu `fairstay/bewertung.js` und `fairstay/links.js`). Sie ist vorerst mit `noindex` vor
Suchmaschinen verborgen.

Aufbau seit dem dritten Umbau am 20.12.2026 (Rückmeldung: „So wie es jetzt ist kann man das niemanden als
Prototyp zeigen“): eine App-artige Seite, die sich wie ein Buchungsportal bedient, mit Fotos, Detailansicht,
eigenem Kalender und Karte.
- **Einstieg**: Kopf mit Sonnenuntergang, Suchleiste (am Rechner eine Zeile, am Handy eine Karte), darunter vier
  Zahlen (Unterkünfte, verglichene Buchungsseiten, Stand, geprüfte Schnäppchen). Beim Scrollen bleibt oben eine
  schmale Leiste mit der Suche.
- **Suche**, zwei Reiter:
  - *Unterkünfte*: Gegend, Reisedaten (eigener Kalender mit Anreise und Abreise in einem Fenster, 12 Monate),
    Gäste und Zimmer (Erwachsene, Kinder mit Alter, Zimmer, mit Plus und Minus).
  - *Flüge*: Hin und zurück oder nur Hinflug, Abflughafen, Flugdaten (derselbe Kalender, mit dem günstigsten
    gesehenen Preis je Tag), Reisende (Erwachsene, Kinder 2–11 mit Alter, Babys) und Klasse.

  Die Suche steht in der Adresse (`?gegend=canggu&an=…&ab=…&erw=2&kinder=7,12&zimmer=1`), man kann sie also
  teilen und mit Zurück wiederholen; Zurück schließt auch die Detailansicht.
- **Die besten Preise** zum Wischen (deutlich unter dem fairen Preis), dann die **Gegenden** als Kacheln.
- **Ergebnisse** als Raster aus Karten: Foto, Stufe, Art, Note, Name, bis zu drei Merkmale (eigener Pool,
  Strand, Frühstück), ein Satz zum Preis („49 % günstiger als ähnliche Villen“), eine schmale Skala, der
  Gesamtpreis (Preis pro Nacht × Nächte), wo er gesehen wurde, und **ein** Knopf. Der Knopf führt immer zu einer
  Seite, die diesen Preis zeigt: zum günstigsten Angebot selbst, wenn dessen Link zu den Nächten passt, sonst zu
  Google Hotels (Preise von Google) oder Tripadvisor (Preise von Xotelo), nur ohne beides zu Booking.com mit
  Daten und Gästen.
- **Detailansicht** (Tippen auf den Namen; am Handy ein Blatt von unten): großes Foto, Fakten, Urteil mit dem
  Preis-Barometer (jede vergleichbare Unterkunft als Strich, fairer Preis als Linie), Ersparnis für den
  Aufenthalt, alle Preise der Buchungsseiten, weitere Links (Tripadvisor, Google Hotels, Booking.com, Website,
  ähnliche Villen bei Airbnb), Lage auf einer kleinen Karte, aufklappbar die Rechnung; unten fest der
  Gesamtpreis und der Knopf.
- **Filter** in einem Fenster (Budget pro Nacht, Weg zum Strand, nur gute Preise, Bewertung ab 4,5, Frühstück,
  eigener Pool; der Knopf zeigt die Zahl der Treffer), Art als Reiter mit Anzahl, Sortierung.
- **Karte** (am Rechner neben der Liste, am Handy statt der Liste): für ganz Bali eine Blase je Gegend mit dem
  günstigsten Preis (antippen wählt die Gegend), in einer Gegend Preisschilder für die besten Angebote und
  Punkte für die übrigen; antippen zeigt eine Vorschau. Küste aus `straende.json`, keine fremden Kacheln.
- **Fotos** nur nach Zustimmung (Hinweis über den Ergebnissen, später im Fuß abschaltbar; gespeichert im
  Browser): Die Seite speichert nur die Adresse des Fotos bei Google (`lh3.googleusercontent.com`) oder
  Tripadvisor (`dynamic-media-cdn.tripadvisor.com`, nur diese beiden, `modell.bild_link`), der Browser des
  Besuchers lädt es dort, ohne Referrer. Ohne Zustimmung, oder wenn ein Foto nicht lädt, zeigt die Karte ein
  gezeichnetes Bild der Gegend (Strand, Klippe, Reisfelder). Ob das Einbinden fremder Fotos so erlaubt ist,
  entscheidet der Betreiber (siehe „Ehrlich“); ohne Zustimmung lädt die Seite nichts von fremden Servern.
- **Villen** erscheinen nur, wenn genug Schlafzimmer da sind (höchstens 2 Personen je Schlafzimmer; Babys
  zählen nicht); Hotels werden mit der gewählten Zahl Zimmer gerechnet.
- **Preise**: Mit dem Live-Vermittler (unten) fragt die Seite die Buchungsseiten in diesem Moment nach den
  Daten und Gästen des Besuchers und bewertet die Antworten im Browser mit demselben Modell (`bewertung.js`, ein
  Test prüft es gegen `modell.py`). Ohne Vermittler zeigt sie die gespeicherten Preise (Xotelo viermal am Tag)
  und sagt, wie alt sie sind; für andere Daten steht „ca.“ und „Richtwert“ da. Tripadvisor-Preise werden überall
  mit 21 % Steuern gerechnet.
- **Flüge**: Knöpfe zu Google Flights, Skyscanner und Aviasales mit Strecke, Daten, Reisenden und Klasse (die
  Preise dort sind live; Aviasales übernimmt die Klasse nicht aus der Adresse), ein **Preiskalender** (günstig,
  mittel, teuer; Tippen setzt den Hinflug) und bewertete Reisen aus der Preisgeschichte (Abflug ±3 Tage,
  ähnlich lang; nur Economy) als Karten mit Strecke, Stufe, Skala und Preis für alle Reisenden. Mit Vermittler
  und Travelpayouts-Token auch Tarife für genau die gewählten Tage.

Die Fotos kommen aus den Antworten, die ohnehin gespeichert werden (`images[].thumbnail` bei Google,
`image` in Xotelos Liste); `python -m fairstay einlesen` liest sie für schon bekannte Unterkünfte nach.

Die Formate der Links stehen in `fairstay/links.js`; Google Flights ist Byte für Byte wie `seite.google_flights`
(Test), die Reisenden als wiederholtes Feld 8 (1 Erwachsener, 2 Kind, 4 Baby auf dem Schoß), die Klasse als
Feld 9. Aus der Sandbox ließ sich keiner der Anbieter öffnen: einmal am Handy antippen.

### Live-Preise (einmalig, nur du)

Der Browser kann Xotelo nicht direkt fragen (Xotelo sendet keinen CORS-Kopf, geprüft am 20.12.2026), und der
Travelpayouts-Token darf nicht in die Seite. Dafür gibt es einen kleinen Vermittler, `live/worker.js`, der
kostenlos bei Cloudflare läuft (Gratis-Tarif: 100.000 Aufrufe am Tag). Er beantwortet nur Anfragen der eigenen
Seite, prüft jede Eingabe, fragt höchstens 20 Unterkünfte je Aufruf und merkt sich Antworten 30 Minuten.

1. Kostenloses Konto bei [Cloudflare](https://dash.cloudflare.com/sign-up) anlegen.
2. Im Dashboard *Workers & Pages* öffnen und eine **workers.dev-Subdomain** wählen (fragt Cloudflare beim ersten
   Mal; beliebiger Name).
3. *My Profile → API Tokens → Create Token* → Vorlage **„Edit Cloudflare Workers“** → Konto auswählen → Token
   kopieren.
4. Die **Account ID** steht im Dashboard rechts unter *Workers & Pages* (oder in der Adresse nach
   `dash.cloudflare.com/`).
5. Im Repo unter *Settings → Secrets and variables → Actions → New repository secret* anlegen:
   `CLOUDFLARE_API_TOKEN` (der Token) und `CLOUDFLARE_ACCOUNT_ID`.
6. *Actions → Preise sammeln → Run workflow* mit Modus **seite**. Der Schritt „Live-Vermittler verteilen“ lädt
   den Vermittler hoch, merkt sich seine Adresse (`live.txt` auf `daten`) und baut die Seite mit Live-Preisen.
   Danach verteilt jeder Lauf ihn nur neu, wenn sich `live/` oder der Travelpayouts-Token geändert hat.

Ist `TRAVELPAYOUTS_TOKEN` gesetzt, bekommt der Vermittler ihn als eigenes Secret und liefert auch Flugtarife.
Eine andere Adresse (eigener Vermittler) geht über die Repository-Variable `FAIRSTAY_LIVE_URL`. Lokal testen:
`node --test live/worker.test.mjs`.

Veröffentlicht wird sie mit **GitHub Pages**: einmal unter *Settings → Pages → Build and deployment → Source*
„GitHub Actions“ wählen. Danach stellt jeder Lauf von „Preise sammeln“ die Seite neu online, ebenso jede
Änderung am Code oder an `kuratiert.json` (Modus **seite**, kostet keine Suche). Adresse:
https://hanoi96international-gif.github.io/Bali-Villa-/

Verfügbarkeit und Links: Die Liste von Google sagt nicht, ob eine Unterkunft noch frei ist, und ihre Links
sind oft nur Suchseiten. Deshalb prüft jeder Lauf die besten Angebote einzeln (`python -m fairstay pruefen`,
eine Detail-Abfrage je Angebot): Ausgebuchte verschwinden von der Seite, freie bekommen „Noch frei, geprüft
…“ und die Preise jeder Plattform mit Googles Link zur Unterkunft. Karten von Google-Unterkünften verlinken
außerdem ihre Seite bei Google Hotels (die Reisedaten wählt man dort). Angebote mit Anreise in der Vergangenheit
blendet die Seite aus. Mit einer Partner-ID von Booking.com als Repository-Variable
`FAIRSTAY_BOOKING_AID` (*Settings → Secrets and variables → Actions → Variables*) kommen Partnerlinks zu
Booking.com dazu, und die Seite kennzeichnet sie. Vor einem echten Start fehlen noch ein Impressum und eine
Datenschutzerklärung.

## Preise sammeln mit GitHub Actions

Der Workflow **Preise sammeln** holt Preise aus Google Hotels über [SerpApi](https://serpapi.com)
und legt sie auf dem Branch `daten` ab: `fairstay.sqlite` (Preisgeschichte), `roh/` (Rohantworten der
letzten 14 Tage, ohne Schlüssel) und `seite/index.html` (die bewertete Seite).

1. Unter *Settings → Secrets and variables → Actions* das Secret `SERPAPI_KEY` anlegen.
2. *Actions → Preise sammeln → Run workflow* mit Modus **probe**: zwei Suchen, um Antwortformat und Seitenwechsel zu prüfen.
3. Danach läuft er jeden Morgen (Bali-Zeit) im Modus **klein** und dreimal am Tag zusätzlich im Modus
   **xotelo** (03:53, 09:53, 15:53 UTC; 0 Suchen bei SerpApi, je etwa 17 Minuten), damit die Preise auf der
   Seite höchstens etwa 6 Stunden alt sind. Jeder Lauf fragt reihum eine andere Anreise
   (`__main__.lauf_nummer`); die Seite zeigt je Unterkunft und Reise das neueste Angebot der letzten 26 Stunden.
   Im Modus **klein**:
   - **Xotelo** (kostenlos): je 100 Unterkünfte in Canggu, Seminyak, Uluwatu und Ubud, Anreise reihum
     morgen, in 3 Tagen oder in einer Woche (gut 17 Minuten am 20.12.2026: 303 Preise, weil der Lauf den
     Gratis-Dienst schont; Variable `FAIRSTAY_XOTELO_ANREISE`, Standard `1,3,7`).
   - **SerpApi** (8 Suchen am Tag, rund 250 im Monat, passt ins Gratis-Paket; jeder Lauf von Hand zählt mit):
     Hotels einer Sterneklasse in einer Gegend (beides reihum, siehe „Hotelsterne“) und Villen in Canggu mit je
     2 Seiten (4 Suchen), die 2 besten Angebote einzeln prüfen (2 Suchen), Google-Flights-Preiskalender für
     2 Abflughäfen, reihum (2 Suchen; Reisen zu 14 Tagen, jeder dritte Kalender zu 21 Tagen).
   - **Travelpayouts** (kostenlos, nur mit `TRAVELPAYOUTS_TOKEN`): Flüge von allen Abflughäfen, 3 Monate.
   - **OpenStreetMap**: Strände, wenn die Datei älter als 30 Tage ist.

   Variablen (*Settings → Secrets and variables → Actions → Variables*): `FAIRSTAY_ANREISETAGE` (z. B. `1,3`;
   jeder Tag kostet 4 Suchen und verdoppelt die Zeit bei Xotelo), `FAIRSTAY_PRUEFEN`, `FAIRSTAY_FLUG_SUCHEN`,
   `FAIRSTAY_ABFLUG` (Standard `FRA,MUC,BER,DUS,HAM,VIE,ZRH`), `FAIRSTAY_XOTELO_GEGENDEN`,
   `FAIRSTAY_XOTELO_ANZAHL`.
4. Mit einem bezahlten Paket die Variable `FAIRSTAY_MODUS` auf `voll` setzen
   (4 Gegenden × 8 Anreisetage × 2 Suchen × 2 Seiten = 128 Suchen am Tag, dazu die Prüfungen).
5. Von Hand: Modus **pruefen** prüft nur die besten Angebote des letzten Laufs, **xotelo** holt nur die
   Preise von Xotelo (keine Suche), **fluege** nur die Flüge, **seite** baut nur die Seite neu (keine Suche;
   fehlen die Strände oder sind sie älter als 30 Tage, holt er sie dazu, kostenlos).
6. Am Ende prüft jeder Lauf, ob jede Quelle Preise gebracht hat (`python -m fairstay lauf`, die Zahlen stehen
   in der Zusammenfassung des Laufs). Fehlt Google Hotels oder Xotelo, wird der Lauf rot, nachdem Daten und
   Seite gespeichert sind, und GitHub schickt eine E-Mail (bei Läufen nach Zeitplan an den, der den Zeitplan
   zuletzt geändert hat; *Settings → Notifications → Actions*). Das trifft vor allem ein aufgebrauchtes
   SerpApi-Kontingent: dann antwortet jede Suche mit einem Fehler, ohne dass der Schritt scheitert. Fehlende
   Flüge sind nur eine Warnung (ein Kalender kann einen Tag leer sein).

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
python -m fairstay demo          # erfundene Beispieldaten (Unterkünfte und Flüge), schreibt dist/fairstay/index.html
python -m pytest -q tests
python -m fairstay xotelo --gegenden canggu --anzahl 20      # kostenlos, ohne Schlüssel
python -m fairstay straende --ausgabe straende.json          # Strände von OpenStreetMap
python -m fairstay seite --straende straende.json
SERPAPI_KEY=... python -m fairstay sammeln --probe --gegenden canggu
SERPAPI_KEY=... python -m fairstay fluege --quelle google --abflug FRA
TRAVELPAYOUTS_TOKEN=... python -m fairstay fluege --quelle aviasales
```

## Ehrlich

Das ist ein Prototyp. Das Antwortformat von SerpApi ist am ersten echten Lauf (19.12.2026) geprüft.
Was die echten Daten zeigen:

- Je Suche kommen 18 Unterkünfte (eine Seite). Bei Ferienvillen nennt Google nur **eine** Buchungsseite
  mit Preis; einen Vergleich mehrerer Plattformen gibt es erst mit einer Detail-Abfrage je Unterkunft
  (kostet je eine Suche).
- Googles Angaben sind oft falsch („Three-Bedroom Villa“ mit „1 bedroom“, ein Bungalow-Zimmer als „Entire
  villa“). Der Sammler glaubt deshalb zuerst dem Namen der gebuchten Einheit.
- Die Entfernung zum Strand ist bei den meisten Unterkünften eine Schätzung aus OpenStreetMap, das Kennzeichen
  „Luxus“ ist vorläufig. Die Bewertung wird erst nach einigen Wochen gesammelter Preise gut, weil der eigene
  Normalpreis eine Preisgeschichte braucht.
- Fotos: Die Seite kopiert keine Fotos, sie bindet die Vorschaubilder von Google und Tripadvisor erst nach
  Zustimmung des Besuchers ein. Ob die Anbieter das erlauben (Nutzungsbedingungen, Urheberrecht der Gastgeber),
  ist nicht geklärt; im Zweifel bleibt es bei den gezeichneten Bildern (ohne Zustimmung lädt die Seite keine
  fremden Inhalte).
