"""Offline tests for NVIDIA request pacing.

Run from the repository root:

    python evaluations/test_nvidia_rate_limit.py

The HTTP transport is mocked. No Groq or NVIDIA request is sent, and the
fake clock does not sleep in real time. Entry times are recorded inside the
mocked inner transport, when the attempt actually begins.

SDK retry sleeps are recorded and do not move the limiter clock. The limiter
keeps its own two-second sleeper, so a Retry-After delay is not counted as
limiter pacing.
"""

from __future__ import annotations

import asyncio
import email.utils
import os
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluations"))
os.environ.setdefault("NVIDIA_API_KEY", "test-key-not-sent")

import httpx2
import nvidia_rate_limit
from nvidia_rate_limit import (  # noqa: E402
    NVIDIA_REQUEST_INTERVAL_SECONDS,
    NVIDIA_REQUESTS_PER_MINUTE,
    NvidiaRequestLimiter,
    PacedAsyncTransport,
    PacedSyncTransport,
)
from model import NemotronEvalModel  # noqa: E402
from schema_response import SchemaResponseError  # noqa: E402
from openai import (  # noqa: E402
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)
from openai._constants import (  # noqa: E402
    INITIAL_RETRY_DELAY,
    MAX_RETRY_AFTER_DELAY,
)


class _Answer(BaseModel):
    value: str


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0
        self._lock = threading.Lock()

    def __call__(self) -> float:
        with self._lock:
            return self.now

    def advance(self, seconds: float) -> None:
        with self._lock:
            self.now += seconds


def _body(content: str) -> dict:
    return {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 0,
        "model": "nvidia/nemotron-3-ultra-550b-a55b",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 1,
            "completion_tokens": 1,
            "total_tokens": 2,
        },
    }


def _response(status: int, content: str, headers: dict | None = None) -> httpx2.Response:
    if status == 200:
        return httpx2.Response(status, json=_body(content), headers=headers)
    return httpx2.Response(
        status,
        json={"error": {"message": "too many requests", "type": "rate_limit_error"}},
        headers=headers,
    )


class _ScriptedTransport(httpx2.BaseTransport):
    """Record the clock at entry, then optionally stall before returning."""

    def __init__(self, script, clock, entries, stall_first: float = 0.0) -> None:
        self._script = list(script)
        self._clock = clock
        self.entries = entries
        self._stall_first = stall_first
        self.attempts = 0
        self.completed_at: list[float] = []

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        self.entries.append(self._clock())
        self.attempts += 1
        if self.attempts == 1 and self._stall_first:
            self._clock.advance(self._stall_first)
        self.completed_at.append(self._clock())
        if not self._script:
            raise AssertionError("unexpected NVIDIA HTTP attempt")
        item = self._script.pop(0)
        headers = item[2] if len(item) > 2 else None
        return _response(item[0], item[1], headers)

    def close(self) -> None:
        return None


class _RaisingTransport(httpx2.BaseTransport):
    def __init__(self, clock, entries) -> None:
        self._clock = clock
        self.entries = entries

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        self.entries.append(self._clock())
        raise RuntimeError("transport failed")

    def close(self) -> None:
        return None


class _HoldingTransport(httpx2.BaseTransport):
    """Block inside the first inner call so a peer can try to enter."""

    def __init__(self, clock, entries, entered, release, content, stall: float) -> None:
        self._clock = clock
        self.entries = entries
        self._entered = entered
        self._release = release
        self._content = content
        self._stall = stall
        self._held = False

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        self.entries.append(self._clock())
        if not self._held and len(self.entries) == 1:
            self._held = True
            self._entered.set()
            if not self._release.wait(timeout=2):
                raise TimeoutError("the in-flight attempt was not released")
            self._clock.advance(self._stall)
        return _response(200, self._content)

    def close(self) -> None:
        return None


class _AsyncGate(httpx2.AsyncBaseTransport):
    def __init__(self, clock, entries, entered, release, stall: float) -> None:
        self._clock = clock
        self.entries = entries
        self._entered = entered
        self._release = release
        self._stall = stall

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        self.entries.append(self._clock())
        if len(self.entries) == 1:
            self._entered.set()
            await self._release.wait()
            self._clock.advance(self._stall)
        return _response(200, "ok")

    async def aclose(self) -> None:
        return None


