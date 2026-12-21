# Aufgaben bis „fertig“

Stand 21.12.2026 morgens, nach dem ersten Lauf mit allen 37 Gegenden; Analyse vom Abend unten. Diese Liste ist die Reihenfolge der Arbeit:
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

## Analyse vom 21.12.2026 abends: Wünsche des Betreibers und eigene Funde

Wünsche (am Handy geprüft): Gäste-Fenster leer, echte Vorschaubilder, Preise in Echtzeit, Airbnb legal in die
Liste, die besten Flüge direkt auf der Seite statt in fremden Apps, alles nutzerfreundlicher. Bewertet nach der
Vorgabe „nichts Verbotenes, kostenlos, keine weiteren Konten“; was nur mit Konto geht, steht unter
„Entscheidungen des Betreibers“.

**Gäste-Fenster leer (iPhone):** behoben und veröffentlicht (21.12., `cbd38ea`). Safari drückte den Inhalt von
Fenstern ohne feste Höhe auf null; betroffen waren Gäste, Reisende, Filter, Impressum/Datenschutz.

**Echte Vorschaubilder:**
- Fotos der Unterkünfte gehören Gastgebern, Gästen und Buchungsseiten. Sie ohne Erlaubnis zu zeigen, auch
  direkt von Googles oder Tripadvisors Servern geladen, verbieten deren Bedingungen und kann in Deutschland
  Abmahnungen bringen. Deshalb bleibt `seite.FREMDE_FOTOS` aus.
- Legal und ohne Konto: (a) freie Fotos je Gegend von Wikimedia Commons, auf der eigenen Seite gespeichert, mit
  Urheber und Lizenz (Nr. 25, in Arbeit); (b) freie Fotos einzelner großer Anlagen, wo es auf Commons welche
  gibt (Nr. 26); (c) Fotos mit Erlaubnis der Gastgeber (Nr. 27).
- Mit Konto: Schnittstellen der Partnerprogramme (Agoda, Booking.com, Expedia u. a.) liefern Fotos mit
  Nutzungsrecht, siehe E1.

**Preise in Echtzeit:**
- Heute: Xotelo viermal am Tag, jede Unterkunft für einige Anreisetage, Flüge einmal am Tag. Der Browser darf
  Xotelo nicht direkt fragen (kein CORS, geprüft 20.12.); dafür braucht es einen kleinen Vermittler im Netz, und
  alle kostenlosen Anbieter (Cloudflare, Deno, Vercel) verlangen ein Konto. `live/worker.js` ist fertig und
  getestet, siehe E2.
- Ohne Konto am nächsten dran (Nr. 28): die angezeigten Spitzenangebote stündlich nachprüfen (GitHub Actions
  ist für öffentliche Repos ohne Minutengrenze; je Lauf etwa 100 Abfragen bei Xotelo, nicht alle 5.000), das
  Alter jedes Preises nennen und den Knopf „Preis jetzt beim Anbieter prüfen“ (öffnet die Seite mit den Daten)
  in den Vordergrund stellen.

**Airbnb legal in der Liste:**
- Airbnb hat keine offene Schnittstelle und kein offenes Partnerprogramm für Preise; das Auslesen verbieten die
  Bedingungen. Preise von Airbnb gibt es deshalb legal nicht.
- Legal sind: (a) Airbnbs eigene Suche mit allen Wünschen (gebaut); (b) Airbnbs offizielles „Einbetten“
  einzelner Inserate (Teilen → Einbetten: Foto, Titel, Bewertung, Link von Airbnb selbst). Der Betreiber wählt
  Villen von Hand und trägt die Inserat-Nummern in `kuratiert.json` ein; die Seite zeigt sie unter „Villen bei
  Airbnb“, geladen erst nach Zustimmung (Airbnbs Skript, Datenschutz). Ob Airbnb das Einbetten noch anbietet,
  am Handy prüfen (Nr. 29, N5); (c) Gastgeber melden ihre Villa selbst mit Fotos und Link (Nr. 27).

**Flüge direkt auf der Seite:**
- Heute: Preiskalender von Google Flights über SerpApi (Tag und Preis, ohne Airline, Zeiten, Umstiege). Die
  Knöpfe zu Google Flights, Skyscanner und Aviasales öffnen deren Suche.
