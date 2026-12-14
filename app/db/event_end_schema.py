"""DP-046 v10 successful no-mail finalization receipts; no pending/mail claim."""

SQL = (
    """CREATE TABLE IF NOT EXISTS event_end_receipts (
        operation_id TEXT PRIMARY KEY NOT NULL CHECK(length(operation_id) BETWEEN 1 AND 128 AND instr(operation_id,char(0))=0 AND operation_id=trim(operation_id)),
        event_id INTEGER NOT NULL UNIQUE REFERENCES event_sessions(id) CHECK(typeof(event_id)='integer' AND event_id>0),
        payload TEXT NOT NULL,
        result TEXT NOT NULL
    )""",
    """CREATE TRIGGER IF NOT EXISTS event_end_receipts_closed BEFORE INSERT ON event_end_receipts
        WHEN NOT EXISTS(SELECT 1 FROM event_sessions WHERE id=NEW.event_id AND status='CLOSED' AND invoice_mail_sent=0)
        BEGIN SELECT RAISE(ABORT,'no closed no-mail event'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_end_receipts_replace BEFORE INSERT ON event_end_receipts
        WHEN EXISTS(SELECT 1 FROM event_end_receipts WHERE operation_id=NEW.operation_id OR event_id=NEW.event_id)
        BEGIN SELECT RAISE(ABORT,'immutable event close identity'); END""",
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS event_end_receipts_{action.lower()} BEFORE {action} ON event_end_receipts
        BEGIN SELECT RAISE(ABORT,'immutable event close receipt'); END"""
        for action in ("UPDATE", "DELETE")
    ),
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
