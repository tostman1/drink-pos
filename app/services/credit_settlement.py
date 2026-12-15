"""Exact-cent debt settlement, with caller-owned serialized transactions."""

import json
from decimal import Decimal

from fastapi import HTTPException

try:
    from app.services import corrections, credit_ledger
    from app.utils.helpers import now_text
except ImportError:
    from services import corrections, credit_ledger
    from utils.helpers import now_text


def allocated(conn, line_id):
    return conn.execute(
        "SELECT COALESCE(SUM(amount_cents),0) FROM credit_allocations WHERE original_order_line_id=?", (line_id,)
    ).fetchone()[0]


def residual(conn, line):
    if not line["quantity"]:
        return 0
    amount = int(line["quantity"]) * price_cents(line["unit_price_eur"]) - allocated(conn, line["id"])
    if amount < 0:
        credit_ledger.reject("Guthabenzuordnung übersteigt offene Originalschuld", 409)
    return amount


def price_cents(value):
    cents = Decimal(str(value)) * 100
    if not cents.is_finite() or cents != cents.to_integral_value() or cents < 0:
        credit_ledger.reject("Buchungspreis ist nicht in exakten EUR-Cent belegt", 409)
    return int(cents)


def reserve_round_sources(conn, line, sources):
    """Reserve matching round consumption newest-first, leaving oldest debt eligible.

    Round evidence identifies the aggregate line, not an individual drink booking.
    The companion records this deterministic attribution without rewriting history.
    """
    deductions = conn.execute(
        """SELECT rd.id,ti.*,rd.consumed_date FROM round_deductions rd
        JOIN transaction_items ti ON ti.id=rd.transaction_item_id
        WHERE rd.original_order_line_id=? AND NOT EXISTS(
        SELECT 1 FROM round_reversals rr WHERE rr.deduction_id=rd.id) ORDER BY rd.id""",
        (line["id"],),
    ).fetchall()
    reserved = {s["id"]: 0 for s in sources}
    for deduction in deductions:
        if deduction["quantity"] != -1 or any(
            deduction[k] != line[k]
            for k in (
                "person_id",
                "item_id",
                "unit_price_eur",
                "unit_purchase_price_eur",
                "item_name_snapshot",
                "item_short_label_snapshot",
                "consumed_date",
            )
        ):
            credit_ledger.reject("Rundenabzug widerspricht Originalbuchung", 409)
        previous = conn.execute(
            "SELECT source_transaction_item_id FROM credit_round_sources WHERE deduction_id=?", (deduction["id"],)
        ).fetchone()
        source = next(
            (
                s
                for s in reversed(sources)
                if (not previous or s["id"] == previous[0])
                and s["quantity"] + s["correction_quantity"] > reserved[s["id"]]
            ),
            None,
        )
        if source is None:
            credit_ledger.reject("Rundenquelle ist nicht sicher zugeordnet", 409)
        if not previous:
            conn.execute("INSERT INTO credit_round_sources VALUES(?,?)", (deduction["id"], source["id"]))
        reserved[source["id"]] += 1
    return reserved


def guard_line(conn, line_id):
    if allocated(conn, line_id):
        raise HTTPException(
            409, "Posten ist bereits mit Guthaben verrechnet; keine Mengenänderung oder neue Vollbetragsforderung"
        )


def policy(conn, person_id):
    row = conn.execute(
        "SELECT * FROM credit_policy_events WHERE person_id=? ORDER BY id DESC LIMIT 1", (person_id,)
    ).fetchone()
    return row if row and row["enabled"] else None


def validate(payload):
    if payload.get("confirmed") is not True:
        credit_ledger.reject("Vorgang muss ausdrücklich bestätigt werden")
    for key, maximum in (("reason", 500), ("operation_id", 128)):
        value = payload.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > maximum or any(ord(c) < 32 for c in value):
            credit_ledger.reject("Begründung oder Vorgangs-ID ist ungültig")


