"""HTTP client used by every collector.

It keeps the collection polite, whatever the collector does: robots.txt is
respected, the robot identifies itself, and requests are spaced out.

robots.txt is read by Protego: the parser of Python ignores the ``*`` inside rules,
so it would allow pages that some websites forbid.
"""

import logging
import time
from types import TracebackType
from typing import Self

import httpx
from protego import Protego

logger = logging.getLogger(__name__)

USER_AGENT = "CultureAgendaBot/0.1"
TIMEOUT_SECONDS = 30.0
DELAY_SECONDS = 1.0


class RobotsForbiddenError(Exception):
    """The website asks robots not to read this URL."""


class PoliteClient:
    """Download documents while respecting the websites.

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
            delay: Pause before each request, in seconds. A website can ask for
                a longer one in its robots.txt.
            transport: Replaces the network in tests.
        """
        self._delay = delay
        self._robots: dict[str, Protego] = {}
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

    def get(self, url: str, params: dict[str, str | int] | None = None) -> httpx.Response:
        """Download a document.

        Args:
            url: Address of the document.
            params: Query parameters.

        Returns:
            The successful answer. Read it with ``.json()`` or ``.text``.

        Raises:
            RobotsForbiddenError: If robots.txt forbids this URL.
            httpx.HTTPError: If the website cannot be reached or answers an error.
        """
        full_url = httpx.URL(url, params=params) if params else httpx.URL(url)
        robots = self._robots_for(full_url)
        if not robots.can_fetch(str(full_url), USER_AGENT):
            msg = f"robots.txt forbids {full_url}"
            raise RobotsForbiddenError(msg)
        response = self._get(full_url, robots.crawl_delay(USER_AGENT))
        response.raise_for_status()
        return response

    def _get(self, url: httpx.URL, asked_delay: float | None = None) -> httpx.Response:
        time.sleep(max(self._delay, asked_delay or 0))
        logger.debug("GET %s", url)
        return self._client.get(url)

    def _robots_for(self, url: httpx.URL) -> Protego:
        """Return the rules of a website, downloaded once."""
        if url.host not in self._robots:
            response = self._get(url.copy_with(raw_path=b"/robots.txt"))
            if response.is_client_error:
                # No robots.txt: the website sets no restriction.
                rules = ""
            else:
                # A server error stops here: without the rules, we do not collect.
                response.raise_for_status()
                rules = response.text
            self._robots[url.host] = Protego.parse(rules)
        return self._robots[url.host]
