"""Unit tests for the agenda of the Théâtre Garonne."""

import pytest

from agenda_toulouse.collectors.garonne import read_agenda
from agenda_toulouse.models import Category

pytestmark = pytest.mark.unit


def make_page(*tags: str, place: str = "") -> str:
    spans = "".join(f"<span>{tag}</span>" for tag in tags)
    return f"""
    <div class="seance">
      <time datetime="2027-01-09T17:00:00+01:00">sam. 09 janvier</time>
      <div class="seance-tags">{spans}</div>
      <div class="seance-title"><a href="/spectacle/2026-2027/frames">Frames</a></div>
      <div class="seance-lieu"> {place} </div>
    </div>"""


def test_a_performance() -> None:
    [event] = read_agenda(make_page("Théâtre"))
    assert event.title == "Frames"
    assert event.starts_at.isoformat() == "2027-01-09T17:00:00+01:00"
    # Their legal notice does not allow links to inner pages.
    assert str(event.url) == "https://www.theatregaronne.com/"


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        (["cirque", "danse"], Category.DANCE),
        (["danse / théâtre", "festival SCÉNO"], Category.DANCE),
        (["théâtre", "musique"], Category.THEATRE),
        (["concert scénographié"], Category.CONCERT),
        (["Installation participative"], Category.EXHIBITION),
        (["cirque", "cabaret"], Category.OTHER),
    ],
)
def test_category(tags: list[str], expected: Category) -> None:
    [event] = read_agenda(make_page(*tags))
    assert event.category == expected


@pytest.mark.parametrize(
    ("place", "count"), [("galeries", 1), ("avec Aurélien Bory", 1), ("au Théâtre Sorano", 0)]
)
def test_only_the_performances_at_the_theatre_are_kept(place: str, count: int) -> None:
    assert len(read_agenda(make_page("Théâtre", place=place))) == count


def test_school_performances_are_left_out() -> None:
    assert read_agenda(make_page("théâtre", "Représentation scolaire")) == []


def test_a_changed_page_is_a_failure() -> None:
    with pytest.raises(ValueError, match="No performance"):
        read_agenda("<p>Bonjour</p>")
