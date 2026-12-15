"""RL-15 bounded asyncio lifecycle worker for durable reminder scheduling.

The worker only wakes on a fixed interval and delegates every policy decision
to the existing ``SQLiteReminderStore.schedule()``: the scheduling-enabled
check, durable UTC slot deduplication and proposal creation. It never reads or
manufactures configuration, activation or dispatch outcomes and performs no
SMTP or network work. The only injected dependencies are the store and an
optional synchronous observation callback.

The loop runs exactly one tick at a time (no overlapping ticks). A failing
``store.schedule()`` call never stops the loop; it only updates a generic
secret-free status (a cumulative failure count and a failed-tick marker) and
the next tick proceeds. Choose ``wakeup_seconds`` no larger than the
configured ``schedule_interval_seconds`` (minimum 60) so every UTC slot is
reached; the store owns slot computation, and multi-process safety comes from
its durable DB slot, not from this worker.
"""

from __future__ import annotations

import asyncio
import math

DEFAULT_WAKEUP_SECONDS = 60.0

STATE_RUNNING = "running"
STATE_STOPPED = "stopped"
TICK_OK = "ok"
TICK_FAILED = "schedule_tick_failed"
CALLBACK_OK = "ok"
CALLBACK_FAILED = "callback_failed"


class ReminderScheduler:
    """Sequential fixed-wakeup loop around one injected store.schedule()."""

    def __init__(self, store, *, wakeup_seconds: float = DEFAULT_WAKEUP_SECONDS, callback=None):
        if isinstance(wakeup_seconds, bool) or not isinstance(wakeup_seconds, (int, float)):
            raise ValueError("wakeup_seconds must be a positive finite number")
        if not math.isfinite(wakeup_seconds) or wakeup_seconds <= 0:
            raise ValueError("wakeup_seconds must be a positive finite number")
        self._store = store
        self._wakeup_seconds = float(wakeup_seconds)
        self._callback = callback
        self._stop_event = None
        self._task = None
        self._running = False
        self._state = STATE_STOPPED
        self._ticks = 0
        self._failures = 0
        self._last_tick = None
        self._last_callback = None

    def status(self):
        """Secret-free status view; never contains exception text or config."""
        return dict(
            state=self._state,
            ticks=self._ticks,
            failures=self._failures,
            last_tick=self._last_tick,
            last_callback=self._last_callback,
        )

    async def run(self, stop_event):
        """Run ticks until ``stop_event`` is set; return the final status."""
        if self._running or (self._task is not None and self._task is not asyncio.current_task()):
            raise RuntimeError("Scheduler already running")
        self._running = True
        self._state = STATE_RUNNING
        self._ticks = 0
        self._failures = 0
        self._last_tick = None
        self._last_callback = None
        try:
            while not stop_event.is_set():
                try:
                    result = await asyncio.to_thread(self._store.schedule)
                    self._last_tick = TICK_OK
                    self._ticks += 1
                    if self._callback is not None:
                        try:
                            self._callback(result)
                            self._last_callback = CALLBACK_OK
                        except Exception:
                            self._last_callback = CALLBACK_FAILED
                except Exception:
                    self._last_tick = TICK_FAILED
                    self._failures += 1
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=self._wakeup_seconds)
                except asyncio.TimeoutError:
                    pass
        finally:
            self._running = False
            self._state = STATE_STOPPED
            if self._task is not None and self._task is asyncio.current_task():
                self._task = None
        return self.status()

    def start(self, stop_event=None):
        """Start the loop as a task on the running loop; returns the task."""
        if self._task is not None and not self._task.done():
            raise RuntimeError("Scheduler already running")
        self._stop_event = stop_event if stop_event is not None else asyncio.Event()
        self._task = asyncio.get_running_loop().create_task(self.run(self._stop_event))
        return self._task

    async def stop(self):
        """Signal the loop to stop and await its clean completion."""
        if self._task is None:
            return self.status()
        self._stop_event.set()
        task, self._task = self._task, None
        return await task
