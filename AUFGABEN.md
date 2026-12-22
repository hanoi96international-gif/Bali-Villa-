# Aufgaben bis „fertig“

Stand 21.12.2026 morgens, nach dem ersten Lauf mit allen 37 Gegenden. Diese Liste ist die Reihenfolge der Arbeit:
oben zuerst. Erledigtes wird abgehakt, nicht gelöscht. Es gilt die Vorgabe des Betreibers: **nichts Verbotenes,
alles kostenlos, keine weiteren Konten** (nur GitHub und der vorhandene Gratiszugang bei SerpApi; Quellen ohne
Konto wie Xotelo und OpenStreetMap).

## Was der Lauf vom 21.12.2026 zeigt

- Katalog: 5.264 Unterkünfte in 37 Gegenden (Tripadvisor ab 4,0 von 5), 358 neue Preise je Xotelo-Lauf, Lauf mit
  allen Gegenden 48 Minuten. Google Hotels: 166 Unterkünfte, 72 Angebote je Tag.
- **1.003 von 1.278 Angeboten ohne Bewertung**, davon 766, weil die Hotelklasse fehlt: Keines der 2.224
  Tripadvisor-Hotels hat eine bekannte Klasse (Tripadvisors Liste nennt sie nicht, Google kennt nur die wenigen
  Hotels aus seinen Suchen).
- **Die meisten Preise passen nicht zu den gewählten Daten:** gespeichert sind nur Anreisen 1, 3 und 7 Tage nach
  dem Lauf (20.–24.12.); wer im Januar sucht, sieht „Richtwert, für andere Daten gesehen“.
- **Flugsuche abgestürzt** (`UnboundLocalError: runde`): seit 20.12. keine neuen Flugpreise. Der Schritt galt
  trotzdem als grün. Die Tabelle Hinflug × Rückflug ist fast leer (nur Reisen zu 14 Tagen ab Frankfurt).
- 97 Unterkünfte liegen nach ihren Koordinaten weit außerhalb ihrer Gegend.
- Seite: 2,2 MB (gzip 340 KB), keine JS-Fehler; alle Karten haben dieselben gezeichneten Bilder.

## Der Reihe nach

### Grundlagen und Fehler

- [x] 1. Flugsuche reparieren (`runde` gehört nur zu Xotelo), Test über `main`; der Schritt „Lauf prüfen“ meldet
  abgestürzte Schritte, statt sie grün zu zeigen.
- [x] 2. Tests im Workflow, bevor die Seite gebaut wird: kaputter Code geht nicht mehr online.
- [x] 3. Preis-Alarm als Feed (`alarm.xml`, je Gegend `alarm/<gegend>.xml`): Top-Deals und sehr gute Preise,
  abonnierbar in jedem Feed-Reader, ohne Konto; Link auf der Seite.

### Preise für die eigenen Reisedaten

- [x] 4. Anreisen weiter in die Zukunft verteilen (Planungshorizont: 1 Tag bis 3 Monate, auch Wochenenden), damit
  es für typische Reisezeiten echte Preise gibt; je Lauf die Unterkünfte zuerst, die am längsten ohne Preis sind.
- [x] 5. Richtwerte mit Saison umrechnen: aus den gesammelten Preisen je Gegend und Art einen Faktor je Woche
  lernen (Weihnachten, Neujahr, Juli/August) und auf der Karte offen sagen, dass es eine Schätzung ist.

### Bewertung für mehr Unterkünfte

- [x] 6. Bewertung ohne Hotelklasse über den **eigenen Normalpreis**: liegt ein Preis deutlich unter den früheren
  Preisen derselben Unterkunft, ist das eine Aussage, die keine Klasse braucht. *Erledigt:* `modell.eigen_bewerten`
  (Saison herausgerechnet, ab 5 Preisen an 3 Anreisetagen; gut/fair/teuer, nie Deal), Karte und Detailansicht.
  Wirkt erst nach einigen Läufen mit den neuen Anreisetagen.
- [x] 7. Einordnung für alle übrigen: „günstiger als 7 von 10 Pensionen in Ubud für diese Nächte“, getrennt vom
  fairen Preis und ohne „guter Preis“-Siegel. *Erledigt:* auf der Seite aus den gezeigten Preisen (`rangGruppen`,
  `rangAus`), Karte, Detailansicht, Sortierung; Hinweis „zu wenige Vergleiche“ verständlicher.
- [x] 8. Hotelklassen sammeln: Googles Hotelsuchen dorthin lenken, wo die meisten Hotels ohne Klasse sind (im
  heutigen Budget); Tripadvisors Art (Resort, Boutique Hotel, Small Hotel …) als Hinweis. *Erledigt:*
  `serpapi.hotel_ziel` (Gegend mit den meisten offenen Hotels, Klasse und Sortierung reihum, 30 Tage Pause),
  Tabelle `hotelsuche`, gleiche Namen bis 1 km, `Unterkunft.typ` und `seite.typ_wort` auf Karte und Detail.
  **[Daten]** nach einer Woche zählen, wie viele Klassen dazukommen.
