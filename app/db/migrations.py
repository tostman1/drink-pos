"""Opt-in, SQLite-native baseline contract. No application/configuration imports.

Existing state must be quiesced, clean rollback-journal SQLite. Active WAL/hot
journals are intervention, never inspected with immutable reads or auto-repaired.
Only fresh initialization and exact-current metadata adoption are implemented.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

VERSION = 16
APPLICATION_ID = 0x44504F53
# Exact sqlite_master fingerprint of synthetic current baseline at 65d7a869.
# No custom triggers/indexes/prototype tables, no historical-release claim.
BASELINE_SCHEMA = "090ea55aa19289c833f2010950722d4eb443c1b567068cbdc04217e1a25256a2"
MIGRATION_ID = "0001-establish-current-baseline"
LEDGER_SQL = """CREATE TABLE schema_migrations (
    target_version INTEGER PRIMARY KEY,
    migration_id TEXT NOT NULL UNIQUE,
    source_version INTEGER NOT NULL,
    checksum TEXT NOT NULL,
    source_schema_sha256 TEXT NOT NULL,
    target_schema_sha256 TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('initialize', 'adopt')),
    completed_at TEXT NOT NULL
)"""
CHECKSUM = hashlib.sha256((MIGRATION_ID + "\n" + BASELINE_SCHEMA + "\n" + LEDGER_SQL).encode()).hexdigest()
V2_SCHEMA = "39dbd90c2aaefdc7437aef27e5ad16bb21db8b1583d2c51d855e50bec32209c5"
V3_SCHEMA = "3c0e3fa8dadd069b1d09bc5338ed51ae3247187a2040b60e9499217d58d0ba00"
V4_SCHEMA = "18ee9efd5405fe904cc2a1c858b4fe7bd0bbcb05bf1bb1757646c005c84d9808"
V5_SCHEMA = "6050262b7372a553a50e817fd25a4bbb0ce49d01793283a26ecfc49d7978cd62"
V6_SCHEMA = "212fb1a4c73cb824a72171195ab53d711dbf10eda10cf775462158c4091c6f67"
V7_SCHEMA = "67b7c4428b912baeb660ea6f7076cc1d06c071094d48ceb3590885a9c0b3df58"
V8_SCHEMA = "ab9298fb1a9b84b3a2d239ad8a7a7fed3da01fa800d1f3c0c1da8220d247a3bb"
V9_SCHEMA = "dd87282477e5fbabbb7398ff06fe01ac075bf8e3ba3e84fdd89929f837c86abd"
V10_SCHEMA = "651414f35080ee9e26af2e3adff4cac5da334cc9ddd2aa3c1e9d86e05645cddd"
V11_SCHEMA = "33cffad7930f3d8d553425f0073f8a5a7c471ca6941d27c32a8c7763471bc721"
V12_SCHEMA = "fe0915e088568c0d13d025543908939df1e8aa001e19f1a4e5691e44d75ea045"
V13_SCHEMA = "31303328d0d5e19e1a73b39f53c51523cd485f902662311cbe787c7e1c16052d"
V14_SCHEMA = "21a121adb4278b60960819540ee4550b17d6bf9e2729ec4fba20c575f0171cf5"
V15_SCHEMA = "e8a23236022e8c5240fbe737dc1c457f5a23453e439a907f89dfd99ea0f2f303"
CURRENT_SCHEMA = "32b97795157944e4b6aae7851011f57a0cec6889a05c0ad20a6fe8b2409f317d"
TRANSITION_ID = "0002-transaction-integrity"
try:
    from app.db.transaction_schema import SQL as TRANSACTION_SQL, initialize as initialize_transaction_schema
except ImportError:
    from db.transaction_schema import SQL as TRANSACTION_SQL, initialize as initialize_transaction_schema
TRANSITION_CHECKSUM = hashlib.sha256(
    (TRANSITION_ID + "\n" + BASELINE_SCHEMA + "\n" + V2_SCHEMA + "\n" + "\n".join(TRANSACTION_SQL)).encode()
).hexdigest()
CONTACT_ID = "0003-private-member-contacts"
try:
    from app.db.contact_schema import SQL as CONTACT_SQL, initialize as initialize_contact_schema
except ImportError:
    from db.contact_schema import SQL as CONTACT_SQL, initialize as initialize_contact_schema
CONTACT_CHECKSUM = hashlib.sha256(
    (CONTACT_ID + "\n" + V2_SCHEMA + "\n" + V3_SCHEMA + "\n" + CONTACT_SQL).encode()
).hexdigest()
CREDIT_ID = "0004-personal-credit-ledger"
try:
    from app.db.credit_schema import SQL as CREDIT_SQL, initialize as initialize_credit_schema
except ImportError:
    from db.credit_schema import SQL as CREDIT_SQL, initialize as initialize_credit_schema
CREDIT_CHECKSUM = hashlib.sha256(
    (CREDIT_ID + "\n" + V3_SCHEMA + "\n" + V4_SCHEMA + "\n" + "\n".join(CREDIT_SQL)).encode()
).hexdigest()
EVENT_QUANTITY_ID = "0005-event-quantity-provenance"
try:
    from app.db.event_quantity_schema import SQL as EVENT_QUANTITY_SQL, initialize as initialize_event_quantity_schema
except ImportError:
    from db.event_quantity_schema import SQL as EVENT_QUANTITY_SQL, initialize as initialize_event_quantity_schema
EVENT_QUANTITY_CHECKSUM = hashlib.sha256(
    (EVENT_QUANTITY_ID + "\n" + V4_SCHEMA + "\n" + V5_SCHEMA + "\n" + "\n".join(EVENT_QUANTITY_SQL)).encode()
).hexdigest()
EVENT_MANUAL_ID = "0006-event-manual-positions"
try:
    from app.db.event_manual_schema import SQL as EVENT_MANUAL_SQL, initialize as initialize_event_manual_schema
except ImportError:
    from db.event_manual_schema import SQL as EVENT_MANUAL_SQL, initialize as initialize_event_manual_schema
EVENT_MANUAL_CHECKSUM = hashlib.sha256(
    (EVENT_MANUAL_ID + "\n" + V5_SCHEMA + "\n" + V6_SCHEMA + "\n" + "\n".join(EVENT_MANUAL_SQL)).encode()
).hexdigest()
ACCEPTANCE_ID = "0007-durable-acceptance-store"
try:
    from app.db.acceptance_schema import SQL as ACCEPTANCE_SQL, initialize as initialize_acceptance_schema
except ImportError:
    from db.acceptance_schema import SQL as ACCEPTANCE_SQL, initialize as initialize_acceptance_schema
ACCEPTANCE_CHECKSUM = hashlib.sha256(
    (ACCEPTANCE_ID + "\n" + V6_SCHEMA + "\n" + V7_SCHEMA + "\n" + "\n".join(ACCEPTANCE_SQL)).encode()
).hexdigest()
PAYMENT_REQUEST_ID = "0008-local-payment-request-claims"
try:
    from app.db.payment_request_schema import (
        SQL as PAYMENT_REQUEST_SQL,
        initialize as initialize_payment_request_schema,
    )
except ImportError:
    from db.payment_request_schema import SQL as PAYMENT_REQUEST_SQL, initialize as initialize_payment_request_schema
PAYMENT_REQUEST_CHECKSUM = hashlib.sha256(
    (PAYMENT_REQUEST_ID + "\n" + V7_SCHEMA + "\n" + V8_SCHEMA + "\n" + "\n".join(PAYMENT_REQUEST_SQL)).encode()
).hexdigest()
REMINDER_ID = "0009-manual-synthetic-reminders"
try:
    from app.db.reminder_schema import SQL as REMINDER_SQL, initialize as initialize_reminder_schema
except ImportError:
    from db.reminder_schema import SQL as REMINDER_SQL, initialize as initialize_reminder_schema
REMINDER_CHECKSUM = hashlib.sha256(
    (REMINDER_ID + "\n" + V8_SCHEMA + "\n" + V9_SCHEMA + "\n" + "\n".join(REMINDER_SQL)).encode()
).hexdigest()
EVENT_END_ID = "0010-no-mail-event-end-receipts"
try:
    from app.db.event_end_schema import SQL as EVENT_END_SQL, initialize as initialize_event_end_schema
except ImportError:
    from db.event_end_schema import SQL as EVENT_END_SQL, initialize as initialize_event_end_schema
EVENT_END_CHECKSUM = hashlib.sha256(
    (EVENT_END_ID + "\n" + V9_SCHEMA + "\n" + V10_SCHEMA + "\n" + "\n".join(EVENT_END_SQL)).encode()
).hexdigest()
SETTLEMENT_ID = "0011-credit-debt-settlement"
try:
    from app.db.credit_settlement_schema import SQL as SETTLEMENT_SQL, initialize as initialize_settlement_schema
except ImportError:
    from db.credit_settlement_schema import SQL as SETTLEMENT_SQL, initialize as initialize_settlement_schema
SETTLEMENT_CHECKSUM = hashlib.sha256(
    (SETTLEMENT_ID + "\n" + V10_SCHEMA + "\n" + V11_SCHEMA + "\n" + "\n".join(SETTLEMENT_SQL)).encode()
).hexdigest()
REMINDER_POLICY_ID = "0012-private-synthetic-reminder-policy"
try:
    from app.db.reminder_policy_schema import (
        SQL as REMINDER_POLICY_SQL,
        initialize as initialize_reminder_policy_schema,
    )
except ImportError:
    from db.reminder_policy_schema import SQL as REMINDER_POLICY_SQL, initialize as initialize_reminder_policy_schema
REMINDER_POLICY_CHECKSUM = hashlib.sha256(
    (REMINDER_POLICY_ID + "\n" + V11_SCHEMA + "\n" + V12_SCHEMA + "\n" + "\n".join(REMINDER_POLICY_SQL)).encode()
).hexdigest()
HOSTED_RECONCILIATION_ID = "0013-synthetic-hosted-reconciliation"
try:
    from app.db.hosted_reconciliation_schema import (
        SQL as HOSTED_RECONCILIATION_SQL,
        initialize as initialize_hosted_reconciliation_schema,
    )
except ImportError:
    from db.hosted_reconciliation_schema import (
        SQL as HOSTED_RECONCILIATION_SQL,
        initialize as initialize_hosted_reconciliation_schema,
    )
HOSTED_RECONCILIATION_CHECKSUM = hashlib.sha256(
    (
        HOSTED_RECONCILIATION_ID + "\n" + V12_SCHEMA + "\n" + V13_SCHEMA + "\n" + "\n".join(HOSTED_RECONCILIATION_SQL)
    ).encode()
).hexdigest()

HOSTED_ALLOCATION_ID = "0014-synthetic-hosted-allocation"
try:
    from app.db.hosted_allocation_schema import (
        SQL as HOSTED_ALLOCATION_SQL,
        initialize as initialize_hosted_allocation_schema,
    )
except ImportError:
    from db.hosted_allocation_schema import (
        SQL as HOSTED_ALLOCATION_SQL,
        initialize as initialize_hosted_allocation_schema,
    )
HOSTED_ALLOCATION_CHECKSUM = hashlib.sha256(
    (HOSTED_ALLOCATION_ID + "\n" + V13_SCHEMA + "\n" + V14_SCHEMA + "\n" + "\n".join(HOSTED_ALLOCATION_SQL)).encode()
).hexdigest()

HOSTED_TOPUP_ID = "0015-synthetic-hosted-topup"
try:
    from app.db.hosted_topup_schema import SQL as HOSTED_TOPUP_SQL, initialize as initialize_hosted_topup_schema
except ImportError:
    from db.hosted_topup_schema import SQL as HOSTED_TOPUP_SQL, initialize as initialize_hosted_topup_schema
HOSTED_TOPUP_CHECKSUM = hashlib.sha256(
    (HOSTED_TOPUP_ID + "\n" + V14_SCHEMA + "\n" + V15_SCHEMA + "\n" + "\n".join(HOSTED_TOPUP_SQL)).encode()
).hexdigest()

HOSTED_CREATION_ID = "0016-synthetic-hosted-creation"
try:
    from app.db.hosted_creation_schema import (
        SQL as HOSTED_CREATION_SQL,
        initialize as initialize_hosted_creation_schema,
    )
except ImportError:
    from db.hosted_creation_schema import SQL as HOSTED_CREATION_SQL, initialize as initialize_hosted_creation_schema
HOSTED_CREATION_CHECKSUM = hashlib.sha256(
    (HOSTED_CREATION_ID + "\n" + V15_SCHEMA + "\n" + CURRENT_SCHEMA + "\n" + "\n".join(HOSTED_CREATION_SQL)).encode()
).hexdigest()


def contracts():
    return {
        1: (MIGRATION_ID, CHECKSUM, BASELINE_SCHEMA),
        2: (TRANSITION_ID, TRANSITION_CHECKSUM, V2_SCHEMA),
        3: (CONTACT_ID, CONTACT_CHECKSUM, V3_SCHEMA),
        4: (CREDIT_ID, CREDIT_CHECKSUM, V4_SCHEMA),
        5: (EVENT_QUANTITY_ID, EVENT_QUANTITY_CHECKSUM, V5_SCHEMA),
        6: (EVENT_MANUAL_ID, EVENT_MANUAL_CHECKSUM, V6_SCHEMA),
        7: (ACCEPTANCE_ID, ACCEPTANCE_CHECKSUM, V7_SCHEMA),
        8: (PAYMENT_REQUEST_ID, PAYMENT_REQUEST_CHECKSUM, V8_SCHEMA),
        9: (REMINDER_ID, REMINDER_CHECKSUM, V9_SCHEMA),
        10: (EVENT_END_ID, EVENT_END_CHECKSUM, V10_SCHEMA),
        11: (SETTLEMENT_ID, SETTLEMENT_CHECKSUM, V11_SCHEMA),
        12: (REMINDER_POLICY_ID, REMINDER_POLICY_CHECKSUM, V12_SCHEMA),
        13: (HOSTED_RECONCILIATION_ID, HOSTED_RECONCILIATION_CHECKSUM, V13_SCHEMA),
        14: (HOSTED_ALLOCATION_ID, HOSTED_ALLOCATION_CHECKSUM, V14_SCHEMA),
        15: (HOSTED_TOPUP_ID, HOSTED_TOPUP_CHECKSUM, V15_SCHEMA),
        16: (HOSTED_CREATION_ID, HOSTED_CREATION_CHECKSUM, CURRENT_SCHEMA),
    }


class MigrationRejected(RuntimeError):
    """Unsupported/unknown state or missing explicit permission; no migration."""


class MigrationBusy(MigrationRejected):
    """Cooperating migration lock or existing SQLite writer; no waiting/retry."""


def schema_hash(rows) -> str:
    return hashlib.sha256(
        json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def path_guard(database: Path) -> str | None:
    for path in (database, *database.parents):
        if os.path.lexists(path):
            stat = path.lstat()
            if path.is_symlink() or getattr(stat, "st_file_attributes", 0) & 0x400:
                return "unsafe-path"
    for suffix in ("-wal", "-shm", "-journal"):
        if os.path.lexists(Path(str(database) + suffix)):
            return "recovery-required"
    if not os.path.lexists(database):
        return "fresh-permission-required"
    if not database.is_file():
        return "unsafe-path"
    with database.open("rb") as source:
        header = source.read(100)
    if len(header) < 100 or header[:16] != b"SQLite format 3\0":
        return "corrupt-or-incomplete"
    if header[18:20] != b"\x01\x01":
        return "recovery-required"
    return None


def inspect_connection(conn: sqlite3.Connection) -> dict:
    """Inspect one consistent SQLite transaction; no DDL or normalization."""
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    app_id = conn.execute("PRAGMA application_id").fetchone()[0]
    if version > VERSION:
        return {"state": "future-version", "version": version}
    if (
        conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
        or conn.execute("PRAGMA foreign_key_check").fetchall()
    ):
        return {"state": "integrity-failure", "version": version}
    rows = [tuple(r) for r in conn.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name")]
    application_rows = [r for r in rows if r[2] != "schema_migrations"]
    fingerprint = schema_hash(application_rows)
    ledger_rows = [r for r in rows if r[2] == "schema_migrations"]
    result = {
        "state": "unknown-schema",
        "version": version,
        "application_schema_sha256": fingerprint,
        "ledger_present": bool(ledger_rows),
    }
    if fingerprint not in {
        BASELINE_SCHEMA,
        V2_SCHEMA,
        V3_SCHEMA,
        V4_SCHEMA,
        V5_SCHEMA,
        V6_SCHEMA,
        V7_SCHEMA,
        V8_SCHEMA,
        V9_SCHEMA,
        V10_SCHEMA,
        V11_SCHEMA,
        V12_SCHEMA,
        V13_SCHEMA,
        V14_SCHEMA,
        V15_SCHEMA,
        CURRENT_SCHEMA,
    }:
        return result
    if not ledger_rows:
        result["state"] = "recognized-unversioned" if version == 0 and app_id == 0 else "missing-ledger"
        return result
    if (
        ledger_rows
        != [
            ("index", "sqlite_autoindex_schema_migrations_1", "schema_migrations", None),
            ("table", "schema_migrations", "schema_migrations", LEDGER_SQL),
        ]
        or version not in contracts()
        or app_id != APPLICATION_ID
    ):
        result["state"] = "inconsistent-ledger"
        return result
    records = conn.execute(
        "SELECT target_version,migration_id,source_version,checksum,source_schema_sha256,target_schema_sha256,kind,completed_at FROM schema_migrations ORDER BY target_version"
    ).fetchall()
    if not records:
        result["state"] = "inconsistent-ledger"
        return result
    definitions = contracts()
    # Only exact direct establishments and contiguous historical suffixes;
    # frozen old receipts are verified, never manufactured or rewritten.
    first_version = records[0][0]
    if first_version not in definitions or [r[0] for r in records] != list(range(first_version, version + 1)):
        result["state"] = "inconsistent-ledger"
        return result
    previous_time = None
    for index, record in enumerate(records):
        target, identity, source, checksum, source_hash, target_hash, kind, completed = record
        expected_id, expected_checksum, expected_hash = definitions[target]
        expected_source = 0 if index == 0 else target - 1
        expected_source_hash = (expected_hash if kind == "adopt" else "") if index == 0 else definitions[target - 1][2]
        try:
            timestamp = datetime.fromisoformat(completed)
            valid_time = timestamp.tzinfo is not None and timestamp <= datetime.now(timezone.utc)
            valid_time = valid_time and (previous_time is None or previous_time <= timestamp)
        except (ValueError, TypeError):
            valid_time = False
        if (
            (identity, source, checksum, source_hash, target_hash)
            != (expected_id, expected_source, expected_checksum, expected_source_hash, expected_hash)
            or kind not in ({"initialize", "adopt"} if index == 0 else {"initialize"})
            or not valid_time
        ):
            result["state"] = "inconsistent-ledger"
            return result
        previous_time = timestamp
    if fingerprint != definitions[version][2]:
        result["state"] = "inconsistent-ledger"
        return result
    result["state"] = "versioned-current" if version == VERSION else "versioned-upgrade-required"
    result["migration_id"], result["checksum"] = definitions[version][:2]
    return result


def inspect(database: Path) -> dict:
    database = Path(database).absolute()
    try:
        state = path_guard(database)
        if state:
            return {"state": state, "version": None}
        before = database.stat()
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=0)) as conn:
            conn.execute("PRAGMA query_only=ON")
            conn.execute("PRAGMA trusted_schema=OFF")
            conn.execute("BEGIN")
            result = inspect_connection(conn)
        after = database.stat()
        if path_guard(database) or (before.st_size, before.st_mtime_ns, before.st_ino, before.st_dev) != (
            after.st_size,
            after.st_mtime_ns,
            after.st_ino,
            after.st_dev,
        ):
            return {"state": "changed-during-inspection", "version": None}
        return result
    except sqlite3.Error:
        return {"state": "unreadable-or-busy", "version": None}
    except OSError:
        return {"state": "unreadable-path", "version": None}


def permitted(result: dict, *, allow_fresh: bool, adopt_legacy: bool) -> None:
    state = result["state"]
    if (
        state in {"versioned-current", "versioned-upgrade-required"}
        or state == "fresh-permission-required"
        and allow_fresh
        or state == "recognized-unversioned"
        and adopt_legacy
    ):
        return
    raise MigrationRejected("Drink POS migration gate: " + state + "; preserve state and obtain operator review")


def migrate(
    database: Path, *, allow_fresh: bool = False, adopt_legacy: bool = False, initialize=None, fault=None
) -> dict:
    """Explicit authorized seam; adoption adds receipts and required empty tables.

    Fault callback is test-only Python dependency injection, never an env/CLI flag.
    SQLite changes and completion commit together; file/lock creation does not.
    """
    database = Path(database).absolute()
    if os.path.lexists(Path(str(database) + ".migration-lock")):
        raise MigrationBusy("Drink POS migration lock owned or stale; operator review required")
    initial = inspect(database)
    permitted(initial, allow_fresh=allow_fresh, adopt_legacy=adopt_legacy)
    if initial["state"] == "versioned-current":
        return initial
    fresh = initial["state"] == "fresh-permission-required"
    if fresh and initialize is None:
        raise MigrationRejected("Fresh initialization requires the authoritative initializer")
    checkpoint = fault or (lambda point, conn: None)
    checkpoint("before-write", None)
    # Filesystem starts only after positive compatibility/permission decision.
    database.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = Path(str(database) + ".migration-lock")
    try:
        descriptor = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise MigrationBusy("Drink POS migration lock owned or stale; operator review required") from exc
    try:
        with os.fdopen(descriptor, "w", encoding="ascii") as stream:
            stream.write(str(os.getpid()))
            stream.flush()
            os.fsync(stream.fileno())
        # Recheck path/header before write-capable SQLite open. Never create an
        # existing installation that disappeared or replace a racing fresh target.
        current = inspect(database)
        permitted(current, allow_fresh=allow_fresh, adopt_legacy=adopt_legacy)
        if current != initial:
            raise MigrationRejected("Installation changed after compatibility decision")
        if fresh:
            fd = os.open(database, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
        with closing(
            sqlite3.connect(database.as_uri() + "?mode=rw", uri=True, timeout=0, isolation_level=None)
        ) as conn:
            try:
                conn.execute("PRAGMA foreign_keys=ON")
                try:
                    conn.execute("BEGIN IMMEDIATE")
                except sqlite3.OperationalError as exc:
                    if "locked" in str(exc).lower() or "busy" in str(exc).lower():
                        raise MigrationBusy("Concurrent SQLite writer; no migration retry") from exc
                    raise
                if fresh:
                    if conn.execute("SELECT name FROM sqlite_master").fetchall():
                        raise MigrationRejected("Fresh target no longer empty")
                    # Row names are required only by existing initialization helpers.
                    conn.row_factory = sqlite3.Row
                    initialize(conn)
                    conn.row_factory = None
                    expected = inspect_connection(conn)
                    if expected["state"] != "recognized-unversioned":
                        raise MigrationRejected("Fresh initialization schema differs from verified baseline")
                elif inspect_connection(conn) != initial:
                    raise MigrationRejected("Source prerequisites changed before transaction")
                upgrading = initial["state"] == "versioned-upgrade-required"
                if not upgrading:
                    conn.execute(LEDGER_SQL)
                checkpoint("after-schema", conn)
                definitions = contracts()
                source_hash = expected["application_schema_sha256"] if fresh else initial["application_schema_sha256"]
                source_version = next(v for v, definition in definitions.items() if definition[2] == source_hash)
                if not upgrading:
                    identity, checksum, fingerprint = definitions[source_version]
                    conn.execute(
                        "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                        (
                            source_version,
                            identity,
                            0,
                            checksum,
                            "" if fresh else fingerprint,
                            fingerprint,
                            "initialize" if fresh else "adopt",
                            datetime.now(timezone.utc).isoformat(),
                        ),
                    )
                extensions = {
                    2: (initialize_transaction_schema, "after-transaction-schema"),
                    3: (initialize_contact_schema, "after-contact-schema"),
                    4: (initialize_credit_schema, "after-credit-schema"),
                    5: (initialize_event_quantity_schema, "after-event-quantity-schema"),
                    6: (initialize_event_manual_schema, "after-event-manual-schema"),
                    7: (initialize_acceptance_schema, "after-acceptance-schema"),
                    8: (initialize_payment_request_schema, "after-payment-request-schema"),
                    9: (initialize_reminder_schema, "after-reminder-schema"),
                    10: (initialize_event_end_schema, "after-event-end-schema"),
                    11: (initialize_settlement_schema, "after-settlement-schema"),
                    12: (initialize_reminder_policy_schema, "after-reminder-policy-schema"),
                    13: (initialize_hosted_reconciliation_schema, "after-hosted-reconciliation-schema"),
                    14: (initialize_hosted_allocation_schema, "after-hosted-allocation-schema"),
                    15: (initialize_hosted_topup_schema, "after-hosted-topup-schema"),
                    16: (initialize_hosted_creation_schema, "after-hosted-creation-schema"),
                }
                for target in range(source_version + 1, VERSION + 1):
                    extension, stage = extensions[target]
                    extension(conn)
                    checkpoint(stage, conn)
                    identity, checksum, fingerprint = definitions[target]
                    conn.execute(
                        "INSERT INTO schema_migrations VALUES(?,?,?,?,?,?,?,?)",
                        (
                            target,
                            identity,
                            target - 1,
                            checksum,
                            definitions[target - 1][2],
                            fingerprint,
                            "initialize",
                            datetime.now(timezone.utc).isoformat(),
                        ),
                    )
                conn.execute(f"PRAGMA application_id={APPLICATION_ID}")
                conn.execute(f"PRAGMA user_version={VERSION}")
                checkpoint("after-ledger", conn)
                result = inspect_connection(conn)
                if result["state"] != "versioned-current":
                    raise MigrationRejected("Post-migration schema/ledger/integrity verification failed")
                checkpoint("before-commit", conn)
                conn.execute("COMMIT")
                return result
            except BaseException:
                if conn.in_transaction:
                    conn.rollback()
                raise
    finally:
        lock.unlink()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Read-only migration contract inspection; never authorizes deployment")
    parser.add_argument("database", type=Path)
    args = parser.parse_args(argv)
    result = inspect(args.database)
    result["deployment_authorized"] = False
    print(json.dumps(result, sort_keys=True))
    return 0 if result["state"] in {"recognized-unversioned", "versioned-current"} else 2


if __name__ == "__main__":
    sys.exit(main())
