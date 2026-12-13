"""DP-046 additive provenance; base DDL and v1–4 receipts remain frozen."""

SQL = (
    """CREATE TABLE IF NOT EXISTS event_quantity_adjustments (
    id INTEGER PRIMARY KEY AUTOINCREMENT CHECK(id > 0),
    event_id INTEGER NOT NULL REFERENCES event_sessions(id),
    line_id INTEGER NOT NULL REFERENCES event_lines(id),
    delta INTEGER NOT NULL CHECK(typeof(delta)='integer' AND delta BETWEEN -2147483647 AND 2147483647 AND delta != 0),
    revision INTEGER NOT NULL CHECK(typeof(revision)='integer' AND revision > 0),
    reason TEXT NOT NULL CHECK(length(trim(reason)) BETWEEN 1 AND 500),
    operator TEXT NOT NULL CHECK(operator IN ('sharedadmin','eventmode')),
    operation_id TEXT NOT NULL UNIQUE CHECK(length(trim(operation_id)) BETWEEN 1 AND 128),
    payload TEXT NOT NULL,
    result TEXT NOT NULL,
    transaction_id INTEGER NOT NULL UNIQUE REFERENCES transactions(id),
    created_at TEXT NOT NULL,
    UNIQUE(line_id,revision)
)""",
    "CREATE INDEX IF NOT EXISTS idx_event_quantity_source ON event_quantity_adjustments(event_id,line_id)",
    """CREATE TRIGGER IF NOT EXISTS event_quantity_validate BEFORE INSERT ON event_quantity_adjustments
BEGIN
    SELECT CASE WHEN EXISTS(SELECT 1 FROM event_quantity_adjustments WHERE id=NEW.id OR operation_id=NEW.operation_id OR transaction_id=NEW.transaction_id OR (line_id=NEW.line_id AND revision=NEW.revision))
        THEN RAISE(ABORT,'event adjustment already exists') END;
    SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM event_lines l JOIN event_sessions e ON e.id=l.event_id WHERE l.id=NEW.line_id AND l.event_id=NEW.event_id AND e.status='ACTIVE')
        THEN RAISE(ABORT,'invalid or closed event source') END;
    SELECT CASE WHEN NEW.revision != 1+(SELECT COUNT(*) FROM event_quantity_adjustments WHERE line_id=NEW.line_id)
        THEN RAISE(ABORT,'stale event revision') END;
    SELECT CASE WHEN (SELECT quantity FROM event_lines WHERE id=NEW.line_id)+COALESCE((SELECT SUM(delta) FROM event_quantity_adjustments WHERE line_id=NEW.line_id),0)+NEW.delta NOT BETWEEN 0 AND 2147483647
        THEN RAISE(ABORT,'invalid effective event quantity') END;
END""",
    """CREATE TRIGGER IF NOT EXISTS event_quantity_no_update BEFORE UPDATE ON event_quantity_adjustments
BEGIN SELECT RAISE(ABORT,'event adjustments are immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_quantity_no_delete BEFORE DELETE ON event_quantity_adjustments
BEGIN SELECT RAISE(ABORT,'event adjustments are immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_original_valid_quantity BEFORE INSERT ON event_lines
WHEN typeof(NEW.quantity) != 'integer' OR NEW.quantity NOT BETWEEN 0 AND 2147483647
BEGIN SELECT RAISE(ABORT,'invalid original event quantity'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_original_no_update BEFORE UPDATE ON event_lines
BEGIN SELECT RAISE(ABORT,'event bookings are immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_original_no_delete BEFORE DELETE ON event_lines
BEGIN SELECT RAISE(ABORT,'event bookings are immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_original_no_replace BEFORE INSERT ON event_lines
WHEN EXISTS(SELECT 1 FROM event_lines WHERE id=NEW.id)
BEGIN SELECT RAISE(ABORT,'event bookings are immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_quantity_audit_no_update BEFORE UPDATE ON transactions
WHEN EXISTS(SELECT 1 FROM event_quantity_adjustments WHERE transaction_id=OLD.id)
BEGIN SELECT RAISE(ABORT,'event adjustment audit is immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_quantity_audit_no_delete BEFORE DELETE ON transactions
WHEN EXISTS(SELECT 1 FROM event_quantity_adjustments WHERE transaction_id=OLD.id)
BEGIN SELECT RAISE(ABORT,'event adjustment audit is immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_quantity_audit_no_replace BEFORE INSERT ON transactions
WHEN EXISTS(SELECT 1 FROM event_quantity_adjustments WHERE transaction_id=NEW.id)
BEGIN SELECT RAISE(ABORT,'event adjustment audit is immutable'); END""",
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
