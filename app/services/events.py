"""Event mode services for Drink POS."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import os
import re
import socket
import smtplib
import sqlite3
import ssl
import uuid
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from email.message import EmailMessage
from pathlib import Path
from typing import Any

try:
    from app.utils.helpers import get_setting, now_text, set_setting
except ImportError:
    from utils.helpers import get_setting, now_text, set_setting

try:
    import qrcode
    from qrcode.constants import ERROR_CORRECT_M
except ImportError:  # pragma: no cover - dependency is installed in the container image.
    qrcode = None
    ERROR_CORRECT_M = None


INVOICE_SETTING_DEFAULTS = {
    "invoice_cashier_email": "",
    "invoice_recipient": "Musikverein Harmonie Altach\nz.Hd. Kassier",
    "invoice_sender_name": "MVH Altach Wirtschaft",
    "invoice_sender_address": "",
    "invoice_number_prefix": "EVENT",
    "invoice_iban": "",
    "invoice_logo_text": "MVH",
    "invoice_footer_text": "Uf a feines Beisammensein: zum Wohle!",
    "invoice_place": "Altach",
    "invoice_notes": "",
}

MAIL_SETTING_DEFAULTS = {
    "mail_test_recipient": "",
    "mail_smtp_provider": "custom",
    "mail_smtp_host": "",
    "mail_smtp_port": "",
    "mail_smtp_username": "",
    "mail_smtp_password": "",
    "mail_smtp_from": "",
    "mail_smtp_encryption": "",
}

MAIL_PROVIDER_PRESETS = {
    "custom": {"host": "", "port": "", "encryption": "starttls"},
    "ionos": {"host": "smtp.ionos.com", "port": "587", "encryption": "starttls"},
    "magenta": {"host": "mail.mymagenta.business", "port": "465", "encryption": "ssl"},
    "world4you": {"host": "smtp.world4you.com", "port": "587", "encryption": "starttls"},
}

EVENT_CSV_HEADERS = [
    "Veranstaltungsname",
    "Startzeit",
    "Endzeit",
    "Getraenkename",
    "Verkaufte Menge",
    "Einzelpreis",
    "Positionssumme",
    "Positionsrabatt %",
    "Positionsrabatt Betrag",
    "Gesamtrabatt %",
    "Gesamtrabatt Betrag",
    "Endsumme",
]


@dataclass(slots=True)
class EventArtifacts:
    csv_path: str
    pdf_path: str | None = None
    mail_sent: bool = False
    mail_copy_sent: bool = False


def data_dir_for_db(db_path: str | os.PathLike[str]) -> Path:
    """Return the server-side data directory next to the active DB."""

    return Path(db_path).resolve().parent


def event_output_dir(db_path: str | os.PathLike[str]) -> Path:
    path = data_dir_for_db(db_path) / "events"
    path.mkdir(parents=True, exist_ok=True)
    return path


def clean_filename_part(value: str) -> str:
    safe = "".join(ch if ch.isalnum() else "_" for ch in str(value or "").strip().lower())
    safe = "_".join(part for part in safe.split("_") if part)
    return safe[:80] or "veranstaltung"


def event_file_base(event: dict[str, Any]) -> str:
    timestamp = str(event.get("start_time") or now_text()).replace(":", "").replace("-", "").replace(" ", "_")
    return f"event_{event.get('id')}_{timestamp}_{clean_filename_part(str(event.get('name') or ''))}"


def money(value: float) -> float:
    return round(float(value or 0), 2)


def event_cents(value: Any) -> Decimal:
    """Commercial invoice rounding; booking/master-price normalization stays unchanged."""
    try:
        amount = Decimal(str(value))
        if not amount.is_finite():
            raise ValueError("Betrag ist keine gültige Zahl")
        return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError("Betrag ist keine gültige Zahl") from exc


def get_invoice_settings(conn: sqlite3.Connection) -> dict[str, str]:
    return {key: str(get_setting(conn, key, default) or "") for key, default in INVOICE_SETTING_DEFAULTS.items()}


def normalize_iban(value: Any) -> str:
    text = "".join(str(value or "").split()).upper()
    if not text:
        return ""
    if not re.fullmatch(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}", text):
        raise ValueError("IBAN ist ungueltig. Bitte die vollstaendige IBAN pruefen.")
    rearranged = text[4:] + text[:4]
    digits = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in rearranged)
    if int(digits) % 97 != 1:
        raise ValueError("IBAN-Pruefziffer ist ungueltig. Bitte die IBAN pruefen.")
    return " ".join(text[idx : idx + 4] for idx in range(0, len(text), 4))


def invoice_qr_available(settings: dict[str, str]) -> bool:
    try:
        return bool(normalize_iban(settings.get("invoice_iban")))
    except ValueError:
        return False


def normalize_external_recipient(
    name: Any,
    email: Any = "",
    address: Any = "",
    require_email: bool = False,
) -> dict[str, str]:
    clean_name = " ".join(str(name or "").strip().split())[:180]
    if not clean_name:
        raise ValueError("Name/Firma des externen Empfängers fehlt")
    clean_email = " ".join(str(email or "").strip().split())[:240]
    if require_email and not clean_email:
        raise ValueError("E-Mail-Adresse des externen Empfängers fehlt")
    if clean_email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", clean_email):
        raise ValueError("E-Mail-Adresse des externen Empfängers ist ungültig")
    clean_address = "\n".join(
        " ".join(line.strip().split()) for line in str(address or "").splitlines() if line.strip()
    )[:900]
    return {"name": clean_name, "email": clean_email, "address": clean_address}


def invoice_settings_for_recipient(settings: dict[str, str], recipient: dict[str, str] | None) -> dict[str, str]:
    if not recipient:
        return dict(settings)
    recipient_lines = [recipient["name"]]
    if recipient.get("address"):
        recipient_lines.append(recipient["address"])
    updated = dict(settings)
    updated["invoice_recipient"] = "\n".join(recipient_lines)
    return updated


def update_invoice_settings(conn: sqlite3.Connection, values: dict[str, Any]) -> dict[str, str]:
    if "invoice_number_prefix" in values:
        format_invoice_prefix(str(values["invoice_number_prefix"] or "").strip()[:180], date(2000, 1, 1))
    for key in INVOICE_SETTING_DEFAULTS:
        if key not in values:
            continue
        value = "" if values[key] is None else str(values[key]).strip()
        if key == "invoice_cashier_email":
            value = value[:180]
        elif key == "invoice_iban":
            value = normalize_iban(value)
        elif key in {"invoice_recipient", "invoice_sender_address", "invoice_footer_text", "invoice_notes"}:
            value = value[:900]
        else:
            value = value[:180]
        set_setting(conn, key, value)
    return get_invoice_settings(conn)


def env_mail_settings() -> dict[str, str]:
    env_port = (os.getenv("DRINK_POS_SMTP_PORT") or "").strip()
    explicit_starttls = os.getenv("DRINK_POS_SMTP_STARTTLS")
    explicit_encryption = (os.getenv("DRINK_POS_SMTP_ENCRYPTION") or "").strip().lower()
    if explicit_encryption in {"ssl", "starttls", "none"}:
        encryption = explicit_encryption
    elif explicit_starttls is not None:
        encryption = "starttls" if explicit_starttls.strip().lower() not in {"0", "false", "no", "off"} else "none"
    elif env_port == "465":
        encryption = "ssl"
    else:
        encryption = "starttls"
    return {
        "mail_smtp_provider": "custom",
        "mail_smtp_host": (os.getenv("DRINK_POS_SMTP_HOST") or "").strip(),
        "mail_smtp_port": env_port,
        "mail_smtp_username": (os.getenv("DRINK_POS_SMTP_USERNAME") or "").strip(),
        "mail_smtp_password": os.getenv("DRINK_POS_SMTP_PASSWORD") or "",
        "mail_smtp_from": (os.getenv("DRINK_POS_SMTP_FROM") or "").strip(),
        "mail_smtp_encryption": encryption,
    }


def get_mail_settings(conn: sqlite3.Connection, include_secret: bool = False) -> dict[str, Any]:
    env = env_mail_settings()
    raw = {key: str(get_setting(conn, key, default) or "") for key, default in MAIL_SETTING_DEFAULTS.items()}
    username = raw["mail_smtp_username"] or env["mail_smtp_username"]
    settings = {
        "mail_test_recipient": raw["mail_test_recipient"],
        "mail_smtp_provider": raw["mail_smtp_provider"] or env["mail_smtp_provider"] or "custom",
        "mail_smtp_host": raw["mail_smtp_host"] or env["mail_smtp_host"],
        "mail_smtp_port": raw["mail_smtp_port"] or env["mail_smtp_port"] or "587",
        "mail_smtp_username": username,
        "mail_smtp_from": username or raw["mail_smtp_from"] or env["mail_smtp_from"],
        "mail_smtp_encryption": raw["mail_smtp_encryption"] or env["mail_smtp_encryption"] or "starttls",
    }
    password = raw["mail_smtp_password"] or env["mail_smtp_password"]
    settings["mail_smtp_password_set"] = bool(password)
    settings["mail_smtp_configured"] = bool(settings["mail_smtp_host"])
    if include_secret:
        settings["mail_smtp_password"] = password
    return settings


def normalize_mail_port(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    try:
        port = int(text)
    except ValueError as exc:
        raise ValueError("SMTP-Port ist keine gültige Zahl") from exc
    if port <= 0 or port > 65535:
        raise ValueError("SMTP-Port muss zwischen 1 und 65535 liegen")
    return str(port)


def normalize_mail_encryption(value: Any) -> str:
    text = str(value or "").strip().lower()
    if text in {"", "starttls", "ssl", "none"}:
        return text
    raise ValueError("SMTP-Verschlüsselung ist ungültig")


def normalize_test_recipient(value: Any, required: bool = False) -> str:
    recipient = str(value or "").strip()
    if not recipient:
        if required:
            raise ValueError("Test-Empfänger fehlt")
        return ""
    if len(recipient) > 240 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", recipient):
        raise ValueError("E-Mail-Adresse des Test-Empfängers ist ungültig")
    return recipient


def update_mail_settings(conn: sqlite3.Connection, values: dict[str, Any]) -> dict[str, Any]:
    if "mail_test_recipient" in values:
        values = {**values, "mail_test_recipient": normalize_test_recipient(values["mail_test_recipient"])}
    if "mail_smtp_clear_password" in values and bool(values["mail_smtp_clear_password"]):
        set_setting(conn, "mail_smtp_password", "")
    for key in MAIL_SETTING_DEFAULTS:
        if key not in values:
            continue
        if key == "mail_smtp_password":
            password = "" if values[key] is None else str(values[key])
            if password:
                set_setting(conn, key, password[:500])
            continue
        value = "" if values[key] is None else str(values[key]).strip()
        if key == "mail_smtp_provider":
            value = value if value in MAIL_PROVIDER_PRESETS else "custom"
        elif key == "mail_smtp_port":
            value = normalize_mail_port(value)
        elif key == "mail_smtp_encryption":
            value = normalize_mail_encryption(value)
        elif key in {"mail_smtp_host", "mail_smtp_username", "mail_smtp_from"}:
            value = value[:240]
        set_setting(conn, key, value)
    return get_mail_settings(conn)


def active_event(conn: sqlite3.Connection) -> sqlite3.Row | None:
    return conn.execute(
        """
        SELECT *
        FROM event_sessions
        WHERE status = 'ACTIVE'
        ORDER BY id DESC
        LIMIT 1
        """
    ).fetchone()


def require_active_event(conn: sqlite3.Connection, expected_event_id: int | None = None) -> sqlite3.Row:
    event = active_event(conn)
    if not event:
        raise ValueError("Keine laufende Veranstaltung")
    if expected_event_id is not None and int(event["id"]) != expected_event_id:
        raise ValueError("Die Veranstaltung hat sich geändert. Bitte die Ansicht aktualisieren.")
    return event


def start_event(conn: sqlite3.Connection, name: str) -> sqlite3.Row:
    clean_name = " ".join(str(name or "").strip().split())
    if not clean_name:
        raise ValueError("Veranstaltungsname fehlt")
    if active_event(conn):
        raise ValueError("Es läuft bereits eine Veranstaltung")
    now = now_text()
    cur = conn.execute(
        """
        INSERT INTO event_sessions (
            name, start_time, end_time, status, created_at, updated_at,
            csv_path, pdf_path, invoice_created, invoice_mail_sent,
            invoice_mail_to, total_eur, discount_total_eur
        ) VALUES (?, ?, NULL, 'ACTIVE', ?, ?, NULL, NULL, 0, 0, NULL, 0, 0)
        """,
        (clean_name, now, now, now),
    )
    return conn.execute("SELECT * FROM event_sessions WHERE id = ?", (int(cur.lastrowid),)).fetchone()


def serialize_event_line(row: sqlite3.Row | dict[str, Any], line_discount_percent: float = 0.0) -> dict[str, Any]:
    quantity = int(row["quantity"] or 0)
    unit_price = money(float(row["unit_price_eur"] or 0))
    subtotal = event_cents(Decimal(quantity) * Decimal(str(unit_price)))
    percent = max(0.0, min(float(line_discount_percent or 0), 100.0))
    discount = event_cents(subtotal * Decimal(str(percent)) / Decimal(100))
    return {
        "id": int(row["id"]),
        "line_id": int(row["id"]),
        "item_id": row["item_id"],
        "item": row["item_name_snapshot"],
        "name": row["item_name_snapshot"],
        "short_label": row["item_short_label_snapshot"],
        "quantity": quantity,
        "original_quantity": int(row["original_quantity"]) if "original_quantity" in row.keys() else quantity,
        "revision": int(row["revision"]) if "revision" in row.keys() else 0,
        "unit_price_eur": unit_price,
        "price": unit_price,
        "subtotal_eur": float(subtotal),
        "line_discount_percent": percent,
        "line_discount_eur": float(discount),
        "line_total_eur": float(subtotal - discount),
    }


def event_lines(conn: sqlite3.Connection, event_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT l.id,l.event_id,l.item_id,l.item_name_snapshot,l.item_short_label_snapshot,
               l.unit_price_eur,l.unit_purchase_price_eur,l.created_at,l.updated_at,
               l.quantity AS original_quantity,
               l.quantity+COALESCE(a.delta,0) AS quantity, COALESCE(a.revision,0) AS revision
        FROM event_lines l LEFT JOIN
            (SELECT line_id,SUM(delta) AS delta,COUNT(*) AS revision FROM event_quantity_adjustments GROUP BY line_id) a
            ON a.line_id=l.id
        WHERE l.event_id = ?
        ORDER BY l.id ASC
        """,
        (event_id,),
    ).fetchall()


