"""Unit tests for the HTTP client. The network is replaced by a function."""

import httpx
import pytest

from agenda_toulouse.web import PoliteClient, RobotsForbiddenError

pytestmark = pytest.mark.unit


def client_for(robots: httpx.Response, visited: list[str] | None = None) -> PoliteClient:
    """Return a client for a website with this robots.txt."""

    def answer(request: httpx.Request) -> httpx.Response:
        if visited is not None:
            visited.append(request.url.path)
        return robots if request.url.path == "/robots.txt" else httpx.Response(200, json={"a": 1})

    return PoliteClient(delay=0, transport=httpx.MockTransport(answer))


def test_document_is_returned_when_robots_txt_allows_it() -> None:
    robots = httpx.Response(200, text="User-agent: *\nDisallow: /wp-admin/")
    with client_for(robots) as client:
        assert client.get("https://example.org/agenda").json() == {"a": 1}


def test_forbidden_document_is_not_requested() -> None:
    visited: list[str] = []
    robots = httpx.Response(200, text="User-agent: *\nDisallow: /api")
    with client_for(robots, visited) as client, pytest.raises(RobotsForbiddenError):
        client.get("https://example.org/api/agenda", {"page": 1})
    assert visited == ["/robots.txt"]


def test_missing_robots_txt_means_no_restriction() -> None:
    with client_for(httpx.Response(404)) as client:
        assert client.get("https://example.org/agenda").json() == {"a": 1}


def test_nothing_is_collected_when_robots_txt_is_unavailable() -> None:
    with client_for(httpx.Response(503)) as client, pytest.raises(httpx.HTTPStatusError):
        client.get("https://example.org/agenda")


def test_robots_txt_is_downloaded_once() -> None:
    visited: list[str] = []
    with client_for(httpx.Response(404), visited) as client:
        client.get("https://example.org/a")
        client.get("https://example.org/b")
    assert visited == ["/robots.txt", "/a", "/b"]


@pytest.mark.parametrize(
    ("url", "allowed"),
    [("https://example.org/agenda", True), ("https://example.org/agenda?page=2", False)],
)
def test_star_in_robots_txt_is_understood(url: str, *, allowed: bool) -> None:
    robots = httpx.Response(200, text="User-agent: *\nDisallow: /*?")
    with client_for(robots) as client:
        if allowed:
            assert client.get(url).is_success
        else:
            with pytest.raises(RobotsForbiddenError):
                client.get(url)


def test_delay_asked_by_the_website_is_respected(monkeypatch: pytest.MonkeyPatch) -> None:
    pauses: list[float] = []
    monkeypatch.setattr("agenda_toulouse.web.time.sleep", pauses.append)
    with client_for(httpx.Response(200, text="User-agent: *\nCrawl-delay: 5")) as client:
        client.get("https://example.org/agenda")
    assert pauses == [0, 5]
