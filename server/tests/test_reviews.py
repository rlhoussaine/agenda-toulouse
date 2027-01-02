"""What the visitors have seen, and their opinion."""

import json
from datetime import timedelta
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from accounts.models import User
from favourites.models import Favourite
from reviews.models import Opinion, Review, Show, Venue

pytestmark = pytest.mark.django_db

PAGE = "/compte/avis/"
SAVE = "/compte/avis/donner/"
TOTALS = "/compte/avis/totaux/"


def make_show(name: str = "le-cid", *, starts_in: int = -3) -> Show:
    day = timezone.localdate() + timedelta(days=starts_in)
    return Show.objects.create(
        id=f"sorano/{name}", title=name, venue="Sorano", first_day=day, last_day=day
    )


@pytest.fixture
def user() -> User:
    return User.objects.create_user("ada@example.org")


@pytest.fixture
def signed(client: Client, user: User) -> Client:
    client.force_login(user)
    return client


def test_opinion_is_given_changed_and_removed(signed: Client) -> None:
    show = make_show()
    for opinion in (Opinion.GOOD, Opinion.BAD):
        assert signed.post(SAVE, {"show": show.id, "opinion": opinion.value})["Location"] == PAGE
        assert Review.objects.get().opinion == opinion
    signed.post(SAVE, {"show": show.id, "opinion": "remove"})
    assert not Review.objects.exists()


def test_show_can_be_seen_without_opinion(signed: Client) -> None:
    signed.post(SAVE, {"show": make_show().id, "opinion": ""})
    assert Review.objects.get().opinion is None
    assert "le-cid" in signed.get(PAGE).content.decode()
    assert signed.get(TOTALS).json() == {}


def test_show_to_come_cannot_be_reviewed(signed: Client) -> None:
    show = make_show(starts_in=2)
    assert signed.post(SAVE, {"show": show.id, "opinion": "1"}).status_code == 404
    assert show.title not in signed.get(PAGE, {"q": "cid"}).content.decode().split("</form>")[1]


def test_favourites_already_started_are_proposed(signed: Client, user: User) -> None:
    show = make_show()
    make_show("autre")
    Favourite.objects.create(user=user, item=show.id, added_on=show.first_day)
    assert list(signed.get(PAGE).context["proposed"]) == [show]
    signed.post(SAVE, {"show": show.id, "opinion": "1"})
    assert list(signed.get(PAGE).context["proposed"]) == []


def test_show_is_found_by_its_title_or_from_its_page(signed: Client) -> None:
    show = make_show()
    make_show("autre")
    assert list(signed.get(PAGE, {"q": "CID"}).context["proposed"]) == [show]
    assert list(signed.get(PAGE, {"spectacle": show.id}).context["proposed"]) == [show]


def test_opinions_are_counted_once_there_are_enough(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "REVIEWS_SHOWN_FROM", 3)
    show = make_show()
    for number, opinion in enumerate([Opinion.GOOD, Opinion.GOOD, Opinion.BAD]):
        assert client.get(TOTALS).json() == {}
        reviewer = User.objects.create_user(f"{number}@example.org")
        Review.objects.create(user=reviewer, show=show, opinion=opinion)
    assert client.get(TOTALS).json() == {show.id: [2, 0, 1]}


def test_visitor_without_account_must_sign_in(client: Client) -> None:
    for response in (client.get(PAGE), client.post(SAVE, {"show": make_show().id})):
        assert response["Location"].startswith("/compte/login/")


def test_reviews_are_deleted_with_the_account(signed: Client, user: User) -> None:
    signed.post(SAVE, {"show": make_show().id, "opinion": "1"})
    user.delete()
    assert not Review.objects.exists()
    assert Show.objects.exists()


def test_shows_are_loaded_every_night(tmp_path: Path) -> None:
    path = tmp_path / "catalogue.json"
    for title, first, last in (
        ("Le Cid", "2027-01-10", "2027-01-15"),
        ("LE CID", "2027-01-15", "2027-01-20"),
    ):
        content = {"title": title, "venue": "Sorano", "first_day": first, "last_day": last}
        path.write_text(
            json.dumps({"venues": {"sorano": title}, "shows": {"sorano/le-cid": content}}),
            encoding="utf-8",
        )
        call_command("load_catalogue", path)
    path.write_text('{"venues": {}, "shows": {}}', encoding="utf-8")
    call_command("load_catalogue", path)
    show = Show.objects.get()
    assert (show.title, str(show.first_day), str(show.last_day)) == (
        "LE CID",
        "2027-01-10",
        "2027-01-20",
    )
    assert Venue.objects.get().name == "LE CID"
