"""Unit tests for Le Chameau Sauvage."""

from datetime import date, datetime

import httpx
import pytest

from agenda_toulouse.collectors.chameau_sauvage import collect, read_articles
from agenda_toulouse.models import PARIS, Category, PeriodEvent, TimedEvent
from agenda_toulouse.web import PoliteClient

pytestmark = pytest.mark.unit


def make_article(
    text: str, *, title: str = "Rencontre", published: str = "2026-12-10T10:00:00"
) -> dict[str, object]:
    return {
        "date": published,
        "link": "https://librairielechameausauvage.fr/rencontre/",
        "title": {"rendered": title},
        "excerpt": {"rendered": f"<p>{text}</p>\n"},
    }


def test_meeting_with_a_time_is_read() -> None:
    text = "Une dédicace au Chameau sauvage ce mercredi 17 décembre de 17 h à 19 h, pour son roman."
    [event] = read_articles([make_article(text, title="L&rsquo;auteur en dédicace")])
    assert isinstance(event, TimedEvent)
    assert (event.title, event.category) == ("L\u2019auteur en dédicace", Category.TALK)
    assert event.starts_at == datetime(2026, 12, 17, 17, tzinfo=PARIS)


def test_meeting_without_time_is_known_by_its_day() -> None:
    article = make_article("Venez au Chameau sauvage ce 5 janvier", title="Atelier BD")
    [event] = read_articles([article])
    assert isinstance(event, PeriodEvent)
    assert event.category is Category.WORKSHOP
    # Published in December: the day is in the next year.
    assert event.first_day == event.last_day == date(2027, 1, 5)


@pytest.mark.parametrize(
    "text",
    [
        "Rencontre ce jeudi 17 décembre à 18 h à la Médiathèque Cabanis.",
        "Le Chameau au Théâtre du Grand Rond ce vendredi 18 décembre.",
        "Des rencontres toute l'année au Chameau sauvage.",
    ],
    ids=["elsewhere", "bookshop elsewhere", "no date"],
)
def test_article_without_date_at_the_bookshop_is_ignored(text: str) -> None:
    assert read_articles([make_article(text)]) == []


def test_no_article_is_an_error() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404 if request.url.path == "/robots.txt" else 200, json=[])

    with (
        PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client,
        pytest.raises(ValueError, match="No article"),
    ):
        collect(client)