- [x] 9. Sterne aus OpenStreetMap (`stars`, frei, ODbL): erst zählen, wie viele es gibt, dann einmal im Monat.
  *Erledigt:* 117 Hotels auf Bali (Geofabrik-Auszug gezählt), `fairstay/sterne.py`, Schritt „Hotelsterne holen“,
  36 Unterkünfte mehr mit Klasse; strenger Namensvergleich, Namensnennung im Fuß.
- [x] 10. Villen ohne Größe (91 Angebote): Schlafzimmer aus Name, Google-Paar oder `kuratiert.json`. *Erledigt,
  soweit es ohne Raten geht:* Namen geben nichts mehr her (Zahlen sind Hausnummern), Google-Paare nennen andere
  Einheiten. 325 der 942 sind Villenanlagen (Name mit „Villas“, „Resort“, „Village“ …): Karte „Villenanlage“,
  eigener Hinweis; Klassen aus Google oder OpenStreetMap machen sie zum Hotel; die übrigen über den eigenen
  Normalpreis (6). Schlafzimmer einzelner Häuser trägt nur `kuratiert.json` nach (**[Nutzer]**, bei Bedarf).
- [x] 11. Die 97 Unterkünfte außerhalb ihrer Gegend prüfen: falsche Zuordnung (`xotelo.zuordnen`) oder falsche
  Koordinaten; Gegend notfalls aus der Lage bestimmen. *Erledigt:* `modell.lage_klaeren` (Name, dann Punkt, sonst
  Punkt verwerfen; Lombok raus): 73 verlegt, 21 Punkte verworfen, 3 auf Lombok.

### Buchen

- [x] 12. Je Buchungsseite ein Link mit Unterkunft, Daten und Gästen (Agoda, Booking.com, Expedia, Hotels.com,
  Trip.com): normale Suchlinks, kein Auslesen. Heute führen Xotelo-Preise nur zu Tripadvisor. *Erledigt:*
  `links.seitenSuche`, Lupe je Preis in der Detailansicht, Agoda unter „Auch ansehen“; am Handy prüfen (N2).

### Flüge

- [x] 13. Flugsuchen im SerpApi-Budget neu planen: Reiselängen reihum (7–21 Nächte), damit sich die Tabelle
  Hinflug × Rückflug füllt; München (leer) klären; das Restkontingent bei SerpApi im Lauf abfragen und nie
  überziehen. *Erledigt:* `fairstay/kontingent.py` liest vor jedem Schritt mit Suchen die freien Suchen
  (kostenlos, nur Zahlen gespeichert) und verteilt sie bis zur Erneuerung; reicht es nicht, bekommt jeder Schritt
  seinen Teil, und „Lauf prüfen“ warnt nur. Flugsuchen: die am längsten nicht gefragten Flughäfen, je Flughafen
  die Längen 14, 10, 21, 7, 14, 17, 12; zwei leere Kalender in Folge (München) → drei Wochen Pause.
  **[Daten]** Nach dem ersten Lauf ansehen: Zeile „SerpApi: … Suchen frei“ im Protokoll, Tag der Erneuerung.
- [x] 14. Flug-Reiter ehrlich: eigener Stand der Flugpreise statt „Preise von heute“, leere Zellen der Tabelle
  führen direkt zum Anbieter mit genau diesen Daten. *Erledigt:* Stand je Abflughafen (Zeile oben, Kalender,
  Tabelle, Termine), ab 2 Tagen mit Hinweis; Zellen ohne Preis sind Links zu Google Flights mit genau diesen
  Daten und Reisenden und wählen das Paar zugleich aus.
- [x] 14d. Jeder Zeitraum (Nutzer, 22.12.2026: „Es müssen alle Zeiträume abrufbar sein egal ob 1 Tag oder 31 / Es
  fehlen so viele Preise“): einfache Flüge hin und zurück je Flughafen (SerpApi `type` 2, 120 Tage, 121 Preise je
  Suche), auf der Seite zu jedem Paar von Tagen zusammengerechnet; 4 Flugsuchen am Tag, Aviasales (wenn das Token
  da ist) mit einfachen Flügen und auch in den Xotelo-Läufen. Geprüft mit echten Daten: 1, 14, 28, 31 Nächte und
  nur Hinflug haben Preise, die Tabelle hat keine leeren Felder mehr.