def event_payload(
    conn: sqlite3.Connection,
    event: sqlite3.Row | dict[str, Any] | None = None,
    discounts: dict[str, Any] | None = None,
    end_time: str | None = None,
) -> dict[str, Any] | None:
    if event is None:
        event = active_event(conn)
    if not event:
        return None
    line_discounts = normalize_line_discounts(discounts or {})
    lines = invoice_lines(conn, int(event["id"]))
    return build_event_summary(dict(event), lines, line_discounts, end_time=end_time)


def add_event_item(
    conn: sqlite3.Connection,
    item_id: int,
    quantity: int = 1,
    event: sqlite3.Row | None = None,
    expected_event_id: int | None = None,
) -> dict[str, Any]:
    event = event or require_active_event(conn, expected_event_id)
    if type(quantity) is not int or not 1 <= quantity <= 2147483647:
        raise ValueError("Menge muss eine positive ganze Zahl bis 2147483647 sein")
    qty = quantity
    item = conn.execute(
        """
        SELECT *
        FROM items
        WHERE id = ? AND active = 1 AND admin_only = 0 AND archived_at IS NULL
        """,
        (int(item_id),),
    ).fetchone()
    if not item:
        raise ValueError("Artikel nicht gefunden oder nicht aktiv")
    price = money(float(item["price_eur"] or 0))
    purchase = money(float(item["purchase_price_eur"] if "purchase_price_eur" in item.keys() else 0))
    now = now_text()
    cur = conn.execute(
        """
            INSERT INTO event_lines (
                event_id, item_id, item_name_snapshot, item_short_label_snapshot,
                quantity, unit_price_eur, unit_purchase_price_eur, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
        (
            int(event["id"]),
            int(item["id"]),
            item["name"],
            item["short_label"],
            qty,
            price,
            purchase,
            now,
            now,
        ),
    )
    line_id = int(cur.lastrowid)
    conn.execute("UPDATE event_sessions SET updated_at = ? WHERE id = ?", (now, int(event["id"])))
    line = conn.execute("SELECT * FROM event_lines WHERE id = ?", (line_id,)).fetchone()
    return {
        "status": "ok",
        "line": serialize_event_line(line),
        "event": event_payload(conn, event),
    }


def remove_event_item(
    conn: sqlite3.Connection, item_id: int, expected_event_id: int | None = None, *, audit_writer=None
) -> dict[str, Any]:
    event = require_active_event(conn, expected_event_id)
    line = next(
        (r for r in reversed(event_lines(conn, int(event["id"]))) if r["item_id"] == item_id and r["quantity"] > 0),
        None,
    )
    if not line:
        raise ValueError("Für dieses Getränk sind keine Striche zum Abziehen vorhanden.")
    return adjust_event_quantity(
        conn,
        dict(
            event_id=int(event["id"]),
            line_id=int(line["id"]),
            quantity=int(line["quantity"]) - 1,
            expected_revision=int(line["revision"]),
            reason="Einen Strich abziehen",
            operation_id=str(uuid.uuid4()),
        ),
        operator="eventmode",
        audit_writer=audit_writer,
    )


class EventQuantityConflict(ValueError):
    """A durable operation conflicts or a source revision is stale."""


def manual_decimal(value: Any, field: str, *, positive: bool = False) -> Decimal:
    """Bound syntax before Decimal construction: 6 integer + 6 fractional digits.

    No exponent, grouping, boolean or nonfinite input; never round a negative
    subcent price into zero. Products fit exact default Decimal precision.
    """
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError(f"{field} ist keine gültige Zahl")
    text = str(value).strip()
    if len(text) > 24 or not re.fullmatch(r"[+]?\d{1,6}(?:[.,]\d{1,6})?", text, flags=re.ASCII):
        raise ValueError(f"{field}: maximal 6 Vor- und 6 Nachkommastellen, ohne Exponent")
    amount = Decimal(text.replace(",", "."))
    if not amount.is_finite() or amount < 0 or (positive and amount == 0):
        raise ValueError(f"{field} muss {'positiv' if positive else 'nicht negativ'} sein")
    return amount


def decimal_text(amount: Decimal) -> str:
    text = format(amount, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def serialize_manual_position(row, line_discount_percent=0.0):
    subtotal = Decimal(row["subtotal_cents"]) / 100
    percent = max(0.0, min(float(line_discount_percent or 0), 100.0))
    discount = event_cents(subtotal * Decimal(str(percent)) / 100)
    return dict(
        id=f"manual:{row['id']}",
        line_id=f"manual:{row['id']}",
        manual_position_id=int(row["id"]),
        kind="manual",
        item_id=None,
        item=row["description"],
        name=row["description"],
        short_label=row["description"],
        quantity=row["quantity"],
        unit=row["unit"],
        unit_price_decimal=row["unit_price_eur"],
        unit_price_eur=float(Decimal(row["unit_price_eur"])),
        price=float(Decimal(row["unit_price_eur"])),
        subtotal_cents=row["subtotal_cents"],
        subtotal_eur=float(subtotal),
        line_discount_percent=percent,
        line_discount_eur=float(discount),
        line_discount_cents=int(discount * 100),
        line_total_eur=float(subtotal - discount),
    )


def invoice_lines(conn, event_id):
    """Invoice-only union; drink consumption callers continue using event_lines."""
    return [
        *event_lines(conn, event_id),
        *[
            {**dict(row), "kind": "manual"}
            for row in conn.execute("SELECT * FROM event_manual_positions WHERE event_id=? ORDER BY id", (event_id,))
        ],
    ]


def add_manual_position(conn, payload: dict, *, audit_writer=None):
    """Append under caller-owned BEGIN IMMEDIATE; replay original durable receipt."""
    if type(payload["event_id"]) is not int or payload["event_id"] <= 0:
        raise ValueError("Ungültige Veranstaltung")
    clean = {}
    for key, maximum in (("description", 180), ("unit", 40), ("operation_id", 128)):
        value = payload[key]
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum:
            raise ValueError("Beschreibung, Einheit und Vorgangskennung sind erforderlich und begrenzt")
        value = value.strip()
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
            raise ValueError("Beschreibung, Einheit und Vorgangskennung dürfen keine Steuerzeichen enthalten")
        clean[key] = value
    quantity = manual_decimal(payload["quantity"], "Menge", positive=True)
    price = manual_decimal(payload["unit_price_eur"], "Einzelpreis")
    clean.update(
        event_id=payload["event_id"],
        quantity=decimal_text(quantity),
        unit_price_eur=decimal_text(price),
        operator="sharedadmin",
    )
    canonical = json.dumps(clean, sort_keys=True, ensure_ascii=False)
    prior = conn.execute(
        "SELECT payload,result FROM event_manual_positions WHERE operation_id=?", (clean["operation_id"],)
    ).fetchone()
    if prior:
        if prior["payload"] != canonical:
            raise EventQuantityConflict("Vorgangskennung wurde mit anderen Angaben verwendet")
        return json.loads(prior["result"])
    event = require_active_event(conn, clean["event_id"])
    with localcontext() as context:
        context.prec = 40  # Bounded inputs have at most 12 significant digits each.
        cents = int(event_cents(quantity * price) * 100)
    now = now_text()
    if audit_writer is None:
        try:
            from app.services.statistics import log_transaction as audit_writer
        except ImportError:
            from services.statistics import log_transaction as audit_writer
    audit_id = audit_writer(
        conn,
        None,
        "EVENT_MANUAL_POSITION_ADDED",
        float(Decimal(cents) / 100),
        f"Veranstaltung #{event['id']}; manuelle Position; sharedadmin; {clean['description']}",
        now,
    )
    next_id = conn.execute(
        "SELECT COALESCE((SELECT seq FROM sqlite_sequence WHERE name='event_manual_positions'),0)+1"
    ).fetchone()[0]
    row = dict(clean, id=next_id, subtotal_cents=cents, kind="manual")
    result = dict(
        status="ok",
        line=serialize_manual_position(row),
        event=build_event_summary(dict(event), [*invoice_lines(conn, clean["event_id"]), row], {}),
    )
    conn.execute(
        """INSERT INTO event_manual_positions(id,event_id,description,quantity,unit,unit_price_eur,
        subtotal_cents,operator,operation_id,payload,result,transaction_id,created_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            next_id,
            clean["event_id"],
            clean["description"],
            clean["quantity"],
            clean["unit"],
            clean["unit_price_eur"],
            cents,
            clean["operator"],
            clean["operation_id"],
            canonical,
            json.dumps(result, ensure_ascii=False),
            audit_id,
            now,
        ),
    )
    conn.execute("UPDATE event_sessions SET updated_at=? WHERE id=?", (now, clean["event_id"]))
    return result


