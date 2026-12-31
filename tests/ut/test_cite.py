"""Unit tests for the programme of the Théâtre de la Cité."""

import pytest

from agenda_toulouse.collectors.cite import read_performances, read_programme
from agenda_toulouse.models import Category, PeriodEvent, TimedEvent

pytestmark = pytest.mark.unit


def make_programme(kind: str, title: str, *types: str) -> str:
    items = "".join(f'<div class="spectacle__types__item">{name}</div>' for name in types)
    return f"""
    <div class="programmation-grid__item programmation-grid__item--calendar is-empty"></div>
    <div class="programmation-grid__item programmation-grid__item--{kind}">
      <a href="https://theatre-cite.com/x/">
        <span class="programmation-grid__item__title__inner">
          {title} </span>{items}
      </a>
    </div>"""


def make_show(day: str, hour: str = "", information: str = "La Salle") -> str:
    hour_tag = f'<div class="spectacle__representations__item__heure"><span>{hour}</span></div>'
    return f"""
    <div class="spectacle__representations__item is-future">
      <div class="spectacle__representations__item__date">{day}</div>{hour_tag if hour else ""}
    </div>
    <div class="spectacle__representations__item is-billeterie">Réserver</div>
    <div class="spectacle__informations__content__line"><p>Le soir<span><br />
    {information[:3]}</span>{information[3:]}<br />
    Durée 1h</p></div>"""


@pytest.mark.parametrize(
    ("kind", "title", "types", "expected"),
    [
        ("spectacles", "Ivanov", ["En famille", "Théâtre"], Category.THEATRE),
        ("spectacles", "Honda Romance", ["Danse", "Musique"], Category.DANCE),
        ("spectacles", "Surprise", [], Category.OTHER),
        ("evenements", "Bord de scène", ["Théâtre"], Category.TALK),
        ("evenements", "Côté coulisses : visite du théâtre", [], Category.VISIT),
    ],
)
def test_category(kind: str, title: str, types: list[str], expected: Category) -> None:
    assert read_programme(make_programme(kind, title, *types)) == [
        ("https://theatre-cite.com/x/", title, expected)
    ]


def test_a_changed_page_is_a_failure() -> None:
    with pytest.raises(ValueError, match="No show"):
        read_programme("<p>Bonjour</p>")


def test_a_performance() -> None:
    page = make_show("Dim. 10 janv. 2027", "15h30")
    [event] = read_performances(page, "Ivanov", Category.THEATRE)
    assert isinstance(event, TimedEvent)
    assert event.starts_at.isoformat() == "2027-01-10T15:30:00+01:00"
    # Their legal notice does not allow links to inner pages.
    assert str(event.url) == "https://theatre-cite.com/"


def test_without_a_time_only_the_day_is_kept() -> None:
    [event] = read_performances(make_show("Jeu. 1 avril 2027"), "Bord de scène", Category.TALK)
    assert isinstance(event, PeriodEvent)
    assert event.first_day == event.last_day


@pytest.mark.parametrize(
    "page",
    [
        make_show("Mar. 12 janv. 2027 *", "14h30"),
        make_show("Mar. 12 janv. 2027", "20h00", information="Au Théâtre Sorano"),
    ],
    ids=["reserved for schools", "in another theatre"],
)
def test_left_out(page: str) -> None:
    assert read_performances(page, "Traversée", Category.THEATRE) == []
