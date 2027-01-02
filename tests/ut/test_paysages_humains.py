"""Unit tests for the Librairie Paysages Humains."""

from datetime import datetime

import httpx
import pytest

from agenda_toulouse.collectors.paysages_humains import collect, read_feed, read_meeting
from agenda_toulouse.models import PARIS, Category, Seats
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit

URL = "https://www.paysages-humains.fr/post/rencontre"
START = datetime(2027, 1, 14, 19, tzinfo=PARIS)


def make_feed(*items: str) -> str:
    return f'<?xml version="1.0"?><rss><channel>{"".join(items)}</channel></rss>'


def make_item(title: str, published: str = "Sat, 28 Nov 2026 06:21:38 GMT") -> str:
    return (
        f"<item><title><![CDATA[{title}]]></title><link>{URL}</link>"
        f"<pubDate>{published}</pubDate></item>"
    )


def make_page(*lines: str) -> str:
    paragraphs = "".join(f"<p><span>{line}</span></p>" for line in lines)
    return f'<div data-hook="post-description">{paragraphs}</div>'


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("jeudi 3 décembre - 19h", datetime(2026, 12, 3, 19, tzinfo=PARIS)),
        ("Jeudi 14 janvier - 18h30", datetime(2027, 1, 14, 18, 30, tzinfo=PARIS)),
    ],
    ids=["same year", "next year"],
)
def test_title_of_an_article_gives_the_date(title: str, expected: datetime) -> None:
    feed = make_feed(make_item("Fermeture exceptionnelle"), make_item(title))
    assert read_feed(feed) == [(URL, expected)]


def test_blog_without_date_is_an_error() -> None:
    with pytest.raises(ValueError, match="No meeting"):
        read_feed(make_feed(make_item("Bonne année")))


@pytest.mark.parametrize(
    ("line", "title"),
    [
        ("Rencontre avec Cécile Cée autour de son livre", "Rencontre avec Cécile Cée"),
        ("Rencontre avec F. Déri à l'occasion de la parution", "Rencontre avec F. Déri"),
        ("De la nouvelle gauche au PSU", "De la nouvelle gauche au PSU"),
    ],
)
def test_name_of_a_meeting_is_short(line: str, title: str) -> None:
    event = read_meeting(make_page("\xa0", line, "Discutante : Mélodie"), start=START, url=URL)
    assert (event.title, event.category, event.seats) == (title, Category.TALK, None)
    assert event.starts_at == START


def test_meeting_can_be_sold_out() -> None:
    page = make_page("Rencontre avec Adèle Haenel - sur réservation COMPLET")
    event = read_meeting(page, start=START, url=URL)
    assert (event.title, event.seats) == ("Rencontre avec Adèle Haenel", Seats.SOLD_OUT)


def test_workshop_has_its_category() -> None:
    page = make_page("Atelier pour enfants avec Éva Offredo")
    assert read_meeting(page, start=START, url=URL).category is Category.WORKSHOP


def test_empty_article_is_an_error() -> None:
    with pytest.raises(ValueError, match="No text"):
        read_meeting("<h1>Nouvelle présentation</h1>", start=START, url=URL)


def test_only_the_articles_to_come_are_read() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path == "/post/rencontre":
            return httpx.Response(200, text=make_page("Rencontre"))
        past = make_item("jeudi 3 décembre - 19h", "Sat, 28 Nov 2020 06:21:38 GMT")
        future = make_item("lundi 5 janvier - 19h", "Thu, 01 Jan 2099 06:00:00 GMT")
        return httpx.Response(200, text=make_feed(past, future))

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        [event] = collect(client)
    assert event.title == "Rencontre"