def configure(conn, payload):
    validate(payload)
    if type(payload.get("enabled")) is not bool:
        credit_ledger.reject("Automatische Verwendung muss ausdrücklich ein- oder ausgeschaltet werden")
    person_id = payload.get("person_id")
    credit_ledger.member(conn, person_id)
    identity = payload["operation_id"]
    canonical = {k: payload.get(k) for k in ("person_id", "action", "enabled", "reason", "confirmed")}
    previous = corrections.replay(conn, identity, "credit-policy", canonical)
    if previous is not None:
        return previous
    corrections.guard_uncertain_payment(conn, person_id)
    if conn.execute("SELECT 1 FROM credit_entries WHERE operation_id=?", (identity,)).fetchone():
        credit_ledger.reject("Vorgangs-ID bereits verwendet", 409)
    tx = conn.execute(
        "INSERT INTO transactions(person_id,type,total,details,timestamp) VALUES(?,'CREDIT_POLICY',0,?,?)",
        (person_id, json.dumps(canonical, ensure_ascii=False), now_text()),
    ).lastrowid
    conn.execute(
        "INSERT INTO credit_policy_events(person_id,enabled,operation_id,reason,authorized_by,transaction_id) VALUES(?,?,?,?,'admin-pin',?)",
        (person_id, int(payload["enabled"]), identity, payload["reason"], tx),
    )
    result = {"status": "ok", "person_id": person_id, "auto_use_at_cashup": payload["enabled"]}
    corrections.receipt(conn, identity, "credit-policy", canonical, result, tx)
    return result


