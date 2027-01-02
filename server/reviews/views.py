"""Pages where a visitor says what they have seen."""

from typing import TYPE_CHECKING

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_POST, require_safe

from reviews.models import Opinion, Review, Show

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponse

MAX_RESULTS = 30


@require_safe
@login_required
def reviews(request: "HttpRequest") -> "HttpResponse":
    """Show what the visitor has seen, and what they could add."""
    query = request.GET.get("q", "").strip()
    started = Show.objects.filter(first_day__lte=timezone.localdate())
    if "spectacle" in request.GET:
        proposed = started.filter(id=request.GET["spectacle"])
    elif query:
        proposed = started.filter(title__icontains=query).order_by("-last_day", "title")
    else:
        # The favourites that have started and are still without opinion.
        kept = request.user.favourites.values("item")
        seen = request.user.reviews.values("show")
        proposed = started.filter(id__in=kept).exclude(id__in=seen).order_by("-last_day")
    context = {
        "query": query,
        "proposed": proposed[:MAX_RESULTS],
        "reviews": request.user.reviews.select_related("show").order_by("-created_at"),
        "opinions": Opinion,
    }
    return render(request, "reviews/reviews.html", context)


@require_POST
@login_required
def save_review(request: "HttpRequest") -> "HttpResponse":
    """Save or remove an opinion. An empty one means "seen", without opinion."""
    started = Show.objects.filter(first_day__lte=timezone.localdate())
    show = get_object_or_404(started, id=request.POST.get("show", ""))
    answer = request.POST.get("opinion", "")
    if answer == "remove":
        request.user.reviews.filter(show=show).delete()
    else:
        opinion = int(answer) if answer in map(str, Opinion.values) else None
        Review.objects.update_or_create(user=request.user, show=show, defaults={"opinion": opinion})
    return redirect("reviews")


@require_safe
@cache_control(public=True, max_age=300)
def totals(request: "HttpRequest") -> "HttpResponse":
    """Return the number of opinions of each kind, by show.

    With very few opinions, one could guess who gave them: those shows are left out.
    """
    del request
    rows = (
        Review.objects.exclude(opinion=None)
        .values("show")
        .annotate(
            total=Count("id"),
            good=Count("id", filter=Q(opinion=Opinion.GOOD)),
            mixed=Count("id", filter=Q(opinion=Opinion.MIXED)),
            bad=Count("id", filter=Q(opinion=Opinion.BAD)),
        )
        .filter(total__gte=settings.REVIEWS_SHOWN_FROM)
    )
    return JsonResponse({row["show"]: [row["good"], row["mixed"], row["bad"]] for row in rows})