def adjust_event_quantity(
    conn: sqlite3.Connection, payload: dict, *, operator="sharedadmin", audit_writer=None
) -> dict:
    """Caller owns BEGIN IMMEDIATE and commit; audit and receipt append atomically."""
    for key in ("event_id", "line_id", "quantity", "expected_revision"):
        if type(payload[key]) is not int or payload[key] < (1 if key.endswith("_id") else 0):
            raise ValueError("Ungültige ganzzahlige Menge oder Quelle")
    if payload["quantity"] > 2147483647:
        raise ValueError("Menge ist zu groß")
    reason = payload["reason"].strip()
    operation_id = payload["operation_id"].strip()
    if not 1 <= len(reason) <= 500 or not 1 <= len(operation_id) <= 128:
        raise ValueError("Begründung und Vorgangskennung sind erforderlich")
    canonical = json.dumps({**payload, "operator": operator}, sort_keys=True, ensure_ascii=False)
    prior = conn.execute(
        "SELECT payload,result FROM event_quantity_adjustments WHERE operation_id=?", (operation_id,)
    ).fetchone()
    if prior:
        if prior["payload"] != canonical:
            raise EventQuantityConflict("Vorgangskennung wurde mit anderen Angaben verwendet")
        return json.loads(prior["result"])
    event = require_active_event(conn, payload["event_id"])
    line = next((r for r in event_lines(conn, payload["event_id"]) if r["id"] == payload["line_id"]), None)
    if line is None:
        raise ValueError("Buchungsquelle gehört nicht zur aktiven Veranstaltung")
    if line["revision"] != payload["expected_revision"]:
        raise EventQuantityConflict("Menge wurde geändert. Bitte die Ansicht aktualisieren.")
    delta = payload["quantity"] - line["quantity"]
    if type(delta) is not int or not -2147483647 <= delta <= 2147483647:
        raise ValueError("Historische Menge kann nicht mit dieser Anpassung korrigiert werden")
    if not delta:
        raise ValueError("Mengenanpassung muss die Menge ändern")
    now = now_text()
    if audit_writer is None:
        try:
            from app.services.statistics import log_transaction as audit_writer
        except ImportError:
            from services.statistics import log_transaction as audit_writer
    audit_id = audit_writer(
        conn,
        None,
        "EVENT_QUANTITY_ADJUSTED" if operator == "sharedadmin" else "EVENT_ITEM_REMOVED",
        float(event_cents(Decimal(str(line["unit_price_eur"])) * delta)),
        f"Veranstaltung #{event['id']}; Quelle #{line['id']}; {delta:+d}x {line['item_name_snapshot']}; {operator}; {reason}",
        now,
    )
    updated = dict(line)
    updated.update(quantity=payload["quantity"], revision=line["revision"] + 1)
    # The immutable result is computed using the same effective projection once.
    projected = [
        updated if r["id"] == line["id"] and "kind" not in r.keys() else dict(r)
        for r in invoice_lines(conn, payload["event_id"])
    ]
    result = {
        "status": "ok",
        "line": serialize_event_line(updated),
        "event": build_event_summary(dict(event), projected, {}),
    }
    conn.execute(
        """INSERT INTO event_quantity_adjustments(event_id,line_id,delta,revision,reason,operator,
        operation_id,payload,result,transaction_id,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (
            payload["event_id"],
            line["id"],
            delta,
            updated["revision"],
            reason,
            operator,
            operation_id,
            canonical,
            json.dumps(result, ensure_ascii=False),
            audit_id,
            now,
        ),
    )
    conn.execute("UPDATE event_sessions SET updated_at = ? WHERE id = ?", (now, int(event["id"])))
    return result


def _validated_percent(value: Any, field_name: str) -> Decimal:
    if value is None or value == "":
        return Decimal(0)
    if isinstance(value, (int, float)):
        percent = Decimal(int(value)) if isinstance(value, bool) else Decimal(str(value))
    else:
        text = str(value).strip().replace("%", "").replace(" ", "").replace("\u00a0", "")
        if "," in text and "." in text:
            text = (
                text.replace(".", "").replace(",", ".") if text.rfind(",") > text.rfind(".") else text.replace(",", "")
            )
        else:
            text = text.replace(",", ".")
        try:
            percent = Decimal(text)
        except InvalidOperation as exc:
            raise ValueError(f"{field_name} ist keine gültige Zahl") from exc
    if not percent.is_finite():
        raise ValueError(f"{field_name} ist keine gültige Zahl")
    if percent < 0:
        raise ValueError(f"{field_name} darf nicht negativ sein")
    if percent > 100:
        raise ValueError(f"{field_name} darf maximal 100 % sein")
    return percent


def normalize_percent(value: Any, field_name: str) -> float:
    return money(float(_validated_percent(value, field_name)))


def normalize_fixed_total_discount(value: Any) -> Decimal | None:
    """Parse an optional fixed-EUR final discount; German decimal comma accepted.

    Returns ``None`` only when the value is omitted (``None``), which retains
    the legacy percent flow. An explicitly provided amount must be a
    non-negative finite number, quantized to commercial cents; any other form
    (empty string, non-numeric, non-finite, negative) is rejected.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("Gesamtrabatt Betrag ist keine gültige Zahl")
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("Gesamtrabatt Betrag ist keine gültige Zahl")
        amount = Decimal(str(value))
    else:
        text = str(value).strip().replace("€", "").replace("EUR", "").replace(" ", "").replace("\u00a0", "")
        if not text:
            raise ValueError("Gesamtrabatt Betrag ist keine gültige Zahl")
        if "," in text and "." in text:
            text = (
                text.replace(".", "").replace(",", ".") if text.rfind(",") > text.rfind(".") else text.replace(",", "")
            )
        else:
            text = text.replace(",", ".")
        try:
            amount = Decimal(text)
        except InvalidOperation as exc:
            raise ValueError("Gesamtrabatt Betrag ist keine gültige Zahl") from exc
    if not amount.is_finite():
        raise ValueError("Gesamtrabatt Betrag ist keine gültige Zahl")
    if amount < 0:
        raise ValueError("Gesamtrabatt Betrag darf nicht negativ sein")
    try:
        quantized = event_cents(amount)
    except ValueError as exc:
        raise ValueError("Gesamtrabatt Betrag ist keine gültige Zahl") from exc
    return quantized


def normalize_line_discounts(values: dict[str, Any]) -> dict[int | str, float]:
    discounts: dict[int | str, float] = {}
    for key, value in (values or {}).items():
        line_id = key if re.fullmatch(r"manual:[1-9][0-9]*", str(key)) else int(key)
        discounts[line_id] = normalize_percent(value, "Positionsrabatt")
    return discounts


def build_event_summary(
    event: dict[str, Any],
    lines: list[sqlite3.Row],
    line_discounts: dict[int | str, float] | None = None,
    total_discount_percent: Any = 0,
    end_time: str | None = None,
    total_discount_eur: Any = None,
) -> dict[str, Any]:
    discounts = line_discounts or {}
    serialized = []
    subtotal = Decimal(0)
    line_discount_total = Decimal(0)
    for row in lines:
        if "kind" in row.keys() and row["kind"] == "manual":
            line = serialize_manual_position(row, discounts.get(f"manual:{row['id']}", 0.0))
            serialized.append(line)
            subtotal += Decimal(line["subtotal_cents"]) / 100
            line_discount_total += Decimal(line["line_discount_cents"]) / 100
            continue
        if int(row["quantity"]) == 0:
            continue
        discount_percent = max(0.0, min(float(discounts.get(int(row["id"]), 0.0) or 0), 100.0))
        line = serialize_event_line(row, discount_percent)
        serialized.append(line)
        subtotal += Decimal(str(line["subtotal_eur"]))
        line_discount_total += Decimal(str(line["line_discount_eur"]))
    after_line_discounts = subtotal - line_discount_total
    supplied_total_discount_percent = _validated_percent(total_discount_percent, "Gesamtrabatt")
    clean_total_discount_percent = money(float(supplied_total_discount_percent))
    fixed_total_discount_eur = normalize_fixed_total_discount(total_discount_eur)
    if fixed_total_discount_eur is not None and supplied_total_discount_percent != 0:
        raise ValueError("Prozentualer Gesamtrabatt und fester Gesamtrabatt dürfen nicht kombiniert werden.")
    if fixed_total_discount_eur is not None:
        total_discount_kind = "fixed"
        clean_total_discount_eur = fixed_total_discount_eur
    else:
        total_discount_kind = "percent"
        clean_total_discount_eur = event_cents(
            after_line_discounts * Decimal(str(clean_total_discount_percent)) / Decimal(100)
        )
    if clean_total_discount_eur > after_line_discounts:
        raise ValueError("Der Gesamtrabatt darf die Summe nach Positionsrabatten nicht überschreiten.")
    final_total = after_line_discounts - clean_total_discount_eur
    return {
        "id": int(event["id"]),
        "name": event["name"],
        "status": event["status"],
        "start_time": event["start_time"],
        "end_time": end_time or event.get("end_time"),
        "lines": serialized,
        "subtotal_eur": float(subtotal),
        "line_discount_total_eur": float(line_discount_total),
        "total_discount_kind": total_discount_kind,
        "total_discount_percent": clean_total_discount_percent,
        "total_discount_eur": float(clean_total_discount_eur),
        "discount_total_eur": float(line_discount_total + clean_total_discount_eur),
        "final_total_eur": float(final_total),
        "total_eur": float(final_total),
        "quantity": sum(int(line["quantity"] or 0) for line in serialized if line.get("kind") != "manual"),
        "csv_path": event.get("csv_path"),
        "pdf_path": event.get("pdf_path"),
        "invoice_created": bool(event.get("invoice_created", 0)),
        "invoice_mail_sent": bool(event.get("invoice_mail_sent", 0)),
    }


def event_invoice_preview(conn, event, line_discounts, total_discount_percent=0, total_discount_eur=None, **options):
    """Derive a versioned opaque revision from one caller-owned SQLite snapshot.

    Include zero-effective drink originals and adjustment revisions, not just
    rendered invoice lines. No clock, mutable item master, PIN or SMTP secret
    participates. This is optimistic confirmation, not durable finalization.
    """
    lines = invoice_lines(conn, int(event["id"]))
    summary = build_event_summary(
        dict(event), lines, line_discounts, total_discount_percent, total_discount_eur=total_discount_eur
    )
    flags = ("create_invoice", "email_invoice", "copy_invoice_to_sender", "include_invoice_qr", "external_recipient")
    recipients = ("external_recipient_name", "external_recipient_email", "external_recipient_address")
    monetary = ("total_discount_kind", "total_discount_percent", "total_discount_eur", "final_total_eur")
    state = {
        "version": 1,
        "event": {key: event[key] for key in ("id", "name", "status", "start_time")},
        "sources": [dict(line) for line in lines],
        "line_discounts": {str(key): value for key, value in line_discounts.items() if value != 0},
        "monetary": {key: summary[key] for key in monetary},
        "options": {
            **{key: bool(options.get(key, False)) for key in flags},
            **{key: str(options.get(key) or "").strip() for key in recipients},
        },
        "invoice_settings": get_invoice_settings(conn),
    }
    encoded = json.dumps(state, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return summary, "event-invoice-v1:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def csv_rows_for_event(summary: dict[str, Any]) -> list[list[object]]:
    rows = []
    event_name = summary["name"]
    start_time = summary["start_time"]
    end_time = summary["end_time"] or ""
    total_discount_percent = f"{summary['total_discount_percent']:.2f}"
    total_discount_eur = f"{summary['total_discount_eur']:.2f}"
    final_total = f"{summary['final_total_eur']:.2f}"
    for line in summary.get("lines") or []:
        rows.append(
            [
                event_name,
                start_time,
                end_time,
                f"Manuell: {line['item']} [{line['unit']}]" if line.get("kind") == "manual" else line["item"],
                line["quantity"] if line.get("kind") == "manual" else int(line["quantity"]),
                line["unit_price_decimal"] if line.get("kind") == "manual" else f"{line['unit_price_eur']:.2f}",
                f"{line['subtotal_eur']:.2f}",
                f"{line['line_discount_percent']:.2f}",
                f"{line['line_discount_eur']:.2f}",
                total_discount_percent,
                total_discount_eur,
                final_total,
            ]
        )
    if not rows:
        rows.append(
            [
                event_name,
                start_time,
                end_time,
                "",
                0,
                "0.00",
                "0.00",
                "0.00",
                "0.00",
                total_discount_percent,
                total_discount_eur,
                final_total,
            ]
        )
    return rows


def save_event_csv(db_path: str | os.PathLike[str], event: dict[str, Any], summary: dict[str, Any]) -> str:
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter=";")
    writer.writerow(EVENT_CSV_HEADERS)
    writer.writerows(csv_rows_for_event(summary))
    path = event_output_dir(db_path) / f"{event_file_base(event)}.csv"
    path.write_bytes(output.getvalue().encode("utf-8-sig"))
    return str(path)


def pdf_escape(value: Any) -> str:
    text = str(value or "")
    replacements = {
        "€": "EUR",
        "ä": "ae",
        "ö": "oe",
        "ü": "ue",
        "Ä": "Ae",
        "Ö": "Oe",
        "Ü": "Ue",
        "ß": "ss",
        "→": "->",
        "–": "-",
        "—": "-",
        "\u00a0": " ",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def pdf_text_line(x: float, y: float, text: Any, size: int = 11, font: str = "F1") -> str:
    return f"BT /{font} {size} Tf {x:.1f} {y:.1f} Td ({pdf_escape(text)}) Tj ET\n"


def pdf_rect(x: float, y: float, width: float, height: float, gray: float = 0.94) -> str:
    return f"{gray:.2f} g {x:.1f} {y:.1f} {width:.1f} {height:.1f} re f 0 g\n"


def pdf_wrapped_lines(value: Any, max_lines: int, max_chars: int = 72) -> list[str]:
    lines: list[str] = []
    for raw in str(value or "").splitlines():
        text = " ".join(raw.split())
        if not text:
            continue
        while len(text) > max_chars and len(lines) < max_lines:
            cut = text.rfind(" ", 0, max_chars + 1)
            if cut < 18:
                cut = max_chars
            lines.append(text[:cut].strip())
            text = text[cut:].strip()
        if text and len(lines) < max_lines:
            lines.append(text[:max_chars].strip())
        if len(lines) >= max_lines:
            break
    return lines


def format_invoice_prefix(prefix: str, invoice_date: date) -> str:
    tokens = {
        "YYYY": f"{invoice_date.year:04d}",
        "YY": f"{invoice_date.year % 100:02d}",
        "MM": f"{invoice_date.month:02d}",
        "dd": f"{invoice_date.day:02d}",
    }
    token_pattern = r"YYYY|YY|MM|dd"
    error = (
        "Ungueltiger Datumsplatzhalter im Rechnungsnummer-Praefix. "
        "Erlaubt sind YYYY, YY, MM und dd in geschweiften Klammern, "
        "getrennt durch - . / _ oder Leerzeichen, z. B. EVENT-{YYYY-MM-dd}."
    )

    def replace_placeholder(match: re.Match[str]) -> str:
        pattern = match.group(1)
        separators = re.sub(token_pattern, "", pattern)
        if not re.search(token_pattern, pattern) or not re.fullmatch(r"[-./_ ]*", separators):
            raise ValueError(error)
        return re.sub(token_pattern, lambda token: tokens[token.group()], pattern)

    formatted = re.sub(r"\{([^{}]*)\}", replace_placeholder, prefix)
    if "{" in formatted or "}" in formatted:
        raise ValueError(error)
    return formatted


def invoice_number_for_summary(summary: dict[str, Any], settings: dict[str, str]) -> str:
    prefix = (settings.get("invoice_number_prefix") or "EVENT").strip()
    invoice_date = date.fromisoformat(str(summary.get("end_time") or now_text())[:10])
    prefix = format_invoice_prefix(prefix, invoice_date)
    number = int(summary.get("id") or 0)
    return f"{prefix}-{number:04d}" if prefix else f"{number:04d}"


def invoice_payment_lines(summary: dict[str, Any], settings: dict[str, str]) -> list[str]:
    iban = str(settings.get("invoice_iban") or "").strip()
    if not iban:
        return []
    invoice_number = invoice_number_for_summary(summary, settings)
    return [
        f"Bitte den Rechnungsbetrag von EUR {summary['final_total_eur']:.2f} per SEPA-Ueberweisung begleichen:",
        f"Empfaenger: {settings.get('invoice_sender_name') or 'Drink POS'}",
        f"IBAN {iban}",
        f"Verwendungszweck: Rechnung {invoice_number}",
    ]


def compact_iban(value: Any) -> str:
    return "".join(ch for ch in str(value or "").upper() if ch.isalnum())


def epc_qr_field(value: Any, max_chars: int) -> str:
    text = " ".join(str(value or "").split())
    return text[:max_chars]


def sepa_qr_payload(summary: dict[str, Any], settings: dict[str, str]) -> str:
    iban = compact_iban(normalize_iban(settings.get("invoice_iban")))
    if not iban:
        raise ValueError(
            "Fuer die Rechnung mit SEPA-QR-Code fehlt die IBAN. "
            "Bitte unter Admin > Rechnung / Veranstaltung die IBAN eintragen und Einstellungen speichern."
        )
    invoice_number = invoice_number_for_summary(summary, settings)
    amount = max(0.0, float(summary.get("final_total_eur") or 0))
    payload = "\n".join(
        [
            "BCD",
            "002",
            "1",
            "SCT",
            "",
            epc_qr_field(settings.get("invoice_sender_name") or "Drink POS", 70),
            iban,
            f"EUR{amount:.2f}" if amount > 0 else "",
            "",
            "",
            epc_qr_field(f"Rechnung {invoice_number}", 140),
            epc_qr_field(f"Veranstaltung {summary.get('name') or ''}", 70),
        ]
    )
    if amount > 999999999.99 or len(payload.encode("utf-8")) > 331:
        raise ValueError("Zahlungsdaten sind fuer einen SEPA-QR-Code zu lang oder der Betrag ist zu hoch.")
    return payload


def sepa_qr_matrix(summary: dict[str, Any], settings: dict[str, str]) -> list[list[bool]]:
    payload = sepa_qr_payload(summary, settings)
    if qrcode is None:
        raise RuntimeError("SEPA-QR-Code konnte nicht erzeugt werden: Die QR-Code-Bibliothek fehlt auf dem Server.")
    qr = qrcode.QRCode(error_correction=ERROR_CORRECT_M, border=4)
    qr.add_data(payload.encode("utf-8"))
    qr.make(fit=True)
    return qr.get_matrix()


def pdf_qr_code(x: float, y: float, size: float, matrix: list[list[bool]]) -> str:
    if not matrix:
        return ""
    rows = len(matrix)
    if rows <= 0:
        return ""
    module = size / rows
    parts = [pdf_rect(x, y, size, size, 1.0)]
    for row_idx, row in enumerate(matrix):
        for col_idx, dark in enumerate(row):
            if not dark:
                continue
            cell_x = x + col_idx * module
            cell_y = y + size - (row_idx + 1) * module
            parts.append(pdf_rect(cell_x, cell_y, module + 0.05, module + 0.05, 0.0))
    return "".join(parts)


def write_simple_invoice_pdf(
    path: Path, summary: dict[str, Any], settings: dict[str, str], include_qr_code: bool = False
) -> None:
    qr_matrix = sepa_qr_matrix(summary, settings) if include_qr_code else []
    width = 595.32
    height = 841.92
    y = 780.0
    content = []
    content.append(pdf_rect(56, 748, 480, 62, 0.95))
    content.append(pdf_text_line(72, 776, settings.get("invoice_logo_text") or "MVH", 28, "F2"))
    content.append(pdf_text_line(156, 769, settings.get("invoice_sender_name") or "Drink POS", 12, "F2"))
    sender_address = pdf_wrapped_lines(settings.get("invoice_sender_address"), 3, 56)
    sender_y = 753
    for line in sender_address:
        content.append(pdf_text_line(156, sender_y, line, 9))
        sender_y -= 12
    y = 690
    recipient_lines = pdf_wrapped_lines(settings.get("invoice_recipient"), 5, 48)
    for line in recipient_lines[:5]:
        content.append(pdf_text_line(72, y, line, 11))
        y -= 17
    place = settings.get("invoice_place") or ""
    invoice_number = invoice_number_for_summary(summary, settings)
    today = str(summary.get("end_time") or now_text())[:10]
    content.append(pdf_text_line(330, 724, "Rechnungsnummer", 9))
    content.append(pdf_text_line(330, 708, invoice_number, 11, "F2"))
    content.append(pdf_text_line(330, 690, "Rechnungsdatum", 11))
    content.append(pdf_text_line(466, 690, today, 11))
    content.append(pdf_text_line(330, 672, "Veranstaltung", 11))
    content.append(pdf_text_line(466, 672, summary.get("name") or "", 11))
    content.append(pdf_text_line(330, 654, "Zeitraum", 11))
    content.append(pdf_text_line(466, 654, str(summary.get("start_time") or "")[:16], 11))
    content.append(pdf_text_line(330, 630, f"{place},", 11))
    content.append(pdf_text_line(466, 630, today, 11))
    content.append(pdf_text_line(72, 580, f"Abrechnung {summary.get('name') or ''}", 14, "F2"))
    note_y = 558
    for line in pdf_wrapped_lines(settings.get("invoice_notes"), 2, 78):
        content.append(pdf_text_line(72, note_y, line, 9))
        note_y -= 13
    content.append(pdf_text_line(72, 506, "Folgende Getraenke wurden konsumiert:", 12))
    content.append(pdf_rect(72, 454, 464, 18, 0.93))
    content.append(pdf_text_line(74, 459, "Pos.", 11, "F2"))
    content.append(pdf_text_line(118, 459, "Bezeichnung", 11, "F2"))
    content.append(pdf_text_line(310, 459, "Menge", 11, "F2"))
    content.append(pdf_text_line(370, 459, "Einzelpreis", 11, "F2"))
    content.append(pdf_text_line(466, 459, "Gesamtpreis", 11, "F2"))
    y = 430
    for idx, line in enumerate(summary.get("lines") or [], start=1):
        if y < 180:
            break
        content.append(pdf_text_line(84, y, idx, 10))
        manual = line.get("kind") == "manual"
        content.append(pdf_text_line(118, y, f"Manuell: {line['item']}" if manual else line["item"], 10))
        content.append(pdf_text_line(324, y, f"{line['quantity']} {line['unit']}" if manual else line["quantity"], 10))
        price_text = line["unit_price_decimal"] if manual else f"{line['unit_price_eur']:.2f}"
        content.append(pdf_text_line(376, y, f"EUR {price_text}", 10))
        content.append(pdf_text_line(468, y, f"EUR {line['subtotal_eur']:.2f}", 10))
        y -= 18
        if float(line.get("line_discount_eur", 0) or 0) > 0:
            content.append(pdf_text_line(118, y, f"Positionsrabatt {line.get('line_discount_percent', 0):.2f}%", 9))
            content.append(pdf_text_line(468, y, f"-EUR {line['line_discount_eur']:.2f}", 9))
            y -= 15
    totals_y = 270
    content.append(pdf_text_line(118, totals_y, "Zwischensumme", 11))
    content.append(pdf_text_line(468, totals_y, f"EUR {summary['subtotal_eur']:.2f}", 11))
    content.append(pdf_text_line(118, totals_y - 18, "Positionsrabatte", 11))
    content.append(pdf_text_line(468, totals_y - 18, f"-EUR {summary['line_discount_total_eur']:.2f}", 11))
    if summary.get("total_discount_kind") == "fixed":
        total_discount_label = "Gesamtrabatt (fest)"
    else:
        total_discount_label = f"Gesamtrabatt {summary['total_discount_percent']:.2f}%"
    content.append(pdf_text_line(118, totals_y - 36, total_discount_label, 11))
    content.append(pdf_text_line(468, totals_y - 36, f"-EUR {summary['total_discount_eur']:.2f}", 11))
    content.append(pdf_rect(72, totals_y - 78, 464, 22, 0.93))
    content.append(pdf_text_line(118, totals_y - 72, "Rechnungsbetrag", 15, "F2"))
    content.append(pdf_text_line(430, totals_y - 72, "EUR", 14, "F2"))
    content.append(pdf_text_line(484, totals_y - 72, f"{summary['final_total_eur']:.2f}", 14, "F2"))
    payment_lines = invoice_payment_lines(summary, settings)
    if payment_lines:
        if qr_matrix:
            content.append(pdf_qr_code(72, 78, 96, qr_matrix))
            content.append(pdf_text_line(72, 182, "SEPA-QR-Code", 9, "F2"))
        payment_x = 184 if qr_matrix else 118
        payment_y = 172
        payment_chars = 64 if qr_matrix else 78
        remaining = 7
        for line in payment_lines:
            for wrapped in pdf_wrapped_lines(line, remaining, payment_chars):
                content.append(pdf_text_line(payment_x, payment_y, wrapped, 9))
                payment_y -= 13
                remaining -= 1
                if remaining <= 0:
                    break
            if remaining <= 0:
                break
    footer_name_y = 54 if payment_lines else 90
    footer_sender_y = footer_name_y - 15
    content.append(pdf_text_line(72, footer_name_y, settings.get("invoice_sender_name") or "Drink POS", 11))
    for line in sender_address[:2]:
        content.append(pdf_text_line(72, footer_sender_y, line, 8))
        footer_sender_y -= 10
    footer = settings.get("invoice_footer_text") or ""
    if footer:
        content.append(pdf_text_line(72, 14 if payment_lines else 48, footer, 9))
    stream = "".join(content).encode("latin-1", errors="replace")
    objects: list[bytes] = []
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    objects.append(
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width:.2f} {height:.2f}] "
        "/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>".encode("ascii")
    )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
    objects.append(b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"endstream")
    pdf = io.BytesIO()
    pdf.write(b"%PDF-1.4\n")
    offsets = [0]
    for i, obj in enumerate(objects, start=1):
        offsets.append(pdf.tell())
        pdf.write(f"{i} 0 obj\n".encode("ascii"))
        pdf.write(obj)
        pdf.write(b"\nendobj\n")
    xref_pos = pdf.tell()
    pdf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.write(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.write(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    path.write_bytes(pdf.getvalue())


def generate_event_invoice_pdf(
    db_path: str | os.PathLike[str],
    event: dict[str, Any],
    summary: dict[str, Any],
    settings: dict[str, str],
    include_qr_code: bool = False,
) -> str:
    path = event_output_dir(db_path) / f"{event_file_base(event)}.pdf"
    write_simple_invoice_pdf(path, summary, settings, include_qr_code=include_qr_code)
    return str(path)


def smtp_configured(conn: sqlite3.Connection | None = None) -> bool:
    if conn is None:
        return bool(env_mail_settings()["mail_smtp_host"])
    return bool(get_mail_settings(conn)["mail_smtp_configured"])


def smtp_error_text(error: Any) -> str:
    if isinstance(error, bytes):
        return error.decode("utf-8", errors="replace")
    return str(error or "").strip()


def mail_exception_message(exc: Exception) -> str:
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return f"SMTP-Login fehlgeschlagen: Benutzername oder Passwort ist falsch oder der Anbieter blockiert den Login ({exc.smtp_code} {smtp_error_text(exc.smtp_error)})."
    if isinstance(exc, smtplib.SMTPConnectError):
        return f"Verbindung zum SMTP-Server fehlgeschlagen: {exc.smtp_code} {smtp_error_text(exc.smtp_error)}."
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return f"Empfängeradresse wurde vom Mailserver abgelehnt: {exc.recipients}."
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return f"Absenderadresse wurde vom Mailserver abgelehnt: {exc.smtp_code} {smtp_error_text(exc.smtp_error)}."
    if isinstance(exc, smtplib.SMTPDataError):
        return f"Mailserver hat die Nachricht abgelehnt: {exc.smtp_code} {smtp_error_text(exc.smtp_error)}."
    if isinstance(exc, smtplib.SMTPServerDisconnected):
        return "SMTP-Server hat die Verbindung getrennt. Bitte Server, Port und Verschlüsselung prüfen."
    if isinstance(exc, smtplib.SMTPException):
        return f"SMTP-Fehler: {exc}."
    if isinstance(exc, ssl.SSLError):
        return f"TLS/SSL-Fehler: Verschlüsselung passt wahrscheinlich nicht zum Port ({exc})."
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return "Timeout beim SMTP-Server. Bitte Serveradresse, Port und Firewall prüfen."
    if isinstance(exc, OSError):
        return f"Netzwerk-/DNS-Fehler beim SMTP-Server: {exc}."
    return str(exc) or "Mailversand fehlgeschlagen."


def clean_mail_addresses(addresses: list[str] | None) -> list[str]:
    return [str(address or "").strip() for address in addresses or [] if str(address or "").strip()]


def send_smtp_message(
    settings: dict[str, Any],
    recipient: str,
    subject: str,
    body: str,
    attachments: list[Path] | None = None,
    cc: list[str] | None = None,
    bcc: list[str] | None = None,
) -> None:
    host = str(settings.get("mail_smtp_host") or "").strip()
    if not host:
        raise RuntimeError("SMTP-Server fehlt")
    try:
        port = int(str(settings.get("mail_smtp_port") or "587").strip())
    except ValueError as exc:
        raise RuntimeError("SMTP-Port ist ungültig") from exc
    username = str(settings.get("mail_smtp_username") or "").strip()
    password = str(settings.get("mail_smtp_password") or "")
    sender = str(username or settings.get("mail_smtp_from") or "").strip()
    if not sender:
        raise RuntimeError("Absenderadresse fehlt")
    encryption = str(settings.get("mail_smtp_encryption") or "starttls").strip().lower()
    if encryption not in {"ssl", "starttls", "none"}:
        raise RuntimeError("SMTP-Verschlüsselung ist ungültig")
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient
    cc_addresses = clean_mail_addresses(cc)
    bcc_addresses = clean_mail_addresses(bcc)
    if cc_addresses:
        msg["Cc"] = ", ".join(cc_addresses)
    if bcc_addresses:
        msg["Bcc"] = ", ".join(bcc_addresses)
    msg.set_content(body)
    for attachment in attachments or []:
        data = attachment.read_bytes()
        msg.add_attachment(data, maintype="application", subtype="pdf", filename=attachment.name)
    smtp_class = smtplib.SMTP_SSL if encryption == "ssl" else smtplib.SMTP
    with smtp_class(host, port, timeout=20) as smtp:
        if encryption == "starttls":
            smtp.starttls()
        if username:
            smtp.login(username, password)
        smtp.send_message(msg)


def send_event_invoice_email(
    pdf_path: str,
    summary: dict[str, Any],
    settings: dict[str, Any],
    copy_to_sender: bool = False,
    send_to_cashier: bool = True,
    recipient: str | None = None,
) -> bool:
    if not send_to_cashier and not copy_to_sender:
        return False
    cashier = str(settings.get("invoice_cashier_email") or "").strip()
    sender = str(settings.get("mail_smtp_username") or settings.get("mail_smtp_from") or "").strip()
    target = str(recipient or "").strip()
    if not target and send_to_cashier:
        target = cashier
    if not target and copy_to_sender:
        target = sender
    if not target:
        raise RuntimeError("Empfänger-Mailadresse fehlt")
    if send_to_cashier and not cashier and not recipient:
        raise RuntimeError("Kassier-Mailadresse fehlt")
    if not sender:
        raise RuntimeError("Absenderadresse fehlt")
    bcc = [sender] if copy_to_sender and sender.lower() != target.lower() else []
    send_smtp_message(
        settings,
        target,
        f"Rechnung {summary['name']}",
        f"Anbei die Rechnung zur Veranstaltung {summary['name']}.",
        [Path(pdf_path)],
        bcc=bcc,
    )
    return bool(copy_to_sender)


def send_test_email(settings: dict[str, Any], recipient: str) -> None:
    clean_recipient = normalize_test_recipient(recipient, required=True)
    send_smtp_message(
        settings,
        clean_recipient,
        "Drink POS Testmail",
        f"Das ist eine Testmail aus Drink POS vom {now_text()}.",
    )


def close_event(
    conn: sqlite3.Connection,
    db_path: str | os.PathLike[str],
    event: sqlite3.Row,
    line_discounts: dict[int, float] | None = None,
    total_discount_percent: Any = 0,
    create_invoice: bool = False,
    email_invoice: bool = False,
    copy_invoice_to_sender: bool = False,
    include_invoice_qr: bool = False,
    external_recipient: bool = False,
    external_recipient_name: Any = "",
    external_recipient_email: Any = "",
    external_recipient_address: Any = "",
    total_discount_eur: Any = None,
) -> dict[str, Any]:
    end_time = now_text()
    summary = build_event_summary(
        dict(event),
        invoice_lines(conn, int(event["id"])),
        line_discounts or {},
        total_discount_percent,
        end_time,
        total_discount_eur=total_discount_eur,
    )
    external = None
    if external_recipient:
        external = normalize_external_recipient(
            external_recipient_name,
            external_recipient_email,
            external_recipient_address,
            require_email=bool(email_invoice),
        )
    event_dict = dict(event)
    csv_path = save_event_csv(db_path, event_dict, summary)
    pdf_path = None
    mail_sent = False
    mail_copy_sent = False
    invoice_settings = get_invoice_settings(conn)
    invoice_settings = invoice_settings_for_recipient(invoice_settings, external)
    mail_settings = get_mail_settings(conn, include_secret=True)
    settings = {**invoice_settings, **mail_settings}
    should_mail = bool(email_invoice or copy_invoice_to_sender)
    should_invoice = bool(create_invoice or should_mail or include_invoice_qr)
    if should_invoice:
        pdf_path = generate_event_invoice_pdf(
            db_path, event_dict, summary, invoice_settings, include_qr_code=include_invoice_qr
        )
    if should_mail:
        if not pdf_path:
            raise RuntimeError("PDF wurde nicht erzeugt")
        try:
            mail_copy_sent = send_event_invoice_email(
                pdf_path,
                summary,
                settings,
                copy_to_sender=bool(copy_invoice_to_sender),
                send_to_cashier=bool(email_invoice),
                recipient=external.get("email") if external and email_invoice else None,
            )
        except Exception as exc:
            raise RuntimeError(mail_exception_message(exc)) from exc
        mail_sent = True
    recipients = []
    if email_invoice:
        recipients.append(
            external.get("email") if external else str(settings.get("invoice_cashier_email") or "").strip()
        )
    if mail_copy_sent:
        recipients.append(str(settings.get("mail_smtp_username") or settings.get("mail_smtp_from") or "").strip())
    conn.execute(
        """
        UPDATE event_sessions
        SET status = 'CLOSED',
            end_time = ?,
            updated_at = ?,
            csv_path = ?,
            pdf_path = ?,
            invoice_created = ?,
            invoice_mail_sent = ?,
            invoice_mail_to = ?,
            total_eur = ?,
            discount_total_eur = ?
        WHERE id = ? AND status = 'ACTIVE'
        """,
        (
            end_time,
            now_text(),
            csv_path,
            pdf_path,
            1 if should_invoice else 0,
            1 if mail_sent else 0,
            ", ".join(clean_mail_addresses(recipients)) if mail_sent else None,
            summary["final_total_eur"],
            summary["discount_total_eur"],
            int(event["id"]),
        ),
    )
    summary.update(
        {
            "status": "CLOSED",
            "end_time": end_time,
            "csv_path": csv_path,
            "pdf_path": pdf_path,
            "invoice_created": should_invoice,
            "invoice_mail_sent": mail_sent,
        }
    )
    return {
        "status": "ok",
        "event": summary,
        "artifacts": asdict(EventArtifacts(csv_path, pdf_path, mail_sent, mail_copy_sent)),
    }
