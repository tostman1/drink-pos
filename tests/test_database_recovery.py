import os
import sqlite3
import sys
import tempfile
import unittest
import shutil
from contextlib import contextmanager
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import backup_database, restore_database  # noqa: E402
from app.db import schema  # noqa: E402
from app.database_recovery import file_metadata  # noqa: E402
from app.services import events  # noqa: E402


@contextmanager
def sqlite_conn(db_path: Path):
    conn = sqlite3.connect(db_path)
    try:
        yield conn
    finally:
        conn.close()


class DatabaseRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.original_env = {
            key: os.environ.get(key)
            for key in [
                "DRINK_POS_DB",
                "DRINK_POS_BACKUP_DIR",
                "DRINK_POS_ENV",
                "DRINK_POS_MESSAGES",
                "DRINK_POS_BACKUP_KEEP",
            ]
        }
        self.original_schema_state = (
            schema.DB_PATH,
            schema.ENV_PIN_CODE,
            schema.ENV_PIN_FROM_ENV,
            schema.get_conn,
        )
        os.environ["DRINK_POS_ENV"] = "production"
        os.environ["DRINK_POS_MESSAGES"] = str(self.root / "messages.json")
        os.environ["DRINK_POS_BACKUP_KEEP"] = ""

    def tearDown(self):
        for key, value in self.original_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        schema.configure_runtime(*self.original_schema_state)
        self.temp_dir.cleanup()

    def configure_schema_for(self, db_path: Path) -> None:
        @contextmanager
        def get_test_conn():
            conn = sqlite3.connect(db_path, timeout=15)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
            finally:
                conn.close()

        schema.configure_runtime(str(db_path), "1234", False, get_test_conn)

    def test_readable_old_database_is_migrated(self):
        db_path = self.root / "old-drink-pos.db"
        with sqlite_conn(db_path) as conn:
            conn.execute(
                """
                CREATE TABLE people (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL
                )
                """
            )
            conn.execute("INSERT INTO people (name) VALUES (?)", ("Alt Tester",))
            conn.commit()

        self.configure_schema_for(db_path)
        schema.init_db()

        with sqlite_conn(db_path) as conn:
            people_columns = {row[1] for row in conn.execute("PRAGMA table_info(people)").fetchall()}
            self.assertIn("first_name", people_columns)
            self.assertIn("last_name", people_columns)
            self.assertIn("active", people_columns)
            self.assertIsNotNone(conn.execute("SELECT 1 FROM items LIMIT 1").fetchone())
            self.assertIsNotNone(
                conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'self_payment_sessions'"
                ).fetchone()
            )

    def test_malformed_database_gets_actionable_startup_error(self):
        db_path = self.root / "drink_pos.db"
        db_path.write_bytes(b"this is not a sqlite database")
        self.configure_schema_for(db_path)

        with self.assertRaises(RuntimeError) as ctx:
            schema.init_db()

        message = str(ctx.exception)
        self.assertIn("not readable", message)
        self.assertIn("not a schema compatibility problem", message)
        self.assertIn("PRAGMA integrity_check", message)

    def populate_operational_database(self):
        source_db = self.root / "drink_pos.db"
        backup_dir = self.root / "backups"
        os.environ["DRINK_POS_DB"] = str(source_db)
        os.environ["DRINK_POS_BACKUP_DIR"] = str(backup_dir)
        self.configure_schema_for(source_db)
        schema.init_db()

        with sqlite_conn(source_db) as conn:
            conn.row_factory = sqlite3.Row
            person_id = conn.execute("SELECT id FROM people ORDER BY id LIMIT 1").fetchone()["id"]
            conn.execute("INSERT INTO member_contacts VALUES(?,?)", (person_id, "Recovery@example.org"))
            item_id = conn.execute("SELECT id FROM items ORDER BY id LIMIT 1").fetchone()["id"]
            transaction_id = conn.execute(
                """
                INSERT INTO transactions (person_id, type, total, details, timestamp)
                VALUES (?, 'PAID_CASH', 2.5, 'restore-test', '2026-08-23 10:00:00')
                """,
                (person_id,),
            ).lastrowid
            message_id = conn.execute(
                """
                INSERT INTO member_messages (title, message, active, created_at, archived_at)
                VALUES ('Info', 'Restore me', 1, '2026-08-23 10:00:00', NULL)
                """
            ).lastrowid
            conn.execute(
                """
                INSERT INTO member_message_recipients (message_id, person_id, acknowledged_at)
                VALUES (?, ?, NULL)
                """,
                (message_id, person_id),
            )
            conn.execute(
                """
                INSERT INTO client_operations (client_operation_id, endpoint, transaction_id, client_time, device_info, created_at)
                VALUES ('restore-op-1', '/api/add-drink', ?, '2026-08-23T10:00:00', 'test', '2026-08-23 10:00:00')
                """,
                (transaction_id,),
            )
            conn.execute(
                """
                INSERT INTO self_payment_sessions (
                    person_id, client_payment_id, status, base_amount_cents, card_fee_cents,
                    rounding_mode, rounding_adjustment_cents, amount_eur, amount_cents,
                    currency, provider, provider_checkout_id, revision, terminal_result,
                    terminal_reference, raw_response, error, transaction_id, created_at,
                    updated_at, completed_at
                )
                VALUES (?, 'restore-payment-1', 'paid', 250, 20, 'none', 0, 2.7, 270,
                        'EUR', 'sumup', 'checkout-1', 'rev-1', 'ok', 'terminal-1',
                        '{}', NULL, ?, '2026-08-23 10:00:00',
                        '2026-08-23 10:01:00', '2026-08-23 10:02:00')
                """,
                (person_id, transaction_id),
            )
            conn.execute(
                """
                INSERT INTO paid_round_units (
                    source_order_line_id, payer_person_id, payer_name_snapshot, round_price_eur,
                    payment_transaction_id, event_open, created_at, closed_at
                )
                VALUES (NULL, ?, 'Alt Tester', 10.0, ?, 1, '2026-08-23 10:00:00', NULL)
                """,
                (person_id, transaction_id),
            )
            conn.execute(
                """
                INSERT INTO transaction_items (
                    transaction_id, person_id, item_id, item_name_snapshot, item_short_label_snapshot,
                    quantity, unit_price_eur, unit_purchase_price_eur, total_eur,
                    purchase_total_eur, profit_eur, kind, timestamp
                )
                VALUES (?, ?, ?, 'Bier gross', 'Gross', 1, 2.5, 1.4, 2.5, 1.4, 1.1, 'drink', '2026-08-23 10:00:00')
                """,
                (transaction_id, person_id, item_id),
            )
            conn.execute(
                """
                INSERT INTO round_events (
                    transaction_id, timestamp, round_price_eur, deducted_vk_eur,
                    deducted_purchase_eur, profit_vs_purchase_eur, profit_vs_retail_eur, details
                )
                VALUES (?, '2026-08-23 10:00:00', 10.0, 2.5, 1.4, 8.6, 7.5, 'restore-test')
                """,
                (transaction_id,),
            )
            line_id = conn.execute(
                """INSERT INTO order_lines(person_id,item_id,quantity,unit_price_eur,
                unit_purchase_price_eur,item_name_snapshot,item_short_label_snapshot,
                consumed_date,event_open,created_at,updated_at)
                VALUES(?,?,3,2.5,1.4,'Historical Bier','Bier','2026-08-23',0,'then','then')""",
                (person_id, item_id),
            ).lastrowid
            conn.execute(
                """INSERT INTO change_requests(person_id,order_line_id,item_id,quantity_to_remove,status,requested_at)
                VALUES(?,?,?,1,'APPROVED','then')""",
                (person_id, line_id, item_id),
            )
            conn.execute(
                "INSERT INTO round_requests(person_id,item_id,quantity,status,requested_at) VALUES(?,?,1,'APPROVED','then')",
                (person_id, item_id),
            )
            conn.execute(
                "INSERT INTO transactions(person_id,type,total,details,timestamp) VALUES(?,'CASHUP',0,'history','then')",
                (person_id,),
            )
            event_id = conn.execute(
                """INSERT INTO event_sessions(name,start_time,status,created_at,updated_at)
                VALUES('Synthetic recovery event','2026-08-23 10:00:00','ACTIVE','then','then')"""
            ).lastrowid
            conn.execute(
                """INSERT INTO event_lines(event_id,item_id,item_name_snapshot,item_short_label_snapshot,
                quantity,unit_price_eur,unit_purchase_price_eur,created_at,updated_at)
                VALUES(?,?,'Historical Bier','Bier',2,2.5,1.4,'then','then')""",
                (event_id, item_id),
            )
            conn.commit()

        return source_db, person_id, message_id, event_id

    def populate_transaction_integrity(self, database):
        # Exercise actual served operations on this owned fixture, leaving the
        # old hand-built historical rows untracked rather than fabricating links.
        from app import application

        app, main = application.create_app("app")
        main.APP_ENV = "development"  # Synthetic legacy fixture deliberately uses 1234.
        with main.get_conn() as conn:
            # Prepare the old synthetic entitlement as operationally closed before
            # new operations; do not fabricate a link to its old payment/deduction.
            conn.execute("UPDATE paid_round_units SET event_open=0,closed_at='synthetic-before-new-audit'")
            conn.commit()
        # Seed v14 through the public synthetic API before this fixture creates
        # unresolved rounds. Keep exact allocation and its replay in recovery.
        from app.services.hosted_reconciliation import SQLiteHostedReconciliationStore, SyntheticHostedLookup
        from app.services.payment_request_store import SQLitePaymentRequestStore

        allocated_person = main.admin_create_person(
            main.AdminPersonCreate(pin="1234", first_name="Synthetic", last_name="Allocated")
        )["id"]
        with main.get_conn() as conn:
            allocated_item = conn.execute("SELECT id FROM items WHERE name='Bier gross'").fetchone()[0]
        main.add_drink(main.AddDrinkRequest(person_id=allocated_person, item_id=allocated_item))
        with main.get_conn() as conn:
            allocated_line = conn.execute(
                "SELECT id FROM order_lines WHERE person_id=? AND quantity>0", (allocated_person,)
            ).fetchone()[0]
        allocation_requests = SQLitePaymentRequestStore(database)
        allocation_request = allocation_requests.create(
            operation_id="recovery-allocation-request",
            member_id=allocated_person,
            order_line_ids=(allocated_line,),
            config_revision="allocation-revision",
            provider="sumup",
            merchant_code="allocation-merchant",
        )
        allocated_amount = allocation_request["amount_cents"]

        class AllocationLookup(SyntheticHostedLookup):
            def lookup_checkout(self, identifier):
                return dict(
                    id=identifier,
                    checkout_reference="allocation-reference",
                    merchant_code="allocation-merchant",
                    amount=allocated_amount / 100,
                    currency="EUR",
                    status="PAID",
                    transaction_id="allocation-provider-tx",
                )

            def lookup_transaction(self, identifier):
                return dict(
                    id=identifier,
                    merchant_code="allocation-merchant",
                    amount=allocated_amount / 100,
                    currency="EUR",
                    status="SUCCESSFUL",
                )

        allocation_store = SQLiteHostedReconciliationStore(database, lookup=AllocationLookup())
        allocation_store.bind_synthetic_intent(
            intent_id="recovery-allocation",
            request_id="recovery-allocation-request",
            provider="sumup",
            config_revision="allocation-revision",
            merchant_code="allocation-merchant",
            checkout_id="allocation-checkout",
            checkout_reference="allocation-reference",
            amount_cents=allocated_amount,
            currency="EUR",
        )
        allocation_store.reconcile("recovery-allocation", owner="allocation-worker")
        allocated = allocation_store.allocate_synthetic_receipt(
            "recovery-allocation",
            operation_id="recovery-allocation-operation",
            request_id="recovery-allocation-request",
            provider_transaction_id="allocation-provider-tx",
        )
        self.assertEqual(allocated["amount_cents"], allocated_amount)

        class TopupLookup(SyntheticHostedLookup):
            def lookup_checkout(self, identifier):
                return dict(
                    id=identifier,
                    checkout_reference="recovery-topup",
                    merchant_code="topup-merchant",
                    amount=1.23,
                    currency="EUR",
                    status="PAID",
                    transaction_id="topup-provider-tx",
                )

            def lookup_transaction(self, identifier):
                return dict(
                    id=identifier, merchant_code="topup-merchant", amount=1.23, currency="EUR", status="SUCCESSFUL"
                )

        topup_store = SQLiteHostedReconciliationStore(database, lookup=TopupLookup())
        topup_store.bind_synthetic_topup(
            intent_id="recovery-topup",
            operation_id="recovery-topup-fund",
            member_id=allocated_person,
            provider="sumup",
            config_revision="topup-revision",
            merchant_code="topup-merchant",
            checkout_id="topup-checkout",
            checkout_reference="recovery-topup",
            amount_cents=123,
            currency="EUR",
        )
        topup_store.reconcile("recovery-topup", owner="topup-worker")
        funded = topup_store.fund_synthetic_topup(
            "recovery-topup",
            operation_id="recovery-topup-fund",
            member_id=allocated_person,
            amount_cents=123,
            provider_transaction_id="topup-provider-tx",
        )
        self.assertEqual(funded["balance_cents"], 123)
        self.assertFalse(funded["provider_verified"])
        # Preserve the irreversible pre-I/O journal and sanitized attachment
        # through the same public synthetic path used by the application tests.
        from app.services.hosted_creation import SQLiteHostedCreationStore
        from app.services.sumup import SumUpConfig, SyntheticHostedCheckoutTransport

        creation_person = main.admin_create_person(
            main.AdminPersonCreate(pin="1234", first_name="Synthetic", last_name="Creation")
        )["id"]
        main.add_drink(main.AddDrinkRequest(person_id=creation_person, item_id=allocated_item))
        with main.get_conn() as conn:
            creation_line = conn.execute(
                "SELECT id FROM order_lines WHERE person_id=? AND quantity>0", (creation_person,)
            ).fetchone()[0]
        allocation_requests.create(
            operation_id="recovery-creation-request",
            member_id=creation_person,
            order_line_ids=(creation_line,),
            config_revision="creation-revision",
            provider="sumup",
            merchant_code="creation-merchant",
        )

        class CreationTransport(SyntheticHostedCheckoutTransport):
            def create_checkout(self, payload):
                return dict(
                    id="recovery-created-checkout",
                    hosted_checkout_url="https://checkout.sumup.com/pay/recovery-created-checkout",
                    **payload,
                )

        creation = SQLiteHostedCreationStore(
            database,
            cfg=SumUpConfig("https://unused.invalid", "SYNTHETIC_ONLY", "creation-merchant"),
            transport=CreationTransport(),
            reconciliation=SQLiteHostedReconciliationStore(database, lookup=AllocationLookup()),
        )
        created = creation.issue_synthetic(
            operation_id="recovery-creation",
            request_id="recovery-creation-request",
            config_revision="creation-revision",
            checkout_reference="recovery-created-reference",
            owner="creation-worker",
        )
        self.assertEqual(created["state"], "BOUND")
        self.assertFalse(created["paid"])
        person = main.admin_create_person(
            main.AdminPersonCreate(pin="1234", first_name="Recovery", last_name="Integrity")
        )["id"]
        with main.get_conn() as conn:
            item = conn.execute("SELECT id FROM items WHERE name='Bier gross'").fetchone()[0]
        for _ in range(3):
            main.add_drink(main.AddDrinkRequest(person_id=person, item_id=item))
        main.create_round_request(main.RoundRequestIn(person_id=person, quantity=2))
        with main.get_conn() as conn:
            units = [r[0] for r in conn.execute("SELECT id FROM round_units ORDER BY id")]
        main.deduct_round(main.RoundDeductionRequest(pin="1234", round_unit_id=units[0]))
        main.admin_cancel_rounds(
            main.RoundCancellationRequest(
                pin="1234",
                round_unit_ids=[units[0]],
                correction_operation_id="recovery-round",
                correction_reason="synthetic",
            )
        )
        with main.get_conn() as conn:
            round_line = conn.execute(
                "SELECT original_order_line_id FROM round_units WHERE id=?", (units[1],)
            ).fetchone()[0]
        main.create_edit_request(main.EditRequestIn(person_id=person, line_quantities={str(round_line): 1}))
        with main.get_conn() as conn:
            change_request = conn.execute("SELECT MAX(id) FROM change_requests").fetchone()[0]
        main.admin_decide_change_request(
            main.AdminChangeRequestDecision(pin="1234", request_id=change_request, decision="reject")
        )
        main.admin_adjust_drink(
            main.AdminAdjustItemRequest(
                pin="1234",
                person_id=person,
                item_id=item,
                delta=-1,
                correction_operation_id="recovery-correction",
                correction_purpose="erroneous_booking",
            )
        )
        main.pay(main.PayRequest(pin="1234", person_id=person, payment_operation_id="recovery-cash"))
        from app.services.credit_ledger import append

        with main.get_conn() as conn:
            original = append(
                conn,
                dict(
                    person_id=person,
                    amount_cents=731,
                    reason="Synthetic recovery credit",
                    operation_id="recovery-credit",
                    action="adjust",
                    confirmed=True,
                ),
            )
        with main.get_conn() as conn:
            append(
                conn,
                dict(
                    person_id=person,
                    amount_cents=-731,
                    reason="Synthetic recovery compensation",
                    operation_id="recovery-credit-correction",
                    action="correct",
                    confirmed=True,
                    source_entry_id=original["entry_id"],
                ),
            )
        # Populate every v11 companion through the real exact-cent settlement
        # service; the all-table recovery assertion below remains strict.
        from app.services import credit_settlement, events

        for _ in range(2):
            main.add_drink(main.AddDrinkRequest(person_id=person, item_id=item))
        main.create_round_request(main.RoundRequestIn(person_id=person, quantity=1))
        with main.get_conn() as conn:
            unit = conn.execute("SELECT MAX(id) FROM round_units").fetchone()[0]
        main.deduct_round(main.RoundDeductionRequest(pin="1234", round_unit_id=unit))
        with main.get_conn() as conn:
            append(
                conn,
                dict(
                    person_id=person,
                    amount_cents=37,
                    reason="Synthetic partial settlement",
                    operation_id="recovery-partial-fund",
                    action="adjust",
                    confirmed=True,
                ),
            )
            conn.execute("BEGIN IMMEDIATE")
            credit_settlement.configure(
                conn,
                dict(
                    person_id=person,
                    action="configure_auto_use",
                    enabled=False,
                    confirmed=True,
                    reason="Synthetic policy",
                    operation_id="recovery-credit-policy",
                ),
            )
            lines = main.get_open_lines(conn, person)
            revision = main.payment_revision(conn, lines, 0)
            credit_settlement.settle(
                conn,
                dict(
                    person_id=person,
                    action="settle",
                    amount_cents=37,
                    expected_balance_cents=37,
                    expected_revision=revision,
                    confirmed=True,
                    reason="Synthetic partial settlement",
                    operation_id="recovery-credit-settle",
                ),
                lines,
                revision,
            )
            conn.commit()

        with main.get_conn() as conn:
            conn.execute("BEGIN IMMEDIATE")
            event = events.active_event(conn)
            line = events.event_lines(conn, event["id"])[0]
            events.adjust_event_quantity(
                conn,
                dict(
                    event_id=event["id"],
                    line_id=line["id"],
                    quantity=line["quantity"] - 1,
                    expected_revision=line["revision"],
                    reason="Synthetic recovery quantity adjustment",
                    operation_id="recovery-event-adjustment",
                ),
            )
            events.add_manual_position(
                conn,
                dict(
                    event_id=event["id"],
                    description="Synthetic recovery manual position",
                    unit="Stunde",
                    quantity="1.25",
                    unit_price_eur="2.005",
                    operation_id="recovery-event-manual-position",
                ),
            )
            conn.commit()

        from datetime import datetime, timezone
        from app.services.acceptance_store import AcceptanceOperation, SQLiteAcceptanceStore
        from app.services.payment_acceptance import (
            AcceptanceConfigIdentity,
            AcceptanceEvidence,
            AcceptanceKind,
            ObservedOutcome,
        )

        acceptance = SQLiteAcceptanceStore(database)
        identity = AcceptanceConfigIdentity("recovery-revision", "sumup", "recovery-merchant", "recovery-reader")
        moment = datetime.now(timezone.utc)
        acceptance.begin(
            AcceptanceOperation("recovery-acceptance", identity, AcceptanceKind.TIMEOUT, moment, synthetic=True)
        )
        acceptance.save_evidence(
            AcceptanceEvidence(
                AcceptanceKind.TIMEOUT,
                identity,
                "recovery-acceptance",
                ObservedOutcome.UNKNOWN,
                0,
                "EUR",
                moment,
                synthetic=True,
            )
        )
        from app.services.payment_request_store import SQLitePaymentRequestStore

        with sqlite_conn(database) as conn:
            line = conn.execute(
                "SELECT id,person_id FROM order_lines WHERE quantity>0 AND unit_price_eur>0 ORDER BY id LIMIT 1"
            ).fetchone()
        requests = SQLitePaymentRequestStore(database)
        requests.create(
            operation_id="recovery-local-intent",
            member_id=line[1],
            order_line_ids=(line[0],),
            config_revision="original-revision",
            provider="sumup",
            merchant_code="synthetic-merchant",
        )
        requests.invalidate(
            "recovery-local-intent", operation_id="recovery-local-invalidate", reason="Synthetic recovery intent"
        )
        from app.services.hosted_reconciliation import SQLiteHostedReconciliationStore, SyntheticHostedLookup

        amount = requests.read("recovery-local-intent")["amount_cents"]

        class RecoveryLookup(SyntheticHostedLookup):
            def lookup_checkout(self, identifier):
                return dict(
                    id=identifier,
                    checkout_reference="recovery-hosted",
                    merchant_code="synthetic-merchant",
                    amount=amount / 100,
                    currency="EUR",
                    status="PAID",
                    transaction_id="recovery-transaction",
                )

            def lookup_transaction(self, identifier):
                return dict(
                    id=identifier,
                    merchant_code="synthetic-merchant",
                    amount=amount / 100,
                    currency="EUR",
                    status="SUCCESSFUL",
                )

        hosted = SQLiteHostedReconciliationStore(database, lookup=RecoveryLookup())
        hosted.bind_synthetic_intent(
            intent_id="recovery-hosted",
            request_id="recovery-local-intent",
            provider="sumup",
            config_revision="original-revision",
            merchant_code="synthetic-merchant",
            checkout_id="recovery-checkout",
            checkout_reference="recovery-hosted",
            amount_cents=amount,
            currency="EUR",
        )
        result = hosted.reconcile("recovery-hosted", owner="recovery-worker")
        self.assertEqual(result["state"], "VERIFIED_HELD")
        self.assertEqual(result["receipt"]["hold_reason"], "SOURCE_DRIFT")
        self.assertFalse(result["paid"])
        from app.services.reminder_store import MODE, SQLiteReminderStore, default_configuration

        with sqlite_conn(database) as conn:
            conn.execute(
                "INSERT INTO member_contacts(person_id,email) VALUES(?,?) "
                "ON CONFLICT(person_id) DO UPDATE SET email=excluded.email",
                (line[1], "synthetic-recovery@example.org"),
            )
        reminders = SQLiteReminderStore(database)
        policy = default_configuration()
        policy.pop("revision")
        policy.update(
            scheduling_enabled=True,
            cooldown_seconds=60,
            schedule_interval_seconds=60,
            rule=dict(
                schema_version=1,
                rule_id="recovery-debt",
                enabled=True,
                root=dict(field="outstanding_cents", op="gte", value=1),
            ),
        )
        reminders.configure(
            operation_id="recovery-policy",
            expected_revision=0,
            confirmed=True,
            reason="Synthetic recovery policy",
            values=policy,
        )
        reminders.set_permission(
            operation_id="recovery-permission",
            member_id=line[1],
            expected_revision=0,
            confirmed=True,
            reason="Synthetic recovery permission",
            status="approved",
            purpose="reminder",
            legal_basis="synthetic-record",
            evidence="recovery-record",
        )
        reminders.propose(operation_id="recovery-policy-preview", member_ids=[line[1]])
        reminders.schedule()
        reminders.preview(operation_id="recovery-reminder-preview", member_ids=[line[1]], mode=MODE)
        reminders.confirm(
            preview_id="recovery-reminder-preview",
            operation_id="recovery-reminder-confirm",
            confirmed=True,
            synthetic_outcomes={line[1]: "UNKNOWN"},
        )
        # Populated additive close ownership survives all-table recovery too.
        with sqlite_conn(database) as conn:
            conn.row_factory = sqlite3.Row
            active = events.active_event(conn)
            result = events.close_event(conn, database, active, create_invoice=True)
            import json

            conn.execute(
                "INSERT INTO event_end_receipts VALUES(?,?,?,?)",
                ("recovery-event-close", active["id"], '{"synthetic":true}', json.dumps(result)),
            )
            conn.commit()

    def test_csv_backup_restore_includes_newer_operational_tables(self):
        source_db, person_id, message_id, event_id = self.populate_operational_database()

        backup_path = backup_database.export_backup()
        restored_db = self.root / "restored.db"
        restore_database.restore_backup(backup_path, restored_db)

        with sqlite_conn(restored_db) as conn:
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(
                conn.execute("SELECT message FROM member_messages WHERE id = ?", (message_id,)).fetchone()[0],
                "Restore me",
            )
            self.assertEqual(
                conn.execute("SELECT client_payment_id FROM self_payment_sessions").fetchone()[0],
                "restore-payment-1",
            )
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM paid_round_units").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM client_operations").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM round_events").fetchone()[0], 1)

    def test_full_database_and_separate_artifacts_recovery_rehearsal(self):
        source_db, person_id, message_id, event_id = self.populate_operational_database()
        self.populate_transaction_integrity(source_db)
        with sqlite_conn(source_db) as conn:
            conn.row_factory = sqlite3.Row
            event = dict(conn.execute("SELECT * FROM event_sessions WHERE id=?", (event_id,)).fetchone())
            lines = conn.execute("SELECT * FROM event_lines WHERE event_id=?", (event_id,)).fetchall()
            summary = events.build_event_summary(event, lines)
            csv_path = Path(events.save_event_csv(source_db, event, summary))
            pdf_path = Path(events.generate_event_invoice_pdf(source_db, event, summary, {}))
            conn.execute(
                "UPDATE event_sessions SET csv_path=?,pdf_path=?,invoice_created=1 WHERE id=?",
                (str(csv_path), str(pdf_path), event_id),
            )
            conn.commit()
        messages = self.root / "messages.json"
        messages.write_text('{"synthetic": "Recovery wording"}', encoding="utf-8")
        artifacts = [csv_path, pdf_path, messages]
        artifact_metadata = {path.name: file_metadata(path) for path in artifacts}
        separate = self.root / "separately-retained-artifacts"
        separate.mkdir()
        for path in artifacts:
            shutil.copy2(path, separate / path.name)

        csv_backup = backup_database.export_backup()
        target = self.root / "recovered" / "database.db"
        restore_database.restore_backup(csv_backup.parent, target)
        with sqlite_conn(source_db) as source, sqlite_conn(target) as recovered:
            tables = [row[0] for row in source.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            self.assertEqual(len(tables), 63)  # Includes irreversible creation companions.
            self.assertEqual(recovered.execute("SELECT count(*) FROM event_end_receipts").fetchone()[0], 1)
            for table in tables:
                with self.subTest(table=table):
                    self.assertGreater(source.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0], 0)
                    self.assertEqual(
                        source.execute(f'SELECT * FROM "{table}" ORDER BY rowid').fetchall(),
                        recovered.execute(f'SELECT * FROM "{table}" ORDER BY rowid').fetchall(),
                    )
            self.assertEqual(
                source.execute("SELECT * FROM sqlite_master ORDER BY type,name").fetchall(),
                recovered.execute("SELECT * FROM sqlite_master ORDER BY type,name").fetchall(),
            )
            self.assertEqual(recovered.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            self.assertFalse(recovered.execute("PRAGMA foreign_key_check").fetchall())
            self.assertEqual(
                recovered.execute(
                    "SELECT quantity,event_open FROM order_lines WHERE item_name_snapshot='Historical Bier'"
                ).fetchone(),
                (3, 0),
            )
            with self.assertRaises(sqlite3.IntegrityError):
                recovered.execute("INSERT INTO client_operations SELECT * FROM client_operations")
            with self.assertRaises(sqlite3.IntegrityError):
                recovered.execute(
                    "INSERT INTO self_payment_sessions(person_id,client_payment_id,status,amount_eur,amount_cents,revision,created_at,updated_at) VALUES(?,'restore-payment-1','unknown',2.7,270,'rev','then','then')",
                    (person_id,),
                )
        # Simulate losing originals. Restoring SQLite alone does not recreate them.
        for path in artifacts:
            path.unlink()
        self.assertFalse(csv_path.exists())
        self.assertFalse(pdf_path.exists())
        for path in artifacts:
            self.assertEqual(file_metadata(separate / path.name), artifact_metadata[path.name])
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(separate / path.name, path)
            self.assertEqual(file_metadata(path), artifact_metadata[path.name])
        self.assertTrue(pdf_path.read_bytes().startswith(b"%PDF"))
        self.assertTrue(csv_path.read_bytes().startswith(b"\xef\xbb\xbf"))
        # Approved synthetic startup seam, not switching a production DB. Normal
        # initialization re-enables WAL without losing recovered history/debt.
        self.configure_schema_for(target)
        schema.init_db()
        with sqlite_conn(target) as recovered:
            self.assertEqual(recovered.execute("PRAGMA journal_mode").fetchone()[0], "wal")
            self.assertEqual(
                recovered.execute(
                    "SELECT quantity,event_open FROM order_lines WHERE item_name_snapshot='Historical Bier'"
                ).fetchone(),
                (3, 0),
            )
            self.assertEqual(
                recovered.execute("SELECT client_payment_id FROM self_payment_sessions").fetchone()[0],
                "restore-payment-1",
            )


if __name__ == "__main__":
    unittest.main()
