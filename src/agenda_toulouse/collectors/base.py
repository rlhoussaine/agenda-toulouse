"""What every collector looks like, and how it is run."""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from agenda_toulouse.models import CollectionReport, Event, Venue
from agenda_toulouse.web import PoliteClient

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Collector:
    """A venue and the function that reads its agenda."""

    venue: Venue
    collect: Callable[[PoliteClient], Sequence[Event]]


def run(collector: Collector, client: PoliteClient) -> tuple[Sequence[Event], CollectionReport]:
    """Run one collector. A website that is down or has changed never raises.

    Returns:
        The events (none after a failure) and the report for the status page.
    """
    slug = collector.venue.slug
    events: Sequence[Event] = []
    error = None
    try:
        # Some websites list the same performance twice, with two booking links for
        # instance: only the first one is kept, in the same order.
        events = list(dict.fromkeys(collector.collect(client)))
    # Catch everything on purpose: whatever goes wrong with one venue, the other
    # ones must still be collected. The traceback is logged.
    except Exception as exc:
        logger.exception("Collection failed for %s", slug)
        error = f"{type(exc).__name__}: {exc}"
    report = CollectionReport(
        venue=slug, finished_at=datetime.now(UTC), event_count=len(events), error=error
    )
    return events, report
