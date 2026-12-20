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