- [x] 14c. Längere Reisen (Nutzer, 22.12.2026: „Es werden immer nur maximal 2 Wochen angezeigt“): gespeichert waren
  fast nur Kalender zu 14 Nächten. *Erledigt:* 3 statt 2 Flugsuchen am Tag (1 statt 2 Prüfungen), 28 Nächte in
  `ZYKLUS`, `fluege --laenge` (Eingabe `laenge` beim Modus `fluege`), Aviasales bis 60 Nächte. Die Liste zeigt
  zuerst Preise für genau die gesuchten Daten; sonst steht das oben, und ähnliche Reisen nennen ihren Unterschied
  („2 Tage später · 14 statt 28 Nächte“, „Diese Daten wählen“).
- [x] 14b. Flüge ohne Zwischenschritt (Wunsch des Nutzers, 22.12.2026, mit Bildschirmfotos): nach „Flüge
  vergleichen“ sofort die günstigsten Flüge als Liste, mit Sortierung und Filtern (Flughafen, Reiselänge,
  Höchstpreis); Anbieter-Knöpfe ans Ende. Amsterdam, Stuttgart, Köln und Genf neu in `ABFLUG` (11 Flughäfen
  reihum, jeder etwa alle 5–6 Tage). Gespeichert sind nur Preise von Google Flights: weitere Quellen nur mit
  Konto (unten).
- [x] 14a. Abflug aus einem ganzen Land (Wunsch des Nutzers, 22.12.2026: „ein Land eingeben … die günstigsten
  Flüge aus allen Städten“). *Erledigt:* `fluege.LAENDER` und `LAND`, Genf neu; die Auswahl beginnt mit
  „Deutschland: alle 7 Flughäfen“ und „Schweiz“, Standard ist das Land des Flughafens mit den meisten Preisen.
  Kalender, Tabelle, günstigste Termine und Karten nehmen je Tag den günstigsten Flughafen und nennen ihn („ab
  München“, Kürzel in der Tabelle); Google Flights bekommt alle Flughäfen des Landes, Skyscanner das Land („de“),
  Aviasales den am günstigsten gesehenen. Gesammelt werden weiter die Flughäfen in `ABFLUG` reihum (heute Preise ab
  Frankfurt, München, Berlin). **[Nutzer]** Am Handy prüfen, ob Google Flights alle Flughäfen übernimmt.

### Urlaub von A bis Z

- [x] 15. Sehenswertes je Gegend aus OpenStreetMap/Overture (Tempel, Wasserfälle, Aussichtspunkte, Strände,
  Märkte): Liste und Karte, im Reiseplan „in der Nähe“, mit Route bei Google Maps. *Erledigt:* 710 Orte aus
  OpenStreetMap (einmal im Monat), Liste der Insel und je Gegend mit Knöpfen je Art, „In der Nähe“ in der
  Detailansicht (Route von der Unterkunft, Punkte auf der kleinen Karte) und im Reiseplan; Wikipedia und Touren
  verlinkt. Strände stehen schon an jeder Unterkunft (Gehminuten).
- [x] 16. Ratgeber je Gegend: für wen sie passt (Surfen, Familie, Ruhe, Nachtleben), Fahrzeit vom Flughafen,
  beste Monate. *Erledigt:* alle 37 Gegenden mit neun Interessen, besten Monaten und Hinweisen; Finder „Was ist
  dir wichtig?“, Fahrzeit auf jeder Kachel, Ratgeber-Karte über den Unterkünften (mit mittlerem Preis und
  Strandnähe aus den eigenen Daten), Hinweis im Reiseplan.
- [x] 17. Reiseplan drucken oder als PDF speichern, Packliste, Kosten vor Ort auch in Rupiah (Referenzkurs der EZB,
  frei). *Erledigt:* Knopf „Drucken oder PDF“ mit eigener Druckansicht; Packliste nach Gegenden, Monaten und
  Reisenden; Kurs der EZB einmal am Tag, Tagesbudget in Rupiah, Umrechner und Tabelle.
  **[Daten]** Nach dem nächsten Lauf ansehen: Zeile „Kurs: 1 € = … IDR“ im Schritt „Wechselkurs holen“.

### Aussehen und Bedienung

- [x] 18. Freie Fotos je Gegend (Wikimedia Commons, mit Lizenz und Namensnennung, auf der eigenen Seite
  gespeichert, keine fremden Server) statt überall derselben Zeichnung. *Erledigt:* `fairstay/bilder.py`, einmal
  im Monat; Kacheln und Ratgeber mit Foto und Nachweis, „Bildnachweise“ im Fuß.
  **[Daten]** Nach dem ersten Lauf die gewählten Bilder im Protokoll ansehen („Bild <gegend>: …“) und
  unpassende über `bilder.TITEL` ersetzen.
