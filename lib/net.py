"""HTTP helpers: per-host rate limiting, retries with backoff, cancellation."""

import email.utils
import json
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime

from .errors import Cancelled, DownloadError

USER_AGENT = "bio-data-downloader"
TIMEOUT = 60  # seconds
RETRIES = 6
RETRY_DELAY = 2  # seconds, doubled after each failed attempt (with jitter)
MAX_RETRY_DELAY = 60  # seconds, cap of the exponential backoff
MAX_RETRY_AFTER = 120  # seconds, cap of the delay a server may ask for
MIN_INTERVAL = 0.3  # seconds between two requests to the same host

# on_wait(seconds, reason), called before waiting to retry a request
WaitCallback = Callable[[float, str], None]


class RateLimiter:
    """Space out requests to one host, across every thread that shares it.

    ``wait`` lets one request through every ``min_interval`` seconds.
    ``pause`` holds back every thread, for example after an HTTP 429.
    """

    def __init__(self, min_interval: float = MIN_INTERVAL) -> None:
        self.min_interval = max(0.0, min_interval)
        self._lock = threading.Lock()
        self._next = 0.0  # time.monotonic() before which no request may start
        self._paused_until = 0.0

    def wait(self, cancel: threading.Event | None = None) -> None:
        while True:
            with self._lock:
                now = time.monotonic()
                start = max(now, self._next, self._paused_until)
                self._next = start + self.min_interval
            _sleep(start - now, cancel)
            # A pause may have started while this thread was sleeping.
            with self._lock:
                if time.monotonic() >= self._paused_until:
                    return

    def pause(self, seconds: float) -> None:
        with self._lock:
            self._paused_until = max(self._paused_until, time.monotonic() + seconds)


def _sleep(seconds: float, cancel: threading.Event | None) -> None:
    """Sleep, but raise Cancelled as soon as ``cancel`` is set."""
    if seconds <= 0:
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        return
    if cancel is None:
        time.sleep(seconds)
    elif cancel.wait(seconds):
        raise Cancelled()


def retry_after(error: urllib.error.HTTPError) -> float | None:
    """Return the delay the server asks for in ``Retry-After``, if any."""
    value = error.headers.get("Retry-After") if error.headers else None
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return max(0.0, (when - datetime.now(UTC)).total_seconds())


def backoff(attempt: int) -> float:
    """Exponential delay with jitter, so that threads do not retry together."""
    return min(MAX_RETRY_DELAY, RETRY_DELAY * 2 ** (attempt - 1)) * random.uniform(
        0.5, 1.0
    )


class Http:
    """Fetch URLs politely: one rate limiter per host, retries, cancellation."""

    def __init__(
        self,
        min_interval: float = MIN_INTERVAL,
        cancel: threading.Event | None = None,
        on_wait: WaitCallback | None = None,
    ) -> None:
        self.min_interval = min_interval
        self.cancel = cancel
        self.on_wait = on_wait
        self._limiters: dict[str, RateLimiter] = {}
        self._lock = threading.Lock()

    def limiter(self, url: str) -> RateLimiter:
        host = urllib.parse.urlsplit(url).netloc.lower()
        with self._lock:
            if host not in self._limiters:
                self._limiters[host] = RateLimiter(self.min_interval)
            return self._limiters[host]

    def fetch(self, url: str) -> bytes:
        """GET ``url`` and return the body, raising DownloadError on failure.

        Transient failures (network errors, HTTP 429 and 5xx) are retried.
        On HTTP 429 every request to the same host is paused, for as long
        as the server asks in ``Retry-After`` when it says so.
        ``self.on_wait`` is called before each wait for a retry, but not for
        the short delays that space out requests.
        Raises Cancelled if ``self.cancel`` is set while waiting.
        """
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        limiter = self.limiter(url)
        for attempt in range(1, RETRIES + 1):
            limiter.wait(self.cancel)
            try:
                with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                    return response.read()
            except urllib.error.HTTPError as error:
                transient = error.code == 429 or error.code >= 500
                reason = f"{error.code} - {url}"
                if not transient or attempt == RETRIES:
                    raise DownloadError(reason) from error
                delay = retry_after(error)
                if delay is None:
                    delay = backoff(attempt)
                delay = min(delay, MAX_RETRY_AFTER)
                if error.code == 429:
                    limiter.pause(delay)
                    self._notify_wait(delay, reason)
                    continue  # limiter.wait() does the waiting
            except (urllib.error.URLError, OSError) as error:
                reason = f"{getattr(error, 'reason', error)} - {url}"
                if attempt == RETRIES:
                    raise DownloadError(reason) from error
                delay = backoff(attempt)
            self._notify_wait(delay, reason)
            _sleep(delay, self.cancel)
        raise AssertionError("unreachable")

    def _notify_wait(self, seconds: float, reason: str) -> None:
        if self.on_wait:
            self.on_wait(seconds, reason)

    def fetch_json(self, url: str):
        try:
            return json.loads(self.fetch(url))
        except json.JSONDecodeError as error:
            raise DownloadError(f"invalid JSON - {url}") from error


def fetch(url: str) -> bytes:
    """Fetch ``url`` once, outside of a batch (see :meth:`Http.fetch`)."""
    return Http().fetch(url)


def fetch_json(url: str):
    return Http().fetch_json(url)
