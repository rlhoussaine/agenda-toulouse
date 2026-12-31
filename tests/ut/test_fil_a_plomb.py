"""Unit tests for the programmes of the Fil à Plomb."""

import logging

import pytest

from agenda_toulouse.collectors.fil_a_plomb import read_programme

pytestmark = pytest.mark.unit


def make_page(*titles: str) -> str:
    return "".join(
        f'<blockquote><p><a href="https://theatrelefilaplomb.fr/x/">{title}</a></p></blockquote>'
        for title in titles
    )


def test_a_show_on_several_days() -> None:
    page = make_page("Soirée : 75 minutes &#8211; Du jeudi 07 au samedi 09 janvier 2027 à 20h30")
    events = read_programme(page)
    assert {event.title for event in events} == {"Soirée : 75 minutes"}
    assert [event.starts_at.isoformat() for event in events] == [
        "2027-01-07T20:30:00+01:00",
        "2027-01-08T20:30:00+01:00",
        "2027-01-09T20:30:00+01:00",
    ]


def test_additional_performance_at_another_time() -> None:
    page = make_page(
        "Le Bazar – Du mardi 29 au mercredi 30 décembre 2026 à 15h30"
        " + Le mercredi 30 décembre 2026 à 10h"
    )
    assert [f"{event.starts_at:%d %H:%M}" for event in read_programme(page)] == [
        "29 15:30",
        "30 15:30",
        "30 10:00",
    ]


@pytest.mark.parametrize(
    "title", ["Bientôt", "Iska – Le jeudi 14 janvier 2027", "Iska – Le jeudi 14 à 20h"]
)
def test_a_title_not_understood_is_logged(title: str, caplog: pytest.LogCaptureFixture) -> None:
    page = make_page(title, "Eclats – Le jeudi 28 janvier 2027 à 20h30")
    with caplog.at_level(logging.WARNING):
        [event] = read_programme(page)
    assert event.title == "Eclats"
    assert title in caplog.text


def test_a_changed_page_is_a_failure() -> None:
    with pytest.raises(ValueError, match="No show"):
        read_programme("<p>Bonjour</p>")
