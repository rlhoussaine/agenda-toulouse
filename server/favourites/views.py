"""The favourites, read and changed by the script of the pages (``favourites.html``)."""

import json
from datetime import date
from typing import TYPE_CHECKING

from django.db import transaction
from django.http import HttpResponseBadRequest, JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from favourites.models import Favourite

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponse

    from accounts.models import User

MAX_FAVOURITES = 2000


@never_cache
@require_http_methods(["GET", "POST"])
def favourites(request: "HttpRequest") -> "HttpResponse":
    """Return the favourites, after the changes sent, if any."""
    if not request.user.is_authenticated:
        return JsonResponse({"signed_in": False})
    if request.method == "POST":
        try:
            changes = _read_changes(request.body)
        except ValueError:
            # Without the reason: it would tell how the server works.
            return HttpResponseBadRequest()
        _save(request.user, changes)
    return JsonResponse(
        {
            "signed_in": True,
            "token": get_token(request),
            "favourites": {
                favourite.item: favourite.added_on.isoformat()
                for favourite in request.user.favourites.all()
            },
        }
    )


def _read_changes(body: bytes) -> dict[str, date | None]:
    """Read ``{"lieu/theatre-sorano": "2027-01-15"}``, where null takes a favourite away."""
    content = json.loads(body)
    if not isinstance(content, dict) or len(content) > MAX_FAVOURITES:
        msg = "Unexpected content"
        raise ValueError(msg)
    changes = {}
    for item, day in content.items():
        if not 0 < len(item) <= Favourite._meta.get_field("item").max_length or "\0" in item:
            msg = "Unexpected identifier"
            raise ValueError(msg)
        changes[item] = None if day is None else date.fromisoformat(str(day))
    return changes


@transaction.atomic
def _save(user: "User", changes: dict[str, date | None]) -> None:
    removed = [item for item, day in changes.items() if day is None]
    user.favourites.filter(item__in=removed).delete()
    left = MAX_FAVOURITES - user.favourites.count()
    added = [Favourite(user=user, item=item, added_on=day) for item, day in changes.items() if day]
    Favourite.objects.bulk_create(added[:left], ignore_conflicts=True)
