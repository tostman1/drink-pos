"""RL-14 v13 strictly additive SYNTHETIC evidence, not payable issuance."""

TABLES = (
    "hosted_provider_intents",
    "hosted_reconciliation_leases",
    "hosted_reconciliation_events",
    "hosted_verified_receipts",
)

SQL = (
    """CREATE TABLE IF NOT EXISTS hosted_provider_intents (
        intent_id TEXT PRIMARY KEY NOT NULL CHECK(length(intent_id) BETWEEN 1 AND 128),
        request_id TEXT NOT NULL UNIQUE REFERENCES local_payment_requests(request_id),
        capability TEXT NOT NULL CHECK(capability='SYNTHETIC_ONLY'),
        provider TEXT NOT NULL CHECK(provider='sumup'),
        config_revision TEXT NOT NULL CHECK(length(config_revision) BETWEEN 1 AND 128),
        merchant_code TEXT NOT NULL CHECK(length(merchant_code) BETWEEN 1 AND 128),
        checkout_id TEXT NOT NULL CHECK(length(checkout_id) BETWEEN 1 AND 128),
        checkout_reference TEXT NOT NULL CHECK(length(checkout_reference) BETWEEN 1 AND 64),
        amount_cents INTEGER NOT NULL CHECK(typeof(amount_cents)='integer' AND amount_cents BETWEEN 1 AND 99999999),
        currency TEXT NOT NULL CHECK(currency='EUR'),
        request_sha256 TEXT NOT NULL CHECK(length(request_sha256)=64),
        created_at TEXT NOT NULL,
        UNIQUE(provider,merchant_code,checkout_id),
        UNIQUE(provider,merchant_code,checkout_reference)
    )""",
    """CREATE TABLE IF NOT EXISTS hosted_reconciliation_leases (
        intent_id TEXT PRIMARY KEY NOT NULL REFERENCES hosted_provider_intents(intent_id),
        epoch INTEGER NOT NULL CHECK(typeof(epoch)='integer' AND epoch>=0),
        owner TEXT NOT NULL,
        acquired_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        active INTEGER NOT NULL CHECK(active IN (0,1))
    )""",
    """CREATE TABLE IF NOT EXISTS hosted_reconciliation_events (
        intent_id TEXT NOT NULL REFERENCES hosted_provider_intents(intent_id),
        sequence INTEGER NOT NULL CHECK(typeof(sequence)='integer' AND sequence>0),
        epoch INTEGER NOT NULL CHECK(typeof(epoch)='integer' AND epoch>=0),
        state TEXT NOT NULL CHECK(state IN ('BOUND','LEASED','UNKNOWN','VERIFIED_HELD','INTERVENTION')),
        at TEXT NOT NULL,
        PRIMARY KEY(intent_id,sequence)
    )""",
    """CREATE TABLE IF NOT EXISTS hosted_verified_receipts (
        intent_id TEXT PRIMARY KEY NOT NULL REFERENCES hosted_provider_intents(intent_id),
        provider TEXT NOT NULL,
        merchant_code TEXT NOT NULL,
        checkout_id TEXT NOT NULL,
        checkout_reference TEXT NOT NULL,
        transaction_id TEXT NOT NULL CHECK(length(transaction_id) BETWEEN 1 AND 128),
        amount_cents INTEGER NOT NULL CHECK(typeof(amount_cents)='integer' AND amount_cents BETWEEN 1 AND 99999999),
        currency TEXT NOT NULL CHECK(currency='EUR'),
        observed_at TEXT NOT NULL,
        hold_reason TEXT NOT NULL CHECK(hold_reason IN ('NO_ALLOCATION','SOURCE_DRIFT')),
        UNIQUE(merchant_code,transaction_id)
    )""",
    """CREATE TRIGGER IF NOT EXISTS hosted_receipt_ownership BEFORE INSERT ON hosted_verified_receipts BEGIN
        SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM hosted_provider_intents i
            WHERE i.intent_id=NEW.intent_id AND i.provider=NEW.provider AND i.merchant_code=NEW.merchant_code
            AND i.checkout_id=NEW.checkout_id AND i.checkout_reference=NEW.checkout_reference
            AND i.amount_cents=NEW.amount_cents AND i.currency=NEW.currency)
            THEN RAISE(ABORT,'hosted receipt ownership') END;
        SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM hosted_reconciliation_leases l
            WHERE l.intent_id=NEW.intent_id AND l.active=1 AND NEW.observed_at>=l.acquired_at
            AND NEW.observed_at<l.expires_at)
            OR (SELECT state FROM hosted_reconciliation_events WHERE intent_id=NEW.intent_id ORDER BY sequence DESC LIMIT 1)<>'LEASED'
            THEN RAISE(ABORT,'hosted receipt fence') END;
    END""",
    """CREATE TRIGGER IF NOT EXISTS hosted_event_sequence BEFORE INSERT ON hosted_reconciliation_events BEGIN
        SELECT CASE WHEN NEW.sequence<>(SELECT coalesce(max(sequence),0)+1 FROM hosted_reconciliation_events WHERE intent_id=NEW.intent_id)
            OR NOT EXISTS(SELECT 1 FROM hosted_reconciliation_leases WHERE intent_id=NEW.intent_id AND epoch=NEW.epoch)
            OR EXISTS(SELECT 1 FROM hosted_reconciliation_events WHERE intent_id=NEW.intent_id AND state IN ('VERIFIED_HELD','INTERVENTION'))
            THEN RAISE(ABORT,'hosted event ownership/sequence') END;
        SELECT CASE WHEN (NEW.sequence=1 AND (NEW.state<>'BOUND' OR NEW.epoch<>0))
            OR (NEW.sequence>1 AND NEW.state='BOUND')
            OR (NEW.state='LEASED' AND NOT EXISTS(SELECT 1 FROM hosted_reconciliation_leases
                WHERE intent_id=NEW.intent_id AND active=1 AND acquired_at=NEW.at))
            OR (NEW.state IN ('UNKNOWN','VERIFIED_HELD','INTERVENTION') AND (
                NOT EXISTS(SELECT 1 FROM hosted_reconciliation_leases WHERE intent_id=NEW.intent_id AND active=0)
                OR (SELECT state FROM hosted_reconciliation_events WHERE intent_id=NEW.intent_id ORDER BY sequence DESC LIMIT 1)<>'LEASED'))
            OR (NEW.state='VERIFIED_HELD' AND NOT EXISTS(SELECT 1 FROM hosted_verified_receipts WHERE intent_id=NEW.intent_id AND observed_at=NEW.at))
            THEN RAISE(ABORT,'hosted event state') END;
    END""",
    """CREATE TRIGGER IF NOT EXISTS hosted_lease_fence BEFORE UPDATE ON hosted_reconciliation_leases BEGIN
        SELECT CASE WHEN NEW.intent_id<>OLD.intent_id OR NOT (
            (NEW.epoch=OLD.epoch+1 AND NEW.active=1 AND NEW.acquired_at>=OLD.acquired_at
             AND (OLD.active=0 OR NEW.acquired_at>=OLD.expires_at)
             AND NOT EXISTS(SELECT 1 FROM hosted_reconciliation_events WHERE intent_id=OLD.intent_id AND state IN ('VERIFIED_HELD','INTERVENTION'))) OR
            (NEW.epoch=OLD.epoch AND OLD.active=1 AND NEW.active=0 AND NEW.owner=OLD.owner
             AND NEW.acquired_at=OLD.acquired_at AND NEW.expires_at=OLD.expires_at))
            THEN RAISE(ABORT,'hosted lease fence') END;
    END""",
    """CREATE TRIGGER IF NOT EXISTS hosted_lease_delete BEFORE DELETE ON hosted_reconciliation_leases
        BEGIN SELECT RAISE(ABORT,'retained hosted lease'); END""",
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS {table}_{action.lower()} BEFORE {action} ON {table}
        BEGIN SELECT RAISE(ABORT,'immutable hosted evidence'); END"""
        for table in (TABLES[0], TABLES[2], TABLES[3])
        for action in ("UPDATE", "DELETE")
    ),
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS {table}_replace BEFORE INSERT ON {table}
        WHEN EXISTS(SELECT 1 FROM {table} WHERE {condition})
        BEGIN SELECT RAISE(ABORT,'immutable hosted identity'); END"""
        for table, condition in (
            (
                TABLES[0],
                "intent_id=NEW.intent_id OR request_id=NEW.request_id OR (provider=NEW.provider AND merchant_code=NEW.merchant_code AND (checkout_id=NEW.checkout_id OR checkout_reference=NEW.checkout_reference))",
            ),
            (TABLES[1], "intent_id=NEW.intent_id"),
            (TABLES[2], "intent_id=NEW.intent_id AND sequence=NEW.sequence"),
            (
                TABLES[3],
                "intent_id=NEW.intent_id OR (merchant_code=NEW.merchant_code AND transaction_id=NEW.transaction_id)",
            ),
        )
    ),
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