class _AsyncRaising(httpx2.AsyncBaseTransport):
    def __init__(self, clock, entries) -> None:
        self._clock = clock
        self.entries = entries

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        self.entries.append(self._clock())
        raise RuntimeError("transport failed")

    async def aclose(self) -> None:
        return None


class _AsyncScripted(httpx2.AsyncBaseTransport):
    def __init__(self, script, clock, entries) -> None:
        self._script = list(script)
        self._clock = clock
        self.entries = entries
        self.attempts = 0

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        self.entries.append(self._clock())
        self.attempts += 1
        if not self._script:
            raise AssertionError("unexpected NVIDIA HTTP attempt")
        item = self._script.pop(0)
        headers = item[2] if len(item) > 2 else None
        return _response(item[0], item[1], headers)

    async def aclose(self) -> None:
        return None


class _AsyncOk(httpx2.AsyncBaseTransport):
    def __init__(self, clock, entries) -> None:
        self._clock = clock
        self.entries = entries

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        self.entries.append(self._clock())
        return _response(200, "ok")

    async def aclose(self) -> None:
        return None


class NvidiaRateLimitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = _Clock()
        self.sleeps: list[float] = []
        self.sdk_sleeps: list[float] = []
        self.entries: list[float] = []
        self._sleep_lock = threading.Lock()
        self.limiter = NvidiaRequestLimiter(
            NVIDIA_REQUEST_INTERVAL_SECONDS,
            clock=self.clock,
            sleeper=self._sleep,
            async_sleeper=self._async_sleep,
        )
        self._previous = nvidia_rate_limit._limiter
        nvidia_rate_limit._limiter = self.limiter
        self._sdk_sleep = patch("openai._base_client.time.sleep", self._record_sdk_sleep)
        self._sdk_async_sleep = patch(
            "openai._base_client.anyio.sleep",
            self._record_sdk_async_sleep,
        )
        # Jitter is 1 - 0.25 * random(). Zero makes the backoff delay exact.
        self._sdk_random = patch("openai._base_client.random", lambda: 0.0)
        self._sdk_sleep.start()
        self._sdk_async_sleep.start()
        self._sdk_random.start()

    def tearDown(self) -> None:
        self._sdk_random.stop()
        self._sdk_async_sleep.stop()
        self._sdk_sleep.stop()
        nvidia_rate_limit._limiter = self._previous

    def _record_sdk_sleep(self, seconds: float) -> None:
        self.sdk_sleeps.append(float(seconds))

    async def _record_sdk_async_sleep(self, seconds: float) -> None:
        self.sdk_sleeps.append(float(seconds))

    def _rewind(self) -> None:
        self.clock.now = 0.0
        self.sleeps.clear()
        self.sdk_sleeps.clear()
        self.entries.clear()
        self.limiter._completed_at = None
        self.limiter._busy = False

    def _sleep(self, seconds: float) -> None:
        with self._sleep_lock:
            self.sleeps.append(seconds)
        self.clock.advance(seconds)

    async def _async_sleep(self, seconds: float) -> None:
        self._sleep(seconds)

    def _model(self, script, entries=None, stall_first: float = 0.0):
        transport = _ScriptedTransport(
            script,
            self.clock,
            self.entries if entries is None else entries,
            stall_first=stall_first,
        )
        return NemotronEvalModel(sync_transport=transport), transport

    def _note_when_blocked(self) -> threading.Event:
        blocked = threading.Event()
        original = self.limiter._wait_while_busy

        def wrapped() -> None:
            blocked.set()
            original()

        self.limiter._wait_while_busy = wrapped
        return blocked

    def test_target_is_thirty_requests_per_minute(self):
        self.assertEqual(NVIDIA_REQUESTS_PER_MINUTE, 30)
        self.assertEqual(NVIDIA_REQUEST_INTERVAL_SECONDS, 2.0)

    def test_consecutive_attempts_are_spaced_by_the_interval(self):
        model, transport = self._model(
            [(200, "one"), (200, "two"), (200, "three")]
        )
        self.assertEqual(model.generate("a"), "one")
        self.assertEqual(model.generate("b"), "two")
        self.assertEqual(model.generate("c"), "three")
        self.assertEqual(transport.attempts, 3)
        self.assertEqual(transport.entries, [0.0, 2.0, 4.0])
        self.assertEqual(self.sleeps, [2.0, 2.0])

    def test_late_completion_keeps_the_next_entry_behind(self):
        # The first attempt enters at t=0 and does not finish until t=2.
        # Spacing from the moment it became eligible would admit the next
        # inner call at t=2. Completion-to-next-start requires t=4.
        model, transport = self._model(
            [(200, "one"), (200, "two")],
            stall_first=2.0,
        )
        self.assertEqual(model.generate("a"), "one")
        self.assertEqual(transport.completed_at, [2.0])
        self.assertEqual(model.generate("b"), "two")
        self.assertEqual(transport.entries, [0.0, 4.0])
        self.assertGreaterEqual(
            transport.entries[1],
            transport.completed_at[0] + NVIDIA_REQUEST_INTERVAL_SECONDS,
        )
        self.assertEqual(self.sleeps, [2.0])

    def test_concurrent_callers_cannot_enter_together(self):
        entries: list[float] = []
        entered = threading.Event()
        release = threading.Event()
        blocked = self._note_when_blocked()
        first = NemotronEvalModel(
            sync_transport=_HoldingTransport(
                self.clock, entries, entered, release, "one", stall=0.5
            )
        )
        second = NemotronEvalModel(
            sync_transport=_HoldingTransport(
                self.clock, entries, entered, release, "two", stall=0.5
            )
        )
        errors: list[BaseException] = []

        def call(model, prompt):
            try:
                model.generate(prompt)
            except BaseException as exc:
                errors.append(exc)

        threads = [
            threading.Thread(target=call, args=(first, "a")),
            threading.Thread(target=call, args=(second, "b")),
        ]
        threads[0].start()
        self.assertTrue(entered.wait(timeout=2))
        threads[1].start()
        self.assertTrue(blocked.wait(timeout=2))
        self.assertEqual(entries, [0.0])
        release.set()
        for thread in threads:
            thread.join(timeout=2)
        self.assertEqual(errors, [])
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(entries, [0.0, 2.5])
        self.assertGreaterEqual(entries[1] - entries[0], 2.0)

    def test_async_callers_wait_until_the_previous_attempt_completes(self):
        entries: list[float] = []
        entered = asyncio.Event()
        release = asyncio.Event()
        blocked = self._note_when_blocked()

        async def scenario():
            first = NemotronEvalModel(
                async_transport=_AsyncGate(self.clock, entries, entered, release, 1.0)
            )
            second = NemotronEvalModel(
                async_transport=_AsyncGate(self.clock, entries, entered, release, 1.0)
            )
            try:
                earlier = asyncio.create_task(first.a_generate("a"))
                await asyncio.wait_for(entered.wait(), timeout=2)
                later = asyncio.create_task(second.a_generate("b"))
                await asyncio.wait_for(asyncio.to_thread(blocked.wait, 2), timeout=2)
                self.assertEqual(entries, [0.0])
                release.set()
                self.assertEqual(
                    await asyncio.wait_for(asyncio.gather(earlier, later), timeout=2),
                    ["ok", "ok"],
                )
            finally:
                await first.async_client.close()
                await second.async_client.close()

        asyncio.run(asyncio.wait_for(scenario(), timeout=2))
        self.assertEqual(entries, [0.0, 3.0])
        self.assertGreaterEqual(entries[1], 1.0 + NVIDIA_REQUEST_INTERVAL_SECONDS)

    def test_sdk_retries_pass_through_the_limiter(self):
        model, transport = self._model(
            [(429, ""), (429, ""), (200, "after-retry")]
        )
        self.assertEqual(model.client.max_retries, 3)
        self.assertEqual(model.generate("prompt"), "after-retry")
        self.assertEqual(transport.attempts, 3)
        self.assertEqual(transport.entries, [0.0, 2.0, 4.0])
        self.assertEqual(self.sleeps, [2.0, 2.0])

    def test_schema_retries_pass_through_the_limiter(self):
        model, transport = self._model(
            [(200, "not-json"), (200, '{"value": "ok"}')]
        )
        self.assertEqual(model.generate("prompt", schema=_Answer).value, "ok")
        self.assertEqual(transport.attempts, 2)
        self.assertEqual(transport.entries, [0.0, 2.0])
        self.assertEqual(self.sleeps, [2.0])

    def test_model_instances_share_one_limiter(self):
        shared: list[float] = []
        first, first_transport = self._model([(200, "one")], shared)
        second, second_transport = self._model([(200, "two")], shared)
        self.assertIsInstance(first.client._client._transport, PacedSyncTransport)
        self.assertIs(
            first.client._client._transport._limiter,
            second.client._client._transport._limiter,
        )
        self.assertIs(first.client._client._transport._limiter, self.limiter)
        self.assertIsInstance(first.async_client._client._transport, PacedAsyncTransport)
        self.assertIs(
            first.async_client._client._transport._limiter,
            second.async_client._client._transport._limiter,
        )
        first.generate("a")
        second.generate("b")
        self.assertEqual(first_transport.attempts, 1)
        self.assertEqual(second_transport.attempts, 1)
        self.assertEqual(shared, [0.0, 2.0])

    def test_rate_limit_errors_still_propagate(self):
        model, transport = self._model([(429, ""), (429, ""), (429, ""), (429, "")])
        with self.assertRaises(RateLimitError):
            model.generate("prompt")
        self.assertEqual(transport.attempts, 4)
        self.assertEqual(transport.entries, [0.0, 2.0, 4.0, 6.0])

    def test_schema_failure_still_propagates(self):
        model, transport = self._model([(200, "not-json"), (200, "still-not-json")])
        with self.assertRaises(SchemaResponseError) as caught:
            model.generate("prompt", schema=_Answer)
        self.assertIsInstance(caught.exception, ValueError)
        self.assertIsNone(getattr(caught.exception, "score", None))
        self.assertIn("after 2 attempts", str(caught.exception))
        self.assertEqual(transport.attempts, 2)
        self.assertEqual(transport.entries, [0.0, 2.0])
        self.assertEqual(model.client.max_retries, 3)

    def test_empty_and_whitespace_schema_responses_are_rejected(self):
        for content in ("", "   \n\t"):
            with self.subTest(content=content):
                model, transport = self._model([(200, content), (200, content)])
                with self.assertRaises(SchemaResponseError):
                    model.generate("prompt", schema=_Answer)
                self.assertEqual(transport.attempts, 2)

    def test_markdown_fence_is_accepted_only_when_it_is_the_whole_response(self):
        fenced = '```json\n{"value": "ok"}\n```'
        model, transport = self._model([(200, fenced)])
        self.assertEqual(model.generate("prompt", schema=_Answer).value, "ok")
        self.assertEqual(transport.attempts, 1)

    def test_prose_around_json_is_not_extracted(self):
        prose = 'The answer is {"value": "ok"} and nothing else.'
        model, transport = self._model([(200, prose), (200, prose)])
        with self.assertRaises(SchemaResponseError):
            model.generate("prompt", schema=_Answer)
        self.assertEqual(transport.attempts, 2)
        self.assertEqual(transport.entries, [0.0, 2.0])

    def test_schema_validation_error_retries_once_and_does_not_score(self):
        model, transport = self._model(
            [(200, "{}"), (200, '{"value": "kept"}')]
        )
        parsed = model.generate("prompt", schema=_Answer)
        self.assertEqual(parsed.value, "kept")
        self.assertEqual(transport.attempts, 2)
        self.assertFalse(hasattr(parsed, "score"))

    def test_wrong_field_type_is_not_accepted(self):
        model, transport = self._model(
            [(200, '{"value": 1}'), (200, '{"value": 2}')]
        )
        with self.assertRaises(SchemaResponseError):
            model.generate("prompt", schema=_Answer)
        self.assertEqual(transport.attempts, 2)

    def test_http_retries_do_not_multiply_the_schema_attempt_budget(self):
        model, transport = self._model(
            [(429, ""), (200, "not-json"), (200, '{"value": "ok"}')]
        )
        self.assertEqual(model.client.max_retries, 3)
        self.assertEqual(model.generate("prompt", schema=_Answer).value, "ok")
        self.assertEqual(transport.attempts, 3)
        self.assertEqual(transport.entries, [0.0, 2.0, 4.0])

    def test_transport_errors_release_the_claim_and_propagate(self):
        failing = NemotronEvalModel(
            sync_transport=_RaisingTransport(self.clock, self.entries)
        )
        with self.assertRaises(RuntimeError) as caught:
            failing.generate("prompt")
        self.assertEqual(str(caught.exception), "transport failed")
        self.assertEqual(self.entries, [0.0])

        follower, transport = self._model([(200, "after-error")], entries=[])
        self.assertEqual(follower.generate("next"), "after-error")
        self.assertEqual(transport.entries, [2.0])

    def test_async_transport_errors_release_the_claim_and_propagate(self):
        request = httpx2.Request("POST", "https://integrate.api.nvidia.com/v1/chat/completions")
        failed: list[float] = []
        followed: list[float] = []

        async def scenario():
            paced = PacedAsyncTransport(
                _AsyncRaising(self.clock, failed),
                self.limiter,
            )
            with self.assertRaises(RuntimeError) as caught:
                await paced.handle_async_request(request)
            self.assertEqual(str(caught.exception), "transport failed")
            nxt = PacedAsyncTransport(_AsyncOk(self.clock, followed), self.limiter)
            response = await nxt.handle_async_request(request)
            self.assertEqual(response.status_code, 200)

        asyncio.run(scenario())
        self.assertEqual(failed, [0.0])
        self.assertEqual(followed, [2.0])

    def _retry_then_ok(self, headers: dict | None):
        self._rewind()
        script = [(429, "", headers), (200, "after-retry")] if headers is not None else [
            (429, ""),
            (200, "after-retry"),
        ]
        model, transport = self._model(script)
        self.assertEqual(model.generate("prompt"), "after-retry")
        self.assertEqual(transport.attempts, 2)
        self.assertEqual(transport.entries, [0.0, 2.0])
        self.assertEqual(self.sleeps, [2.0])
        return self.sdk_sleeps

    def test_numeric_retry_after_sets_the_sdk_delay(self):
        delays = self._retry_then_ok({"Retry-After": "4"})
        self.assertEqual(delays, [4.0])
        self.assertNotEqual(self.sleeps, delays)

    def test_retry_after_ms_is_converted_and_preferred(self):
        delays = self._retry_then_ok({"retry-after-ms": "2500", "Retry-After": "9"})
        self.assertEqual(delays, [2.5])
        self.assertEqual(self.sleeps, [2.0])

    def test_http_date_retry_after_sets_the_sdk_delay(self):
        moment = 1_700_000_000
        header = email.utils.formatdate(moment + 30, usegmt=True)
        with patch("openai._base_client.time.time", return_value=moment):
            delays = self._retry_then_ok({"Retry-After": header})
        self.assertEqual(delays, [30.0])
        self.assertEqual(self.sleeps, [2.0])

    def test_missing_retry_header_uses_exponential_backoff(self):
        delays = self._retry_then_ok(None)
        self.assertEqual(delays, [INITIAL_RETRY_DELAY])
        self.assertEqual(self.sleeps, [2.0])

    def test_invalid_retry_header_uses_exponential_backoff(self):
        delays = self._retry_then_ok({"Retry-After": "not-a-delay"})
        self.assertEqual(delays, [INITIAL_RETRY_DELAY])

    def test_zero_and_negative_retry_delays_use_exponential_backoff(self):
        for header in ("0", "-5", "0.0"):
            with self.subTest(header=header):
                delays = self._retry_then_ok({"Retry-After": header})
                self.assertEqual(delays, [INITIAL_RETRY_DELAY])
                self.assertEqual(self.sleeps, [2.0])

    def test_retry_after_above_the_sdk_maximum_is_not_retried(self):
        self._rewind()
        too_long = str(int(MAX_RETRY_AFTER_DELAY) + 1)
        model, transport = self._model([(429, "", {"Retry-After": too_long})])
        with self.assertRaises(RateLimitError) as caught:
            model.generate("prompt")
        self.assertEqual(caught.exception.status_code, 429)
        self.assertEqual(transport.attempts, 1)
        self.assertEqual(self.sdk_sleeps, [])
        self.assertEqual(self.sleeps, [])
        follower, followed = self._model([(200, "after-refusal")], entries=[])
        self.assertEqual(follower.generate("next"), "after-refusal")
        self.assertEqual(followed.entries, [2.0])

    def test_retryable_http_statuses_are_retried_once(self):
        for status in (408, 409, 429, 500):
            with self.subTest(status=status):
                self._rewind()
                model, transport = self._model([(status, ""), (200, "ok")])
                self.assertEqual(model.generate("prompt"), "ok")
                self.assertEqual(model.client.max_retries, 3)
                self.assertEqual(transport.attempts, 2)
                self.assertEqual(transport.entries, [0.0, 2.0])
                self.assertEqual(self.sdk_sleeps, [INITIAL_RETRY_DELAY])
                self.assertEqual(self.sleeps, [2.0])

    def test_client_errors_are_not_retried(self):
        for status, exc_type in ((400, BadRequestError), (401, AuthenticationError)):
            with self.subTest(status=status):
                self._rewind()
                model, transport = self._model([(status, "")])
                with self.assertRaises(exc_type) as caught:
                    model.generate("prompt")
                self.assertEqual(caught.exception.status_code, status)
                self.assertEqual(transport.attempts, 1)
                self.assertEqual(self.sdk_sleeps, [])
                self.assertEqual(self.sleeps, [])
                follower, followed = self._model([(200, "after-error")], entries=[])
                self.assertEqual(follower.generate("next"), "after-error")
                self.assertEqual(followed.entries, [2.0])

    def test_rate_limit_stops_after_the_initial_request_and_three_retries(self):
        self._rewind()
        model, transport = self._model([(429, ""), (429, ""), (429, ""), (429, "")])
        with self.assertRaises(RateLimitError) as caught:
            model.generate("prompt")
        self.assertEqual(caught.exception.status_code, 429)
        self.assertEqual(model.client.max_retries, 3)
        self.assertEqual(transport.attempts, 4)
        self.assertEqual(transport.entries, [0.0, 2.0, 4.0, 6.0])
        self.assertEqual(self.sdk_sleeps, [0.5, 1.0, 2.0])
        self.assertEqual(self.sleeps, [2.0, 2.0, 2.0])

    def test_async_retry_after_shares_the_limiter_without_a_second_wait(self):
        self._rewind()
        async_entries: list[float] = []
        async_transport = _AsyncScripted(
            [(429, "", {"Retry-After": "3"}), (200, "async-ok")],
            self.clock,
            async_entries,
        )
        async_model = NemotronEvalModel(async_transport=async_transport)
        sync_model, sync_transport = self._model([(200, "sync-ok")], entries=[])
        self.assertIs(
            async_model.async_client._client._transport._limiter,
            sync_model.client._client._transport._limiter,
        )
        self.assertEqual(async_model.async_client.max_retries, 3)

        async def once():
            try:
                return await async_model.a_generate("prompt")
            finally:
                await async_model.async_client.close()

        self.assertEqual(asyncio.run(once()), "async-ok")
        self.assertEqual(async_transport.attempts, 2)
        self.assertEqual(async_entries, [0.0, 2.0])
        self.assertEqual(self.sdk_sleeps, [3.0])
        self.assertEqual(self.sleeps, [2.0])

        self.assertEqual(sync_model.generate("next"), "sync-ok")
        self.assertEqual(sync_transport.entries, [4.0])
        self.assertEqual(self.sleeps, [2.0, 2.0])
        self.assertEqual(self.sdk_sleeps, [3.0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
