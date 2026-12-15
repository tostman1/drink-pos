"""RL-14 v14 additive exact SYNTHETIC settlement evidence, not a ledger."""

TABLES = ("hosted_allocations", "hosted_allocation_sources")
SQL = (
    """CREATE TABLE IF NOT EXISTS hosted_allocations (
        intent_id TEXT PRIMARY KEY NOT NULL REFERENCES hosted_verified_receipts(intent_id),
        request_id TEXT NOT NULL UNIQUE REFERENCES local_payment_requests(request_id),
        operation_id TEXT NOT NULL UNIQUE REFERENCES operation_receipts(operation_id) DEFERRABLE INITIALLY DEFERRED,
        merchant_code TEXT NOT NULL,
        provider_transaction_id TEXT NOT NULL,
        transaction_id INTEGER NOT NULL UNIQUE REFERENCES transactions(id),
        amount_cents INTEGER NOT NULL CHECK(typeof(amount_cents)='integer' AND amount_cents BETWEEN 1 AND 99999999),
        capability TEXT NOT NULL CHECK(capability='SYNTHETIC_ONLY'),
        allocated_at TEXT NOT NULL,
        UNIQUE(merchant_code,provider_transaction_id)
    )""",
    """CREATE TABLE IF NOT EXISTS hosted_allocation_sources (
        intent_id TEXT NOT NULL REFERENCES hosted_allocations(intent_id),
        source_transaction_item_id INTEGER NOT NULL UNIQUE REFERENCES booking_sources(transaction_item_id),
        original_order_line_id INTEGER NOT NULL REFERENCES order_lines(id),
        payment_transaction_item_id INTEGER NOT NULL UNIQUE REFERENCES transaction_items(id),
        quantity INTEGER NOT NULL CHECK(typeof(quantity)='integer' AND quantity>0),
        unit_price_cents INTEGER NOT NULL CHECK(typeof(unit_price_cents)='integer' AND unit_price_cents>=0),
        amount_cents INTEGER NOT NULL CHECK(typeof(amount_cents)='integer' AND amount_cents=quantity*unit_price_cents),
        source_json TEXT NOT NULL,
        PRIMARY KEY(intent_id,source_transaction_item_id)
    )""",
    """CREATE TRIGGER IF NOT EXISTS hosted_allocation_ownership BEFORE INSERT ON hosted_allocations BEGIN
        SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM hosted_verified_receipts r
            JOIN hosted_provider_intents i ON i.intent_id=r.intent_id
            JOIN transactions t ON t.id=NEW.transaction_id
            JOIN local_payment_requests p ON p.request_id=i.request_id
            WHERE r.intent_id=NEW.intent_id AND i.request_id=NEW.request_id
            AND r.merchant_code=NEW.merchant_code AND r.transaction_id=NEW.provider_transaction_id
            AND r.amount_cents=NEW.amount_cents AND r.hold_reason='NO_ALLOCATION'
            AND t.type='PAID_SUMUP' AND t.person_id=p.member_id AND t.total=NEW.amount_cents/100.0)
            THEN RAISE(ABORT,'hosted allocation ownership') END;
    END""",
    """CREATE TRIGGER IF NOT EXISTS hosted_allocation_source_ownership BEFORE INSERT ON hosted_allocation_sources BEGIN
        SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM booking_sources bs
            JOIN transaction_items s ON s.id=bs.transaction_item_id
            JOIN transaction_items p ON p.id=NEW.payment_transaction_item_id
            JOIN hosted_allocations a ON a.intent_id=NEW.intent_id
            WHERE s.id=NEW.source_transaction_item_id AND bs.original_order_line_id=NEW.original_order_line_id
            AND s.kind='CONSUME' AND s.quantity=NEW.quantity AND s.unit_price_eur=NEW.unit_price_cents/100.0
            AND p.transaction_id=a.transaction_id AND p.kind='PAID_SUMUP' AND p.quantity=s.quantity
            AND p.person_id=s.person_id AND p.item_id IS s.item_id
            AND p.unit_price_eur=s.unit_price_eur AND p.unit_purchase_price_eur=s.unit_purchase_price_eur
            AND p.item_name_snapshot IS s.item_name_snapshot AND p.item_short_label_snapshot IS s.item_short_label_snapshot)
            THEN RAISE(ABORT,'hosted allocation source ownership') END;
    END""",
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS {table}_{action.lower()} BEFORE {action} ON {table}
        BEGIN SELECT RAISE(ABORT,'immutable hosted allocation'); END"""
        for table in TABLES
        for action in ("UPDATE", "DELETE")
    ),
    """CREATE TRIGGER IF NOT EXISTS hosted_allocations_replace BEFORE INSERT ON hosted_allocations
        WHEN EXISTS(SELECT 1 FROM hosted_allocations WHERE intent_id=NEW.intent_id OR request_id=NEW.request_id
            OR operation_id=NEW.operation_id OR transaction_id=NEW.transaction_id
            OR (merchant_code=NEW.merchant_code AND provider_transaction_id=NEW.provider_transaction_id))
        BEGIN SELECT RAISE(ABORT,'immutable hosted allocation identity'); END""",
    """CREATE TRIGGER IF NOT EXISTS hosted_allocation_sources_replace BEFORE INSERT ON hosted_allocation_sources
        WHEN EXISTS(SELECT 1 FROM hosted_allocation_sources WHERE source_transaction_item_id=NEW.source_transaction_item_id
            OR payment_transaction_item_id=NEW.payment_transaction_item_id)
        BEGIN SELECT RAISE(ABORT,'immutable hosted allocation source'); END""",
    *tuple(
        f"""CREATE TRIGGER IF NOT EXISTS hosted_source_{table}_guard BEFORE INSERT ON {table}
        WHEN EXISTS(SELECT 1 FROM hosted_allocation_sources WHERE source_transaction_item_id=NEW.source_transaction_item_id)
        BEGIN SELECT RAISE(ABORT,'hosted settled source requires intervention'); END"""
        for table in ("credit_allocations", "correction_details", "credit_round_sources")
    ),
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
