"""Counts the visits, and shows the totals to the administrator."""

import json
import re
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from django.contrib import admin
from django.db.models import Count, F, Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe

from accounts.models import User
from audience.models import DailyCount, Kind
from favourites.models import Favourite
from reviews.models import Review, Show, Venue

if TYPE_CHECKING:
    from collections.abc import Iterator
    from datetime import date

    from django.http import HttpRequest

MAX_SIZE = 1000
PAGES = {"days": "Par jour", "venues": "Par lieu"}
DIRECT = "Accès direct"
OTHER = "Autres sites"
HOST = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)+")
# Anyone can invent a source: beyond this number in a day, they are counted together.
MAX_SOURCES = 200
PERIODS = (7, 30, 90, 365)
TOP = 10


@csrf_exempt  # changes nothing for the visitor, and the pages have no token
@require_POST
def count(request: "HttpRequest") -> HttpResponse:
    """Add one to the totals of the day.

    The address of the visitor, their browser and their account are never read.
    """
    today = timezone.localdate()
    if request.headers.get("Sec-Fetch-Site") == "same-origin":
        for kind, name in _read(request, today):
            DailyCount.objects.update_or_create(
                day=today,
                kind=kind,
                name=name,
                defaults={"total": F("total") + 1},
                create_defaults={"total": 1},
            )
    return HttpResponse(status=204)


def _read(request: "HttpRequest", today: "date") -> "Iterator[tuple[Kind, str]]":
    """Return what happened. What is unknown is ignored."""
    try:
        event = json.loads(request.body) if len(request.body) <= MAX_SIZE else None
    except ValueError:
        return
    if not isinstance(event, dict):
        return
    event = {key: value for key, value in event.items() if isinstance(value, str)}
    if event.get("page") in PAGES:
        yield Kind.PAGE, event["page"]
        if "source" in event:
            yield Kind.SOURCE, _read_source(event["source"], today)
    if Venue.objects.filter(id=event.get("venue")).exists():
        yield Kind.VENUE, event["venue"]
    if Show.objects.filter(id=event.get("show")).exists():
        yield Kind.SHOW, event["show"]


def _read_source(host: str, today: "date") -> str:
    """Return the website the visitor comes from."""
    if not host:
        return DIRECT
    host = host.lower().removeprefix("www.")
    if len(host) > 100 or not HOST.fullmatch(host):
        return OTHER
    sources = DailyCount.objects.filter(day=today, kind=Kind.SOURCE)
    if sources.count() >= MAX_SOURCES and not sources.filter(name=host).exists():
        return OTHER
    return host


@require_safe
def statistics(request: "HttpRequest") -> HttpResponse:
    """Show the totals of a period, today included."""
    asked = request.GET.get("jours", "")
    length = int(asked) if asked in map(str, PERIODS) else 30
    today = timezone.localdate()
    first = today - timedelta(days=length - 1)
    counts = DailyCount.objects.filter(day__gte=first)
    before = DailyCount.objects.filter(day__gte=first - timedelta(days=length), day__lt=first)
    venues = dict(Venue.objects.values_list("id", "name"))
    shows = dict(Show.objects.values_list("id", "title"))
    places = {f"lieu/{slug}": name for slug, name in venues.items()}
    context = {
        "periods": PERIODS,
        "length": length,
        "figures": [
            (label, _add(counts, kind), _add(before, kind))
            for label, kind in (
                ("Visites", Kind.SOURCE),
                ("Pages vues", Kind.PAGE),
                ("Clics sortants", Kind.VENUE),
            )
        ],
        "community": [
            ("Comptes", User.objects.count()),
            ("Favoris", Favourite.objects.count()),
            ("Avis", Review.objects.exclude(opinion=None).count()),
        ],
        "chart": _draw(counts, first, length),
        "tables": [
            ("Lieux les plus cliqués", _rank(counts, Kind.VENUE, venues)),
            ("Spectacles les plus cliqués", _rank(counts, Kind.SHOW, shows)),
            ("D'où viennent les visiteurs", _rank(counts, Kind.SOURCE, {})),
            ("Pages vues", _rank(counts, Kind.PAGE, PAGES)),
            (
                "Plus souvent en favori",
                _measure(
                    Favourite.objects.values_list("item")
                    .annotate(total=Count("id"))
                    .order_by("-total", "item")[:TOP],
                    shows | places,
                ),
            ),
        ],
    }
    return render(request, "audience/statistics.html", context)


def _add(counts: Any, kind: Kind) -> int:
    return counts.filter(kind=kind).aggregate(sum=Sum("total"))["sum"] or 0


def _rank(counts: Any, kind: Kind, names: dict[str, str]) -> list[tuple[str, int, float]]:
    rows = counts.filter(kind=kind).values_list("name").annotate(sum=Sum("total"))
    return _measure(rows.order_by("-sum", "name")[:TOP], names)


def _measure(rows: Any, names: dict[str, str]) -> list[tuple[str, int, float]]:
    """Return the name, the total and the length of the bar, in percent of the longest."""
    rows = list(rows)
    return [(names.get(name, name), total, 100 * total / rows[0][1]) for name, total in rows]


def _draw(counts: Any, first: "date", length: int) -> dict[str, Any]:
    """Return the bars of the visits, by day, or by week for a year."""
    step = 7 if length > max(PERIODS[:-1]) else 1
    totals = [0] * ((length - 1) // step + 1)
    rows = counts.filter(kind=Kind.SOURCE).values_list("day").annotate(sum=Sum("total"))
    for day, total in rows:
        totals[(day - first).days // step] += total
    highest = max(totals)
    width = 100 / len(totals)
    return {
        "highest": highest,
        "weekly": step > 1,
        "first": first,
        "bars": [
            {
                "day": first + timedelta(days=index * step),
                "total": total,
                "slot": index * width,
                "slot_width": width,
                "x": index * width + width * 0.1,
                "width": width * 0.8,
                "height": 100 * total / highest if highest else 0,
                "y": 100 - 100 * total / highest if highest else 100,
            }
            for index, total in enumerate(totals)
        ],
    }


# Same door as the rest of the administration: an administrator with a second factor.
private_statistics = admin.site.admin_view(statistics)
