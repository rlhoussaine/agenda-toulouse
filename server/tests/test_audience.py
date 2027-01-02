"""The visits are counted without following anyone, and only the administrator sees them."""

import json
from datetime import timedelta

import pytest
from allauth.mfa.totp.internal.auth import TOTP
from django.test import Client
from django.utils import timezone

from accounts.models import User
from audience import views
from audience.models import DailyCount, Kind
from favourites.models import Favourite
from reviews.models import Show, Venue

pytestmark = pytest.mark.django_db

PAGE = "/gestion/statistiques/"


@pytest.fixture(autouse=True)
def catalogue() -> None:
    today = timezone.localdate()
    Venue.objects.create(id="sorano", name="Théâtre Sorano")
    Show.objects.create(
        id="sorano/le-cid", title="Le Cid", venue="Sorano", first_day=today, last_day=today
    )


def send(client: Client, event: object, origin: str = "same-origin") -> None:
    body = event if isinstance(event, str) else json.dumps(event)
    headers = {"Sec-Fetch-Site": origin}
    response = client.post("/compte/visite/", body, content_type="text/plain", headers=headers)
    assert response.status_code == 204
    assert not response.cookies


def read_totals() -> dict[tuple[str, str], int]:
    return {(row.kind, row.name): row.total for row in DailyCount.objects.all()}


def test_visits_and_clicks_are_added_up() -> None:
    client = Client(enforce_csrf_checks=True)
    send(client, {"page": "days", "source": "www.Google.com"})
    send(client, {"page": "venues"})
    send(client, {"page": "days", "source": ""})
    send(client, {"venue": "sorano", "show": "sorano/le-cid"})
    send(client, {"venue": "sorano"})
    assert read_totals() == {
        (Kind.PAGE, "days"): 2,
        (Kind.PAGE, "venues"): 1,
        (Kind.SOURCE, "google.com"): 1,
        (Kind.SOURCE, "Accès direct"): 1,
        (Kind.VENUE, "sorano"): 2,
        (Kind.SHOW, "sorano/le-cid"): 1,
    }


@pytest.mark.parametrize(
    "event",
    ["{", "[]", "é" * 2000, {"page": "no"}, {"page": ["days"]}, {"venue": "no", "show": "no"}],
)
def test_what_is_unknown_is_ignored(client: Client, event: object) -> None:
    send(client, event)
    assert read_totals() == {}


def test_other_websites_cannot_add_visits(client: Client) -> None:
    send(client, {"page": "days"}, origin="cross-site")
    assert read_totals() == {}


def test_invented_sources_do_not_fill_the_database(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(views, "MAX_SOURCES", 2)
    for host in ("a.fr", "b.fr", "c.fr", "a.fr", "<script>", "x" * 200 + ".fr"):
        send(client, {"page": "days", "source": host})
    sources = {name: total for (kind, name), total in read_totals().items() if kind == "source"}
    assert sources == {"a.fr": 2, "b.fr": 1, "Autres sites": 3}


def test_statistics_are_only_for_the_administrator(client: Client) -> None:
    def follow() -> str:
        return client.get(PAGE, follow=True).redirect_chain[-1][0]

    assert follow().startswith("/compte/login/")
    client.force_login(User.objects.create_user("ada@example.org"))
    assert client.get(PAGE, follow=True).status_code == 403
    client.force_login(User.objects.create_superuser("admin@example.org"))
    assert follow() == "/compte/2fa/"


@pytest.fixture
def admin(client: Client) -> Client:
    user = User.objects.create_superuser("admin@example.org")
    TOTP.activate(user, "JBSWY3DPEHPK3PXP")
    client.force_login(user)
    return client


def test_statistics_of_a_period(admin: Client) -> None:
    today = timezone.localdate()
    for ago, total in ((0, 4), (6, 2), (7, 5), (400, 9)):
        day = today - timedelta(days=ago)
        DailyCount.objects.create(day=day, kind=Kind.SOURCE, name="google.com", total=total)
    DailyCount.objects.create(day=today, kind=Kind.VENUE, name="sorano", total=3)
    Favourite.objects.create(user=User.objects.get(), item="lieu/sorano", added_on=today)
    context = admin.get(PAGE, {"jours": "7"}).context
    assert context["figures"][0] == ("Visites", 6, 5)
    assert [bar["total"] for bar in context["chart"]["bars"]] == [2, 0, 0, 0, 0, 0, 4]
    tables = dict(context["tables"])
    assert tables["Lieux les plus cliqués"] == [("Théâtre Sorano", 3, 100)]
    assert tables["Plus souvent en favori"] == [("Théâtre Sorano", 1, 100)]
    year = admin.get(PAGE, {"jours": "365"}).context["chart"]
    assert sum(bar["total"] for bar in year["bars"]) == 11
    assert len(year["bars"]) == 53


def test_statistics_without_any_visit(admin: Client) -> None:
    response = admin.get(PAGE, {"jours": "no"})
    assert response.context["length"] == 30
    assert "Aucune visite" in response.content.decode()
