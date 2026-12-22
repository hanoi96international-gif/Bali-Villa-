"""All areas of Bali the page knows: name, part of the island, TripAdvisor places, centre and neighbours.

One list for every module: the collectors (TripAdvisor places through Xotelo, names for Google), the model
(neighbours for the comparison group, centre and radius for the plausibility of coordinates) and the page
(filter grouped by part of the island, short texts).

TripAdvisor nests its places: the list of Denpasar holds Sanur, Karangasem holds Amed and Sidemen, Canggu holds
Pererenan (diagnosis runs of 20.12.2026, Xotelo /list). A property belongs to the area whose place stands in
its own TripAdvisor address (Hotel_Review-g<place>-d<id>); see xotelo.zuordnen. Centres are the medians of the
first 100 properties of each list, or the place itself where a list holds a wider area.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Gegend:
    id: str
    name: str
    teil: str
    text: str
    mitte: tuple[float, float]
    ta: tuple[str, ...] = ()  # TripAdvisor places whose lists Xotelo gives
    nachbarn: tuple[str, ...] = ()
    radius_km: float = 15.0  # coordinates farther from the centre are taken for wrong


TEILE = ("Süden", "Bukit-Halbinsel", "Mitte und Berge", "Osten", "Norden", "Westen", "Inseln")

GEGENDEN = (
    # --- the south: from Seseh to Sanur
    Gegend("canggu", "Canggu", "Süden", "Surfen, Cafés, Reisfelder", (-8.647, 115.138), ("g311298",),
           ("pererenan", "kerobokan", "seminyak", "seseh")),
    Gegend("pererenan", "Pererenan", "Süden", "ruhiger Nachbar von Canggu", (-8.640, 115.123), ("g5323528",),
           ("canggu", "seseh")),
    Gegend("seseh", "Seseh, Cemagi & Mengwi", "Süden", "stille Strände westlich von Canggu", (-8.626, 115.128),
           ("g1025508",), ("canggu", "pererenan", "tanahlot")),
    Gegend("kerobokan", "Kerobokan & Umalas", "Süden", "Villen zwischen Canggu und Seminyak", (-8.660, 115.159),
           ("g608486",), ("canggu", "seminyak")),
    Gegend("seminyak", "Seminyak", "Süden", "Strand, Restaurants, Shopping", (-8.690, 115.168), ("g469404",),
           ("canggu", "kerobokan", "legian")),
    Gegend("legian", "Legian", "Süden", "langer Strand zwischen Kuta und Seminyak", (-8.703, 115.170), ("g608487",),
           ("seminyak", "kuta")),
    Gegend("kuta", "Kuta", "Süden", "Surfanfänger, Nachtleben, nah am Flughafen", (-8.722, 115.170), ("g297697",),
           ("legian",)),
    Gegend("sanur", "Sanur", "Süden", "ruhiger Strand, Familien, Boote nach Nusa Penida", (-8.696, 115.261),
           ("g297700",), ("denpasar",)),
    Gegend("denpasar", "Denpasar", "Süden", "Inselhauptstadt, Märkte, günstige Hotels", (-8.656, 115.216),
           ("g297694",), ("sanur",), 12.0),
    # --- the Bukit peninsula
    Gegend("jimbaran", "Jimbaran", "Bukit-Halbinsel", "Bucht, Fisch am Strand bei Sonnenuntergang", (-8.788, 115.164),
           ("g297696",), ("ungasan", "nusadua")),
    Gegend("uluwatu", "Uluwatu", "Bukit-Halbinsel", "Klippen, Surfspots, Sonnenuntergänge", (-8.815, 115.110),
           ("g1380108",), ("bingin", "ungasan")),
    Gegend("bingin", "Bingin", "Bukit-Halbinsel", "Klippenstrände bei Uluwatu", (-8.806, 115.113), (), ("uluwatu",)),
    Gegend("ungasan", "Ungasan", "Bukit-Halbinsel", "Klippen-Resorts im Süden der Halbinsel", (-8.824, 115.158),
           ("g1219108",), ("uluwatu", "jimbaran", "nusadua")),
    Gegend("nusadua", "Nusa Dua", "Bukit-Halbinsel", "große Resorts, ruhiges Wasser", (-8.798, 115.220), ("g297698",),
           ("tanjungbenoa", "jimbaran", "ungasan")),
    Gegend("tanjungbenoa", "Tanjung Benoa", "Bukit-Halbinsel", "Wassersport, Resorts am ruhigen Wasser",
           (-8.776, 115.223), ("g1465999",), ("nusadua",)),
    # --- the middle and the mountains
    Gegend("ubud", "Ubud", "Mitte und Berge", "Dschungel, Reisterrassen, Kultur", (-8.507, 115.263), ("g297701",),
           ("tegalalang", "gianyar")),
    Gegend("tegalalang", "Tegallalang", "Mitte und Berge", "Reisterrassen nördlich von Ubud", (-8.440, 115.284),
           ("g608497", "g23984724"), ("ubud", "gianyar")),
    Gegend("gianyar", "Gianyar", "Mitte und Berge", "ruhige Dörfer rund um Ubud bis zur Küste", (-8.501, 115.277),
           ("g297695",), ("ubud", "tegalalang"), 20.0),
    Gegend("kintamani", "Kintamani", "Mitte und Berge", "Vulkan Batur, Sonnenaufgang, kühles Hochland",
           (-8.250, 115.391), ("g303952",), (), 15.0),
    Gegend("bedugul", "Bedugul", "Mitte und Berge", "Bergseen und der Tempel Ulun Danu Beratan", (-8.274, 115.165),
           ("g7713260",), ("munduk",)),
    Gegend("munduk", "Munduk", "Mitte und Berge", "Wasserfälle, Kaffee, Bergdörfer", (-8.265, 115.058), ("g608490",),
           ("bedugul",)),
    Gegend("jatiluwih", "Jatiluwih & Penebel", "Mitte und Berge", "Reisterrassen (UNESCO) am Vulkan Batukaru",
           (-8.382, 115.130), ("g13219442", "g3365818"), (), 15.0),
    # --- the east
    Gegend("sidemen", "Sidemen", "Osten", "Reisterrassen im Tal, sehr ruhig", (-8.474, 115.442), ("g608495",)),
    Gegend("padangbai", "Padangbai", "Osten", "Hafen nach Lombok, Schnorcheln", (-8.532, 115.506), ("g1078452",),
           ("candidasa",)),
    Gegend("candidasa", "Candidasa", "Osten", "ruhige Ostküste, Lagune, Tauchen", (-8.509, 115.567), ("g312684",),
           ("padangbai",)),
    Gegend("amed", "Amed", "Osten", "Tauchen und Schnorcheln in ruhigen Buchten", (-8.341, 115.665), ("g608478",),
           ("tulamben",)),
    Gegend("tulamben", "Tulamben", "Osten", "Tauchen am Wrack der Liberty", (-8.278, 115.593), ("g469406",),
           ("amed",)),
    Gegend("karangasem", "Weitere Orte im Osten", "Osten", "Tirta Gangga, Tempel Lempuyang, kleine Dörfer",
           (-8.445, 115.600), ("g608484",), (), 30.0),
    # --- the north
    Gegend("lovina", "Lovina", "Norden", "schwarzer Sand, Delfine, ruhiger Norden", (-8.162, 115.029), ("g1599559",),
           ("singaraja",)),
    Gegend("singaraja", "Singaraja", "Norden", "Hauptort des Nordens, Wasserfälle in der Nähe", (-8.154, 115.067),
           ("g297699",), ("lovina",), 25.0),
    Gegend("pemuteran", "Pemuteran", "Norden", "Tauchen vor Menjangan, Nationalpark im Westen", (-8.147, 114.656),
           ("g608493",), (), 20.0),
    # --- the west
    Gegend("tanahlot", "Tanah Lot & Kediri", "Westen", "Meerestempel, Strände westlich von Canggu", (-8.577, 115.100),
           ("g3418279", "g2283829", "g10351164"), ("seseh",)),
    Gegend("balian", "Balian & Selemadeg", "Westen", "Surfstrand, viel Natur, sehr ruhig", (-8.491, 115.010),
           ("g3596611",), (), 20.0),
    Gegend("medewi", "Medewi & Jembrana", "Westen", "lange Surfwelle, ursprünglicher Westen", (-8.414, 114.807),
           ("g3175960", "g608482"), (), 35.0),
    # --- the islands off Sanur
    Gegend("nusapenida", "Nusa Penida", "Inseln", "Klippen, Kelingking Beach, Mantas", (-8.730, 115.540),
           ("g2538506",), ("lembongan", "ceningan"), 20.0),
    Gegend("lembongan", "Nusa Lembongan", "Inseln", "kleine Insel, Strände, Schnorcheln", (-8.683, 115.440),
           ("g1137831",), ("ceningan", "nusapenida")),
    Gegend("ceningan", "Nusa Ceningan", "Inseln", "Blue Lagoon und Klippen auf der kleinsten Insel",
           (-8.700, 115.447), ("g2538504",), ("lembongan", "nusapenida")),
)

NACH_ID = {g.id: g for g in GEGENDEN}
REIHE = tuple(g.id for g in GEGENDEN)


# ---------- the guide: who an area suits, the best months, what to know ----------
# Written by hand from general knowledge of Bali (no source to fetch); drive times are not here, the page
# works them out from the centres like the transfers of the trip plan.

INTERESSEN = ("surfen", "baden", "tauchen", "familie", "ruhe", "nachtleben", "essen", "kultur", "natur")


@dataclass(frozen=True)
class Ratgeber:
    passt: tuple[str, ...]  # from INTERESSEN, the strongest first
    monate: tuple[int, ...]  # best months, 1 to 12
    wann: str
    text: str


TROCKEN = (4, 5, 6, 7, 8, 9, 10)
BERGE = (5, 6, 7, 8, 9)
MEER = (4, 5, 6, 7, 8, 9, 10, 11)
W_WEST = ("Wellen und Wind passen an der Westküste in der Trockenzeit (April bis Oktober) am besten; dann ist es "
          "auch am vollsten.")
W_ALLG = ("Trockenzeit von April bis Oktober; in der Regenzeit (November bis März) kurze, kräftige Schauer, dafür "
          "oft günstiger.")
W_RUHIG = "Das Wasser hinter dem Riff ist meist das ganze Jahr ruhig; am trockensten von April bis Oktober."
W_UBUD = "Am angenehmsten von April bis Oktober; in der Regenzeit regnet es hier mehr als an der Küste."
W_BERGE = "Klare Sicht und trockene Wege am ehesten von Mai bis September; nachts kühl, eine Jacke mitnehmen."
W_TAUCHEN = ("Tauchen und Schnorcheln das ganze Jahr; die Sicht ist meist in der Trockenzeit am besten (etwa April "
             "bis November).")
W_NORDEN = "Der Norden ist trockener als der Süden, das Meer meist ruhig; am besten von April bis November."
W_NUSA = ("Mantas das ganze Jahr, Mondfische (Mola Mola) meist von Juli bis Oktober. Bei hohem Wellengang fallen "
          "Boote aus.")

RATGEBER = {
    "canggu": Ratgeber(("surfen", "essen", "nachtleben"), TROCKEN, W_WEST,
                       "Für Surfer, Cafés, Coworking und Beachclubs. Zum Baden ist das Meer oft zu rau (auf die "
                       "Flaggen achten), und die engen Straßen sind abends oft verstopft."),
    "pererenan": Ratgeber(("surfen", "ruhe", "essen"), TROCKEN, W_WEST,
                          "Wie Canggu, nur ruhiger: gute Cafés, ein Surfstrand, weniger Verkehr. Fürs Nachtleben "
                          "fährt man nach Canggu."),
    "seseh": Ratgeber(("ruhe", "surfen"), TROCKEN, W_WEST,
                      "Lange, stille Strände mit schwarzem Sand und Villen zwischen Reisfeldern. Kaum Restaurants zu "
                      "Fuß; ohne Roller oder Fahrer kommt man schlecht weg."),
    "kerobokan": Ratgeber(("familie", "essen", "ruhe"), TROCKEN, W_ALLG,
                          "Viele Villen mit Pool in einer Wohngegend mit Supermärkten und internationalen Schulen, "
                          "beliebt bei Familien. Zum Strand fährt man von den meisten Villen ein Stück."),
    "seminyak": Ratgeber(("essen", "nachtleben"), TROCKEN, W_ALLG,
                         "Restaurants, Boutiquen und Beachclubs am langen Sandstrand, vieles zu Fuß. Teurer als Kuta; "
                         "im Meer starke Strömungen, nur zwischen den Flaggen baden."),
    "legian": Ratgeber(("surfen", "familie"), TROCKEN, W_WEST,
                       "Langer Sandstrand mit Surfschulen, viele Hotels mit Pool für Familien, günstiger als "
                       "Seminyak. Kuta und Seminyak liegen gleich nebenan."),
    "kuta": Ratgeber(("surfen", "nachtleben", "familie"), TROCKEN, W_WEST,
                     "Surfkurse für Anfänger, Bars, Einkaufszentren und der Wasserpark Waterbom, der Flughafen ist "
                     "nah. Laut und voll: eher für die erste oder letzte Nacht."),
    "sanur": Ratgeber(("familie", "ruhe", "baden"), TROCKEN,
                      "Sonnig von April bis Oktober; das Wasser hinter dem Riff ist meist ruhig. Die Riffwellen vor "
                      "Sanur laufen eher in der Regenzeit.",
                      "Flaches, ruhiges Wasser hinter dem Riff (bei Ebbe sehr flach), eine lange Promenade zum "
                      "Radfahren, viele Familien. Hier legen die Schnellboote nach Nusa Penida und Lembongan ab."),
    "denpasar": Ratgeber(("kultur",), TROCKEN, W_ALLG,
                         "Die Hauptstadt mit großen Märkten, dem Bali-Museum und günstigen Hotels, aber ohne Strand "
                         "und Urlaubsstimmung. Gut für eine Nacht auf der Durchreise."),
    "jimbaran": Ratgeber(("baden", "familie", "essen"), TROCKEN, W_RUHIG,
                         "Eine weite Bucht mit ruhigerem Wasser, Fischrestaurants direkt am Sand zum Sonnenuntergang "
                         "und große Resorts. Nah am Flughafen."),
    "uluwatu": Ratgeber(("surfen", "kultur", "nachtleben"), TROCKEN,
                        "Die berühmten Riffwellen laufen vor allem in der Trockenzeit (April bis Oktober); dann sind "
                        "sie auch am vollsten.",
                        "Klippen, Surfspots für Könner, der Tempel Uluwatu mit Kecak-Tanz bei Sonnenuntergang und "
                        "Bars über dem Meer. Die Strände liegen unten an der Klippe, oft über viele Stufen; alles ist "
                        "verstreut, ohne Roller oder Fahrer geht wenig."),
    "bingin": Ratgeber(("surfen", "ruhe"), TROCKEN, W_WEST,
                       "Ein kleiner Strand unter der Klippe mit Surfwelle und Warungs, die Unterkünfte am Hang. Nur "
                       "über steile Treppen erreichbar, nichts für Kinderwagen."),
    "ungasan": Ratgeber(("ruhe",), TROCKEN, W_ALLG,
                        "Luxusresorts und Villen auf den Klippen ganz im Süden, mit Blick aufs Meer. Strände wie "
                        "Melasti und Pandawa erreicht man mit dem Auto."),
    "nusadua": Ratgeber(("familie", "baden", "ruhe"), TROCKEN, W_RUHIG,
                        "Eine abgeschlossene Anlage mit großen Resorts, gepflegtem Strand und ruhigem Wasser: einfach "
                        "mit Kindern. Wenig balinesisches Leben vor der Tür; für Ausflüge braucht man einen Fahrer."),
    "tanjungbenoa": Ratgeber(("familie", "baden"), TROCKEN, W_RUHIG,
                             "Die Landzunge neben Nusa Dua mit Wassersport (Jetski, Parasailing, Bananenboot) und "
                             "Resorts am ruhigen Wasser. Tagsüber laut von den Booten, abends still."),
    "ubud": Ratgeber(("kultur", "natur", "essen"), TROCKEN, W_UBUD,
                     "Kunst, Tanz, Tempel, Yoga und Reisterrassen, dazu viele Restaurants und Cafés. Kein Strand; der "
                     "Ortskern ist voll, Unterkünfte am Rand mit Blick ins Grüne sind ruhiger."),
    "tegalalang": Ratgeber(("natur", "ruhe"), TROCKEN, W_UBUD,
                           "Reisterrassen und Villen mit Blick ins Dschungeltal nördlich von Ubud. Tagsüber kommen "
                           "viele Ausflügler zu den Terrassen, abends ist es still."),
    "gianyar": Ratgeber(("ruhe", "kultur"), TROCKEN, W_UBUD,
                        "Dörfer mit Handwerk, Tempeln und Reisfeldern zwischen Ubud und der Küste, wenige Gäste. An "
                        "der Küste schwarzer Sand und die Surfwelle von Keramas."),
    "kintamani": Ratgeber(("natur",), BERGE,
                          "Für den Sonnenaufgang auf dem Batur am besten von Mai bis September, dann ist der Himmel "
                          "oft klar. Nachts kühl, eine Jacke mitnehmen.",
                          "Eine Kraterlandschaft mit dem Vulkan Batur und seinem See, Wanderung zum Sonnenaufgang "
                          "(Start in der Nacht) und heiße Quellen. Einfache Unterkünfte, oft mit Blick auf den Vulkan."),
    "bedugul": Ratgeber(("natur", "kultur"), BERGE, W_BERGE,
                        "Bergseen, der Tempel Ulun Danu Beratan am See, der Botanische Garten und Märkte mit Obst und "
                        "Blumen. Kühl und oft neblig, ein Ziel für ein, zwei Nächte."),
    "munduk": Ratgeber(("natur", "ruhe"), BERGE, W_BERGE,
                       "Wasserfälle, Kaffee- und Nelkengärten und Wanderwege zwischen den Bergdörfern. Abends still "
                       "und kühl; die Straßen dorthin sind kurvig."),
    "jatiluwih": Ratgeber(("natur", "ruhe", "kultur"), TROCKEN,
                          "Zum Wandern am besten von April bis Oktober; die Terrassen sind je nach Anbau grün oder "
                          "abgeerntet.",
                          "Die weiten Reisterrassen mit dem alten Bewässerungssystem Subak (UNESCO-Welterbe) am Fuß des "
                          "Batukaru. Sehr ruhig, wenige Unterkünfte; viele kommen nur für einen Tag."),
    "sidemen": Ratgeber(("ruhe", "natur"), TROCKEN, W_ALLG,
                        "Ein grünes Tal mit Reisterrassen, Webereien und Blick auf den Agung, kaum Verkehr. Zum "
                        "Wandern und Abschalten; gegessen wird meist in der Unterkunft."),
    "padangbai": Ratgeber(("tauchen", "baden"), MEER, W_TAUCHEN,
                          "Ein kleiner Hafenort mit Fähren nach Lombok und Booten zu den Gili-Inseln, Tauchschulen und "
                          "zwei kleinen Buchten (Blue Lagoon, Bias Tugel) zum Schnorcheln und Baden. Einfache "
                          "Unterkünfte, eher für Taucher und die Durchreise."),
    "candidasa": Ratgeber(("ruhe", "tauchen"), MEER, W_TAUCHEN,
                          "Ein ruhiger Ort an der Ostküste mit Lagune, Tauchplätzen vor der Küste und dem Wasserpalast "
                          "Tirta Gangga in der Nähe. Der Strand ist schmal, viele Hotels haben dafür Pools am Meer."),
    "amed": Ratgeber(("tauchen", "ruhe"), MEER, W_TAUCHEN,
                     "Kleine Buchten mit schwarzem Sand, Korallen direkt vom Strand und Blick auf den Agung. Weit weg "
                     "vom Süden: mehrere Nächte lohnen sich."),
    "tulamben": Ratgeber(("tauchen", "ruhe"), MEER, W_TAUCHEN,
                         "Das Wrack der USAT Liberty liegt wenige Meter vor dem Steinstrand, auch zum Schnorcheln nah. "
                         "Ein Ort fast nur für Taucher, ruhig und einfach."),
    "karangasem": Ratgeber(("kultur", "natur"), TROCKEN, W_ALLG,
                           "Der Wasserpalast Tirta Gangga, das Tor des Tempels Lempuyang, der Muttertempel Besakih und "
                           "Dörfer am Vulkan Agung. Lange Wege; gut für Ausflüge oder ein, zwei ruhige Nächte."),
    "lovina": Ratgeber(("ruhe", "baden", "tauchen"), MEER, W_NORDEN,
                       "Schwarzer Sand, ruhiges Meer, Delfine am frühen Morgen und Wasserfälle im Hinterland. "
                       "Entspannt und günstig, weit weg vom Trubel des Südens."),
    "singaraja": Ratgeber(("kultur", "natur"), MEER, W_NORDEN,
                          "Die frühere Hauptstadt mit altem Hafen und chinesischem Tempel, in der Nähe die Wasserfälle "
                          "Gitgit und Aling-Aling. Eine Stadt, kein Badeort."),
    "pemuteran": Ratgeber(("tauchen", "ruhe", "natur"), MEER, W_NORDEN,
                          "Tauchen und Schnorcheln an der Insel Menjangan im Nationalpark West-Bali und am Biorock-Riff "
                          "vor dem Strand. Sehr ruhig und weit vom Flughafen."),
    "tanahlot": Ratgeber(("kultur", "surfen", "ruhe"), TROCKEN, W_WEST,
                         "Der Meerestempel Tanah Lot auf seinem Felsen, Strände mit schwarzem Sand und die Surfwelle "
                         "von Kedungu. Ländlich und ruhig; zum Sonnenuntergang kommen viele Ausflügler zum Tempel."),
    "balian": Ratgeber(("surfen", "ruhe", "natur"), TROCKEN, W_WEST,
                       "Eine Flussmündung mit Surfwelle, schwarzem Sand und viel Grün, wenige Unterkünfte. Zum Baden "
                       "ist das Meer meist zu rau."),
    "medewi": Ratgeber(("surfen", "ruhe"), TROCKEN, W_WEST,
                       "Eine lange, gleichmäßige Welle über Steinen und ein ursprünglicher Westen mit Reisfeldern. "
                       "Wenig Infrastruktur; für Surfer und alle, die Ruhe suchen."),
    "nusapenida": Ratgeber(("natur", "tauchen"), MEER, W_NUSA,
                           "Steile Klippen und Strände wie Kelingking und Diamond Beach, Tauchen mit Mantas. Die "
                           "Straßen sind oft schlecht, die Wege hinunter zu den Stränden steil; die Insel ist größer, "
                           "als sie aussieht."),
    "lembongan": Ratgeber(("tauchen", "surfen", "ruhe"), MEER, W_NUSA,
                          "Eine kleine Insel mit Sandbuchten, Mangroven, Schnorcheln und Riffwellen, alles mit dem "
                          "Roller erreichbar. Entspannter als Nusa Penida; über die gelbe Brücke nach Ceningan."),
    "ceningan": Ratgeber(("ruhe", "tauchen"), MEER, W_NUSA,
                         "Die kleinste der drei Inseln, mit der Blue Lagoon zum Schnorcheln und wenigen Unterkünften. "
                         "Sehr ruhig; über die Brücke nach Lembongan."),
}
