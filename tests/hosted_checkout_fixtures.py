"""Deterministic synthetic lookup fixture for hosted checkout reconciliation.

Provider-independent stand-in for the two read-only provider lookups that a
durable central reconciliation must bind before any allocation: checkout
lookup by exact provider checkout ID and authoritative transaction lookup by
exact transaction ID.

Contract (fixed seam for the upcoming durable reconciliation tests):
- Lookup only. There is no creation, modification, allocation, retry or
  cancellation API; the fixture cannot authorize or invent anything.
- Per-ID queues. ``queue_checkout``/``queue_transaction`` queue dict payloads
  or Exception instances in call order; each lookup consumes exactly one
  queued outcome. An id without a remaining outcome raises
  ``HostedLookupError.not_found``; it never invents a payload or re-serves a
  consumed outcome.
- Deterministic call record. Every lookup appends ``(kind, id)``; ``calls``
  and ``call_count`` expose the exact history and call bounds.
- Payload isolation. Lookups return deep copies, so callers cannot mutate
  stored payloads and stored payloads are never mutated.
- Snapshot restart. ``snapshot()`` is a plain mapping of exactly the
  remaining queues plus the call record; ``from_snapshot`` restores both
  exactly, preserving original ids. Restart neither invents outcomes nor
  allocations nor retry authorization.
- Offline. No network, credentials, clock or sleep; plain Python data only.
"""

from __future__ import annotations

import copy

SNAPSHOT_VERSION = 1
_KINDS = ("checkout", "transaction")
_SNAPSHOT_KEYS = {"version", "queues", "calls"}


class HostedLookupError(Exception):
    """Provider-independent lookup failure; unknown never proves payment failure."""

    def __init__(self, category: str, message: str, status_code: int | None = None):
        super().__init__(message)
        self.category = category
        self.message = message
        self.status_code = status_code

    @classmethod
    def unknown(cls, message: str) -> "HostedLookupError":
        return cls("unknown", message)

    @classmethod
    def not_found(cls, message: str) -> "HostedLookupError":
        return cls("not_found", message, status_code=404)


def _identifier(kind: str, value: object) -> str:
    if (
        type(value) is not str
        or not value
        or value != value.strip()
        or any(ord(character) < 32 or ord(character) == 127 for character in value)
    ):
        raise ValueError(f"{kind} id must be a non-empty, untrimmed identifier string")
    return value


def _copy_outcomes(outcomes: object) -> list[object]:
    if type(outcomes) is not list or not all(
        type(outcome) is dict or isinstance(outcome, Exception) for outcome in outcomes
    ):
        raise ValueError("queued outcomes must be a list of dict payloads or Exception instances")
    return [copy.deepcopy(outcome) if type(outcome) is dict else outcome for outcome in outcomes]


class HostedLookupFixture:
    """Queued, call-recorded, snapshot-restartable synthetic lookup store."""

    def __init__(self) -> None:
        self._queues: dict[str, dict[str, list[object]]] = {kind: {} for kind in _KINDS}
        self._calls: list[tuple[str, str]] = []

    # -- queueing -----------------------------------------------------------

    def queue_checkout(self, checkout_id: str, *outcomes: object) -> None:
        """Queue dict payloads or Exception instances for checkout lookups."""
        self._queue("checkout", checkout_id, outcomes)

    def queue_transaction(self, transaction_id: str, *outcomes: object) -> None:
        """Queue dict payloads or Exception instances for transaction lookups."""
        self._queue("transaction", transaction_id, outcomes)

    def _queue(self, kind: str, identifier: str, outcomes: tuple[object, ...]) -> None:
        _identifier(kind, identifier)
        if not outcomes:
            raise ValueError("at least one queued outcome is required")
        stored = _copy_outcomes(list(outcomes))
        self._queues[kind].setdefault(identifier, []).extend(stored)

    # -- lookup ---------------------------------------------------------------

    def lookup_checkout(self, checkout_id: str) -> dict:
        """Consume one queued checkout outcome; record exactly one call."""
        return self._lookup("checkout", checkout_id)

    def lookup_transaction(self, transaction_id: str) -> dict:
        """Consume one queued transaction outcome; record exactly one call."""
        return self._lookup("transaction", transaction_id)

    def _lookup(self, kind: str, identifier: str) -> dict:
        _identifier(kind, identifier)
        self._calls.append((kind, identifier))
        queue = self._queues[kind].get(identifier, [])
        if not queue:
            raise HostedLookupError.not_found(f"{kind} {identifier!r} has no remaining evidence.")
        outcome = queue.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return copy.deepcopy(outcome)

    # -- deterministic introspection -------------------------------------------

    @property
    def calls(self) -> list[tuple[str, str]]:
        """Exact lookup history as (kind, id) pairs, in call order."""
        return list(self._calls)

    @property
    def call_count(self) -> int:
        return len(self._calls)

    def pending(self, kind: str, identifier: str) -> int:
        """Remaining unconsumed outcomes for one id; 0 means no more evidence."""
        if kind not in _KINDS:
            raise ValueError(f"unknown lookup kind {kind!r}")
        _identifier(kind, identifier)
        return len(self._queues[kind].get(identifier, []))

    # -- snapshot restart --------------------------------------------------------

    def snapshot(self) -> dict:
        """Restart state: exactly the remaining queues plus the call record.

        The mapping carries no allocation, authorization or retry state
        because the fixture holds none.
        """
        return {
            "version": SNAPSHOT_VERSION,
            "queues": {
                kind: {identifier: _copy_outcomes(queue) for identifier, queue in by_id.items()}
                for kind, by_id in self._queues.items()
            },
            "calls": [list(call) for call in self._calls],
        }

    @classmethod
    def from_snapshot(cls, state: object) -> "HostedLookupFixture":
        """Rebuild a fixture from ``snapshot()`` state; restores nothing else."""
        if type(state) is not dict or set(state) != _SNAPSHOT_KEYS or state["version"] != SNAPSHOT_VERSION:
            raise ValueError("unsupported hosted lookup snapshot")
        fixture = cls()
        queues = state["queues"]
        if type(queues) is not dict or set(queues) != set(_KINDS):
            raise ValueError("unsupported hosted lookup snapshot queues")
        for kind in _KINDS:
            by_id = queues[kind]
            if type(by_id) is not dict:
                raise ValueError("unsupported hosted lookup snapshot queues")
            for identifier, outcomes in by_id.items():
                _identifier(kind, identifier)
                fixture._queues[kind][identifier] = _copy_outcomes(outcomes)
        calls = state["calls"]
        if type(calls) is not list:
            raise ValueError("unsupported hosted lookup snapshot calls")
        for call in calls:
            if type(call) is not list or len(call) != 2:
                raise ValueError("unsupported hosted lookup snapshot call")
            kind, identifier = call
            if kind not in _KINDS:
                raise ValueError("unsupported hosted lookup snapshot call")
            _identifier(kind, identifier)
            fixture._calls.append((kind, identifier))
        return fixture
