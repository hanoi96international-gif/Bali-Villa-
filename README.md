# 🏝️ FairStay Bali

Bewertet Preise von Unterkünften auf Bali, von der einfachen Pension bis zur Luxusvilla:
**Ist der Preis gut?** Verglichen wird mit ähnlichen Unterkünften (gleiches Segment, gleiche Gegend,
ähnliche Größe, Pool, Strandnähe, Bewertung, Service) und mit dem üblichen Preis derselben Unterkunft.
Ein **Top-Deal** muss beides schaffen: deutlich unter dem fairen Preis und deutlich unter dem eigenen Normalpreis.
Seit 20.12.2026 genauso für **Flüge nach Bali** (Abflug in Deutschland, Wien, Zürich).

## Datenquellen: alle kostenlos

**Vorgabe des Betreibers (20.12.2026):** „Nix verbotenes / Und es muss alles kostenlos ohne andere Accounts
gehen“. Genutzt werden deshalb nur Quellen, die nichts kosten, kein eigenes Konto brauchen und deren Bedingungen
das Abfragen nicht verbieten: Xotelo, OpenStreetMap (über Overture Maps) und der schon vorhandene Gratiszugang
bei SerpApi; dazu GitHub für Code, Läufe und Seite. Kein Auslesen fremder Seiten (Airbnb, Booking.com, Google),
keine bezahlten Dienste, keine Partnerprogramme. Code für Travelpayouts und den Live-Vermittler bei Cloudflare
ist da, bleibt aber ohne Konto still (nichts zu tun).

