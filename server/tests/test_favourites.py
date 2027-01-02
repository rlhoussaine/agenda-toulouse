"""The favourites kept in the account."""

import pytest
from django.test import Client

from accounts.models import User
from favourites.models import Favourite

pytestmark = pytest.mark.django_db

URL = "/compte/favoris/"


def send(client: Client, changes: object, **headers: str) -> dict:
    response = client.post(URL, changes, content_type="application/json", headers=headers)
    return response.json() if response.status_code == 200 else {"status": response.status_code}


@pytest.fixture
def signed(client: Client) -> Client:
    client.force_login(User.objects.create_user("ada@example.org"))
    return client


def test_favourites_are_added_and_removed(signed: Client) -> None:
    send(signed, {"lieu/theatre-sorano": "2027-01-15", "film/le-cid": "2027-01-16"})
    send(signed, {"film/le-cid": None})
    assert signed.get(URL).json()["favourites"] == {"lieu/theatre-sorano": "2027-01-15"}


def test_favourite_already_kept_keeps_its_date(signed: Client) -> None:
    send(signed, {"film/le-cid": "2027-01-16"})
    answer = send(signed, {"film/le-cid": "2027-02-01"})
    assert answer["favourites"] == {"film/le-cid": "2027-01-16"}


def test_visitor_without_account_has_no_list(client: Client) -> None:
    assert client.get(URL).json() == {"signed_in": False}
    assert send(client, {"film/le-cid": "2027-01-16"}) == {"signed_in": False}
    assert not Favourite.objects.exists()


def test_each_account_has_its_own_list(signed: Client) -> None:
    send(signed, {"film/le-cid": "2027-01-16"})
    other = Client()
    other.force_login(User.objects.create_user("bob@example.org"))
    send(other, {"film/le-cid": None})
    assert other.get(URL).json()["favourites"] == {}
    assert Favourite.objects.count() == 1


@pytest.mark.parametrize(
    "changes",
    [["film/le-cid"], {"": "2027-01-16"}, {"a" * 301: None}, {"a\0": "2027-01-16"}, {"a": "hier"}],
    ids=["list", "empty", "long", "null-character", "not-a-date"],
)
def test_unexpected_content_is_refused(signed: Client, changes: object) -> None:
    response = signed.post(URL, changes, content_type="application/json")
    assert (response.status_code, response.content) == (400, b"")


def test_number_of_favourites_is_limited(signed: Client, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("favourites.views.MAX_FAVOURITES", 2)
    send(signed, {"a": "2027-01-16", "b": "2027-01-16"})
    assert set(send(signed, {"c": "2027-01-16"})["favourites"]) == {"a", "b"}


def test_another_website_cannot_change_the_list() -> None:
    client = Client(enforce_csrf_checks=True)
    client.force_login(User.objects.create_user("ada@example.org"))
    token = client.get(URL).json()["token"]
    assert send(client, {"a": "2027-01-16"}) == {"status": 403}
    assert send(client, {"a": "2027-01-16"}, **{"X-CSRFToken": token})["favourites"]


def test_favourites_are_deleted_with_the_account(signed: Client) -> None:
    send(signed, {"film/le-cid": "2027-01-16"})
    User.objects.get().delete()
    assert not Favourite.objects.exists()