- Ohne Konto (Nr. 30): je Tag 1 bis 2 SerpApi-Suchen `google_flights` für die günstigsten Termine des Kalenders:
  Airline, Abflug und Ankunft, Dauer, Umstiege, Gepäckhinweis, Preis, direkt als Flugkarten auf der Seite,
  Buchen bei Google Flights mit genau diesem Flug. Begrenzung: 250 Suchen im Monat für alles; beliebige Daten
  jedes Besuchers live geht damit nicht.
- Skyscanner, Kayak, Momondo geben Flugdaten nur an Partner mit Konto: dort bleiben es Links.

**Eigene Funde (Screenshots und Prüfung):**
- Die Kacheln der Gegenden: Text läuft über die gezeichnete Sonne (schlecht lesbar); mit Fotos (Nr. 25) und
  einem dunklen Verlauf unter dem Text beheben.
- Zeile „Preise von gestern, 19:16 Uhr“ bricht am Handy um; kürzer („Preise: gestern 19:16“).
- 2 Erwachsene + 1 Kind ergeben von selbst 2 Hotelzimmer; die meisten Hotels nehmen 2 + 1 in einem Zimmer.
- Seite 2,2 MB (Nr. 19), Barrierefreiheit (Nr. 20), Englisch (Nr. 22): weiter offen.
- Safari: alle Fenster und Abläufe einmal am iPhone durchgehen (N2), weil Chromium solche Fehler nicht zeigt.

### Neu in der Reihe (nach Nr. 14)

- [ ] 25. Freie Fotos je Gegend von Wikimedia Commons (Auswahl von Hand in `bilder.json`, `fairstay/bilder.py`,
  Kacheln, Karten mit Hinweis „Foto der Gegend“, Detail mit Namensnennung, Bildnachweise).
- [ ] 26. Freie Fotos einzelner Anlagen von Commons (Fotos mit Ort nahe der Unterkunft und passendem Namen).
- [ ] 27. „Für Gastgeber“: Gastgeber melden Fotos und Links ihrer Unterkunft mit Erlaubnis (Formular ohne
  Konto, z. B. vorbereitete E-Mail), Einträge in `kuratiert.json`.
- [ ] 28. Spitzenangebote stündlich nachprüfen, Alter jedes Preises überall, „Preis jetzt prüfen“ vorn.
- [ ] 29. Airbnb-Inserate offiziell eingebettet (Auswahl von Hand, nach Zustimmung geladen).
- [ ] 30. Die besten Flüge mit Airline, Zeiten, Dauer und Umstiegen direkt auf der Seite (SerpApi
  `google_flights` für die günstigsten Termine, im Budget).
- [ ] 31. Kleinigkeiten aus den Screenshots: Text auf den Kacheln, Zeile mit dem Stand, Zimmer für Familien.
- [ ] 32. **Agoda anbinden**, sobald die Schlüssel eingetragen sind (N6): Hotel-Datei laden, mit unseren
  Unterkünften über Name und Lage abgleichen, echte Fotos auf Karten und in der Detailansicht (nach Agodas Regeln,
  Datenschutz-Hinweis: die Fotos lädt der Browser von Agoda); Agoda-Preise für die Reisedaten mehrmals am Tag;
  Links mit Site ID, als Partnerlink gekennzeichnet.
- [ ] 33. **Travelpayouts wieder an** (N6): Aviasales-Flugdaten (Code steht, Format am ersten echten Lauf prüfen),
  Partnerlinks für Booking.com, Expedia, Trip.com, Touren; Kennzeichnung und FAQ „Verdient FairStay an den Links?“.

## Entscheidungen des Betreibers

Diese Punkte gehen nur mit einem weiteren, kostenlosen Konto, also gegen die Vorgabe „keine weiteren Konten“
(für E1 und E3 vom Betreiber am 21.12.2026 erlaubt):

