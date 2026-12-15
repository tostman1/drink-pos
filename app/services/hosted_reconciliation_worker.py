"""DP-045 explicit synthetic worker using the existing sequential lifecycle loop.

No default lookup, credentials, activation or financial writer. The caller must
supply the capability-gated store; durable leases remain owned by that store.
"""

try:
    from app.services.hosted_reconciliation import SQLiteHostedReconciliationStore
    from app.services.reminder_scheduler import ReminderScheduler
except ImportError:
    from services.hosted_reconciliation import SQLiteHostedReconciliationStore
    from services.reminder_scheduler import ReminderScheduler


class HostedReconciliationWorker(ReminderScheduler):
    def __init__(self, store, *, owner, limit=100, wakeup_seconds=60):
        if not isinstance(store, SQLiteHostedReconciliationStore):
            raise ValueError("Explicit synthetic hosted store required")
        # Validate before starting, without issuing any lookup or writing state.
        try:
            from app.services.hosted_reconciliation import _identity, _integer
        except ImportError:
            from services.hosted_reconciliation import _identity, _integer
        _identity(owner)
        _integer(limit, 1, 100)

        class Tick:
            def schedule(self):
                return store.reconcile_pending(owner=owner, limit=limit)

        super().__init__(Tick(), wakeup_seconds=wakeup_seconds)
