"""Unit tests for what all collectors have in common."""

import httpx
import pytest
from tests.ut.factories import make_timed_event, make_venue

from agenda_toulouse.collectors import COLLECTORS
from agenda_toulouse.collectors.base import Collector, run
from agenda_toulouse.models import Event
from agenda_toulouse.web import PoliteClient, RobotsForbiddenError

pytestmark = pytest.mark.unit


@pytest.fixture
def client() -> PoliteClient:
    return PoliteClient(delay=0, transport=httpx.MockTransport(lambda _: httpx.Response(404)))


def test_run_reports_the_number_of_events(client: PoliteClient) -> None:
    collector = Collector(make_venue(), lambda _client: [make_timed_event()])
    events, report = run(collector, client)
    assert len(events) == report.event_count == 1
    assert report.succeeded


@pytest.mark.parametrize(
    "problem",
    [
        httpx.ConnectError("panne"),
        RobotsForbiddenError("panne"),
        ValueError("panne"),
        KeyError("panne"),
    ],
    ids=["website down", "forbidden", "format changed", "bug in the collector"],
)
def test_run_reports_a_failure_instead_of_raising(client: PoliteClient, problem: Exception) -> None:
    def broken(_client: PoliteClient) -> list[Event]:
        raise problem

    events, report = run(Collector(make_venue(), broken), client)
    assert not events
    assert report.error is not None
    assert "panne" in report.error


@pytest.mark.parametrize("slug", sorted(COLLECTORS))
def test_collector_reads_the_website_of_its_venue(slug: str) -> None:
    """Each collector goes through the client and stays on its own website."""
    collector = COLLECTORS[slug]
    hosts: set[str] = set()

    def answer(request: httpx.Request) -> httpx.Response:
        hosts.add(request.url.host)
        return httpx.Response(503)

    with PoliteClient(delay=0, transport=httpx.MockTransport(answer)) as client:
        _, report = run(collector, client)
    assert hosts == {collector.venue.website.host}
    assert not report.succeeded
