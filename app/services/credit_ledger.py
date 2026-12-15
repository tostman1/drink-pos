"""Personal credit ledger: adjustments, exact corrections and owner-approved
manual funding/payout records; never consumption, debt or settlement."""

import json
from datetime import datetime, timezone

from fastapi import HTTPException

try:
    from ..utils.helpers import now_text
except ImportError:
    from utils.helpers import now_text

MAX_CENTS = 2**63 - 1

# Public actions. Manual entries are stored as plain adjustments (frozen v4
# DDL); their distinct identity lives in the canonical payload and the
# transaction type, and the read path maps them back to meaningful actions.
PUBLIC_ACTIONS = ("adjust", "correct", "fund_cash", "fund_card", "payout_record")
MANUAL_ENTRY_ACTIONS = ("fund_cash", "fund_card", "payout_record")
TRANSACTION_TYPES = {
    "adjust": "CREDIT_ADJUSTMENT",
    "correct": "CREDIT_CORRECTION",
    "fund_cash": "CREDIT_FUNDING_CASH",
    "fund_card": "CREDIT_FUNDING_CARD_RECORDED",
    "payout_record": "CREDIT_PAYOUT_RECORDED",
}
LEDGER_ACTION_BY_TRANSACTION_TYPE = {
    "CREDIT_FUNDING_CASH": "fund_cash",
    "CREDIT_FUNDING_CARD_RECORDED": "fund_card",
    "CREDIT_PAYOUT_RECORDED": "payout_record",
}


def reject(message, status=400):
    raise HTTPException(status_code=status, detail=message)


def member(conn, person_id):
    if type(person_id) is not int or not 0 < person_id <= MAX_CENTS:
        reject("Mitglied-ID ist ungültig")
    if not conn.execute("SELECT 1 FROM people WHERE id=?", (person_id,)).fetchone():
        reject("Mitglied nicht gefunden", 404)


def read(conn, person_id):
    member(conn, person_id)
    rows = conn.execute(
        "SELECT id,amount_cents,balance_cents,action,reason,operator,source_entry_id,transaction_id,created_at FROM credit_entries WHERE person_id=? ORDER BY id",
        (person_id,),
    ).fetchall()
    entries = []
    for row in rows:
        entry = dict(row)
        transaction_type = conn.execute("SELECT type FROM transactions WHERE id=?", (row["transaction_id"],)).fetchone()
        entry.pop("transaction_id")
        settlement = conn.execute(
            "SELECT authorization FROM credit_settlements WHERE credit_entry_id=?", (row["id"],)
        ).fetchone()
        if settlement:
            entry["action"] = "settle"
            entry["authorization"] = settlement[0]
            entry["allocations"] = [
                dict(r)
                for r in conn.execute(
                    "SELECT source_transaction_item_id,original_order_line_id,amount_cents FROM credit_allocations WHERE credit_entry_id=? ORDER BY id",
                    (row["id"],),
                )
            ]
        elif transaction_type:
            # Manual funding/payout entries are stored adjustments; the audit
            # transaction type is their distinct public identity.
            entry["action"] = LEDGER_ACTION_BY_TRANSACTION_TYPE.get(transaction_type[0], entry["action"])
        entries.append(entry)
    return {
        "person_id": person_id,
        "currency": "EUR",
        "balance_cents": sum(r["amount_cents"] for r in rows),
        "entries": entries,
    }


def append(conn, payload):
    try:
        conn.execute("BEGIN IMMEDIATE")
        result = append_in_transaction(conn, payload)
        conn.commit()
        return result
    except BaseException:
        conn.rollback()
        raise


