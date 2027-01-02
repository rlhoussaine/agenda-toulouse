"""Ticket office shared by the Théâtre du Capitole and the Orchestre national du Capitole.

Their websites do not tell whether a performance is sold out, but their ticket office does.
The list of the shows, at ``/list/events``, says which ones are entirely sold out::

    <section class="product" id="prod_10229737862494">
      <p class="buy_unavailable">Epuisé</p>
    </section>

The page of a show given several times has one block per performance::

    <li class="performance">
      <span class="availability limited"></span>
      <div class="date_time_venue" data-date="2027-04-23"> <span class="time">19:30</span> </div>
    </li>

The state is ``available``, ``limited`` or ``sold_out``. We never open the seat map, which
would be needed to count the seats.
"""

import logging
from collections.abc import Collection
from datetime import datetime

import httpx
from bs4 import BeautifulSoup

from agenda_toulouse.models import PARIS, Seats
from agenda_toulouse.web import PoliteClient, RobotsForbiddenError

logger = logging.getLogger(__name__)

WEBSITE = "https://billetterie.theatreorchestre.toulouse-metropole.fr"
SHOWS = f"{WEBSITE}/list/events"
SEATS_BY_CLASS = {"sold_out": Seats.SOLD_OUT, "limited": Seats.FEW_LEFT}


class TicketOffice:
    """Read the seats left. Without an answer, they are unknown: the agenda goes on."""

    def __init__(self, client: PoliteClient) -> None:
        """Prepare the reading. Nothing is downloaded before the first show."""
        self._client = client
        self._sold_out: set[str] | None = None
        self._is_down = False

    def read_seats(self, link: str, performances: Collection[datetime]) -> dict[datetime, Seats]:
        """Return the state of the performances that are sold out or nearly so.

        Args:
            link: Page of the show on the ticket office.
            performances: Start of each performance of the show.
        """
        if self._is_down or not link.startswith(WEBSITE):
            return {}
        try:
            if self._sold_out is None:
                self._sold_out = read_sold_out_shows(self._client.get(SHOWS).text)
            if httpx.URL(link).params.get("productId") in self._sold_out:
                return dict.fromkeys(performances, Seats.SOLD_OUT)
            if len(performances) == 1:
                # The ticket office then shows the seat map at once, without any state.
                return {}
            return read_performances(self._client.get(link).text)
        except (httpx.HTTPError, RobotsForbiddenError, ValueError) as exc:
            logger.warning("Seats unknown, the ticket office cannot be read: %s", exc)
            self._is_down = True
            return {}


def read_sold_out_shows(page: str) -> set[str]:
    """Return the identifiers of the shows that are entirely sold out.

    Raises:
        ValueError: If there is no show, which means that the page has changed.
    """
    shows = BeautifulSoup(page, "html.parser").select(".product[id^=prod_]")
    if not shows:
        msg = "No show found on the ticket office"
        raise ValueError(msg)
    return {
        str(show["id"]).removeprefix("prod_") for show in shows if show.select(".buy_unavailable")
    }


def read_performances(page: str) -> dict[datetime, Seats]:
    """Return the performances of a show that are sold out or nearly so.

    Raises:
        ValueError: If there is no performance, which means that the page has changed.
    """
    performances = BeautifulSoup(page, "html.parser").select(".performance")
    if not performances:
        msg = "No performance found on the ticket office"
        raise ValueError(msg)
    seats = {}
    for performance in performances:
        [day] = performance.select("[data-date]")
        [hour] = performance.select(".time")
        [bullet] = performance.select("span.availability")
        [state] = {"available", *SEATS_BY_CLASS}.intersection(bullet["class"])
        if state in SEATS_BY_CLASS:
            start = datetime.fromisoformat(f"{day['data-date']}T{hour.get_text(strip=True)}")
            seats[start.replace(tzinfo=PARIS)] = SEATS_BY_CLASS[state]
    return seats