| Quelle | Wofür | Kosten, Grenzen | Was es braucht |
|---|---|---|---|
| [Xotelo](https://xotelo.com) | Unterkünfte: Tripadvisors ganze Liste für alle 37 Gegenden von Bali, Echtzeitpreise aller Buchungsseiten (Agoda, Booking.com, Expedia, Trip.com …) | kostenlos, ohne Schlüssel und Suchlimit; etwa 2–4 s je Unterkunft, der Lauf fragt langsam | nichts |
| SerpApi (Google Hotels) | Ferienvillen (bei Tripadvisor selten), Hotelsterne, Prüfung der besten Angebote | 250 Suchen im Monat gratis | Secret `SERPAPI_KEY` (da) |
| SerpApi (Google Flights) | Preiskalender: 1 Suche = Preis für jeden Abflugtag der nächsten 120 Tage (einfache Flüge hin oder zurück, oder Hin- und Rückflüge einer Länge) | aus denselben 250 Suchen, 4 am Tag | Secret `SERPAPI_KEY` (da) |
| Travelpayouts (Aviasales) | Flüge: günstigste Preise der letzten 48 Stunden, mit Airline, Umstiegen, Reisezeit | kostenlos, aber nur mit Partnerkonto | **nicht genutzt** (braucht ein Konto, siehe unten) |
| OpenStreetMap (über [Overture Maps](https://overturemaps.org), sonst Overpass oder ohsome) | Gehminuten zum Strand für jede Unterkunft, Hotelsterne, Sehenswertes |
| [Wikimedia Commons](https://commons.wikimedia.org) (über die Wikipedia-API) | Fotos der Gegenden | kostenlos, freie Lizenzen mit Namensnennung, einmal im Monat | nichts |
| [Europäische Zentralbank](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.de.html) | Referenzkurs Euro–Rupiah für die Kosten im Reiseplan | kostenlos, einmal am Tag (`fairstay/kurs.py`, `daten/kurs.json`), Quelle genannt | nichts | kostenlos, einmal im Monat, © OpenStreetMap-Mitwirkende (ODbL) | nichts (im Lauf wird dafür `pyarrow` installiert) |

**Geprüft am 20.12.2026:** Xotelo live (Canggu: 1.237 Unterkünfte, Preise für 38 von 40 gefragten;
Uluwatu, Seminyak, Ubud über ihre Tripadvisor-Orte), das Format des Google-Flights-Kalenders an der Doku von
SerpApi, eine echte Antwort des Kalenders (FRA, 42 Abflugtage; MUC am selben Tag leer, „Fully empty“), die
Strände über Overture Maps (159 Strände, 108 MB in 55 s). Travelpayouts ist nicht eingerichtet (braucht ein
Konto); sein Leser folgt den öffentlichen Client-Bibliotheken und ist an keiner echten Antwort geprüft. Overpass war vom GitHub-Runner aus zweimal nicht erreichbar (overpass-api.de ohne Netz oder 502, die
Spiegel mit HTML statt JSON) und antwortete einmal (14:02 UTC); es ist deshalb nur der Ausweg, mit allen Servern
je per POST und GET, danach ohsome (Uni Heidelberg, nur Strände).

**Alle Gegenden (seit 20.12.2026, `fairstay/gegenden.py`):** 37 Gegenden in sieben Inselteilen (Süden,
Bukit-Halbinsel, Mitte und Berge, Osten, Norden, Westen, Inseln), jede mit Mitte, Nachbarn, Radius und ihren
Tripadvisor-Orten. Tripadvisors Listen sind verschachtelt (geprüft an echten Antworten): Denpasar (1.605
Unterkünfte) enthält Sanur, Karangasem (753) enthält Amed, Sidemen und Candidasa, Canggu (1.237) enthält
Pererenan, Ubud (2.860) die Dörfer ringsum, Kediri Belalang und Kedungu. Der `key` eines Eintrags trägt den Ort
der **Liste**, nicht den des Hotels; den eigenen Ort nennt die Adresse (`Hotel_Review-g<ort>-d<nr>`). Deshalb
holt der Lauf einmal am Tag jede Liste ganz (Seiten zu 100, gespeichert bei den Rohantworten), gibt jedem Hotel
genau eine Gegend (die seines eigenen Orts, sonst die kleinste Liste, `xotelo.zuordnen`) und führt Einträge
früherer Läufe zusammen (`speicher.ta_vereinen`). Die Preise je Lauf (Standard 500) teilt `xotelo.verteilen`
nach der Größe der Gegenden auf, mindestens 5 je Gegend; in jeder Gegend kommt die erste Hälfte nach
Tripadvisors „bestem Preis-Leistungs-Verhältnis“ in jedem Lauf dran, der Rest reihum. Bingin hat keinen eigenen
Tripadvisor-Ort: Seine Unterkünfte stehen unter Uluwatu und Pecatu.
Liegt der Punkt einer Unterkunft weit außerhalb ihrer Gegend (Radius, `modell.lage_plausibel`), entscheidet
`modell.lage_klaeren`: nennt der Name eine Gegend, gilt sie (mit dem Punkt, wenn er dort liegt, sonst ohne);
sonst die Gegend des Punkts (`gegend_aus_lage`; die Liste von Tanah Lot enthält Häuser bei Jatiluwih, Bedugul
und Balian); weit weg von Bali bleibt die Gegend der Liste ohne Punkt; Häuser auf Lombok (die Liste von Kuta
enthält Kuta auf Lombok) fallen weg. Mit den Daten vom 21.12.2026: 73 verlegt, 21 Punkte verworfen, 3 auf
Lombok. Tripadvisors Punkt kann selbst falsch sein („Desa Seni“, Canggu, liegt laut Tripadvisor bei Bedugul).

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
28 €). Die Google-Hotelsuche (eine Klasse, 2 Seiten am Tag) geht seit 21.12.2026 dorthin, wo die meisten
Tripadvisor-Hotels mit Preis noch keine Klasse haben (`serpapi.hotel_ziel`, `__main__.offene_hotels`; an dem Tag
458, davon 104 in Ubud, 70 in Seminyak, 52 in Uluwatu; mitgezählt Villen ohne bekannte Größe, weil eine
Villenanlage mit Sternen bei Google zum Hotel wird). Dort fragt sie die Klasse (2–3, 4, 5 Sterne) und Googles
Sortierung (eigene, meiste Bewertungen, günstigste) ab, die am längsten nicht dran war; dieselbe Gegend, Klasse
und Sortierung erst nach 30 Tagen wieder (Tabelle `hotelsuche`). Der Lauf druckt das Ziel. Variable
`FAIRSTAY_HOTEL_GEGENDEN`, Standard `alle`. Einmal bekannte Sterne bleiben gespeichert. Gleiche Namen gelten bis
1 km Abstand als dieselbe Unterkunft (sonst 250 m). Tripadvisors Art („Resort“, „Small Hotel“, „Bed and
Breakfast“ …) zeigt die Seite als „Resort“, „Kleines Hotel“, „B&B“ usw. (`seite.typ_wort`, nur wo sie zu unserer
Art passt); für die Bewertung zählt sie nicht. Dazu kommen die Sterne aus **OpenStreetMap** (`fairstay/sterne.py`,
Tag `stars`, einmal im Monat über Overpass in `daten/sterne.json`, Befehl `python -m fairstay sterne`): am
21.12.2026 117 Hotels auf Bali, fast alle große Häuser; mit den Daten des Tages bekamen dadurch 36 Unterkünfte
eine Klasse. Der Name muss strenger passen als bei Google (dieselben Wörter, oder zwei gemeinsame und die Hälfte
des längeren Namens): mit der Google-Regel hätte „Rama Residence Padma“ die 5 Sterne des Nachbarn „Padma Resort
Legian“ bekommen. Googles Klasse geht vor, `kuratiert.json` zuletzt. Eine Tripadvisor-Villa ohne Zahl der
Schlafzimmer, deren Name eine Anlage nennt („Villas“, „Resort“, „Village“, „Residence“, „Suites“, „Estate“), heißt
auf der Seite „Villenanlage“ (`modell.villenanlage`): ihr Preis gilt für die günstigste Einheit. Im ersten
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
für eine öffentliche Seite wäre das ein rechtliches Risiko, und der Betreiber hat es ausgeschlossen (Vorgabe oben). Deshalb führt die Seite zweimal zu Airbnbs eigener
Suche, mit allem, was der Besucher schon gewählt hat: In der Ergebnisliste steht nach der vierten Karte „Auch
bei Airbnb suchen“ (Gegend, Daten, Erwachsene, Kinder, Babys, nur ganze Unterkünfte, Schlafzimmer aus dem Filter
oder halb so viele wie Personen, eigener Pool, Budget; `links.airbnbSuche`), und jede Villenkarte hat den Link
„Ähnliche Villen bei Airbnb“: Airbnbs eigene Suche um die Villa herum (etwa 1,3 km), für dieselben Nächte, ganze
Unterkünfte mit mindestens so vielen Schlafzimmern (`seite.airbnb_vergleich`). So vergleicht man in einem
Fingertipp, ohne dass FairStay Airbnbs Preise speichert. Bluepillow, eine Metasuche, die auch Airbnb-Inserate
führt, kommt über Google Hotels schon vor (101 Preise am 20.12.2026); ob ein Bluepillow-Preis ein Airbnb-Inserat
ist, verrät die Antwort nicht (die erkennbaren waren Booking.com).

**Verworfen, mit Grund (Stand 20.12.2026):** Amadeus Self-Service (am 17.7.2026 eingestellt), Hotellook von
Travelpayouts (20.10.2025 eingestellt), Kiwi.com Tequila (seit 2024 nur auf Einladung), liteAPI/Nuitée (Suchen nur
gratis, solange auch gebucht wird), Booking.com Demand API (nur für Managed Affiliate Partner mit Vertrag), Agoda
Lite API (nur nach Aufnahme ins Partnerprogramm, also mit Konto: nach der Vorgabe oben nicht),
Google oder Booking.com selbst auslesen (verstößt gegen deren Bedingungen). Xotelo ist kein offizieller Dienst
von Tripadvisor: Vor einem kommerziellen Start den Betreiber fragen oder dessen bezahlten Zugang nutzen.

### Travelpayouts (im Code, nicht eingerichtet)

Travelpayouts gäbe Flugpreise ohne Suchlimit, verlangt aber ein Partnerkonto (Token als Secret
`TRAVELPAYOUTS_TOKEN`, Partner-ID als Variable `FAIRSTAY_TP_MARKER`). Nach der Vorgabe oben bleibt es aus: ohne
Token fragt der Lauf nur den Google-Flights-Kalender über SerpApi (2 Suchen am Tag), und die Seite verlinkt
Aviasales, Skyscanner und Google Flights als normale Links mit Strecke, Daten und Reisenden.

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

**Ladezeit** (Punkt 19, gemessen mit Lighthouse am Handy, gedrosselt, Daten wie auf Pages mit gzip): für GitHub
Pages baut der Workflow mit `--getrennt`. Dann liegen die Daten in `daten.json` neben der Seite (1,9 MB, mit gzip
280 KB), der Name trägt eine Prüfsumme (`daten.json?v=…`), und der Kopf lädt sie per `preload` gleich mit. Kopf
und Suche erscheinen sofort; der Rest der Seite bleibt verborgen, bis die Daten da sind („Preise werden geladen
…“), damit nichts springt. Dazu wird jeder gespeicherte Preis je Suche nur einmal gerechnet (`gespeichert`),
und eine gemeinsame Liste dient den Arten, den besten Preisen und der Liste. Vorher und nachher: Leistung 86 →
93, erster Inhalt 2,5 → 1,1 s, blockiert 310 → 220 ms, Layout-Sprung 0 → 0,003, Aufbau der Liste 631 → 164 ms
(CPU ×4). Ohne `--getrennt` (lokal, `demo`, Tests) stehen die Daten wie bisher in `index.html`, so lässt sich die
Datei auch direkt öffnen.

**Barrierefreiheit** (Punkt 20, geprüft mit axe-core nach WCAG 2.1 AA auf acht Ansichten und mit Lighthouse: 100):
Grautöne und Grün so dunkel, dass Text mindestens 4,5 : 1 Kontrast hat (`--zart`, `--sehr`); die Reiter der Suche
nach dem Muster für Tabs (ein Halt für die Tab-Taste, Pfeile, Pos1/Ende, `role="tabpanel"` um die Formulare); jeder
Knopf beginnt seinen Namen mit dem sichtbaren Text (für Sprachsteuerung), was nur Screenreader brauchen, steht in
`.sr` (Name der Unterkunft, Wochentag, Hin- und Rückflug, „neues Fenster“), Kurzformen wie „14 N.“ sind für sie
verborgen (`versteckt`). Ein Sprunglink „Zu den Unterkünften springen“ ist der erste Halt der Tab-Taste, die
Trefferzahl wird angesagt (`aria-live`), Fenster halten den Fokus und geben ihn beim Schließen zurück, auch an
die Karte, wenn die Liste inzwischen neu gezeichnet wurde.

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
- **Die besten Preise** zum Wischen (deutlich unter dem fairen Preis), dann die **Gegenden**: alle 37, nach
  sieben Inselteilen als Knöpfe (mit Anzahl), darunter je Teil die Kacheln mit kurzer Beschreibung und dem
  günstigsten Preis; Gegenden ohne Unterkünfte stehen trotzdem da („folgen mit der nächsten Abfrage“). Im
  Suchfeld sind die Gegenden nach Inselteilen gruppiert.
- **Ergebnisse** als Raster aus Karten: Foto, Stufe, Art, Note, Name, bis zu drei Merkmale (eigener Pool,
  Strand, Frühstück), ein Satz zum Preis („49 % günstiger als ähnliche Villen“), eine schmale Skala, der
  Gesamtpreis (Preis pro Nacht × Nächte), wo er gesehen wurde, und **ein** Knopf. Der Knopf führt immer zu einer
  Seite, die diesen Preis zeigt: zum günstigsten Angebot selbst, wenn dessen Link zu den Nächten passt, sonst zu
  Google Hotels (Preise von Google) oder Tripadvisor (Preise von Xotelo), nur ohne beides zu Booking.com mit
  Daten und Gästen.
- **Detailansicht** (Tippen auf den Namen; am Handy ein Blatt von unten): großes Foto, Fakten, Urteil mit dem
  Preis-Barometer (jede vergleichbare Unterkunft als Strich, fairer Preis als Linie), Ersparnis für den
  Aufenthalt, alle Preise der Buchungsseiten (ohne direkten Link führt eine Lupe zur Suche der Seite mit Name,
  Daten, Gästen je Zimmer und Kinderalter: Booking.com, Agoda, Expedia, Hotels.com, Trip.com, `links.seitenSuche`;
  andere Seiten wie Priceline ohne Link), weitere Links (Tripadvisor, Google Hotels, Booking.com, Agoda, Website,
  ähnliche Villen bei Airbnb), Lage auf einer kleinen Karte, aufklappbar die Rechnung; unten fest der
  Gesamtpreis und der Knopf.
- **Filter** in einem Fenster (Budget pro Nacht, Bewertung ab 4,0, 4,5 oder 4,8 von 5 mit mindestens 10
  Bewertungen, Weg zum Strand, Schlafzimmer ab 2 bis ab 5 für Villen, nur gute Preise, für Familien, Frühstück,
  eigener Pool; der Knopf zeigt die Zahl der Treffer), Art als Reiter mit Anzahl, Sortierung. „Für Familien“
  heißt: bei Google Hotels als „Kid-friendly“ geführt (`Unterkunft.kinderfreundlich`; Tripadvisors Liste kennt so
  etwas nicht, nur „Breakfast included“) oder eine ganze Villa ab 2 Schlafzimmern. Frühstück und Kinder nimmt
  eine Tripadvisor-Unterkunft auch von ihrem Google-Partner.
- **Letzte Suche**: Daten, Gäste und die Flugsuche bleiben im Browser (`localStorage` `fairstay-suche`); wer
  wiederkommt, sieht seine Daten statt des Standards (der Anreisetag mit den meisten gespeicherten Preisen). Ein
  Link mit eigener Suche geht vor, vergangene Daten fallen weg.
- **Airbnb**: ein Kasten in der Liste führt zu Airbnbs Suche mit denselben Wünschen (siehe „Airbnb“ oben).
- **Karte** (am Rechner neben der Liste, am Handy statt der Liste): für ganz Bali eine Blase je Gegend mit dem
  günstigsten Preis (antippen wählt die Gegend), in einer Gegend Preisschilder für die besten Angebote und
  Punkte für die übrigen; antippen zeigt eine Vorschau. Küste aus `straende.json`, keine fremden Kacheln.
- **Bilder**: Fotos der **Gegenden** von Wikimedia Commons (`fairstay/bilder.py`, Befehl `python -m fairstay
  bilder`, einmal im Monat): je Gegend das freie Hauptbild eines passenden Wikipedia-Artikels (`bilder.TITEL`,
  etwa „Pura Ulun Danu Bratan“ für Bedugul, „Mount Batur“ für Kintamani), nur JPEG-Fotos ab 800 Pixel Breite
  unter CC0, gemeinfrei, CC BY oder CC BY-SA (nichts mit NC oder ND, keine Karten und Wappen). Der Lauf speichert
  eine Kopie 960 Pixel breit in `daten/bilder/`, die Seite liefert sie von ihrer eigenen Adresse aus: der Browser
  fragt Wikimedia nicht. Urheber, Lizenz (mit Link) und Quelle stehen unter dem Foto im Ratgeber, unter den
  Kacheln und vollständig unter „Bildnachweise“ im Fuß. Ohne Foto bleibt die Zeichnung. Für die
  Unterkünfte gibt es weiter gezeichnete Bilder je Gegend (Strand, Klippe, Reisfelder), keine Fotos. Fotos von
  Google und Tripadvisor einzubinden ist eingebaut (nur nach Zustimmung des Besuchers, ohne Referrer, nur
  `lh3.googleusercontent.com` und `dynamic-media-cdn.tripadvisor.com`, `modell.bild_link`), aber abgeschaltet
  (`seite.FREMDE_FOTOS = False`): Die Bedingungen der Anbieter und die Rechte der Gastgeber erlauben es nicht
  sicher (Vorgabe „nichts Verbotenes“). Damit lädt die Seite nichts von fremden Servern; die FAQ erklärt es.
- **Villen** erscheinen nur, wenn genug Schlafzimmer da sind (höchstens 2 Personen je Schlafzimmer; Babys
  zählen nicht); Hotels werden mit der gewählten Zahl Zimmer gerechnet.
- **Preise**: Mit dem Live-Vermittler (unten) fragt die Seite die Buchungsseiten in diesem Moment nach den
  Daten und Gästen des Besuchers und bewertet die Antworten im Browser mit demselben Modell (`bewertung.js`, ein
  Test prüft es gegen `modell.py`). Ohne Vermittler zeigt sie die gespeicherten Preise (Xotelo viermal am Tag)
  und sagt, wie alt sie sind; für andere Daten steht „ca.“ und „Richtwert“ da. Ein Richtwert nimmt das Angebot
  mit der nächsten Anreise und rechnet es mit dem **Saisonverlauf** auf die Nächte des Besuchers um
  (`seite.saison_index`: aus den gespeicherten Angeboten der letzten 14 Tage, je Unterkunft mit mindestens drei
  Anreisen jeder Preis gegen ihren eigenen Median, je Tag der Median dieser Verhältnisse ab 20 Unterkünften;
  dazwischen linear, höchstens ±45 %; außerhalb der bekannten Tage bleibt der Preis, wie er gesehen wurde). Karte
  und Detailansicht sagen „mit Saison umgerechnet“ und nennen den gesehenen Preis. Tripadvisor-Preise werden
  überall mit 21 % Steuern gerechnet.
- **Eigener Normalpreis**: Fehlt der faire Preis (Hotelklasse oder Größe unbekannt, zu wenige Vergleiche),
  vergleicht `modell.eigen_bewerten` das Angebot mit den früheren Preisen derselben Unterkunft für gleich viele
  Nächte (mindestens 5 Preise an 3 Anreisetagen der letzten 14 Tage, jeder durch den Saisonverlauf seines
  Tages geteilt; der Median mal die Saison der Anreise ist der übliche Preis). 20 % darunter heißt „guter
  Preis“, 20 % darüber „teuer“, bis 10 % „fairer Preis“; nie „sehr guter Preis“ oder Top-Deal, also auch nie
  im Preis-Alarm. Karte und Detailansicht sagen „unter ihrem üblichen Preis“ statt „unter dem fairen Preis“
  und zeigen keine Skala.
- **Einordnung in der Gegend**: Ohne Bewertung sagt die Karte, wo der Preis unter derselben Art in derselben
  Gegend steht („Günstiger als 13 von 19 Villen mit 2 Schlafzimmern in Canggu“; Villen nach Schlafzimmern, ab 5
  zusammen, Villen ohne bekannte Größe nicht). Gezählt werden alle, die zu den Gästen passen und für die die
  Seite einen Preis zu den Daten des Besuchers hat (live, gespeichert oder Richtwert, mit Steuern), ab 5
  anderen; die Karte zeigt es nur, wenn der Preis unter mindestens der Hälfte liegt, die Detailansicht immer.
  Kein Siegel, sondern ein Satz; in „Empfohlen“ ordnet es die Unbewerteten.
- **Abflug aus einem Land**: Die Auswahl bietet erst ganze Länder („Deutschland: alle 7 Flughäfen“, Schweiz;
  `fluege.LAENDER`, `LAND`), dann die Flughäfen nach Land. Mit einem Land nehmen Kalender, Tabelle, Termine und
  Karten je Tag den günstigsten Flughafen und nennen ihn; Google Flights bekommt alle Flughäfen (Feld 13 und 14 je
  Flughafen), Skyscanner das Land, Aviasales den am günstigsten gesehenen Flughafen.
- **Flugliste zuerst** (Wunsch des Nutzers, 22.12.2026: kein Zwischenschritt): Nach „Flüge vergleichen“ stehen
  direkt die günstigsten gespeicherten Flüge da (Abflug ±3 Tage, ähnlich lange Reise, aus allen Flughäfen des
  Landes; je Tag, Rückflug und Flughafen der günstigste), jede Karte mit „Buchen“ (Google Flights mit genau dieser
  Reise). Gibt es für die Reise keinen Preis, die günstigsten um die Daten oder in den nächsten Wochen mit „Diese
  Daten“; ab einem Flughafen ohne Preise die ab anderen Flughäfen. Sortierung (günstigste, früheste, kürzeste,
  längste Reise), Filter Abflughafen, Reiselänge und Höchstpreis pro Person, „Mehr Flüge zeigen“ (je 8). Die
  Anbieter-Knöpfe stehen klein am Ende („Selbst bei den Anbietern suchen“).
- **Flüge**: Knöpfe zu Google Flights, Skyscanner und Aviasales mit Strecke, Daten, Reisenden und Klasse (die
  Preise dort sind live; Aviasales übernimmt die Klasse nicht aus der Adresse), ein **Preiskalender** (günstig,
  mittel, teuer; Tippen setzt den Hinflug), eine **Tabelle Hinflug × Rückflug** (7 × 7 Tage um die gewählten
  Daten, jede Zelle der günstigste gesehene Preis für genau dieses Paar, die günstigste markiert; Tippen übernimmt
  beide Daten; eine Zelle ohne Preis „?“ öffnet genau diese Reise mit den Reisenden bei Google Flights), darunter
  die **günstigsten Termine** als Liste, und bewertete Reisen aus der Preisgeschichte (Abflug ±3 Tage,
  ähnlich lang; nur Economy) als Karten mit Strecke, Stufe, Skala und Preis für alle Reisenden. Tarife für genau
  die gewählten Tage zeigt der Anbieter hinter dem Knopf (live). Weil die Abflughäfen reihum gefragt werden, nennt
  der Reiter den Stand des gewählten Flughafens (Zeile über der Überschrift, Kalender, Tabelle, Termine: „Gesehen
  …“), ab 2 Tagen mit dem Hinweis, dass sich die Preise seitdem geändert haben können.

- **Ratgeber je Gegend** (`gegenden.RATGEBER`, von Hand geschrieben): für jede der 37 Gegenden, wem sie passt
  (aus neun Interessen: Surfen, Baden, Tauchen & Schnorcheln, Familien, Ruhe, Nachtleben, Cafés & Restaurants,
  Kultur, Natur & Wandern), die besten Monate mit einem Satz dazu (Wellen an der Westküste in der Trockenzeit,
  Riffwellen vor Sanur eher in der Regenzeit, Berge mit klarer Sicht Mai bis September, Mola Mola vor Nusa Penida
  meist Juli bis Oktober …) und zwei Sätze, was man wissen sollte (Treppen in Uluwatu, Verkehr in Canggu,
  schlechte Straßen auf Nusa Penida). Über den Gegenden fragt die Seite „Was ist dir wichtig?“ (mehrere
  Knöpfe): dann stehen die Gegenden aus allen Teilen der Insel da, die zu allem passen zuerst, und jede Kachel
  sagt, wozu sie passt. Jede Kachel nennt die Fahrzeit vom Flughafen (derselbe Richtwert wie im Reiseplan; für
  die Inseln Fahrer bis Sanur und Boot). Ist eine Gegend gewählt, steht über den Unterkünften eine Karte mit
  den Interessen, dem Text, der Fahrzeit, der besten Reisezeit (zwölf Monate, die Monate der Reise umrandet,
  mit Hinweis, wenn die Reise außerhalb liegt), der Zahl der passenden Unterkünfte mit dem mittleren Preis
  (aus den gesehenen Preisen für die Gäste und Daten) und wie viele bis 10 Minuten zum Strand haben, dazu
  Links zu Sehenswertem, Route, Restaurants und Touren. Im Reiseplan bekommt ein Aufenthalt außerhalb der besten
  Monate seiner Gegend einen Hinweis.
- **Sehenswertes** (`fairstay/sehenswert.py`, unter den Ergebnissen): Tempel, Wasserfälle, Aussichtspunkte,
  Museen, Märkte, Freizeitparks, Natur und Geschichte aus **OpenStreetMap** (Overpass, einmal im Monat, Befehl
  `python -m fairstay sehenswert`, `daten/sehenswert.json`; © OpenStreetMap-Mitwirkende, ODbL, unter der Liste
  genannt). Bali hat in OpenStreetMap Tausende kleiner Dorftempel und Märkte; Tempel, Märkte und Denkmäler
  zählen deshalb nur mit Wikidata-Eintrag, Kirchen und Moscheen nur als ausgewiesene Sehenswürdigkeit. Jeder Ort
  bekommt Punkte (Wikipedia/Wikidata 6, Sehenswürdigkeit 2, deutscher oder englischer Name 1, Art, wie gut er
  erfasst ist), behalten werden die 900 besten ab 1 Punkt; derselbe Ort zweimal (gleiches Wikidata bis 2 km,
  „Tanah Lot“ und „Tanah Lot Temple“ bis 300 m) zählt einmal. Am 21.12.2026: 710 Orte (90 Wasserfälle, 58
  Tempel, 153 Aussichtspunkte, 70 Museen …). Ohne Gegend zeigt die Seite die bekanntesten der Insel, in einer
  Gegend alle bis 12 km um ihre Mitte (bekannt und nah zuerst: Punkte − 0,4 je km), mit Knöpfen je Art und
  „Mehr anzeigen“. Je Ort: Entfernung in Luftlinie, Karte bei Google Maps, Wikipedia (wenn verlinkt), Touren
  bei GetYourGuide. Die Detailansicht nennt „In der Nähe“ fünf Orte bis 6 km mit Route von der Unterkunft
  und zeigt sie als orange Punkte auf der kleinen Karte; im Reiseplan stehen unter jedem Aufenthalt drei.
- **Meine Reise** (dritter Reiter, `?suche=reise`): ein Reiseplan von A bis Z, gespeichert nur im Browser
  (`localStorage` `fairstay-reise`). Herz auf jeder Unterkunft, „Für meine Reise merken“ in der Detailansicht, Herz
  auf Flugkarten und „Merken“ in der Tabelle Hinflug × Rückflug. Der Plan zeigt in der richtigen Reihenfolge:
  Hinflug (Ankunft meist am Tag danach), Fahrten (Flughafen → Gegend, zwischen den Gegenden, zurück; Richtwerte
  aus der Luftlinie zwischen den Mitten der Gegenden: Straße × 1,4, etwa 30 km/h, privater Fahrer 8 € + 0,45 €
  je km, größeres Auto ab 5 Personen; zu den Nusa-Inseln über den Hafen Sanur mit Schnellboot; je Fahrt die Route
  bei Google Maps), Unterkünfte mit Preis, „Preise ansehen“ und Booking.com, je Gegend Links zu Sehenswertem,
  Restaurants (Google Maps) und Touren (GetYourGuide), **Nächte ohne Unterkunft** mit „Unterkunft für diese
  Nächte suchen“ (Daten und Reisende des Flugs, Gegend daneben), Überschneidungen, Rückflug, und Nyepi
  (2027 voraussichtlich 8. März) mit Warnung, wenn an dem Tag ein Flug oder Wechsel geplant ist. Ohne Flug:
  „Passende Flüge suchen“ (Tag vor der ersten Anreise bis zur letzten Abreise). Daneben die **Kosten** (Flug ×
  Plätze, Unterkünfte, Fahrten, vor Ort mit einstellbarem Betrag pro Person und Tag, Summe pro Person; Abgaben nur
  als Hinweis auf die amtlichen Seiten), darunter **Reisezeit** (zwölf Monate, Trocken- und Regenzeit,
  Hochsaison) und eine **Checkliste** für Einreise und Vorbereitung (Reisepass, Visum, „All Indonesia“, Love
  Bali, Versicherung, Gesundheit, Krisenvorsorgeliste, Strom, Geld, Internet, Roller; mit den amtlichen Links,
  ohne eigene Beträge). **Teilen** als Link (`#reise=`, der Plan steckt Base64 in der Adresse, beim Öffnen
  geprüft; ist schon ein eigener Plan da, fragt die Seite), **In den Kalender** als `.ics` (ganztägig je Flug und
  Aufenthalt). Die Links zu Google Maps (`api=1`) und GetYourGuide (`/s/?q=`) baut `links.js`; aus der Sandbox
  ließ sich keiner öffnen.
  **Drucken oder PDF** (`reiseDrucken`, `@media print`): nur der Plan mit Kopfzeile (Zeitraum, Druckdatum),
  ohne Knöpfe, Links und Kopf der Seite; Kästen brechen nicht mitten durch; Haken der Listen bleiben sichtbar.
  **Packliste** neben der Checkliste: immer Papiere, Karten, Kleidung, Tempelkleidung, Sonne, Mückenschutz,
  Reiseapotheke, Technik, Trinkflasche; dazu passend zum Plan Regenjacke (Monate der Regenzeit), warme Jacke
  (Kintamani, Bedugul, Munduk, Jatiluwih), Stirnlampe (Kintamani), Tauchschein (Gegenden zum Tauchen),
  Rashguard (Surfgegenden), Sachen für Kinder und Baby, je mit dem Grund. Haken bleiben im Browser, nicht im
  geteilten Link. **Rupiah**: Der Lauf holt einmal am Tag den Referenzkurs der EZB (`python -m fairstay kurs`,
  Schritt „Wechselkurs holen“; ohne Antwort gilt der letzte, ohne Datei zeigt die Seite nur Euro). Die Kosten
  nennen das Tagesbudget auch in Rupiah, darunter ein Umrechner in beide Richtungen und eine Tabelle zum Merken
  (Rp 10.000 bis 1.000.000), mit Datum und Hinweis, dass Karten und Wechselstuben eigene Kurse haben.

Die Adressen der Fotos stehen weiter in der Datenbank (`images[].thumbnail` bei Google, `image` in Xotelos
Liste; `python -m fairstay einlesen` liest sie nach), kommen aber nicht in die Seite, solange `FREMDE_FOTOS`
aus ist.

- **Preis-Alarm** als Feed (Atom, `fairstay/feed.py`): `alarm.xml` (ganz Bali, Unterkünfte und Flüge) und je
  Gegend `alarm/<gegend>.xml`, neben der Seite auf GitHub Pages, nach jedem Lauf neu. Darin stehen die Top-Deals
  und sehr guten Preise mit Anreise ab heute, je Unterkunft das beste Angebot, ohne ausgebuchte, mit Link zur
  Seite mit Gegend und Daten (höchstens 60 Einträge). Die Kennung eines Eintrags ist Unterkunft plus Daten: Ein
  Feed-Reader meldet ein Angebot einmal. Wer ihn liest, braucht kein Konto bei uns. Auf der Seite: Knopf
  „Preis-Alarm“ über der Liste (mit der gewählten Gegend), Frage in den FAQ mit „Adresse kopieren“, und
  `<link rel="alternate">` im Kopf. Die Adresse der Seite gibt der Workflow als `FAIRSTAY_ADRESSE` mit (GitHub
  Pages des Repos; eine eigene Domain über die gleichnamige Repository-Variable); ohne Adresse kein Feed.
- **Impressum und Datenschutz** im Fuß der Seite (ein Fenster, `rechtZeigen`). Die Angaben zum Anbieter kommen
  aus der Repository-Variable `FAIRSTAY_IMPRESSUM` (*Settings → Secrets and variables → Actions → Variables →
  New repository variable*, eine Angabe je Zeile: Name, Anschrift, Kontakt; höchstens 15 Zeilen). Sie stehen
  dann öffentlich auf der Seite, wie es das Impressum verlangt, aber nicht im Code. Ohne Variable steht dort „Die
  Angaben zum Anbieter folgen“. Die Datenschutzerklärung beschreibt, was die Seite wirklich tut (Hosting bei
  GitHub Pages, nur `localStorage`, keine Cookies, keine Fotos fremder Server, Links zu Anbietern, geteilte
  Reisepläne nur in der Adresse); sie ist ein sorgfältiger Entwurf, keine Rechtsberatung.

Die Formate der Links stehen in `fairstay/links.js`; Google Flights ist Byte für Byte wie `seite.google_flights`
(Test), die Reisenden als wiederholtes Feld 8 (1 Erwachsener, 2 Kind, 4 Baby auf dem Schoß), die Klasse als
Feld 9. Aus der Sandbox ließ sich keiner der Anbieter öffnen: einmal am Handy antippen.

### Live-Preise (im Code, nicht eingerichtet)

Die Preise auf der Seite sind die der Läufe: Xotelo viermal am Tag ganz, die sichtbaren alle 30 Minuten (Modus
`frisch`), die Seite nimmt je Unterkunft und Anreise
das neueste Angebot der letzten 38 Stunden (sechs Läufe) und nennt sein Alter; den Preis in diesem Moment zeigt der Anbieter hinter dem
Knopf. Echte Live-Preise in der Seite gingen nur über einen Vermittler, weil der Browser Xotelo nicht direkt
fragen kann (Xotelo sendet keinen CORS-Kopf, geprüft am 20.12.2026). Den gibt es (`live/worker.js`, Tests mit
`node --test live/worker.test.mjs`), er bräuchte aber ein Konto bei Cloudflare und ist deshalb nach der
Vorgabe oben **nicht eingerichtet**; ohne die Secrets überspringt der Workflow den Schritt, und die Seite fragt
nichts live. Er beantwortet nur Anfragen der eigenen Seite, prüft jede Eingabe, fragt höchstens 20 Unterkünfte
je Aufruf und merkt sich Antworten 30 Minuten. Falls die Vorgabe sich einmal ändert, die Schritte:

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

Ist `TRAVELPAYOUTS_TOKEN` gesetzt, bekommt der Vermittler ihn als eigenes Secret und liefert auch Flugtarife:
`/fluege` (Tarife für die gewählten Tage), `/kalender` (Preis je Abflugtag) und `/matrix` (Paare aus Hin- und
Rückflug ±3 Tage, aus Travelpayouts' Wochen-Matrix und den Preisen je Datum, für die Tabelle der Flugsuche).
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
Booking.com dazu, und die Seite kennzeichnet sie (braucht ein Partnerkonto: nach der Vorgabe oben nicht
genutzt). Impressum und Datenschutz: siehe „Website“.

## Preise sammeln mit GitHub Actions

Der Workflow **Preise sammeln** holt Preise aus Google Hotels über [SerpApi](https://serpapi.com)
und legt sie auf dem Branch `daten` ab: `fairstay.sqlite` (Preisgeschichte), `roh/` (Rohantworten der
letzten 14 Tage, ohne Schlüssel) und `seite/index.html` (die bewertete Seite).

1. Unter *Settings → Secrets and variables → Actions* das Secret `SERPAPI_KEY` anlegen.
2. *Actions → Preise sammeln → Run workflow* mit Modus **probe**: zwei Suchen, um Antwortformat und Seitenwechsel zu prüfen.
3. Danach läuft er jeden Morgen (Bali-Zeit) im Modus **klein** und dreimal am Tag zusätzlich im Modus
   **xotelo** (03:53, 09:53, 15:53 UTC; 0 Suchen bei SerpApi, je etwa 48 Minuten mit allen Gegenden; GitHub
   startet Zeitpläne oft Stunden später, am 21.12.2026 den von 22:23 UTC um 01:23). Dazu **alle 30 Minuten** der
   Modus **frisch** (:07 und :37 UTC, 0 Suchen, etwa 10 Minuten; Name „Preise auffrischen“, eigene Warteschlange):
   `python -m fairstay frisch` bewertet den Markt wie die Seite und fragt bei Xotelo höchstens 7 Minuten lang die
   Angebote neu, die die Seite zuerst zeigt (Top-Deals, sehr gute und gute Preise, dann die drei günstigsten jeder
   Gegend; je Unterkunft eins, das älteste zuerst, nichts unter 25 Minuten; `xotelo.frisch_auswahl`,
   `auffrischen`), für ihre eigenen Daten, jeden Preis mit der Minute der Abfrage. Der Job `vorab` hält die Läufe
   auseinander: eine Auffrischung entfällt, solange ein anderer Lauf sammelt, ein anderer Lauf wartet bis zu
   15 Minuten auf eine laufende Auffrischung; die Auffrischung speichert `daten` nur auf den Stand, von dem sie
   ausging (`--force-with-lease`). Die Seite zeigt bei jedem Preis „gesehen vor 12 Min.“ (zählt im Browser
   weiter) und oben das Alter der Abfrage (grün bis 90 Minuten, danach gelb). Jeder Lauf fragt reihum eine
   andere Anreise (`__main__.lauf_nummer`): morgen, in 3, 7, 14, 30 und 60 Tagen (Variable
   `FAIRSTAY_XOTELO_ANREISE`), damit es auch für Reisen in einigen Wochen echte Preise gibt; die Seite zeigt je
   Unterkunft und Reise das neueste Angebot der letzten 38 Stunden, also aus den letzten sechs Läufen
   (`__main__.FENSTER`). Je Gegend fragt jeder Lauf ein Viertel fest (Tripadvisors Reihenfolge „bestes
   Preis-Leistungs-Verhältnis“) und ein neues Fenster der übrigen (`xotelo.auswahl`): Jede Unterkunft bekommt so
   alle 3 bis 4 Tage einen Preis (vorher fest die Hälfte: etwa einmal im Monat).
   Im Modus **klein**:
   - **Xotelo** (kostenlos): alle 37 Gegenden, einmal am Tag die ganzen Listen, je Lauf 500 Preise nach
     Größe der Gegenden verteilt (siehe „Alle Gegenden“), Anreise reihum (siehe oben)
     (am 20.12.2026 mit 4 Gegenden: 303 Preise in gut 17 Minuten, weil der Lauf den Gratis-Dienst schont;
     Variablen `FAIRSTAY_XOTELO_ANREISE`, Standard `1,3,7,14,30,60`, und `FAIRSTAY_XOTELO_ANZAHL`, Standard `500`).
   - **SerpApi** (8 Suchen am Tag, rund 250 im Monat, passt ins Gratis-Paket; jeder Lauf von Hand zählt mit,
     siehe „SerpApi-Kontingent“): Hotels einer Sterneklasse dort, wo die meisten Klassen fehlen (siehe
     „Hotelsterne“), und Villen in Canggu mit je 2 Seiten (4 Suchen), die 2 besten Angebote einzeln prüfen
     (2 Suchen), Google-Flights-Preiskalender für 2 Abflughäfen (2 Suchen, siehe „Flugsuchen“).
   - **Travelpayouts** (nur mit `TRAVELPAYOUTS_TOKEN`, braucht ein Konto: nicht eingerichtet): Flüge von allen
     Abflughäfen, 3 Monate.
   - **OpenStreetMap**: Strände, wenn die Datei älter als 30 Tage ist.

   Variablen (*Settings → Secrets and variables → Actions → Variables*): `FAIRSTAY_ANREISETAGE` (z. B. `1,3`;
   jeder Tag kostet 4 Suchen und verdoppelt die Zeit bei Xotelo), `FAIRSTAY_PRUEFEN`, `FAIRSTAY_FLUG_SUCHEN`,
   `FAIRSTAY_ABFLUG` (Standard `FRA,MUC,BER,DUS,HAM,STR,CGN,VIE,ZRH,GVA,AMS`), `FAIRSTAY_XOTELO_GEGENDEN` (Standard `alle`),
   `FAIRSTAY_XOTELO_ANZAHL`, `FAIRSTAY_HOTEL_GEGENDEN` (Gegenden, unter denen die Google-Hotelsuche für die
   Sterne wählt; Standard `alle`).
4. Mit einem bezahlten Paket die Variable `FAIRSTAY_MODUS` auf `voll` setzen
   (4 Gegenden × 8 Anreisetage × 2 Suchen × 2 Seiten = 128 Suchen am Tag, dazu die Prüfungen).
5. Von Hand: Modus **pruefen** prüft nur die besten Angebote des letzten Laufs, **xotelo** holt nur die
   Preise von Xotelo (keine Suche), **fluege** nur die Flüge, **seite** baut nur die Seite neu (keine Suche;
   fehlen die Strände oder sind sie älter als 30 Tage, holt er sie dazu, kostenlos).
6. Am Ende prüft jeder Lauf, ob jede Quelle Preise gebracht hat (`python -m fairstay lauf`, die Zahlen stehen
   in der Zusammenfassung des Laufs). Fehlt Google Hotels oder Xotelo, wird der Lauf rot, nachdem Daten und
   Seite gespeichert sind, und GitHub schickt eine E-Mail (bei Läufen nach Zeitplan an den, der den Zeitplan
   zuletzt geändert hat; *Settings → Notifications → Actions*). Lässt das SerpApi-Kontingent dem Tag keine Suche,
   ist das nur eine Warnung (siehe „SerpApi-Kontingent“). Fehlende Flüge sind nur eine Warnung (ein Kalender
   kann einen Tag leer sein).

### SerpApi-Kontingent

Vor jedem Schritt mit Suchen (Unterkünfte, Prüfung, Flüge) liest der Lauf über SerpApis Account-API, wie viele
Suchen noch frei sind (`fairstay/kontingent.py`; kostenlos, zählt nicht als Suche). Aus der Antwort nimmt er nur
die Zahlen; E-Mail und Schlüssel, die auch darin stehen, werden weder gedruckt noch gespeichert. Die Stände stehen
in der Tabelle `kontostand`. Jeder Tag bekommt, was bei seiner ersten Abfrage frei war, geteilt durch die Tage
bis zur Erneuerung; ein Lauf von Hand am selben Tag bekommt nur, was die Läufe des Tages übrig gelassen haben.
Reicht der Anteil des Tages nicht für den Plan (Variable des Laufs `FAIRSTAY_SERPAPI_TAG`, im Modus klein
4 + Prüfungen + Flugsuchen), bekommt jeder Schritt seinen Teil davon, und die Unterkunftssuche fragt nur die
ersten Seiten. Den Tag der Erneuerung nennt SerpApi nicht: Der Lauf lernt ihn an dem Tag, an dem die freien
Suchen wieder steigen. Bis dahin nimmt er den Tag im Monat der ersten gespeicherten Suche (Gratis-Konten erneuern
sich monatlich ab der Anmeldung, die erste Suche liegt am selben Tag oder später, also eher zu sparsam). Lässt
das Kontingent einem Tag nichts, ist eine fehlende Quelle von SerpApi beim „Lauf prüfen“ nur eine Warnung.
Lässt sich das Kontingent nicht lesen, sucht der Lauf wie geplant: Über das Kontingent hinaus lehnt SerpApi
selbst ab.

### Flugsuchen

Je Lauf 4 Preiskalender (`FAIRSTAY_FLUG_SUCHEN`, seit 22.12.2026; Prüfungen `FAIRSTAY_PRUEFEN` dafür 0), die
am längsten nicht gefragten (`flugdaten.planen`, Tabelle `flugsuche`). Je Flughafen gibt es drei Arten:
**einfache Flüge hin** (Flughafen → DPS, `type` 2) und **zurück** (DPS → Flughafen), je 1 Suche für jeden
Abflugtag der nächsten 120 Tage (`KALENDER_TAGE`, `date_range_end`; der Test am 22.12.2026 gab 121 Tage), und
**Hin- und Rückflüge** einer Länge (eine Diagonale der Tabelle Hinflug × Rückflug; in der Runde 14, 10, 21, 7, 28,
14, 17 und 12 Nächte, `ZYKLUS`). Hin- und Rückflug-Kalender zählen halb so alt (`RUND_GEWICHT`): die einfachen
Flüge kommen etwa doppelt so oft. Bei 11 Flughäfen und 4 Suchen am Tag sind die einfachen Flüge eines Flughafens
etwa eine Woche alt, die Seite zeigt Preise bis 15 Tage (`__main__.FLUG_FENSTER`) mit ihrem Alter. Waren die
letzten zwei Kalender einer Art leer (München am 20.12.2026: „Fully empty“), pausiert sie drei Wochen.

**Jede Reise hat einen Preis:** Die Seite rechnet für jedes Paar aus Hin- und Rückflugtag (1 bis 120 Tage) den
günstigsten einfachen Flug hin plus den günstigsten zurück (`kombi`, `optionen`), ab einem Land auch hin ab dem
einen Flughafen und zurück zum anderen. Sie steht neben dem gespeicherten Hin- und Rückflug-Ticket; das
günstigere zählt. Zwei Einzelflüge sind als solche markiert („2 einzelne Flüge“, „2 Flüge“ in der Tabelle) und
haben je einen Knopf zum Buchen. Dazu sagt die Karte, wie viel ein Ticket hin und zurück dort, wo wir beides
kennen, im Mittel günstiger war (`TICKET_WENIGER`; Frankfurt am 22.12.2026: 21 %), mit dem Link „Als ein
Ticket prüfen“. Der Kalender zeigt für genau die gesuchte Länge den Preis je Abflugtag, die Liste zuerst die
Preise für genau die gesuchten Tage (je Flughafen), dann günstigere Tage um sie herum (je bis 3 Tage).
Ein Lauf von Hand (`fluege`, Eingabe `anzahl`) darf Suchen späterer Tage vorziehen (`--vorziehen`), jeder
spätere Tag behält mindestens 6 (`kontingent.MIN_TAG`).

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
python -m fairstay seite --straende straende.json --getrennt  # wie auf Pages (Daten in daten.json, nur über http)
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
- Fotos: Die Seite zeigt keine Fotos der Unterkünfte, nur gezeichnete Bilder je Gegend. Das Einbinden der
  Vorschaubilder von Google und Tripadvisor ist eingebaut, aber abgeschaltet (`seite.FREMDE_FOTOS`), weil
  nicht geklärt ist, ob die Anbieter und die Gastgeber (Urheberrecht) das erlauben.
