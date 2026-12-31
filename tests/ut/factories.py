"""Ready-made objects for the tests. Pass a field to change it."""

from datetime import date

from agenda_toulouse.models import Category, PeriodEvent, TimedEvent, Venue

URL = "https://example.org/spectacle"


def make_venue(**changes: object) -> Venue:
    fields: dict[str, object] = {
        "slug": "salle-exemple",
        "name": "Salle Exemple",
        "address": "1 rue Exemple, 31000 Toulouse",
        "latitude": 43.60,
        "longitude": 1.44,
        "website": "https://example.org",
    }
    return Venue.model_validate(fields | changes)


def make_timed_event(**changes: object) -> TimedEvent:
    fields: dict[str, object] = {
        "venue": "salle-exemple",
        "title": "Le Cid",
        "category": Category.THEATRE,
        "url": URL,
        "starts_at": "2027-01-15T20:30:00+01:00",
    }
    return TimedEvent.model_validate(fields | changes)


def make_period_event(first_day: date, last_day: date) -> PeriodEvent:
    return PeriodEvent.model_validate(
        {
            "venue": "salle-exemple",
            "title": "Une exposition",
            "category": "exposition",
            "url": URL,
            "first_day": first_day,
            "last_day": last_day,
        }
    )