def settle(conn, payload, lines, revision, *, authorization="manual-admin-pin", policy_event=None):
    validate(payload)
    person_id = payload.get("person_id")
    credit_ledger.member(conn, person_id)
    amount = payload.get("amount_cents")
    if type(amount) is not int or not 0 < amount <= credit_ledger.MAX_CENTS:
        credit_ledger.reject("Ausgleichsbetrag muss in positiven ganzen EUR-Cent angegeben werden")
    canonical = {
        k: payload.get(k)
        for k in (
            "person_id",
            "action",
            "amount_cents",
            "expected_revision",
            "expected_balance_cents",
            "reason",
            "confirmed",
        )
    }
    canonical["authorization"] = authorization
    identity = payload["operation_id"]
    previous = corrections.replay(conn, identity, "credit-settle", canonical)
    if previous is not None:
        return previous
    if conn.execute("SELECT 1 FROM credit_entries WHERE operation_id=?", (identity,)).fetchone():
        credit_ledger.reject("Vorgangs-ID bereits für Guthabenbuchung verwendet", 409)
    if payload.get("expected_revision") != revision:
        credit_ledger.reject("Offener Stand wurde zwischenzeitlich geändert", 409)
    balance = credit_ledger.read(conn, person_id)["balance_cents"]
    if type(payload.get("expected_balance_cents")) is not int or payload["expected_balance_cents"] != balance:
        credit_ledger.reject("Guthaben wurde zwischenzeitlich geändert", 409)
    if amount > balance:
        credit_ledger.reject("Guthaben reicht nicht aus", 409)
    corrections.guard_uncertain_payment(conn, person_id)
    if conn.execute(
        "SELECT 1 FROM change_requests WHERE person_id=? AND status='PENDING' UNION ALL SELECT 1 FROM round_requests WHERE person_id=? AND status='PENDING'",
        (person_id, person_id),
    ).fetchone():
        credit_ledger.reject("Offene Änderungsanfragen zuerst klären", 409)
    candidates = []
    for line in lines:
        if line["person_id"] != person_id or not line["quantity"] or line["item_name_snapshot"] == "1 Runde":
            continue
        if conn.execute(
            "SELECT 1 FROM local_payment_claims c WHERE c.order_line_id=? AND NOT EXISTS(SELECT 1 FROM local_payment_history h WHERE h.request_id=c.request_id AND h.state='INVALIDATED')",
            (line["id"],),
        ).fetchone():
            credit_ledger.reject("Aktive lokale Zahlungsforderung zuerst ausdrücklich klären", 409)
        sources = conn.execute(
            """SELECT ti.*,bs.consumed_date,
            COALESCE((SELECT SUM(cti.quantity) FROM correction_details cd JOIN transaction_items cti ON cti.id=cd.transaction_item_id WHERE cd.source_transaction_item_id=ti.id),0) AS correction_quantity,
            COALESCE((SELECT SUM(amount_cents) FROM credit_allocations WHERE source_transaction_item_id=ti.id),0) AS allocated_cents
            FROM booking_sources bs JOIN transaction_items ti ON ti.id=bs.transaction_item_id
            WHERE bs.original_order_line_id=? ORDER BY bs.consumed_date,ti.timestamp,ti.id""",
            (line["id"],),
        ).fetchall()
        reserved = reserve_round_sources(conn, line, sources)
        if (
            not sources
            or sum(s["quantity"] + s["correction_quantity"] - reserved[s["id"]] for s in sources) != line["quantity"]
        ):
            credit_ledger.reject("Ursprüngliche Buchungszuordnung ist nicht sicher; Admin-Abgleich erforderlich", 409)
        for source in sources:
            if (
                source["kind"] != "CONSUME"
                or any(
                    source[k] != line[k]
                    for k in (
                        "person_id",
                        "item_id",
                        "unit_price_eur",
                        "unit_purchase_price_eur",
                        "item_name_snapshot",
                        "item_short_label_snapshot",
                        "consumed_date",
                    )
                )
                or line["item_name_snapshot"] == "1 Runde"
            ):
                credit_ledger.reject("Buchungsquelle ist nicht für Guthabenausgleich geeignet", 409)
            cents = price_cents(source["unit_price_eur"])
            available = (
                cents * (source["quantity"] + source["correction_quantity"] - reserved[source["id"]])
                - source["allocated_cents"]
            )
            if available < 0:
                credit_ledger.reject("Originalquelle ist bereits überbelegt", 409)
            if available > 0:
                candidates.append((source, line, available))
    candidates.sort(key=lambda c: (c[0]["consumed_date"], c[0]["timestamp"], c[0]["id"]))
    if amount > sum(c[2] for c in candidates):
        credit_ledger.reject("Ausgleich übersteigt die sicher zugeordnete offene Schuld", 409)
    result = credit_ledger.append_in_transaction(
        conn,
        dict(
            person_id=person_id,
            amount_cents=-amount,
            action="adjust",
            source_entry_id=None,
            confirmed=True,
            reason=payload["reason"],
            operation_id=identity,
            expected_balance_cents=balance,
        ),
        transaction_type="CREDIT_SETTLEMENT",
    )
    conn.execute(
        "INSERT INTO credit_settlements VALUES(?,?,?,?)",
        (result["entry_id"], authorization, policy_event["id"] if policy_event else None, revision),
    )
    remaining = amount
    allocations = []
    for source, line, available in candidates:
        take = min(remaining, available)
        if not take:
            break
        conn.execute(
            "INSERT INTO credit_allocations(credit_entry_id,source_transaction_item_id,original_order_line_id,amount_cents) VALUES(?,?,?,?)",
            (result["entry_id"], source["id"], line["id"], take),
        )
        allocations.append(dict(source_transaction_item_id=source["id"], line_id=line["id"], amount_cents=take))
        remaining -= take
    for line in lines:
        if line["quantity"] and residual(conn, line) == 0:
            conn.execute("UPDATE order_lines SET quantity=0,updated_at=? WHERE id=?", (now_text(), line["id"]))
    result.update(action="settle", authorization=authorization, amount_cents=amount, allocations=allocations)
    corrections.receipt(conn, identity, "credit-settle", canonical, result)
    return result
