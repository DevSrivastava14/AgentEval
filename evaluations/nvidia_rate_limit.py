"""Pace every NVIDIA HTTP attempt made by this process.

The dashboard shows 40 requests per minute for the API key. This limiter
targets 30 per minute. The next attempt cannot start until 2 seconds after
the previous attempt has finished. It is a client-side safeguard. It does
not describe NVIDIA's quota enforcement, and it cannot see requests another
process makes with the same key.
"""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Awaitable, Callable

import httpx2

# Displayed NVIDIA API-key limit. Not used as the pacing target.
NVIDIA_DISPLAYED_KEY_LIMIT_PER_MINUTE = 40
NVIDIA_REQUESTS_PER_MINUTE = 30
NVIDIA_REQUEST_INTERVAL_SECONDS = 60.0 / NVIDIA_REQUESTS_PER_MINUTE


class NvidiaRequestLimiter:
    """Let one NVIDIA attempt run, then wait out the interval after it finishes.

    Sync and async transports share this object. A threading.Condition guards
    the claim so a sync caller and an async caller cannot enter the inner
    transport together. Waiting for a busy attempt uses that condition, which
    releases its lock. Waiting for the interval uses the sync sleeper or the
    async sleeper, outside the lock. The async path never calls the sync
    sleeper on the event-loop thread.
    """

    def __init__(
        self,
        interval_seconds: float = NVIDIA_REQUEST_INTERVAL_SECONDS,
        *,
        clock=time.monotonic,
        sleeper=time.sleep,
        async_sleeper: Callable[[float], Awaitable[None]] | None = None,
    ) -> None:
        if isinstance(interval_seconds, bool) or not isinstance(interval_seconds, (int, float)):
            raise TypeError("interval_seconds must be a number")
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        self.interval_seconds = float(interval_seconds)
        self._clock = clock
        self._sleeper = sleeper
        self._async_sleeper = async_sleeper or self._default_async_sleep
        self._condition = threading.Condition()
        self._busy = False
        self._completed_at: float | None = None

    def run(self, send: Callable[[], object]) -> object:
        """Run one synchronous transport attempt inside the exclusive claim."""
        self._acquire()
        try:
            return send()
        finally:
            self._release()

    async def run_async(self, send: Callable[[], Awaitable[object]]) -> object:
        """Run one asynchronous transport attempt inside the same claim."""
        await self._acquire_async()
        try:
            return await send()
        finally:
            self._release()

    def _eligible(self, now: float) -> bool:
        if self._completed_at is None:
            return True
        return now >= self._completed_at + self.interval_seconds

    def _remaining(self, now: float) -> float:
        if self._completed_at is None:
            return 0.0
        return self._completed_at + self.interval_seconds - now

    def _acquire(self) -> None:
        while True:
            with self._condition:
                now = self._clock()
                if not self._busy and self._eligible(now):
                    self._busy = True
                    return
                if self._busy:
                    waiting = True
                    delay = 0.0
                else:
                    waiting = False
                    delay = self._remaining(now)
            if waiting:
                self._wait_while_busy()
            elif delay > 0:
                self._sleeper(delay)

    async def _acquire_async(self) -> None:
        while True:
            with self._condition:
                now = self._clock()
                if not self._busy and self._eligible(now):
                    self._busy = True
                    return
                if self._busy:
                    busy = True
                    delay = 0.0
                else:
                    busy = False
                    delay = self._remaining(now)
            if busy:
                await asyncio.to_thread(self._wait_while_busy)
            elif delay > 0:
                await self._async_sleeper(delay)

    def _wait_while_busy(self) -> None:
        with self._condition:
            while self._busy:
                self._condition.wait()

    def _release(self) -> None:
        with self._condition:
            self._completed_at = self._clock()
            self._busy = False
            self._condition.notify_all()

    async def _default_async_sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)


_limiter = NvidiaRequestLimiter()


def nvidia_request_limiter() -> NvidiaRequestLimiter:
    """The one limiter shared by every NemotronEvalModel in this process."""
    return _limiter


class PacedSyncTransport(httpx2.BaseTransport):
    """Hold the claim across each synchronous HTTP attempt.

    httpx Client.send reaches this method once per call. The OpenAI SDK retry
    loop calls Client.send again for every retry, so those attempts are paced
    too. A schema retry is a separate SDK request and takes the same path.
    """

    def __init__(self, inner: httpx2.BaseTransport, limiter: NvidiaRequestLimiter) -> None:
        self._inner = inner
        self._limiter = limiter

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        return self._limiter.run(lambda: self._inner.handle_request(request))

    def close(self) -> None:
        self._inner.close()


class PacedAsyncTransport(httpx2.AsyncBaseTransport):
    """Async counterpart. It uses the same process-wide claim."""

    def __init__(self, inner: httpx2.AsyncBaseTransport, limiter: NvidiaRequestLimiter) -> None:
        self._inner = inner
        self._limiter = limiter

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        return await self._limiter.run_async(
            lambda: self._inner.handle_async_request(request)
        )

    async def aclose(self) -> None:
        await self._inner.aclose()


def paced_sync_client(
    timeout: float,
    inner: httpx2.BaseTransport | None = None,
) -> httpx2.Client:
    """Build the sync client OpenAI should use for NVIDIA requests."""
    transport = PacedSyncTransport(
        inner or httpx2.HTTPTransport(),
        nvidia_request_limiter(),
    )
    return httpx2.Client(
        transport=transport,
        timeout=httpx2.Timeout(timeout),
        follow_redirects=True,
    )


def paced_async_client(
    timeout: float,
    inner: httpx2.AsyncBaseTransport | None = None,
) -> httpx2.AsyncClient:
    """Build the async client OpenAI should use for NVIDIA requests."""
    transport = PacedAsyncTransport(
        inner or httpx2.AsyncHTTPTransport(),
        nvidia_request_limiter(),
    )
    return httpx2.AsyncClient(
        transport=transport,
        timeout=httpx2.Timeout(timeout),
        follow_redirects=True,
    )
