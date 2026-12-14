"""RL-14 v8 local NONPAYABLE, NOT_ISSUED intentions only; no provider state."""

SQL = (
    """CREATE TABLE IF NOT EXISTS local_payment_requests (
        request_id TEXT PRIMARY KEY NOT NULL CHECK(length(request_id) BETWEEN 1 AND 128 AND instr(request_id,char(0))=0),
        member_id INTEGER NOT NULL REFERENCES people(id) CHECK(member_id>0),
        amount_cents INTEGER NOT NULL CHECK(typeof(amount_cents)='integer' AND amount_cents BETWEEN 1 AND 99999999),
        currency TEXT NOT NULL CHECK(currency='EUR'),
        payload TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS local_payment_claims (
        request_id TEXT NOT NULL REFERENCES local_payment_requests(request_id),
        order_line_id INTEGER NOT NULL REFERENCES order_lines(id) CHECK(order_line_id>0),
        quantity INTEGER NOT NULL CHECK(typeof(quantity)='integer' AND quantity BETWEEN 1 AND 99999999),
        unit_price_cents INTEGER NOT NULL CHECK(typeof(unit_price_cents)='integer' AND unit_price_cents BETWEEN 0 AND 99999999),
        snapshot TEXT NOT NULL,
        PRIMARY KEY(request_id,order_line_id)
    )""",
    """CREATE TABLE IF NOT EXISTS local_payment_history (
        request_id TEXT NOT NULL REFERENCES local_payment_requests(request_id),
        sequence INTEGER NOT NULL CHECK(typeof(sequence)='integer' AND sequence IN (1,2)),
        state TEXT NOT NULL CHECK((sequence=1 AND state='ACTIVE') OR (sequence=2 AND state='INVALIDATED')),
        payload TEXT NOT NULL,
        PRIMARY KEY(request_id,sequence)
    )""",
    """CREATE TABLE IF NOT EXISTS local_payment_operations (
        operation_id TEXT PRIMARY KEY NOT NULL CHECK(length(operation_id) BETWEEN 1 AND 128 AND instr(operation_id,char(0))=0),
        request_id TEXT NOT NULL REFERENCES local_payment_requests(request_id),
        payload TEXT NOT NULL
    )""",
    """CREATE TRIGGER IF NOT EXISTS local_payment_claim_overlap BEFORE INSERT ON local_payment_claims BEGIN
        SELECT CASE WHEN EXISTS(SELECT 1 FROM local_payment_claims c WHERE c.order_line_id=NEW.order_line_id
            AND NOT EXISTS(SELECT 1 FROM local_payment_history h WHERE h.request_id=c.request_id AND h.state='INVALIDATED'))
            THEN RAISE(ABORT,'overlapping local payment reservation') END;
        SELECT CASE WHEN EXISTS(SELECT 1 FROM local_payment_history WHERE request_id=NEW.request_id)
            THEN RAISE(ABORT,'sealed local payment claims') END;
    END""",
    """CREATE TRIGGER IF NOT EXISTS local_payment_history_sequence BEFORE INSERT ON local_payment_history BEGIN
        SELECT CASE WHEN NEW.sequence<>(SELECT coalesce(max(sequence),0)+1 FROM local_payment_history WHERE request_id=NEW.request_id)
            OR NOT EXISTS(SELECT 1 FROM local_payment_claims WHERE request_id=NEW.request_id)
            THEN RAISE(ABORT,'local payment history ownership/sequence') END;
        SELECT CASE WHEN NEW.sequence=1 AND
            (SELECT sum(quantity*unit_price_cents) FROM local_payment_claims WHERE request_id=NEW.request_id)<>
            (SELECT amount_cents FROM local_payment_requests WHERE request_id=NEW.request_id)
            THEN RAISE(ABORT,'local payment claim total mismatch') END;
    END""",
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS {table}_{action.lower()} BEFORE {action} ON {table}
        BEGIN SELECT RAISE(ABORT,'immutable local payment evidence'); END"""
        for table in (
            "local_payment_requests",
            "local_payment_claims",
            "local_payment_history",
            "local_payment_operations",
        )
        for action in ("UPDATE", "DELETE")
    ),
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS {table}_replace BEFORE INSERT ON {table}
        WHEN EXISTS(SELECT 1 FROM {table} WHERE {condition})
        BEGIN SELECT RAISE(ABORT,'immutable local payment identity'); END"""
        for table, condition in (
            ("local_payment_requests", "request_id=NEW.request_id"),
            ("local_payment_claims", "request_id=NEW.request_id AND order_line_id=NEW.order_line_id"),
            ("local_payment_history", "request_id=NEW.request_id AND sequence=NEW.sequence"),
            ("local_payment_operations", "operation_id=NEW.operation_id"),
        )
    ),
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
