"""DP-043 additive settlement allocations; the v4 ledger remains frozen."""

SQL = (
    """CREATE TABLE IF NOT EXISTS credit_round_sources (
    deduction_id INTEGER PRIMARY KEY REFERENCES round_deductions(id),
    source_transaction_item_id INTEGER NOT NULL REFERENCES booking_sources(transaction_item_id)
)""",
    """CREATE TABLE IF NOT EXISTS credit_policy_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER NOT NULL REFERENCES people(id),
    enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
    operation_id TEXT NOT NULL UNIQUE,
    reason TEXT NOT NULL,
    authorized_by TEXT NOT NULL CHECK(authorized_by='admin-pin'),
    transaction_id INTEGER NOT NULL UNIQUE REFERENCES transactions(id)
)""",
    """CREATE TABLE IF NOT EXISTS credit_settlements (
    credit_entry_id INTEGER PRIMARY KEY REFERENCES credit_entries(id),
    authorization TEXT NOT NULL CHECK(authorization IN ('manual-admin-pin','cashup-policy')),
    policy_event_id INTEGER REFERENCES credit_policy_events(id),
    expected_revision TEXT NOT NULL,
    CHECK((authorization='manual-admin-pin' AND policy_event_id IS NULL) OR
          (authorization='cashup-policy' AND policy_event_id IS NOT NULL))
)""",
    """CREATE TABLE IF NOT EXISTS credit_allocations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    credit_entry_id INTEGER NOT NULL REFERENCES credit_settlements(credit_entry_id),
    source_transaction_item_id INTEGER NOT NULL REFERENCES booking_sources(transaction_item_id),
    original_order_line_id INTEGER NOT NULL REFERENCES order_lines(id),
    amount_cents INTEGER NOT NULL CHECK(typeof(amount_cents)='integer' AND amount_cents>0),
    UNIQUE(credit_entry_id,source_transaction_item_id)
)""",
    "CREATE INDEX IF NOT EXISTS idx_credit_allocations_line ON credit_allocations(original_order_line_id)",
    """CREATE TRIGGER IF NOT EXISTS credit_allocation_guard BEFORE INSERT ON credit_allocations
BEGIN
    SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM credit_entries ce JOIN credit_settlements cs ON cs.credit_entry_id=ce.id
        JOIN booking_sources bs ON bs.transaction_item_id=NEW.source_transaction_item_id
        JOIN transaction_items ti ON ti.id=bs.transaction_item_id JOIN order_lines ol ON ol.id=bs.original_order_line_id
        WHERE ce.id=NEW.credit_entry_id AND ce.amount_cents<0 AND ce.person_id=ol.person_id
        AND bs.original_order_line_id=NEW.original_order_line_id AND ti.kind='CONSUME' AND ti.quantity>0)
        THEN RAISE(ABORT,'invalid settlement source') END;
    SELECT CASE WHEN NOT EXISTS(SELECT 1 FROM transaction_items ti JOIN order_lines ol ON ol.id=NEW.original_order_line_id
        JOIN booking_sources bs ON bs.transaction_item_id=ti.id WHERE ti.id=NEW.source_transaction_item_id
        AND ti.person_id=ol.person_id AND ti.item_id IS ol.item_id
        AND ti.unit_price_eur=ol.unit_price_eur AND ti.unit_purchase_price_eur=ol.unit_purchase_price_eur
        AND ti.unit_price_eur=ROUND(ti.unit_price_eur,2) AND ti.unit_price_eur>=0
        AND ti.item_name_snapshot=ol.item_name_snapshot AND ti.item_short_label_snapshot=ol.item_short_label_snapshot
        AND bs.consumed_date=ol.consumed_date AND ol.quantity>0)
        THEN RAISE(ABORT,'settlement snapshot mismatch') END;
    SELECT CASE WHEN NEW.amount_cents+COALESCE((SELECT SUM(amount_cents) FROM credit_allocations WHERE original_order_line_id=NEW.original_order_line_id),0)
        > (SELECT CAST(ROUND(unit_price_eur*100) AS INTEGER)*quantity FROM order_lines WHERE id=NEW.original_order_line_id)
        THEN RAISE(ABORT,'line already settled') END;
    SELECT CASE WHEN NEW.amount_cents+COALESCE((SELECT SUM(amount_cents) FROM credit_allocations WHERE credit_entry_id=NEW.credit_entry_id),0)
        > -(SELECT amount_cents FROM credit_entries WHERE id=NEW.credit_entry_id)
        THEN RAISE(ABORT,'settlement allocation exceeds debit') END;
    SELECT CASE WHEN NEW.amount_cents+COALESCE((SELECT SUM(amount_cents) FROM credit_allocations WHERE source_transaction_item_id=NEW.source_transaction_item_id),0)
        > (SELECT CAST(ROUND(ti.unit_price_eur*100) AS INTEGER)*(ti.quantity+COALESCE((SELECT SUM(cti.quantity) FROM correction_details cd JOIN transaction_items cti ON cti.id=cd.transaction_item_id WHERE cd.source_transaction_item_id=ti.id),0)-(SELECT COUNT(*) FROM credit_round_sources crs WHERE crs.source_transaction_item_id=ti.id)) FROM transaction_items ti WHERE ti.id=NEW.source_transaction_item_id)
        THEN RAISE(ABORT,'source already settled') END;
END""",
    """CREATE TRIGGER IF NOT EXISTS credit_settlement_no_compensation BEFORE INSERT ON credit_entries
WHEN EXISTS(SELECT 1 FROM credit_settlements WHERE credit_entry_id=NEW.source_entry_id)
BEGIN SELECT RAISE(ABORT,'settlement requires separate reconciliation'); END""",
)

