"""DP-046 additive manual positions; frozen v1–5 DDL is not modified."""


def canonical_decimal(column):
    """Canonical unsigned decimal, at most six integer/fractional digits."""
    integer = f"CASE WHEN instr({column},'.')=0 THEN {column} ELSE substr({column},1,instr({column},'.')-1) END"
    return f"""instr({column},char(0))=0 AND {column} NOT GLOB '*[^0-9.]*' AND length({column}) BETWEEN 1 AND 13
        AND length({column})-length(replace({column},'.','')) <= 1
        AND length({integer}) BETWEEN 1 AND 6
        AND (length({integer})=1 OR substr({integer},1,1)!='0')
        AND (instr({column},'.')=0 OR
            (length({column})-instr({column},'.') BETWEEN 1 AND 6 AND substr({column},-1)!='0'))"""


def decimal_parts(column):
    integer = f"CAST({column} AS INTEGER)"
    fraction = f"CASE WHEN instr({column},'.')=0 THEN 0 ELSE CAST(substr(substr({column},instr({column},'.')+1)||'000000',1,6) AS INTEGER) END"
    return integer, f"({fraction})"


Q, q = decimal_parts("NEW.quantity")
P, p = decimal_parts("NEW.unit_price_eur")
CROSS = f"({Q}*{p}+{P}*{q})"
# Decompose micro-unit product before multiplying: every intermediate fits signed
# int64 (cross < 2e12, fraction product < 1e12, total cents < 1e14).
# Integer division plus half a cent implements positive ROUND_HALF_UP exactly.
EXACT_CENTS = f"({Q}*{P}*100+{CROSS}/10000+(({CROSS}%10000)*1000000+{q}*{p}+5000000000)/10000000000)"

SQL = (
    f"""CREATE TABLE IF NOT EXISTS event_manual_positions (
    id INTEGER PRIMARY KEY AUTOINCREMENT CHECK(id > 0),
    event_id INTEGER NOT NULL REFERENCES event_sessions(id),
    description TEXT NOT NULL CHECK(length(trim(description)) BETWEEN 1 AND 180),
    quantity TEXT NOT NULL CHECK(({canonical_decimal("quantity")}) AND quantity!='0'),
    unit TEXT NOT NULL CHECK(length(trim(unit)) BETWEEN 1 AND 40),
    unit_price_eur TEXT NOT NULL CHECK({canonical_decimal("unit_price_eur")}),
    subtotal_cents INTEGER NOT NULL CHECK(typeof(subtotal_cents)='integer' AND subtotal_cents BETWEEN 0 AND 99999999999999),
    operator TEXT NOT NULL CHECK(operator='sharedadmin'),
    operation_id TEXT NOT NULL UNIQUE CHECK(length(trim(operation_id)) BETWEEN 1 AND 128),
    payload TEXT NOT NULL,
    result TEXT NOT NULL,
    transaction_id INTEGER NOT NULL UNIQUE REFERENCES transactions(id),
    created_at TEXT NOT NULL
)""",
    "CREATE INDEX IF NOT EXISTS idx_event_manual_event ON event_manual_positions(event_id,id)",
    f"""CREATE TRIGGER IF NOT EXISTS event_manual_validate BEFORE INSERT ON event_manual_positions
BEGIN
    SELECT CASE WHEN NEW.subtotal_cents != {EXACT_CENTS}
        THEN RAISE(ABORT,'invalid manual subtotal') END;
    SELECT CASE WHEN EXISTS(SELECT 1 FROM event_manual_positions WHERE id=NEW.id OR operation_id=NEW.operation_id OR transaction_id=NEW.transaction_id)
        THEN RAISE(ABORT,'manual position already exists') END;
    SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM event_sessions WHERE id=NEW.event_id AND status='ACTIVE')
        THEN RAISE(ABORT,'invalid or closed event') END;
END""",
    """CREATE TRIGGER IF NOT EXISTS event_manual_no_update BEFORE UPDATE ON event_manual_positions
BEGIN SELECT RAISE(ABORT,'manual positions are immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_manual_no_delete BEFORE DELETE ON event_manual_positions
BEGIN SELECT RAISE(ABORT,'manual positions are immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_manual_audit_no_update BEFORE UPDATE ON transactions
WHEN EXISTS(SELECT 1 FROM event_manual_positions WHERE transaction_id=OLD.id)
BEGIN SELECT RAISE(ABORT,'manual position audit is immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_manual_audit_no_delete BEFORE DELETE ON transactions
WHEN EXISTS(SELECT 1 FROM event_manual_positions WHERE transaction_id=OLD.id)
BEGIN SELECT RAISE(ABORT,'manual position audit is immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS event_manual_audit_no_replace BEFORE INSERT ON transactions
WHEN EXISTS(SELECT 1 FROM event_manual_positions WHERE transaction_id=NEW.id)
BEGIN SELECT RAISE(ABORT,'manual position audit is immutable'); END""",
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