- [x] E1. **Partnerprogramm** für echte Fotos: am 21.12.2026 vom Betreiber gewählt. Eine Anmeldung für alle
  Seiten mit Fotos gibt es nicht (jede Buchungsseite gibt Fotos und Preise nur direkten Partnern; Booking.coms
  Schnittstelle nur für betreute Partner; Travelpayouts' Hotel-Schnittstelle Hotellook seit 10/2025 eingestellt).
  Deshalb zwei Anmeldungen: **Agoda Partners** (Fotos, Preise, Provision) und **Travelpayouts** (Partnerlinks für
  Booking.com, Expedia, Trip.com u. a., Flugdaten von Aviasales). Schritte in `ANLEITUNG-PARTNERPROGRAMME.md`.
- [ ] E2. **Live-Vermittler bei Cloudflare** (kostenlos, Konto nötig, Code fertig): Preise von Xotelo für genau
  die Daten und Gäste des Besuchers, höchstens 30 Minuten alt.
- [x] E3. **Flug-Partnerprogramm:** mit E1 erledigt (Travelpayouts mit Aviasales-Flugdaten).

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

### Urlaub von A bis Z

- [x] 15. Sehenswertes je Gegend aus OpenStreetMap/Overture (Tempel, Wasserfälle, Aussichtspunkte, Strände,
  Märkte): Liste und Karte, im Reiseplan „in der Nähe“, mit Route bei Google Maps. *Erledigt (21.12.2026):*
  `fairstay/sehenswert.py` (710 Orte, monatlich), Reihe „Sehenswertes in …“ unter den Gegenden, „In der Nähe“ in
  der Detailansicht (6 Orte mit Gehzeit oder Fahrzeit, Route, Wikipedia), Marken auf der Karte (Stern-Knopf,
  höchstens 14 im Ausschnitt), im Reiseplan je Aufenthalt aufklappbar.
- [ ] 16. Ratgeber je Gegend: für wen sie passt (Surfen, Familie, Ruhe, Nachtleben), Fahrzeit vom Flughafen,
  beste Monate.
- [ ] 17. Reiseplan drucken oder als PDF speichern, Packliste, Kosten vor Ort auch in Rupiah (Referenzkurs der EZB,
  frei).

### Aussehen und Bedienung

- [ ] 18. Freie Fotos je Gegend (Wikimedia Commons, mit Lizenz und Namensnennung, auf der eigenen Seite
  gespeichert, keine fremden Server) statt überall derselben Zeichnung.
- [ ] 19. Ladezeit: Katalog als eigene Datei nachladen; Lighthouse am Handy messen.
- [ ] 20. Barrierefreiheit: Prüfung mit axe/Lighthouse, Tastatur, Kontraste, Texte für Screenreader.
- [ ] 21. Filter und Sortierung: Art, Bewertung ab, Frühstück, für Familien, nach Strandnähe; die Standarddaten
  nicht fest auf Weihnachten.

### Reichweite und Betrieb

- [ ] 22. Englische Fassung.
- [ ] 23. Xotelos Preis-Kalender (`/heatmap`) prüfen: günstige und teure Tage je Unterkunft.
- [ ] 24. Betrieb: Größe von `daten`, Laufzeiten, Doku (README, `ZIEL.md`, `CLAUDE.md`) aktuell halten.

## Nur der Betreiber

- [ ] N6. **Partnerprogramme anmelden** nach `ANLEITUNG-PARTNERPROGRAMME.md`: Agoda Partners und Travelpayouts,
  Schlüssel als GitHub-Secrets, dann im Chat Bescheid geben (ohne Schlüssel). Vorher N1.
- [ ] N1. Impressum: Name, Anschrift und Kontakt als Repository-Variable `FAIRSTAY_IMPRESSUM` eintragen (*Settings
  → Secrets and variables → Actions → Variables*, eine Angabe je Zeile).
- [ ] N2. Am Handy einmal antippen: Booking.com, Agoda, Expedia, Hotels.com, Trip.com (Lupe in der
  Detailansicht), Airbnb, Google Flights, Skyscanner, Aviasales, Google Maps,
  GetYourGuide. Stehen dort die richtigen Daten und Personen?
- [ ] N3. Vor einem kommerziellen Start Xotelo fragen, ob die Nutzung so in Ordnung ist.
- [ ] N4. Entscheiden, wann Suchmaschinen die Seite finden dürfen (heute `noindex`).
- [ ] N5. Bei einem Airbnb-Inserat am Handy „Teilen“ antippen: Gibt es „Einbetten“? (für Nr. 29)

## Unter der Vorgabe nicht möglich

- Live-Preise in der Seite: Der Browser darf Xotelo nicht direkt fragen; ein Vermittler bräuchte ein Konto.
  Den Preis im Moment zeigt der Anbieter hinter dem Knopf.
- Preise von Airbnb (keine Schnittstelle, Auslesen verboten), Fotos der Unterkünfte (Rechte), Flugdaten über das
  Gratis-Kontingent von SerpApi hinaus (250 Suchen im Monat für Hotels und Flüge zusammen).
