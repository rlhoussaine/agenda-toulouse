"""Libraries of the city: https://bibliotheque.toulouse.fr.

They share one website, so this file has one collector per library. The website
is made like those of the opera and the museums: see ``readers/toulouse_city.py``.
"""

from collections.abc import Sequence
from functools import partial

from agenda_toulouse.collectors.base import Collector
from agenda_toulouse.models import Category, Event, Venue
from agenda_toulouse.readers.toulouse_city import read_events
from agenda_toulouse.web import PoliteClient

WEBSITE = "https://bibliotheque.toulouse.fr"

# Identifier on the website, slug, name, address, latitude, longitude.
LIBRARIES = [
    (1744, "mediatheque-jose-cabanis", "Médiathèque José Cabanis", "1 allée Jacques Chaban-Delmas, 31500 Toulouse", 43.6103, 1.4554),
    (2490, "bibliotheque-du-patrimoine", "Bibliothèque d'Étude et du Patrimoine", "1 rue de Périgord, 31000 Toulouse", 43.6073, 1.4433),
    (2273, "bibliotheque-ancely", "Bibliothèque Ancely", "2 allées du Velay, 31300 Toulouse", 43.6182, 1.3995),
    (2362, "bibliotheque-bonnefoy", "Bibliothèque Bonnefoy", "4 rue du Faubourg Bonnefoy, 31500 Toulouse", 43.6163, 1.4536),
    (2496, "mediatheque-cote-pavee", "Médiathèque Côte Pavée", "125 avenue Jean Rieux, 31500 Toulouse", 43.5938, 1.4659),
    (1943, "mediatheque-daniele-damin", "Médiathèque Danièle Damin", "122 route d'Albi, 31200 Toulouse", 43.6359, 1.4642),
    (2275, "bibliotheque-duranti", "Bibliothèque Duranti", "6 rue du Lieutenant-Colonel Pélissier, 31000 Toulouse", 43.6034, 1.4468),
    (2418, "mediatheque-empalot", "Médiathèque Empalot", "40 avenue Jean Moulin, 31400 Toulouse", 43.5789, 1.4416),
    (1747, "mediatheque-fabre", "Médiathèque Fabre", "6 rue Saint-Jean, 31000 Toulouse", 43.5971, 1.4433),
    (2417, "mediatheque-grand-m", "Médiathèque Grand M", "37 avenue de Reynerie, 31100 Toulouse", 43.5672, 1.4008),
    (1743, "mediatheque-des-izards", "Médiathèque des Izards", "1 place Micoulaud, 31200 Toulouse", 43.6381, 1.4440),
    (2448, "mediatheque-des-minimes", "Médiathèque des Minimes", "3 place du Marché aux Cochons, 31200 Toulouse", 43.6204, 1.4347),
    (2352, "bibliotheque-pinel", "Bibliothèque Pinel", "7 place Marius Pinel, 31500 Toulouse", 43.6024, 1.4674),
    (2497, "bibliotheque-pont-des-demoiselles", "Bibliothèque Pont des Demoiselles", "63 bis avenue Saint-Exupéry, 31400 Toulouse", 43.5856, 1.4659),
    (2398, "mediatheque-des-pradettes", "Médiathèque des Pradettes", "3 avenue de la Dépêche, 31100 Toulouse", 43.5827, 1.3894),
    (1729, "mediatheque-rangueil", "Médiathèque Rangueil", "9 rue Claude de Forbin, 31400 Toulouse", 43.5756, 1.4630),
    (2274, "bibliotheque-roseraie", "Bibliothèque Roseraie", "100 avenue Yves Brunaud, 31500 Toulouse", 43.6197, 1.4685),
    (1765, "mediatheque-saint-cyprien", "Médiathèque Saint-Cyprien", "Square Maurice Pujol, 31300 Toulouse", 43.5986, 1.4307),
    (2560, "mediatheque-saint-exupery", "Médiathèque Saint-Exupéry", "37 rue du Lot, 31100 Toulouse", 43.5801, 1.4119),
    (2381, "mediatheque-serveyrolles", "Médiathèque Serveyrolles", "10 rue Charles Garnier, 31500 Toulouse", 43.6089, 1.4786),
]  # fmt: skip

# Identifiers used by the website. Readings, games and clubs stay in "other".
CATEGORY_BY_TYPE = {
    1482: Category.WORKSHOP,  # Atelier
    1490: Category.WORKSHOP,  # Atelier numérique
    1536: Category.CONCERT,  # Concert
    1513: Category.TALK,  # Conférence
    1550: Category.CINEMA,  # Projection
    1509: Category.TALK,  # Rencontre
    1537: Category.THEATRE,  # Spectacle
    1610: Category.VISIT,  # Visite
    1533: Category.FESTIVAL,  # Temps fort
    1459: Category.EXHIBITION,  # Exposition
}


def collect(client: PoliteClient, *, place: int, slug: str) -> Sequence[Event]:
    """Read the events of a library."""
    return read_events(client, WEBSITE, venue=slug, place=place, category_by_type=CATEGORY_BY_TYPE)


COLLECTORS = [
    Collector(
        venue=Venue.model_validate(
            {
                "slug": slug,
                "name": name,
                "address": address,
                "latitude": latitude,
                "longitude": longitude,
                "website": WEBSITE,
                "has_books": True,
            }
        ),
        collect=partial(collect, place=place, slug=slug),
    )
    for place, slug, name, address, latitude, longitude in LIBRARIES
]
