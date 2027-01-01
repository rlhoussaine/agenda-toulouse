"""Places whose events are in the agenda of the city: https://metropole.toulouse.fr/agenda.

Most are run by the city and have no website of their own, such as the cultural
centres. This file has one collector per place. The agenda is read by
``readers/city_agenda.py``.
"""

from collections.abc import Collection, Sequence
from functools import partial

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Event, Venue
from agenda_toulouse.readers.city_agenda import SEARCH, read_events
from agenda_toulouse.readers.visiting_musicians import add_visitors
from agenda_toulouse.web import PoliteClient

# Slug, name, address, latitude, longitude, words to search, names in the agenda.
PLACES = [
    ("centre-culturel-alban-minville", "Centre culturel Alban-Minville", "1 place Martin Luther King, 31100 Toulouse", 43.5646, 1.3991, "minville", {"Centre culturel Alban-Minville", "Centre Culturel Alban Minville"}),
    ("centre-culturel-bellegarde", "Centre culturel Bellegarde", "17 rue Bellegarde, 31000 Toulouse", 43.6085, 1.4445, "bellegarde", {"Centre culturel Bellegarde"}),
    ("centre-culturel-bonnefoy", "Centre culturel Bonnefoy", "4 rue du Faubourg Bonnefoy, 31500 Toulouse", 43.6163, 1.4536, "bonnefoy", {"Centre culturel Bonnefoy"}),
    ("centre-culturel-bordeblanche", "Centre culturel Bordeblanche", "5 rue Yves Rouquette, 31100 Toulouse", 43.5830, 1.3889, "bordeblanche", {"Centre culturel Bordeblanche"}),
    ("centre-culturel-brique-rouge", "Centre culturel La Brique Rouge", "9 rue Maria Mombiola, 31400 Toulouse", 43.5782, 1.4387, "brique rouge", {"Centre culturel La Brique Rouge"}),
    ("centre-culturel-desbals", "Centre culturel Henri-Desbals", "128 rue Henri Desbals, 31100 Toulouse", 43.5795, 1.4119, "desbals", {"Centre culturel Henri-Desbals"}),
    ("centre-culturel-mazades", "Centre culturel – Théâtre des Mazades", "10 avenue des Mazades, 31200 Toulouse", 43.6238, 1.4386, "mazades", {"Centre Culturel Théâtre des Mazades", "Centre culturel - Théâtre des Mazades", "Théatre des Mazades"}),
    ("centre-culturel-minimes", "Centre culturel des Minimes", "6 rue du Caillou Gris, 31200 Toulouse", 43.6201, 1.4352, "minimes", {"Centre culturel des Minimes"}),
    ("centre-culturel-renan", "Centre culturel Ernest-Renan", "5 chemin d'Audibert, 31200 Toulouse", 43.6364, 1.4425, "renan", {"Centre culturel Renan", "Micro-Folie Toulouse Ernest-Renan"}),
    ("centre-culturel-reynerie", "Centre culturel Reynerie", "1 place Conchita Grange Ramos, 31100 Toulouse", 43.5721, 1.4033, "reynerie", {"Centre culturel Reynerie"}),
    ("centre-culturel-saint-cyprien", "Centre culturel Saint-Cyprien", "56 allées Charles de Fitte, 31300 Toulouse", 43.5984, 1.4308, "saint-cyprien", {"Centre Culturel Saint-Cyprien"}),
    ("centre-culturel-saint-simon", "Centre culturel Saint-Simon", "10 chemin de Liffard, 31100 Toulouse", 43.5618, 1.3790, "saint-simon", {"Centre culturel Saint-Simon"}),
    ("centre-culturel-soupetard", "Centre culturel Soupetard", "63 chemin de Heredia, 31500 Toulouse", 43.6143, 1.4746, "soupetard", {"Centre culturel Soupetard"}),
    ("espace-job", "Espace Job", "105 route de Blagnac, 31200 Toulouse", 43.6161, 1.4082, "job", {"Centre Culturel Espace Job"}),
    ("theatre-jules-julien", "Théâtre Jules-Julien", "6 avenue des Écoles Jules Julien, 31400 Toulouse", 43.5741, 1.4533, "jules julien", {"Théâtre Jules Julien"}),
    ("mjc-croix-daurade", "MJC Croix-Daurade", "141 chemin de Nicol, 31200 Toulouse", 43.6347, 1.4661, "croix-daurade", {"MJC Croix-Daurade"}),
    ("salle-du-senechal", "Salle du Sénéchal", "17 rue de Rémusat, 31000 Toulouse", 43.6065, 1.4447, "sénéchal", {"Salle du Sénéchal", "Salle du sénéchal"}),
    ("la-fabrique", "La Fabrique – Université Jean-Jaurès", "5 allées Antonio Machado, 31100 Toulouse", 43.5784, 1.4010, "fabrique", {"La Fabrique - CIAM UT2J"}),
    ("zenith", "Zénith de Toulouse", "11 avenue Raymond Badiou, 31300 Toulouse", 43.5982, 1.4093, "zénith", {"Zénith de Toulouse", "Zénith Toulouse Métropole"}),
    ("archives-municipales", "Archives municipales", "2 rue des Archives, 31500 Toulouse", 43.6241, 1.4616, "archives", {"Archives municipales"}),
    ("le-castelet", "Le Castelet", "18 bis Grande Rue Saint-Michel, 31400 Toulouse", 43.5861, 1.4475, "castelet", {"Le Castelet"}),
    ("chapelle-de-la-grave", "Chapelle de La Grave", "Rue du Pont Saint-Pierre, 31300 Toulouse", 43.5993, 1.4328, "grave", {"Chapelle de La Grave"}),
    ("eglise-du-gesu", "Église du Gesù", "22 rue des Fleurs, 31000 Toulouse", 43.5944, 1.4467, "gesù", {"Église du Gesù"}),
    ("le-noviciat", "Le Noviciat", "17 place de la Daurade, 31000 Toulouse", 43.6027, 1.4389, "noviciat", {"Noviciat"}),
    ("cite-de-l-espace", "Cité de l'espace", "Avenue Jean Gonord, 31500 Toulouse", 43.5936, 1.4912, "cité de l'espace", {"Cité de l'espace"}),
    ("envol-des-pionniers", "L'Envol des Pionniers", "6 rue Jacqueline Auriol, 31400 Toulouse", 43.5742, 1.4769, "envol des pionniers", {"L'Envol des Pionniers"}),
    ("instituto-cervantes", "Instituto Cervantes", "31 rue des Chalets, 31000 Toulouse", 43.6131, 1.4413, "cervantes", {"Instituto Cervantes"}),
]  # fmt: skip


def collect(
    client: PoliteClient, *, slug: str, search: str, places: Collection[str]
) -> Sequence[Event]:
    """Read the events of a place."""
    events = read_events(client, venue=slug, search=search, places=places)
    if slug == "salle-du-senechal":
        return add_visitors(events, client, venue=slug, place="sénéchal")
    return events


COLLECTORS = [
    Collector(
        venue=Venue.model_validate(
            {
                "slug": slug,
                "name": name,
                "address": address,
                "latitude": latitude,
                "longitude": longitude,
                "website": SEARCH,
            }
        ),
        collect=partial(collect, slug=slug, search=search, places=places),
    )
    for slug, name, address, latitude, longitude, search, places in PLACES
]
