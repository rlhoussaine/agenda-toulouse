"""Unit tests for the Studio 55."""

from datetime import date, datetime

import pytest

from agenda_toulouse.collectors.studio_55 import read_programme
from agenda_toulouse.models import PARIS

pytestmark = pytest.mark.unit

LINK = "https://www.studio-55.fr/spectacles/boomer"


def block(*texts: str) -> str:
    paragraphs = "".join(f"<p><span>{text}</span></p>" for text in texts)
    return f'<div class="wixui-repeater__item">{paragraphs}<a href="{LINK}">+ d\'infos</a></div>'


@pytest.mark.parametrize(
    "texts",
    [
        ("BOOMER !", "Retour dans les années 80 !", "16/01/27 21:00"),
        ("BOOMER ! ", "", "16/01/27 21:00"),
    ],
    ids=["with subtitle", "without"],
)
def test_performance_is_read(texts: tuple[str, ...]) -> None:
    past = block("LE DÎNER", "31/12/26 21:00")
    (performance,) = read_programme(past + block(*texts), date(2027, 1, 1))
    assert performance.title == "BOOMER !"
    assert performance.starts_at == datetime(2027, 1, 16, 21, 0, tzinfo=PARIS)
    assert str(performance.url) == LINK


def test_changed_page_is_an_error() -> None:
    with pytest.raises(ValueError, match="No show"):
        read_programme("<h1>Nouvelle présentation</h1>", date(2027, 1, 1))
