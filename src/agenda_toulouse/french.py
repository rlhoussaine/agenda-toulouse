"""Dates in French, without depending on the languages installed on the computer."""

import re
from datetime import date, time, timedelta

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
SHORT_MONTHS = [
    "janv.",
    "févr.",
    "mars",
    "avr.",
    "mai",
    "juin",
    "juil.",
    "août",
    "sept.",
    "oct.",
    "nov.",
    "déc.",
]


def format_date(day: date) -> str:
    """Return a date such as "1er mars 2027"."""
    number = "1er" if day.day == 1 else str(day.day)
    return f"{number} {MONTHS[day.month - 1]} {day.year}"


def format_day(day: date) -> str:
    """Return a date with its weekday, such as "lundi 1er mars 2027"."""
    return f"{DAYS[day.weekday()]} {format_date(day)}"


def format_short_day(day: date, today: date) -> str:
    """Return a short date, such as "lun. 1er mars". The year is only told if it is another one."""
    number = "1er" if day.day == 1 else str(day.day)
    year = "" if day.year == today.year else f" {day.year}"
    return f"{DAYS[day.weekday()][:3]}. {number} {SHORT_MONTHS[day.month - 1]}{year}"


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


# "11h" is a time, not a day.
_DATE_WORD = re.compile(rf"\b(20\d\d|\d{{1,2}}|au|{'|'.join(MONTHS)})(?:er)?\b")
# "Les mercredis" means every Wednesday, unlike "le mercredi".
_EVERY_WEEKDAY = re.compile(rf"\b({'|'.join(DAYS)})s\b")
_HOUR = re.compile(r"\b(?:à|de) (\d{1,2})h(\d{2})?")


def read_days(text: str) -> list[date]:
    """Read all the days of a sentence, in chronological order.

    Examples of sentences::

        Le jeudi 31 décembre 2026 à 21h
        Du jeudi 07 au samedi 09 janvier 2027
        Les mercredis 27 janvier et 03 février 2027
        Du mercredi 13 au samedi 23 janvier 2027 – Les mercredis et samedis

    The month and the year are often written once, after several days. So the
    sentence is read from the end: the last month and year seen are the right ones.

    Raises:
        ValueError: If the sentence has no day, or a day without month or year.
    """
    days: list[date] = []
    month = year = 0
    range_end: date | None = None
    for word in reversed(_DATE_WORD.findall(text.lower())):
        if word == "au":
            range_end = days[-1] if days else None
        elif word in MONTHS:
            number = MONTHS.index(word) + 1
            # "Du 28 décembre au 3 janvier 2027" starts the year before.
            if month and number > month:
                year -= 1
            month = number
        elif len(word) == len("2027"):
            year, month = int(word), 0
        else:
            day = date(year, month, int(word))
            days.append(day)
            if range_end is not None:
                days += [day + timedelta(n) for n in range(1, (range_end - day).days)]
                range_end = None
    weekdays = {DAYS.index(name) for name in _EVERY_WEEKDAY.findall(text.lower())}
    kept = sorted(day for day in days if not weekdays or day.weekday() in weekdays)
    if not kept:
        msg = f"No day found in {text!r}"
        raise ValueError(msg)
    return kept


def read_days_without_year(text: str, today: date) -> list[date]:
    """Read all the days of a sentence without year, such as "Lundi 15 février".

    The weekday gives the year: in neighbouring years, a date never falls on the
    same one.

    Raises:
        ValueError: If no year around today matches the weekday.
    """
    weekday = text.lower().split()[0]
    for year in (today.year, today.year + 1, today.year - 1):
        days = read_days(f"{text} {year}")
        if DAYS[days[0].weekday()] == weekday:
            return days
    msg = f"No year found for {text!r}"
    raise ValueError(msg)


def read_hour(text: str) -> time | None:
    """Read the first time of a sentence, such as "à 21h" or "de 15h30 à 17h"."""
    match = _HOUR.search(text)
    return time(int(match[1]), int(match[2] or 0)) if match else None