- [x] 19. Ladezeit: Katalog als eigene Datei nachladen; Lighthouse am Handy messen. *Erledigt:* `--getrennt`
  (`daten.json` mit Prüfsumme und `preload`), nichts springt beim Laden, Preise je Suche nur einmal gerechnet;
  Lighthouse Leistung 86 → 93, erster Inhalt 2,5 → 1,1 s (README „Website“).
- [x] 20. Barrierefreiheit: Prüfung mit axe/Lighthouse, Tastatur, Kontraste, Texte für Screenreader. *Erledigt:*
  axe (WCAG 2.1 AA und Best Practice) ohne Befund auf Start, Gegend, Detail, Kalender, Gäste, Filter, Flüge und
  Reise; Lighthouse Barrierefreiheit 96 → 100 (README „Website“).
- [x] 21. Filter und Sortierung: Art, Bewertung ab, Frühstück, für Familien, nach Strandnähe; die Standarddaten
  nicht fest auf Weihnachten. *Erledigt:* Bewertung ab 4,0/4,5/4,8, „Für Familien“ (Googles „Kid-friendly“, neu
  `Unterkunft.kinderfreundlich`, oder ganze Villa ab 2 Schlafzimmern), Frühstück und Kinder auch vom Google-Partner
  einer Tripadvisor-Unterkunft; Art, Strand und Sortierung gab es schon. Die letzte Suche (Daten, Gäste, Flug)
  bleibt im Browser, ein Link mit Suche geht vor. **[Daten]** Wie viele Unterkünfte „kf“ tragen, zeigt sich erst
  mit neuen Google-Antworten.

### Reichweite und Betrieb

- [x] 21a. Preise frischer (Wunsch des Nutzers, 22.12.2026: „auf die Minute genau aktuell“). *Erledigt:* Modus
  `frisch` alle 30 Minuten (0 Suchen): die Angebote, die die Seite zuerst zeigt, neu bei Xotelo für ihre Daten;
  jede Karte zeigt „gesehen vor n Min.“ und zählt weiter, oben das Alter der Abfrage. Vorher waren die
  Xotelo-Preise im Mittel 17 Stunden alt, die Top-Deals bis 38 Stunden. Auf die Minute genau für jede Unterkunft
  und beliebige Daten ginge nur mit einer Abfrage aus dem Browser (siehe unten „Unter der Vorgabe nicht möglich“).
  **[Daten]** Nach einem Tag: Laufzeit je Auffrischung, wie viele ausfallen, Alter der Top-Deals.

- [ ] 22. Englische Fassung. *Plan:* `fairstay/englisch.py` mit Paaren Deutsch → Englisch für die Vorlage (längste
  zuerst, kurze Wörter mit Anführungszeichen als Kontext) und für Daten (Texte der Gegenden, Inselteile, Ratgeber,
  Hinweise von `modell.ohne_vergleich`, Korrekturen, Flughäfen, Quellen); `de-DE` → `en-GB`, in `links.js` `hl=en`
  und `en-gb`; Bau nach `ausgabe/en/` mit eigener `daten.json`, Fotos aus `../bilder/`; Sprachwahl im Kopf, die
  die Suche behält, `hreflang`; Test: im Ergebnis bleibt kein deutsches Wort.
- [ ] 23. Xotelos Preis-Kalender (`/heatmap`) prüfen: günstige und teure Tage je Unterkunft.
- [ ] 24. Betrieb: Größe von `daten`, Laufzeiten, Doku (README, `ZIEL.md`, `CLAUDE.md`) aktuell halten.

## Nur der Betreiber

- [ ] N1. Impressum: Name, Anschrift und Kontakt als Repository-Variable `FAIRSTAY_IMPRESSUM` eintragen (*Settings
  → Secrets and variables → Actions → Variables*, eine Angabe je Zeile).
- [ ] N2. Am Handy einmal antippen: Booking.com, Agoda, Expedia, Hotels.com, Trip.com (Lupe in der
  Detailansicht), Airbnb, Google Flights, Skyscanner, Aviasales, Google Maps,
  GetYourGuide. Stehen dort die richtigen Daten und Personen?
- [ ] N3. Vor einem kommerziellen Start Xotelo fragen, ob die Nutzung so in Ordnung ist.
- [ ] N4. Entscheiden, wann Suchmaschinen die Seite finden dürfen (heute `noindex`).

## Unter der Vorgabe nicht möglich

- Live-Preise in der Seite: Der Browser darf Xotelo nicht direkt fragen; ein Vermittler bräuchte ein Konto.
  Den Preis im Moment zeigt der Anbieter hinter dem Knopf.
- Preise von Airbnb (keine Schnittstelle, Auslesen verboten), Fotos der Unterkünfte (Rechte), Flugdaten über das
  Gratis-Kontingent von SerpApi hinaus (250 Suchen im Monat für Hotels und Flüge zusammen).
