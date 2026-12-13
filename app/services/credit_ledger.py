"""Personal credit adjustments only: never consumption, debt or settlement."""

import json
from datetime import datetime, timezone

from fastapi import HTTPException

try:
    from ..utils.helpers import now_text
except ImportError:
    from utils.helpers import now_text

MAX_CENTS = 2**63 - 1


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
        "SELECT id,amount_cents,balance_cents,action,reason,operator,source_entry_id,created_at FROM credit_entries WHERE person_id=? ORDER BY id",
        (person_id,),
    ).fetchall()
    return {
        "person_id": person_id,
        "currency": "EUR",
        "balance_cents": sum(r["amount_cents"] for r in rows),
        "entries": [dict(r) for r in rows],
    }


def append(conn, payload):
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
    if not isinstance(action, str) or action not in {"adjust", "correct"}:
        reject("Guthabenaktion ist ungültig")
    if (action == "adjust" and source is not None) or (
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
    try:
        conn.execute("BEGIN IMMEDIATE")
        member(conn, person_id)
        prior = conn.execute("SELECT * FROM credit_entries WHERE operation_id=?", (key,)).fetchone()
        if prior:
            if prior["payload"] != canonical:
                reject("Vorgangs-ID wurde mit anderem Inhalt verwendet", 409)
            result = response(prior["id"], person_id, prior["balance_cents"])
            conn.commit()
            return result
        last = conn.execute(
            "SELECT balance_cents FROM credit_entries WHERE person_id=? ORDER BY id DESC LIMIT 1", (person_id,)
        ).fetchone()
        balance = last[0] if last else 0
        if expected is not None and expected != balance:
            reject("Guthaben wurde zwischenzeitlich geändert", 409)
        if action == "correct":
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
            (person_id, "CREDIT_ADJUSTMENT" if action == "adjust" else "CREDIT_CORRECTION", audit, now_text()),
        ).lastrowid
        entry = conn.execute(
            "INSERT INTO credit_entries(person_id,amount_cents,balance_cents,action,reason,operator,source_entry_id,operation_id,payload,transaction_id,created_at) VALUES(?,?,?,?,?,'sharedadmin',?,?,?,?,?)",
            (person_id, amount, resulting, action, reason, source, key, canonical, transaction, timestamp),
        ).lastrowid
        conn.commit()
        return response(entry, person_id, resulting)
    except BaseException:
        conn.rollback()
        raise


def response(entry_id, person_id, balance):
    return {"status": "ok", "entry_id": entry_id, "person_id": person_id, "currency": "EUR", "balance_cents": balance}
