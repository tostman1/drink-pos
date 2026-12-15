"""RL-14/DP-045 v16 additive, irreversible synthetic creation journal.

An immutable attempt is a permanent creation fence, NOT an expiring lease.
Only sanitized acknowledged results can enter the existing debt binding namespace.
"""

TABLES = ("hosted_creation_attempts", "hosted_creation_events", "hosted_creation_results")

SQL = (
    """CREATE TABLE IF NOT EXISTS hosted_creation_attempts (
        operation_id TEXT PRIMARY KEY NOT NULL,
        request_id TEXT NOT NULL UNIQUE REFERENCES local_payment_requests(request_id),
        provider TEXT NOT NULL CHECK(provider='sumup'),
        merchant_code TEXT NOT NULL,
        config_revision TEXT NOT NULL,
        checkout_reference TEXT NOT NULL,
        amount_cents INTEGER NOT NULL CHECK(typeof(amount_cents)='integer' AND amount_cents BETWEEN 1 AND 99999999),
        currency TEXT NOT NULL CHECK(currency='EUR'),
        expires_at TEXT NOT NULL,
        request_sha256 TEXT NOT NULL CHECK(length(request_sha256)=64),
        owner TEXT NOT NULL,
        fence TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL,
        UNIQUE(provider,merchant_code,checkout_reference)
    )""",
    """CREATE TABLE IF NOT EXISTS hosted_creation_events (
        operation_id TEXT NOT NULL REFERENCES hosted_creation_attempts(operation_id),
        sequence INTEGER NOT NULL CHECK(typeof(sequence)='integer' AND sequence BETWEEN 1 AND 3),
        state TEXT NOT NULL CHECK(state IN ('ATTEMPTED','UNKNOWN','RESULT_HELD','BOUND')),
        at TEXT NOT NULL,
        PRIMARY KEY(operation_id,sequence)
    )""",
    """CREATE TABLE IF NOT EXISTS hosted_creation_results (
        operation_id TEXT PRIMARY KEY NOT NULL REFERENCES hosted_creation_attempts(operation_id),
        checkout_id TEXT NOT NULL,
        checkout_reference TEXT NOT NULL,
        checkout_url TEXT NOT NULL CHECK(length(checkout_url) BETWEEN 1 AND 4096),
        observed_at TEXT NOT NULL,
        UNIQUE(checkout_id)
    )""",
    """CREATE TRIGGER IF NOT EXISTS creation_event_sequence BEFORE INSERT ON hosted_creation_events BEGIN
        SELECT CASE WHEN NEW.sequence<>(SELECT coalesce(max(sequence),0)+1 FROM hosted_creation_events WHERE operation_id=NEW.operation_id)
            OR NEW.at<(SELECT created_at FROM hosted_creation_attempts WHERE operation_id=NEW.operation_id)
            OR EXISTS(SELECT 1 FROM hosted_creation_events WHERE operation_id=NEW.operation_id AND at>NEW.at)
            OR (NEW.sequence=1 AND (NEW.state<>'ATTEMPTED' OR NEW.at<>(SELECT created_at FROM hosted_creation_attempts WHERE operation_id=NEW.operation_id)))
            OR (NEW.sequence=2 AND (NEW.state NOT IN ('UNKNOWN','RESULT_HELD') OR
                (SELECT state FROM hosted_creation_events WHERE operation_id=NEW.operation_id ORDER BY sequence DESC LIMIT 1)<>'ATTEMPTED'))
            OR (NEW.sequence=3 AND (NEW.state<>'BOUND' OR
                (SELECT state FROM hosted_creation_events WHERE operation_id=NEW.operation_id ORDER BY sequence DESC LIMIT 1)<>'RESULT_HELD'))
            OR (NEW.state='RESULT_HELD' AND NOT EXISTS(SELECT 1 FROM hosted_creation_results WHERE operation_id=NEW.operation_id AND observed_at=NEW.at))
            OR (NEW.state='BOUND' AND NOT EXISTS(SELECT 1 FROM hosted_provider_intents WHERE intent_id=NEW.operation_id))
            THEN RAISE(ABORT,'creation event ownership/state') END;
    END""",
    """CREATE TRIGGER IF NOT EXISTS creation_result_ownership BEFORE INSERT ON hosted_creation_results BEGIN
        SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM hosted_creation_attempts a
            JOIN hosted_creation_events e ON e.operation_id=a.operation_id
            WHERE a.operation_id=NEW.operation_id AND a.checkout_reference=NEW.checkout_reference
            AND e.sequence=1 AND e.state='ATTEMPTED' AND NEW.observed_at>=e.at)
            OR EXISTS(SELECT 1 FROM hosted_creation_events WHERE operation_id=NEW.operation_id AND sequence>1)
            OR EXISTS(SELECT 1 FROM hosted_provider_intents WHERE checkout_id=NEW.checkout_id)
            OR EXISTS(SELECT 1 FROM hosted_topup_intents WHERE checkout_id=NEW.checkout_id)
            THEN RAISE(ABORT,'creation result ownership/namespace') END;
    END""",
    """CREATE TRIGGER IF NOT EXISTS creation_attempt_namespace BEFORE INSERT ON hosted_creation_attempts BEGIN
        SELECT CASE WHEN EXISTS(SELECT 1 FROM hosted_provider_intents WHERE intent_id=NEW.operation_id OR request_id=NEW.request_id OR
            (provider=NEW.provider AND merchant_code=NEW.merchant_code AND checkout_reference=NEW.checkout_reference))
            OR EXISTS(SELECT 1 FROM hosted_topup_intents WHERE intent_id=NEW.operation_id OR operation_id=NEW.operation_id OR
            (provider=NEW.provider AND merchant_code=NEW.merchant_code AND checkout_reference=NEW.checkout_reference))
            OR EXISTS(SELECT 1 FROM local_payment_operations WHERE operation_id=NEW.operation_id)
            OR EXISTS(SELECT 1 FROM credit_entries WHERE operation_id=NEW.operation_id)
            OR EXISTS(SELECT 1 FROM operation_receipts WHERE operation_id=NEW.operation_id)
            THEN RAISE(ABORT,'creation attempt namespace') END;
    END""",
    """CREATE TRIGGER IF NOT EXISTS creation_debt_namespace BEFORE INSERT ON hosted_provider_intents BEGIN
        SELECT CASE WHEN EXISTS(SELECT 1 FROM hosted_creation_attempts a WHERE
            (a.operation_id=NEW.intent_id OR a.request_id=NEW.request_id OR
             (a.provider=NEW.provider AND a.merchant_code=NEW.merchant_code AND a.checkout_reference=NEW.checkout_reference))
            AND NOT EXISTS(SELECT 1 FROM hosted_creation_results r WHERE r.operation_id=a.operation_id
                AND a.operation_id=NEW.intent_id AND a.request_id=NEW.request_id AND a.provider=NEW.provider
                AND a.merchant_code=NEW.merchant_code AND a.config_revision=NEW.config_revision
                AND a.checkout_reference=NEW.checkout_reference AND a.amount_cents=NEW.amount_cents
                AND a.currency=NEW.currency AND a.request_sha256=NEW.request_sha256 AND r.checkout_id=NEW.checkout_id))
            OR EXISTS(SELECT 1 FROM hosted_creation_results WHERE checkout_id=NEW.checkout_id AND operation_id<>NEW.intent_id)
            THEN RAISE(ABORT,'creation debt namespace') END;
    END""",
    """CREATE TRIGGER IF NOT EXISTS creation_topup_namespace BEFORE INSERT ON hosted_topup_intents BEGIN
        SELECT CASE WHEN EXISTS(SELECT 1 FROM hosted_creation_attempts WHERE operation_id=NEW.intent_id OR operation_id=NEW.operation_id OR
            (provider=NEW.provider AND merchant_code=NEW.merchant_code AND checkout_reference=NEW.checkout_reference))
            OR EXISTS(SELECT 1 FROM hosted_creation_results WHERE checkout_id=NEW.checkout_id)
            THEN RAISE(ABORT,'creation topup namespace') END;
    END""",
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS creation_operation_namespace_{table} BEFORE INSERT ON {table}
        WHEN EXISTS(SELECT 1 FROM hosted_creation_attempts WHERE operation_id=NEW.operation_id)
        BEGIN SELECT RAISE(ABORT,'reserved creation operation'); END"""
        for table in ("credit_entries", "local_payment_operations", "operation_receipts")
    ),
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS creation_{table}_{action.lower()} BEFORE {action} ON {table}
        BEGIN SELECT RAISE(ABORT,'immutable creation evidence'); END"""
        for table in TABLES
        for action in ("UPDATE", "DELETE")
    ),
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS creation_{table}_replace BEFORE INSERT ON {table}
        WHEN EXISTS(SELECT 1 FROM {table} WHERE {condition})
        BEGIN SELECT RAISE(ABORT,'immutable creation identity'); END"""
        for table, condition in (
            (
                TABLES[0],
                "operation_id=NEW.operation_id OR request_id=NEW.request_id OR fence=NEW.fence OR (provider=NEW.provider AND merchant_code=NEW.merchant_code AND checkout_reference=NEW.checkout_reference)",
            ),
            (TABLES[1], "operation_id=NEW.operation_id AND sequence=NEW.sequence"),
            (TABLES[2], "operation_id=NEW.operation_id OR checkout_id=NEW.checkout_id"),
        )
    ),
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
