"""HTTP client used by every collector.

It keeps the collection polite, whatever the collector does: robots.txt is
respected, the robot identifies itself, and requests are spaced out.
"""

import logging
import time
from types import TracebackType
from typing import Any, Self
from urllib.robotparser import RobotFileParser

import httpx

logger = logging.getLogger(__name__)

USER_AGENT = "CultureAgendaBot/0.1"
TIMEOUT_SECONDS = 30.0
DELAY_SECONDS = 1.0


class RobotsForbiddenError(Exception):
    """The website asks robots not to read this URL."""


class PoliteClient:
    """Download JSON documents while respecting the websites.

    Use it as a context manager, so that connections are closed at the end.
    """

    def __init__(
        self,
        *,
        delay: float = DELAY_SECONDS,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        """Prepare the client.

        Args:
            delay: Pause before each request, in seconds.
            transport: Replaces the network in tests.
        """
        self._delay = delay
        self._robots: dict[str, RobotFileParser] = {}
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT_SECONDS,
            follow_redirects=True,
            transport=transport,
        )

    def __enter__(self) -> Self:
        """Return the client itself."""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the connections."""
        self._client.close()

    def get_json(self, url: str, params: dict[str, str | int] | None = None) -> Any:
        """Download a JSON document.

        Args:
            url: Address of the document.
            params: Query parameters.

        Returns:
            The decoded document. Its content is not checked here.

        Raises:
            RobotsForbiddenError: If robots.txt forbids this URL.
            httpx.HTTPError: If the website cannot be reached or answers an error.
        """
        full_url = httpx.URL(url, params=params) if params else httpx.URL(url)
        if not self._robots_for(full_url).can_fetch(USER_AGENT, str(full_url)):
            msg = f"robots.txt forbids {full_url}"
            raise RobotsForbiddenError(msg)
        response = self._get(full_url)
        response.raise_for_status()
        return response.json()

    def _get(self, url: httpx.URL) -> httpx.Response:
        time.sleep(self._delay)
        logger.debug("GET %s", url)
        return self._client.get(url)

    def _robots_for(self, url: httpx.URL) -> RobotFileParser:
        """Return the rules of a website, downloaded once."""
        if url.host not in self._robots:
            response = self._get(url.copy_with(raw_path=b"/robots.txt"))
            rules = RobotFileParser()
            if response.is_client_error:
                # No robots.txt: the website sets no restriction.
                rules.parse([])
            else:
                # A server error stops here: without the rules, we do not collect.
                response.raise_for_status()
                rules.parse(response.text.splitlines())
            self._robots[url.host] = rules
        return self._robots[url.host]