def append_in_transaction(conn, payload, *, transaction_type=None):
    """Caller authorizes freshly submitted PIN; transaction owns check+audit+append.

    No successful response is returned before commit. Failed operations roll back;
    exact replay retains its original balance result even after intervening entries.
    """
    person_id = payload.get("person_id")
    amount = payload.get("amount_cents")
    reason = payload.get("reason")
    key = payload.get("operation_id")
    action = payload.get("action")
    source = payload.get("source_entry_id")
    if payload.get("confirmed") is not True:
        reject("Guthabenanpassung muss ausdrücklich bestätigt werden")
    if type(amount) is not int or amount == 0 or not -MAX_CENTS <= amount <= MAX_CENTS:
        reject("Betrag muss in ganzen EUR-Cent angegeben werden")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 500 or any(ord(c) < 32 for c in reason):
        reject("Begründung fehlt oder ist ungültig (maximal 500 Zeichen)")
    if not isinstance(key, str) or not 1 <= len(key) <= 128 or not key.strip() or any(ord(c) < 33 for c in key):
        reject("Vorgangs-ID ist ungültig")
    if not isinstance(action, str) or action not in PUBLIC_ACTIONS:
        reject("Guthabenaktion ist ungültig")
    if action in MANUAL_ENTRY_ACTIONS and amount <= 0:
        reject("Manuelle Geldeingänge und Auszahlungen benötigen einen positiven Betrag")
    if (action != "correct" and source is not None) or (
        action == "correct" and (type(source) is not int or not 0 < source <= MAX_CENTS)
    ):
        reject("Quellbuchung ist ungültig")
    expected = payload.get("expected_balance_cents")
    if expected is not None and (type(expected) is not int or not 0 <= expected <= MAX_CENTS):
        reject("Erwartetes Guthaben ist ungültig")
    canonical = json.dumps(
        dict(person_id=person_id, amount_cents=amount, reason=reason, action=action, source_entry_id=source),
        sort_keys=True,
        separators=(",", ":"),
    )
    # Preserve the original positive request in the canonical payload; only
    # the stored ledger movement for a payout is negative.
    amount = -amount if action == "payout_record" else amount
    try:
        member(conn, person_id)
        prior = conn.execute("SELECT * FROM credit_entries WHERE operation_id=?", (key,)).fetchone()
        if prior:
            if prior["payload"] != canonical:
                reject("Vorgangs-ID wurde mit anderem Inhalt verwendet", 409)
            result = response(prior["id"], person_id, prior["balance_cents"], action)
            return result
        if conn.execute("SELECT 1 FROM operation_receipts WHERE operation_id=?", (key,)).fetchone():
            reject("Vorgangs-ID wurde bereits verwendet", 409)
        last = conn.execute(
            "SELECT balance_cents FROM credit_entries WHERE person_id=? ORDER BY id DESC LIMIT 1", (person_id,)
        ).fetchone()
        balance = last[0] if last else 0
        if expected is not None and expected != balance:
            reject("Guthaben wurde zwischenzeitlich geändert", 409)
        if action == "correct":
            if conn.execute("SELECT 1 FROM credit_settlements WHERE credit_entry_id=?", (source,)).fetchone():
                reject("Guthabenausgleich benötigt gesonderten Abgleich; keine Anpassungskorrektur", 409)
            original = conn.execute("SELECT * FROM credit_entries WHERE id=?", (source,)).fetchone()
            if (
                not original
                or original["person_id"] != person_id
                or original["action"] != "adjust"
                or original["amount_cents"] != -amount
            ):
                reject("Korrektur muss die ursprüngliche Anpassung exakt ausgleichen", 409)
            if conn.execute("SELECT 1 FROM credit_entries WHERE source_entry_id=?", (source,)).fetchone():
                reject("Quellbuchung wurde bereits korrigiert", 409)
        resulting = balance + amount
        if not 0 <= resulting <= MAX_CENTS:
            reject("Guthaben reicht nicht aus oder überschreitet den zulässigen Bereich", 409)
        timestamp = datetime.now(timezone.utc).isoformat()
        audit = json.dumps(
            dict(memberID=person_id, action=action, reason=reason, operator="sharedadmin"),
            ensure_ascii=False,
            sort_keys=True,
        )
        transaction = conn.execute(
            "INSERT INTO transactions(person_id,type,total,details,timestamp) VALUES(?,?,0,?,?)",
            (
                person_id,
                transaction_type or TRANSACTION_TYPES[action],
                audit,
                now_text(),
            ),
        ).lastrowid
        entry = conn.execute(
            "INSERT INTO credit_entries(person_id,amount_cents,balance_cents,action,reason,operator,source_entry_id,operation_id,payload,transaction_id,created_at) VALUES(?,?,?,?,?,'sharedadmin',?,?,?,?,?)",
            (
                person_id,
                amount,
                resulting,
                "adjust" if action in MANUAL_ENTRY_ACTIONS else action,
                reason,
                source,
                key,
                canonical,
                transaction,
                timestamp,
            ),
        ).lastrowid
        return response(entry, person_id, resulting, action)
    except BaseException:
        conn.rollback()
        raise


def response(entry_id, person_id, balance, action=None):
    result = {"status": "ok", "entry_id": entry_id, "person_id": person_id, "currency": "EUR", "balance_cents": balance}
    if action in MANUAL_ENTRY_ACTIONS:
        result.update(action=action, manual_record=True)
        if action == "fund_card":
            result["provider_verified"] = False
        if action == "payout_record":
            result["transfer_executed"] = False
    return result
