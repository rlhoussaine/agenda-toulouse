"""Dates in French, without depending on the languages installed on the computer."""

from datetime import date

DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MONTHS = [
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
]


def format_date(day: date) -> str:
    """Return a date such as "1er mars 2027"."""
    number = "1er" if day.day == 1 else str(day.day)
    return f"{number} {MONTHS[day.month - 1]} {day.year}"


def format_day(day: date) -> str:
    """Return a date with its weekday, such as "lundi 1er mars 2027"."""
    return f"{DAYS[day.weekday()]} {format_date(day)}"


def parse_date(text: str) -> date:
    """Read a date such as "lundi 1er mars 2027", "1 mars 2027" or "10 janv. 2027".

    Raises:
        ValueError: If the text is not such a date.
    """
    *_, number, month, year = text.lower().split()
    # A month cut short is only accepted if a single month starts that way.
    [month_number] = [
        position
        for position, name in enumerate(MONTHS, start=1)
        if name == month or (month.endswith(".") and name.startswith(month.removesuffix(".")))
    ]
    return date(int(year), month_number, int(number.removesuffix("er")))