SQL += tuple(
    f"CREATE TRIGGER IF NOT EXISTS {table}_{action.lower()} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'credit evidence is immutable'); END"
    for table in ("credit_policy_events", "credit_settlements", "credit_allocations", "credit_round_sources")
    for action in ("UPDATE", "DELETE")
)
SQL += (
    """CREATE TRIGGER IF NOT EXISTS credit_round_source_guard BEFORE INSERT ON credit_round_sources
BEGIN
    SELECT CASE WHEN EXISTS(SELECT 1 FROM credit_round_sources WHERE deduction_id=NEW.deduction_id)
        OR NOT EXISTS(SELECT 1 FROM round_deductions rd JOIN booking_sources bs ON bs.original_order_line_id=rd.original_order_line_id
        JOIN transaction_items ti ON ti.id=bs.transaction_item_id
        WHERE rd.id=NEW.deduction_id AND bs.transaction_item_id=NEW.source_transaction_item_id AND ti.kind='CONSUME'
        AND NOT EXISTS(SELECT 1 FROM round_reversals WHERE deduction_id=rd.id))
        THEN RAISE(ABORT,'invalid round source') END;
    SELECT CASE WHEN (SELECT COUNT(*)+1 FROM credit_round_sources WHERE source_transaction_item_id=NEW.source_transaction_item_id)
        > (SELECT quantity+COALESCE((SELECT SUM(cti.quantity) FROM correction_details cd JOIN transaction_items cti ON cti.id=cd.transaction_item_id WHERE cd.source_transaction_item_id=ti.id),0) FROM transaction_items ti WHERE ti.id=NEW.source_transaction_item_id)
        OR EXISTS(SELECT 1 FROM credit_allocations WHERE source_transaction_item_id=NEW.source_transaction_item_id)
        THEN RAISE(ABORT,'round source already allocated') END;
END""",
    """CREATE TRIGGER IF NOT EXISTS credit_round_no_restoration BEFORE INSERT ON round_reversals
WHEN EXISTS(SELECT 1 FROM credit_round_sources WHERE deduction_id=NEW.deduction_id)
BEGIN SELECT RAISE(ABORT,'credit round source requires reconciliation'); END""",
    """CREATE TRIGGER IF NOT EXISTS credit_policy_no_replace BEFORE INSERT ON credit_policy_events
WHEN EXISTS(SELECT 1 FROM credit_policy_events WHERE id=NEW.id OR operation_id=NEW.operation_id OR transaction_id=NEW.transaction_id)
BEGIN SELECT RAISE(ABORT,'credit policy identity is immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS credit_settlement_no_replace BEFORE INSERT ON credit_settlements
WHEN EXISTS(SELECT 1 FROM credit_settlements WHERE credit_entry_id=NEW.credit_entry_id)
BEGIN SELECT RAISE(ABORT,'credit settlement identity is immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS credit_allocation_no_replace BEFORE INSERT ON credit_allocations
WHEN EXISTS(SELECT 1 FROM credit_allocations WHERE id=NEW.id OR (credit_entry_id=NEW.credit_entry_id AND source_transaction_item_id=NEW.source_transaction_item_id))
BEGIN SELECT RAISE(ABORT,'credit allocation identity is immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS credit_policy_audit_no_update BEFORE UPDATE ON transactions
WHEN EXISTS(SELECT 1 FROM credit_policy_events WHERE transaction_id=OLD.id)
BEGIN SELECT RAISE(ABORT,'credit policy audit is immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS credit_policy_audit_no_delete BEFORE DELETE ON transactions
WHEN EXISTS(SELECT 1 FROM credit_policy_events WHERE transaction_id=OLD.id)
BEGIN SELECT RAISE(ABORT,'credit policy audit is immutable'); END""",
    """CREATE TRIGGER IF NOT EXISTS credit_policy_audit_no_replace BEFORE INSERT ON transactions
WHEN EXISTS(SELECT 1 FROM credit_policy_events WHERE transaction_id=NEW.id)
BEGIN SELECT RAISE(ABORT,'credit policy audit is immutable'); END""",
)


def initialize(conn):
    for statement in SQL:
        conn.execute(statement)
