# Ziel: den Bali-Urlaub von A bis Z auf einer Seite planen

Stand 20.12.2026 nachts. Was die Seite können muss, was davon da ist und was es braucht. Markierung wie in
`CLAUDE.md`: **[Nutzer]** nur der Betreiber, **[Session]** baut eine Session, **[Daten]** braucht Läufe.
**da** = gebaut und geprüft, **offen** = noch nicht gebaut.

Der Weg eines Gastes: *Wann fahre ich? → Flug → Unterkunft (oft zwei oder drei Orte) → Transfer → was mache ich
dort? → Einreise und Vorbereitung → Überblick und Kosten → buchen.* Jeder Schritt endet bei einem Anbieter, der
wirklich bucht; FairStay sagt vorher ehrlich, ob der Preis gut ist.

## 1. Reisezeit und Daten

| Kann | Stand |
|---|---|
| Wetter je Monat (Trocken- und Regenzeit), Ferien und Feiertage auf Bali (Nyepi: ein Tag alles zu, auch der Flughafen) | da: Reisezeit je Monat im Reiseplan, Nyepi mit Warnung bei Flug oder Wechsel an dem Tag |
| Günstige Reisetage sehen: Flugpreise je Tag im Kalender | da (Kalender mit Preisen je Tag) |
| Hin- und Rückflug zusammen sehen: welche Kombination ist am günstigsten | da: Tabelle Hinflug × Rückflug (7 × 7 Tage) und günstigste Termine |

## 2. Flug

| Kann | Stand |
|---|---|
| Abflughafen, Daten, Reisende, Klasse wählen | da |
| Günstigste Kombination aus Hin- und Rückflug (Tabelle) | da: aus gespeicherten Preisen; live für ±3 Tage mit Travelpayouts (`/matrix`, **[Nutzer]** A4, L1) |
| Die besten Flüge mit Airline, Zeiten, Dauer, Umstiegen | live mit Travelpayouts (Aviasales-Tarife); **[Nutzer]** A4 Token, L1 Vermittler |
| Bis zur Buchung: Link öffnet genau diese Reise mit allen Reisenden | da für Google Flights, Skyscanner, Aviasales; Aviasales-Tarif öffnet den einzelnen Flug (mit Token) |
| Preisbewertung (fair, gut, teuer) | da, Schwellen **[Daten]** C16 |
| Mehr Abflughäfen | **[Session]** C20; ohne SerpApi-Budget nur über Travelpayouts (live, jeder Flughafen) |
| Preis-Alarm | offen **[Session]** E24 (RSS oder Mail über Partner) |

## 3. Unterkunft

| Kann | Stand |
|---|---|
| Alle Unterkünfte einer Gegend, nicht nur die 100 besten | da: ganze Tripadvisor-Liste je Gegend als Katalog (Canggu allein über 1.200), verschachtelte Listen aufgelöst; Preise 500 je Lauf reihum |
| Alle Gegenden von Bali | da: 37 in sieben Inselteilen (`fairstay/gegenden.py`), Schlüssel per Diagnose-Lauf geprüft; die neuen füllen sich mit dem nächsten Xotelo-Lauf |
| Preise für genau die Daten und Gäste | gespeichert viermal am Tag; live mit Vermittler **[Nutzer]** L1 |
| Fotos, Bewertung, Lage, Strand, Pool, Frühstück, Karte | da (Fotos nach Zustimmung, Rechte **[Nutzer]** E26) |
| Ehrliche Preisbewertung gegen ähnliche Unterkünfte | da |
| Airbnb | da: Suche bei Airbnb mit Gegend, Daten, Gästen, Schlafzimmern, Pool, Budget; je Villa „ähnliche Villen“ (keine erlaubte Preisquelle, siehe README) |
| Bedarf filtern: Schlafzimmer, Pool, Strand, Budget, Note, Frühstück | da |
| Mehrere Orte nacheinander (z. B. 5 Nächte Ubud, 7 Nächte Canggu) | da: „Meine Reise“ mit beliebig vielen Aufenthalten (höchstens 12), Lücken und Überschneidungen |

## 4. Transfer und unterwegs

| Kann | Stand |
|---|---|
| Flughafen → Gegend: Fahrzeit und Richtpreis, Fahrer vorbuchen oder Grab/Gojek | da: Richtwert je Fahrt (Zeit und Preis aus der Entfernung) und Route bei Google Maps; Fahrer vorbuchen offen (Partner) |
| Zwischen den Orten, Fähren nach Nusa Penida / Gilis | da: Richtwerte (Schnellboot über Sanur); Buchungslinks **[Nutzer]** Partnerprogramme F28 |
| Roller, Fahrer pro Tag | Hinweise |

## 5. Erleben

| Kann | Stand |
|---|---|
| Je Gegend: was man dort macht (Surfen, Tempel, Reisterrassen, Tauchen) | da: Kurztext je Gegend und im Reiseplan Links zu Sehenswertem (Google Maps) und Touren (GetYourGuide) |
| Restaurants, Beach Clubs | Link zur Suche bei Google Maps je Gegend; eigene Liste offen (Quelle: OpenStreetMap/Overture wie bei den Stränden) |

## 6. Einreise und Vorbereitung

| Kann | Stand |
|---|---|
| Reisepass, Visum bei Ankunft oder online, Touristenabgabe, Ankunftserklärung | da: Checkliste mit Links zu den amtlichen Seiten (keine eigenen Beträge, die ändern sich) |
| Versicherung, Impfungen, Geld, Strom, Mobilfunk | da: Checkliste |

## 7. Überblick, Kosten, teilen

| Kann | Stand |
|---|---|
| Merken: Flug und Unterkünfte in „Meine Reise“ | da, im Browser gespeichert |
| Gesamtkosten: Flug für alle, Unterkünfte, Transfer, Abgaben, Tagesbudget | da (Abgaben als Link, ohne Beträge) |
| Teilen per Link, in den Kalender eintragen (.ics) | da |
| Konto, Sync zwischen Geräten | offen (bräuchte einen Server) |

## 8. Betrieb und Vertrauen

| Kann | Stand |
|---|---|
| Impressum, Datenschutz | **[Nutzer]** F29, dringend seit die Seite öffentlich ist |
| Partnerprogramme (Booking.com, Travelpayouts, Touren) — verdient Geld, Preis bleibt gleich | **[Nutzer]** F28, A4 |
| Englische Fassung, Suchmaschinen | **[Session]** E23, E25 |

## Was am meisten fehlt und nur der Betreiber freischalten kann

1. **Travelpayouts** (kostenlos, A4): echte Flüge mit Zeiten, Airlines und Buchungslink, jeder Abflughafen,
   Kalender Hin × Rück live. Ohne Token zeigt die Seite nur, was Google Flights' Preiskalender über SerpApi
   (2 Suchen am Tag) liefert.
2. **Cloudflare** (kostenlos, L1): Preise für genau die gewählten Daten, statt Richtwerten.
3. **Impressum und Datenschutz** (F29) und die Frage der Fotos (E26), bevor die Seite beworben wird.
