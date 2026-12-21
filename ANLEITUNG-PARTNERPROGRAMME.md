# Anleitung: Partnerprogramme für echte Fotos, Preise und Provision

Stand 21.12.2026. Entscheidung des Betreibers: Für echte Fotos der Unterkünfte darf FairStay ein kostenloses
Partnerkonto nutzen (Ausnahme von der Regel „keine weiteren Konten“).

## Warum zwei Anmeldungen und nicht eine

Eine einzige Anmeldung für alle Buchungsseiten **mit Fotos** gibt es nicht. Jede große Buchungsseite gibt ihre
Fotos und Preise nur ihren eigenen, direkt angemeldeten Partnern:

| Anmeldung | Was FairStay damit bekommt | Was nicht |
|---|---|---|
| **1. Agoda Partners** (direkt bei Agoda) | Echte Fotos der Unterkünfte (bis 20 je Haus), Preise für beliebige Reisedaten über eine Schnittstelle, Provision auf Agoda-Buchungen. Agoda ist in Asien und auf Bali sehr stark. | Fotos und Preise anderer Seiten |
| **2. Travelpayouts** (ein Konto für viele Marken) | Partnerlinks mit Provision für Booking.com, Expedia, Trip.com, Agoda und weitere; dazu die Flugdaten von Aviasales (Preise für beliebige Daten, Airline, Umstiege), Touren und Transfers. | Keine Fotos und keine Hotelpreise: Die Hotel-Schnittstelle von Travelpayouts (Hotellook) wurde im Oktober 2025 eingestellt. |

Mit beiden zusammen ist alles abgedeckt, was legal geht. **Airbnb** bietet kein Partnerprogramm mit Fotos oder
Preisen an; dort bleibt es bei Airbnbs eigener Suche mit deinen Filtern.

## Vorher: Impressum eintragen (5 Minuten, Pflicht)

Mit Partnerlinks ist die Seite geschäftlich: Ein Impressum ist Pflicht, und die Partnerprogramme prüfen die
Seite vor der Freischaltung.

1. github.com → Repository **Bali-Villa-** → **Settings** → **Secrets and variables** → **Actions**.
2. Reiter **Variables** → **New repository variable**.
3. Name: `FAIRSTAY_IMPRESSUM`. Wert: eine Angabe je Zeile, zum Beispiel
   ```
   Vorname Nachname
   Straße Nr.
   PLZ Ort
   E-Mail: kontakt@beispiel.de
   ```
4. **Add variable**. Beim nächsten Lauf steht es auf der Seite unter „Impressum“. Nie in den Code oder den Chat
   schreiben: das Repository ist öffentlich.

## Schritt 1: Agoda Partners

1. **partners.agoda.com** öffnen → **Sign up** (Registrieren).
2. Formular ausfüllen:
   - Website: `https://hanoi96international-gif.github.io/Bali-Villa-/`
   - Art der Website: Preisvergleich / Reise-Inhalte
   - Beschreibung (Vorschlag): *„FairStay Bali compares prices of villas, hotels and guesthouses on Bali and
     tells travellers whether a price is fair, with links to book.“*
3. Die **Affiliate-Vereinbarung** lesen und zustimmen. Darin stehen die Regeln, wie Fotos und Preise gezeigt
   werden dürfen; ich halte mich beim Einbauen daran.
4. Auf die Freischaltung warten (meist einige Tage, per E-Mail).
5. Nach der Freischaltung im Partner-Portal die **Site ID** (auch „CID“) notieren.
6. **Schnittstelle und Hotel-Datei anfragen:** Im Portal (oder über das Entwickler-Portal von Agoda, Anfrage mit
   „Partnership Type: Agoda Affiliate“) um Zugang bitten. Textvorschlag:
   > *Hello, we would like to use the Affiliate (Long Tail / Search) API and the Hotel Data File with photos for
   > our price comparison of accommodation on Bali. Could you please enable API access for our Site ID and send
   > the API key? Thank you.*
7. Agoda schickt einen **API-Schlüssel** (oder ein „Client Secret“) per E-Mail.

**In GitHub eintragen** (Settings → Secrets and variables → Actions):

| Wo | Name | Inhalt |
|---|---|---|
| Variables | `AGODA_SITE_ID` | die Site ID (steht ohnehin in jedem Partnerlink) |
| Secrets | `AGODA_API_KEY` | der API-Schlüssel (oder das Client Secret) |
| Secrets | `AGODA_DATEI_URL` | nur falls der Download-Link der Hotel-Datei einen persönlichen Schlüssel enthält |

Secrets: Reiter **Secrets** → **New repository secret**. Schlüssel nie in den Chat oder den Code.

## Schritt 2: Travelpayouts

1. **travelpayouts.com** öffnen → **Registrieren** (E-Mail genügt).
2. Ein **Projekt** anlegen: Website wie oben, Thema Reisen.
3. Im Katalog den Programmen **beitreten**: Aviasales (Flüge), Booking.com, Expedia, Trip.com, dazu nach Wunsch
   Touren (z. B. GetYourGuide oder Klook) und Transfers. Manche Programme prüfen die Seite erst.
4. Im Profil den **API-Token** und den **Marker** (die Partnernummer) kopieren.

**In GitHub eintragen:**

| Wo | Name | Inhalt |
|---|---|---|
| Secrets | `TRAVELPAYOUTS_TOKEN` | der API-Token |
| Variables | `FAIRSTAY_TP_MARKER` | der Marker |

## Schritt 3: Mir Bescheid geben

Schreib im Chat nur, **was** eingetragen ist (zum Beispiel „Agoda und Travelpayouts sind eingetragen“), nie die
Schlüssel selbst. Dann baue ich ein und prüfe mit einem Lauf:

- echte Fotos der Unterkünfte aus Agodas Hotel-Datei, abgeglichen über Name und Lage, auf Karten und in der
  Detailansicht (bis dahin: freie Fotos der Gegend);
- Agoda-Preise für die Reisedaten, mehrmals am Tag in GitHub Actions, neben den Preisen der anderen Seiten;
- Flüge mit Airline, Zeiten und Umstiegen aus Aviasales direkt auf der Seite;
- alle Links als Partnerlinks, auf der Seite als „Partnerlink“ gekennzeichnet; die Bewertung bleibt neutral.

## Gut zu wissen

- **Kosten:** Beide Programme sind kostenlos.
- **Steuern:** Provisionen sind Einnahmen. Ob ein Gewerbe nötig ist und wie sie versteuert werden, klärst du am
  besten kurz mit einer Steuerberatung.
- **Kennzeichnung:** In Deutschland müssen Partnerlinks als Werbung erkennbar sein. Das baue ich mit den
  Partnerlinks ein (Hinweis am Link und in den Fragen).
- **Echtzeit:** Auch mit den Partnerkonten fragt die Seite die Preise in GitHub Actions ab, nicht im Browser
  (die Schlüssel dürfen nicht öffentlich werden). Wirklich live für jeden Besucher bräuchte zusätzlich einen
  kleinen Vermittler mit eigenem Konto (Entscheidung E2 in `AUFGABEN.md`).
