"""RL-15 bounded asyncio reminder scheduler worker, deterministic lifecycle tests.

The worker only wakes on a fixed interval and delegates every policy decision to
the existing SQLiteReminderStore.schedule() (scheduling-enabled check, durable
UTC slot deduplication, proposal creation). These tests use a recording
stand-in plus one real disabled store with mocked observation callbacks.
No test blocks the event-loop thread: progress is awaited with bounded
zero-duration loop yields (a scheduling hand-off, not a delay), gate events
are only waited on from worker threads, and tick counts are therefore exact
with no sleep- or wall-clock-driven flakiness.
"""

import asyncio
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from app.db.schema import initialize_current
from app.services.reminder_scheduler import (
    CALLBACK_FAILED,
    CALLBACK_OK,
    STATE_RUNNING,
    STATE_STOPPED,
    TICK_FAILED,
    TICK_OK,
    ReminderScheduler,
)
from app.services.reminder_store import SQLiteReminderStore

MAIN_THREAD = threading.main_thread().name
RESULT = dict(scheduled=False, proposals=[])
IDLE_STATUS = dict(state=STATE_STOPPED, ticks=0, failures=0, last_tick=None, last_callback=None)
YIELD_BOUND = 20000


class RecordingStore:
    """Deterministic stand-in exposing only the schedule() worker contract."""

    def __init__(self, outcomes, gate=None):
        self.outcomes = list(outcomes)
        self.gate = gate
        self.calls = []
        self.active = 0
        self.max_active = 0
        self.lock = threading.Lock()

    def schedule(self):
        with self.lock:
            index = len(self.calls)
            self.calls.append(threading.current_thread().name)
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        if self.gate is not None and not self.gate.is_set():
            self.gate.wait(5.0)
        outcome = self.outcomes[index] if index < len(self.outcomes) else self.outcomes[-1]
        with self.lock:
            self.active -= 1
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def snapshot(self):
        with self.lock:
            return dict(calls=list(self.calls), active=self.active, max_active=self.max_active)


