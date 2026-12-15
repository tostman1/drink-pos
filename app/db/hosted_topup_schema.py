"""DP-045 v15 additive CREDIT_TOPUP companions using the frozen hosted fence.

The v13 debt schema is not changed. Both purposes share one store/lookup algorithm;
cross-purpose triggers reserve the same intent, checkout and receipt namespace.
"""

from .hosted_reconciliation_schema import SQL as DEBT_SQL

TABLES = (
    "hosted_topup_intents",
    "hosted_topup_leases",
    "hosted_topup_events",
    "hosted_topup_receipts",
    "hosted_topup_fundings",
)
NAMES = dict(
    zip(
        (
            "hosted_provider_intents",
            "hosted_reconciliation_leases",
            "hosted_reconciliation_events",
            "hosted_verified_receipts",
        ),
        TABLES,
    )
)


def companion(statement):
    for old, new in NAMES.items():
        statement = statement.replace(old, new)
    return (
        statement.replace("hosted_", "topup_", 1)
        if statement.startswith("CREATE TRIGGER IF NOT EXISTS hosted_")
        else statement
    )


SQL = (
    """CREATE TABLE IF NOT EXISTS hosted_topup_intents (
        intent_id TEXT PRIMARY KEY NOT NULL CHECK(length(intent_id) BETWEEN 1 AND 128),
        operation_id TEXT NOT NULL UNIQUE CHECK(length(operation_id) BETWEEN 1 AND 128),
        purpose TEXT NOT NULL CHECK(purpose='CREDIT_TOPUP'),
        member_id INTEGER NOT NULL REFERENCES people(id),
        capability TEXT NOT NULL CHECK(capability='SYNTHETIC_ONLY'),
        provider TEXT NOT NULL CHECK(provider='sumup'),
        config_revision TEXT NOT NULL CHECK(length(config_revision) BETWEEN 1 AND 128),
        merchant_code TEXT NOT NULL CHECK(length(merchant_code) BETWEEN 1 AND 128),
        checkout_id TEXT NOT NULL CHECK(length(checkout_id) BETWEEN 1 AND 128),
        checkout_reference TEXT NOT NULL CHECK(length(checkout_reference) BETWEEN 1 AND 64),
        amount_cents INTEGER NOT NULL CHECK(typeof(amount_cents)='integer' AND amount_cents BETWEEN 1 AND 99999999),
        currency TEXT NOT NULL CHECK(currency='EUR'),
        created_at TEXT NOT NULL,
        UNIQUE(provider,merchant_code,checkout_id),
        UNIQUE(provider,merchant_code,checkout_reference)
    )""",
    *(companion(s).replace("request_id=NEW.request_id OR ", "operation_id=NEW.operation_id OR ") for s in DEBT_SQL[1:]),
    """CREATE TABLE IF NOT EXISTS hosted_topup_fundings (
        intent_id TEXT PRIMARY KEY NOT NULL REFERENCES hosted_topup_receipts(intent_id),
        operation_id TEXT NOT NULL UNIQUE REFERENCES operation_receipts(operation_id) DEFERRABLE INITIALLY DEFERRED,
        credit_entry_id INTEGER NOT NULL UNIQUE REFERENCES credit_entries(id),
        capability TEXT NOT NULL CHECK(capability='SYNTHETIC_ONLY'),
        funded_at TEXT NOT NULL
    )""",
    """CREATE TRIGGER IF NOT EXISTS topup_funding_ownership BEFORE INSERT ON hosted_topup_fundings BEGIN
        SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM hosted_topup_intents i
            JOIN hosted_topup_receipts r ON r.intent_id=i.intent_id
            JOIN credit_entries e ON e.id=NEW.credit_entry_id
            JOIN transactions t ON t.id=e.transaction_id
            WHERE i.intent_id=NEW.intent_id AND i.operation_id=NEW.operation_id
            AND e.operation_id=i.operation_id AND e.person_id=i.member_id AND e.amount_cents=i.amount_cents
            AND e.action='adjust' AND e.source_entry_id IS NULL AND r.hold_reason='NO_ALLOCATION'
            AND t.type='CREDIT_FUNDING_CARD_RECORDED' AND t.total=0)
            THEN RAISE(ABORT,'topup funding ownership') END;
    END""",
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS topup_funding_{action.lower()} BEFORE {action} ON hosted_topup_fundings
        BEGIN SELECT RAISE(ABORT,'immutable topup funding'); END"""
        for action in ("UPDATE", "DELETE")
    ),
    """CREATE TRIGGER IF NOT EXISTS topup_funding_replace BEFORE INSERT ON hosted_topup_fundings
        WHEN EXISTS(SELECT 1 FROM hosted_topup_fundings WHERE intent_id=NEW.intent_id OR operation_id=NEW.operation_id OR credit_entry_id=NEW.credit_entry_id)
        BEGIN SELECT RAISE(ABORT,'immutable topup funding identity'); END""",
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS topup_namespace_{table} BEFORE INSERT ON {table}
        WHEN EXISTS(SELECT 1 FROM {other} WHERE intent_id=NEW.intent_id OR
            (provider=NEW.provider AND merchant_code=NEW.merchant_code AND
             (checkout_id=NEW.checkout_id OR checkout_reference=NEW.checkout_reference)))
        BEGIN SELECT RAISE(ABORT,'shared hosted intent namespace'); END"""
        for table, other in (("hosted_provider_intents", TABLES[0]), (TABLES[0], "hosted_provider_intents"))
    ),
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS topup_receipt_namespace_{table} BEFORE INSERT ON {table}
        WHEN EXISTS(SELECT 1 FROM {other} WHERE merchant_code=NEW.merchant_code AND transaction_id=NEW.transaction_id)
        BEGIN SELECT RAISE(ABORT,'shared hosted receipt namespace'); END"""
        for table, other in (("hosted_verified_receipts", TABLES[3]), (TABLES[3], "hosted_verified_receipts"))
    ),
    """CREATE TRIGGER IF NOT EXISTS topup_no_adjustment_correction BEFORE INSERT ON credit_entries
        WHEN EXISTS(SELECT 1 FROM hosted_topup_fundings WHERE credit_entry_id=NEW.source_entry_id)
        BEGIN SELECT RAISE(ABORT,'verified topup requires separate reconciliation'); END""",
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
