"""The price alarm feeds (fairstay/feed.py) and their link on the page."""
import json
from datetime import date, datetime
from xml.etree import ElementTree as ET

from fairstay import feed, seite
from fairstay.fluege import Flug, FlugBewertung, FlugErgebnis
from fairstay.modell import Angebot, Bewertung, Ergebnis, FairerPreis, Unterkunft

A = "{http://www.w3.org/2005/Atom}"
ADRESSE = "https://beispiel.github.io/Bali-Villa-/"
HEUTE = date(2027, 1, 10)
STAND = datetime(2027, 1, 10, 1, 30)


def _e(uid, name, gegend, stufe, preis, anreise=date(2027, 1, 20), quelle="xotelo", verfuegbar=None):
    u = Unterkunft(uid, name, gegend, "hotel", sterne=4)
    a = Angebot(uid, anreise, 3, {"Agoda": preis}, STAND, quelle=quelle, verfuegbar=verfuegbar)
    b = Bewertung(stufe, "Agoda", preis, FairerPreis(preis * 1.4, preis * 1.4, [], []), None, 0.29, None)
    return Ergebnis(u, a, b, [])


def _flug(stufe, hin=date(2027, 2, 1)):
    f = Flug("FRA", "DPS", hin, date(2027, 2, 15), 640, STAND, quelle="google")
    return FlugErgebnis(f, FlugBewertung(stufe, 640, None, None, 0.25, None), [])


def test_feeds_nur_gute_preise_ab_heute(tmp_path):
    ergebnisse = [
        _e("ta-1", "Ubud Garden\x07 Hotel", "ubud", "sehr_gut", 40),
        _e("ta-1", "Ubud Garden Hotel", "ubud", "top", 38, anreise=date(2027, 1, 22)),  # the same stay: one entry
        _e("ta-2", "Old Deal", "ubud", "top", 30, anreise=date(2027, 1, 5)),  # arrival in the past
        _e("g-3", "Booked Out", "canggu", "top", 50, quelle="google", verfuegbar=False),
        _e("ta-4", "Fair Place", "canggu", "fair", 60),
        _e("g-5", "Canggu <Villa> & Co", "canggu", "sehr_gut", 90, quelle="google"),
    ]
    n = feed.schreiben(tmp_path, ADRESSE, ergebnisse, [_flug("sehr_gut"), _flug("gut", date(2027, 2, 2))], STAND,
                       HEUTE)
    assert n == 3  # Ubud Garden (top), the villa, the flight
    wurzel = ET.parse(tmp_path / "alarm.xml").getroot()
    assert wurzel.tag == A + "feed" and wurzel.find(A + "updated").text == "2027-01-10T01:30:00Z"
    eintraege = wurzel.findall(A + "entry")
    titel = [x.find(A + "title").text for x in eintraege]
    assert titel[0] == "Top-Deal: Ubud Garden Hotel (Ubud)"  # control character gone, top deals first
    assert "Sehr guter Preis: Canggu <Villa> & Co (Canggu)" in titel
    assert "Sehr guter Preis: Flug Frankfurt → Bali" in titel
    for x in eintraege:
        assert x.find(A + "link").get("href").startswith(ADRESSE + "?")
        assert x.find(A + "id").text.startswith(ADRESSE + "#")
    ubud = next(x for x in eintraege if "Ubud" in x.find(A + "title").text)
    assert "an=2027-01-22" in ubud.find(A + "link").get("href") and "gegend=ubud" in ubud.find(A + "link").get("href")
    # TripAdvisor's rates come without tax: the feed names the price as the page does (38 € + 21 %)
    assert ubud.find(A + "summary").text.startswith("46 € pro Nacht bei Agoda (mit etwa 21 %")
    # one feed per area, with its stays only
    canggu = ET.parse(tmp_path / "alarm" / "canggu.xml").getroot().findall(A + "entry")
    assert [x.find(A + "title").text for x in canggu] == ["Sehr guter Preis: Canggu <Villa> & Co (Canggu)"]
    assert (tmp_path / "alarm" / "amed.xml").exists()  # every area, also without entries
    assert b"&lt;Villa&gt; &amp; Co" in (tmp_path / "alarm.xml").read_bytes()


def test_ohne_oeffentliche_adresse_kein_feed(tmp_path):
    assert feed.schreiben(tmp_path, "http://unsicher.example/", [], [], STAND, HEUTE) == 0
    assert not (tmp_path / "alarm.xml").exists()


def test_adresse_pruefen():
    assert seite.adresse_pruefen("https://Beispiel.github.io/Bali-Villa-") == "https://beispiel.github.io/Bali-Villa-/"
    assert seite.adresse_pruefen("https://beispiel.github.io/") == "https://beispiel.github.io/"
    for falsch in ["", "http://beispiel.github.io/", "https://x.io/?a=1", "javascript:alert(1)", "https:///pfad"]:
        assert seite.adresse_pruefen(falsch) == ""


def test_seite_verlinkt_den_feed():
    def daten(html):
        return json.loads(html.split('<script id="daten" type="application/json">')[1].split("</script>")[0])
    mit = seite.bauen([], STAND, False, adresse='https://beispiel.github.io/a"b/')
    assert daten(mit)["alarm"] == 'https://beispiel.github.io/a"b/'
    assert '<link rel="alternate" type="application/atom+xml" title="FairStay Bali · Preis-Alarm" ' \
           'href="https://beispiel.github.io/a&quot;b/alarm.xml">' in mit
    ohne = seite.bauen([], STAND, False)
    assert daten(ohne)["alarm"] == "" and "application/atom+xml" not in ohne and "{{ALARM}}" not in ohne


def test_saison_index():
    """Per arrival day the median of each stay's price against its own median, from SAISON_MIN stays."""
    angebote = []
    tage = [date(2027, 1, 5), date(2027, 1, 12), date(2027, 1, 19)]
    for i in range(seite.SAISON_MIN):
        for tag, faktor in zip(tage, (1.0, 1.2, 0.9)):
            preis = (40 + i) * faktor
            angebote.append(Angebot(f"ta-{i}", tag, 3, {"Agoda": preis, "Trip.com": preis * 1.1}, STAND, quelle="xotelo"))
    # a stay with two arrivals only, and one with other nights: not counted
    angebote += [Angebot("ta-x", tage[0], 3, {"Agoda": 500}, STAND), Angebot("ta-x", tage[1], 3, {"Agoda": 900}, STAND),
                 Angebot("ta-y", tage[0], 5, {"Agoda": 999}, STAND)]
    index = dict(seite.saison_index(angebote))
    assert index == {"2027-01-05": 1.0, "2027-01-12": 1.2, "2027-01-19": 0.9}
    # an outlier site (far below all others) does not count, like in the rating
    a = Angebot("ta-0", tage[0], 3, {"Vio": 10, "Agoda": 40, "Trip.com": 41}, STAND)
    assert seite._nachtpreis(a) == 40
    assert seite.saison_index(angebote[:5]) == []  # too few stays: no season, the page shows prices as seen