class ReminderSchedulerWorkerTests(unittest.IsolatedAsyncioTestCase):
    async def yield_until(self, predicate):
        """Hand the loop to worker threads one step at a time until the predicate holds."""
        for _ in range(YIELD_BOUND):
            if predicate():
                return True
            await asyncio.sleep(0)
        return predicate()

    async def test_ticks_run_store_schedule_off_loop_and_stop_on_event(self):
        store = RecordingStore([RESULT])
        stop = asyncio.Event()
        received = []

        def observe(outcome):
            received.append(outcome)
            if len(received) == 2:
                stop.set()

        scheduler = ReminderScheduler(store, wakeup_seconds=0.02, callback=observe)
        task = scheduler.start(stop)
        final = await asyncio.wait_for(task, 5.0)
        self.assertEqual(len(store.snapshot()["calls"]), 2)
        self.assertNotIn(MAIN_THREAD, set(store.calls))
        self.assertEqual(received, [RESULT, RESULT])
        self.assertIs(received[0], RESULT)
        self.assertEqual(final["state"], STATE_STOPPED)
        self.assertEqual(final["ticks"], 2)
        self.assertEqual(final["failures"], 0)
        self.assertEqual(final["last_tick"], TICK_OK)
        self.assertEqual(final["last_callback"], CALLBACK_OK)

    async def test_loop_continues_after_store_failure_with_generic_secret_free_status(self):
        fault = RuntimeError("smtp-password=hunter2 token=eyJsecret path=C:/secret/key.pem")
        store = RecordingStore([RESULT, fault, RESULT, RESULT])
        stop = asyncio.Event()
        successful = 0
        observed_after_failure = None
        calls_after_failure = None

        def observe(outcome):
            nonlocal successful, observed_after_failure, calls_after_failure
            successful += 1
            if successful == 2:
                observed_after_failure = scheduler.status()
                calls_after_failure = len(store.calls)
            if successful == 3:
                stop.set()

        scheduler = ReminderScheduler(store, wakeup_seconds=0.02, callback=observe)
        final = await scheduler.run(stop)
        self.assertEqual(observed_after_failure["failures"], 1)
        self.assertEqual(observed_after_failure["ticks"], 2)
        self.assertEqual(calls_after_failure, 3)
        self.assertEqual(final["state"], STATE_STOPPED)
        self.assertEqual(final["ticks"], 3)
        self.assertEqual(final["failures"], 1)
        self.assertEqual(final["last_tick"], TICK_OK)
        self.assertEqual(final["last_callback"], CALLBACK_OK)
        self.assertEqual(len(store.calls), 4)
        text = repr([final, observed_after_failure])
        for needle in ("hunter2", "eyJsecret", "smtp-password", "key.pem", "C:/secret"):
            self.assertNotIn(needle, text)

    async def test_failed_tick_reports_generic_tick_failed_status(self):
        fault = RuntimeError("provider outage secret=do-not-log")
        store = RecordingStore([fault])
        scheduler = ReminderScheduler(store, wakeup_seconds=0.02)
        task = scheduler.start()
        self.assertTrue(await self.yield_until(lambda: scheduler.status()["failures"] >= 1))
        observed = scheduler.status()
        self.assertEqual(observed["state"], STATE_RUNNING)
        self.assertEqual(observed["last_tick"], TICK_FAILED)
        self.assertEqual(observed["ticks"], 0)
        self.assertEqual(observed["failures"], 1)
        self.assertEqual(len(store.snapshot()["calls"]), 1)
        text = repr(observed)
        self.assertNotIn("do-not-log", text)
        self.assertNotIn("provider outage", text)
        final = await asyncio.wait_for(scheduler.stop(), 5.0)
        self.assertTrue(task.done())
        self.assertEqual(final["state"], STATE_STOPPED)
        self.assertEqual(final["failures"], 1)
        self.assertEqual(len(store.snapshot()["calls"]), 1)

    async def test_no_overlapping_ticks_while_store_work_blocks(self):
        gate = threading.Event()
        store = RecordingStore([RESULT], gate=gate)
        stop = asyncio.Event()
        scheduler = ReminderScheduler(store, wakeup_seconds=0.02)
        task = scheduler.start(stop)
        self.assertTrue(await self.yield_until(lambda: len(store.snapshot()["calls"]) >= 1))
        held = store.snapshot()
        self.assertEqual(len(held["calls"]), 1)
        self.assertEqual(held["active"], 1)
        stopping = asyncio.ensure_future(scheduler.stop())
        await asyncio.sleep(0)  # one loop yield so stop() sets the event before release
        gate.set()
        final = await asyncio.wait_for(stopping, 5.0)
        self.assertTrue(task.done())
        released = store.snapshot()
        self.assertEqual(released["max_active"], 1)
        self.assertEqual(len(released["calls"]), 1)
        self.assertEqual(final["state"], STATE_STOPPED)
        self.assertEqual(final["ticks"], 1)

    async def test_cancellation_is_clean_and_starts_no_further_ticks(self):
        gate = threading.Event()
        store = RecordingStore([RESULT], gate=gate)
        scheduler = ReminderScheduler(store, wakeup_seconds=0.02)
        task = scheduler.start()
        self.assertTrue(await self.yield_until(lambda: len(store.snapshot()["calls"]) >= 1))
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(len(store.snapshot()["calls"]), 1)
        self.assertEqual(scheduler.status()["state"], STATE_STOPPED)
        self.assertIsNone(scheduler.status()["last_tick"])
        gate.set()

    async def test_callback_failure_is_observed_and_loop_continues(self):
        store = RecordingStore([RESULT])
        stop = asyncio.Event()
        seen = 0

        def observe(outcome):
            nonlocal seen
            seen += 1
            if seen == 2:
                raise ValueError("observer exploded")
            if seen == 3:
                stop.set()

        scheduler = ReminderScheduler(store, wakeup_seconds=0.02, callback=observe)
        task = scheduler.start(stop)
        self.assertTrue(await self.yield_until(lambda: scheduler.status()["last_callback"] == CALLBACK_FAILED))
        observed = scheduler.status()
        self.assertEqual(observed["last_tick"], TICK_OK)
        self.assertEqual(observed["ticks"], 2)
        self.assertNotIn("observer exploded", repr(observed))
        final = await asyncio.wait_for(task, 5.0)
        self.assertEqual(final["state"], STATE_STOPPED)
        self.assertEqual(final["ticks"], 3)
        self.assertEqual(final["last_tick"], TICK_OK)
        self.assertEqual(final["last_callback"], CALLBACK_OK)
        self.assertEqual(len(store.calls), 3)

    async def test_public_start_returns_running_task_and_stop_completes_it(self):
        store = RecordingStore([RESULT], gate=threading.Event())
        idle = ReminderScheduler(store, wakeup_seconds=0.02)
        self.assertEqual(await idle.stop(), IDLE_STATUS)
        stop = asyncio.Event()
        scheduler = ReminderScheduler(store, wakeup_seconds=0.02)
        task = scheduler.start(stop)
        self.assertFalse(task.done())
        self.assertTrue(await self.yield_until(lambda: len(store.snapshot()["calls"]) >= 1))
        self.assertFalse(task.done())
        self.assertEqual(scheduler.status()["state"], STATE_RUNNING)
        stopping = asyncio.ensure_future(scheduler.stop())
        await asyncio.sleep(0)  # one loop yield so stop() sets the event before release
        store.gate.set()
        final = await asyncio.wait_for(stopping, 5.0)
        self.assertTrue(task.done())
        self.assertEqual(final["state"], STATE_STOPPED)
        self.assertEqual(final["ticks"], 1)
        self.assertEqual(final["failures"], 0)
        self.assertEqual(len(store.calls), 1)
        self.assertEqual(final, scheduler.status())

    async def test_double_start_rejected_and_restart_after_stop_is_fresh(self):
        store = RecordingStore([RESULT])
        stop = asyncio.Event()
        holder = dict(event=stop)
        seen = []

        def observe(outcome):
            seen.append(outcome)
            holder["event"].set()

        scheduler = ReminderScheduler(store, wakeup_seconds=0.02, callback=observe)
        task = scheduler.start(stop)
        with self.assertRaises(RuntimeError):
            scheduler.start(stop)
        await asyncio.wait_for(task, 5.0)
        self.assertEqual(scheduler.status()["ticks"], 1)
        second = asyncio.Event()
        holder["event"] = second
        task2 = scheduler.start(second)
        await asyncio.wait_for(task2, 5.0)
        self.assertEqual(seen, [RESULT, RESULT])
        self.assertEqual(scheduler.status()["ticks"], 1)
        self.assertEqual(scheduler.status()["failures"], 0)
        self.assertEqual(scheduler.status()["state"], STATE_STOPPED)


class RealStoreSchedulerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "reminders.db"
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.row_factory = sqlite3.Row
            initialize_current(conn)
        self.now = datetime(2026, 12, 15, 12, 0, 0, tzinfo=timezone.utc)
        self.store = SQLiteReminderStore(self.path, clock=lambda: self.now)

    async def test_disabled_scheduling_passes_through_without_activation(self):
        stop = asyncio.Event()
        received = []

        def observe(outcome):
            received.append(outcome)
            if len(received) == 2:
                stop.set()

        scheduler = ReminderScheduler(self.store, wakeup_seconds=0.02, callback=observe)
        final = await scheduler.run(stop)
        self.assertEqual(received, [dict(RESULT), dict(RESULT)])
        self.assertEqual(final["state"], STATE_STOPPED)
        self.assertEqual(final["ticks"], 2)
        self.assertEqual(final["failures"], 0)
        self.assertEqual(final["last_tick"], TICK_OK)
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM reminder_schedule_slots").fetchone()[0], 0)


class ReminderSchedulerConstructionTests(unittest.TestCase):
    def test_wakeup_must_be_finite_positive_number(self):
        bad = (0, -1, 0.0, True, False, float("nan"), float("inf"), float("-inf"), "60", None, [60])
        for value in bad:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    ReminderScheduler(object(), wakeup_seconds=value)

    def test_valid_integer_wakeup_accepted(self):
        scheduler = ReminderScheduler(object(), wakeup_seconds=60)
        self.assertEqual(scheduler.status(), IDLE_STATUS)


if __name__ == "__main__":
    unittest.main()
