"""DP-043 additive exact-cent ledger. Existing schema literals stay frozen."""

SQL = (
    """CREATE TABLE IF NOT EXISTS credit_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER NOT NULL REFERENCES people(id),
    amount_cents INTEGER NOT NULL CHECK(typeof(amount_cents)='integer' AND amount_cents != 0 AND amount_cents BETWEEN -9223372036854775807 AND 9223372036854775807),
    balance_cents INTEGER NOT NULL CHECK(typeof(balance_cents)='integer' AND balance_cents >= 0),
    action TEXT NOT NULL CHECK(action IN ('adjust','correct')),
    reason TEXT NOT NULL CHECK(length(trim(reason)) BETWEEN 1 AND 500),
    operator TEXT NOT NULL CHECK(operator='sharedadmin'),
    source_entry_id INTEGER UNIQUE REFERENCES credit_entries(id),
    operation_id TEXT NOT NULL UNIQUE CHECK(length(operation_id) BETWEEN 1 AND 128),
    payload TEXT NOT NULL,
    transaction_id INTEGER NOT NULL UNIQUE REFERENCES transactions(id),
    created_at TEXT NOT NULL,
    CHECK((action='adjust' AND source_entry_id IS NULL) OR (action='correct' AND source_entry_id IS NOT NULL))
)""",
    "CREATE INDEX IF NOT EXISTS idx_credit_member ON credit_entries(person_id,id)",
    """CREATE TRIGGER IF NOT EXISTS credit_positive_increasing_id AFTER INSERT ON credit_entries
WHEN NEW.id <= 0 OR EXISTS(SELECT 1 FROM credit_entries WHERE id != NEW.id AND id >= NEW.id)
BEGIN SELECT RAISE(ABORT,'credit IDs must be positive and increase'); END""",
    """CREATE TRIGGER IF NOT EXISTS credit_no_update BEFORE UPDATE ON credit_entries
BEGIN SELECT RAISE(ABORT,'credit entries are immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS credit_no_delete BEFORE DELETE ON credit_entries
BEGIN SELECT RAISE(ABORT,'credit entries are immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS credit_validate BEFORE INSERT ON credit_entries
BEGIN
    SELECT CASE WHEN NEW.id != -1 AND NEW.id <= COALESCE((SELECT MAX(id) FROM credit_entries),0)
        THEN RAISE(ABORT,'credit IDs must increase') END;
    SELECT CASE WHEN EXISTS(SELECT 1 FROM credit_entries WHERE id=NEW.id OR operation_id=NEW.operation_id OR transaction_id=NEW.transaction_id OR source_entry_id=NEW.source_entry_id)
        THEN RAISE(ABORT,'credit entry already exists') END;
    SELECT CASE WHEN NEW.action='correct' AND NOT EXISTS(SELECT 1 FROM credit_entries WHERE id=NEW.source_entry_id AND person_id=NEW.person_id AND action='adjust' AND amount_cents=-NEW.amount_cents)
        THEN RAISE(ABORT,'invalid credit source') END;
    SELECT CASE WHEN NEW.amount_cents > 0 AND NEW.amount_cents > 9223372036854775807-COALESCE((SELECT balance_cents FROM credit_entries WHERE person_id=NEW.person_id ORDER BY id DESC LIMIT 1),0)
        THEN RAISE(ABORT,'credit overflow') END;
    SELECT CASE WHEN NEW.balance_cents != COALESCE((SELECT balance_cents FROM credit_entries WHERE person_id=NEW.person_id ORDER BY id DESC LIMIT 1),0)+NEW.amount_cents
        THEN RAISE(ABORT,'invalid credit balance') END;
END""",
    """CREATE TRIGGER IF NOT EXISTS credit_audit_no_update BEFORE UPDATE ON transactions
WHEN EXISTS(SELECT 1 FROM credit_entries WHERE transaction_id=OLD.id)
BEGIN SELECT RAISE(ABORT,'credit audit is immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS credit_audit_no_delete BEFORE DELETE ON transactions
WHEN EXISTS(SELECT 1 FROM credit_entries WHERE transaction_id=OLD.id)
BEGIN SELECT RAISE(ABORT,'credit audit is immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS credit_audit_no_replace BEFORE INSERT ON transactions
WHEN EXISTS(SELECT 1 FROM credit_entries WHERE transaction_id=NEW.id)
BEGIN SELECT RAISE(ABORT,'credit audit is immutable'); END""",
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
