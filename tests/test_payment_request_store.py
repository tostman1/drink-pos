"""DP-045 local-only claims: no provider, settlement or debt mutation."""

import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.db.schema import initialize_current
from app.services.payment_request_store import SQLitePaymentRequestStore


class PaymentRequestStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "claims.db"
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.row_factory = sqlite3.Row
            initialize_current(conn)
            conn.execute("INSERT INTO people(id,name) VALUES(100,'Synthetic member')")
            conn.execute("""INSERT INTO order_lines(id,person_id,quantity,unit_price_eur,
                item_name_snapshot,item_short_label_snapshot,consumed_date,created_at,updated_at)
                VALUES(100,100,2,2.5,'Original drink','D','2026-01-01','original','original')""")
        self.now = datetime.now(timezone.utc)
        self.store = SQLitePaymentRequestStore(self.path, clock=lambda: self.now)

    def create(self, operation_id="op", lines=(100,), **kwargs):
        return self.store.create(
            operation_id=operation_id,
            member_id=100,
            order_line_ids=lines,
            config_revision="revision",
            provider="sumup",
            merchant_code="merchant",
            **kwargs,
        )

    def test_server_amount_exact_snapshot_and_newer_debt_exclusion(self):
        request = self.create()
        self.assertEqual(request["amount_cents"], 500)
        self.assertFalse(request["payable"])
        self.assertEqual(request["provider_state"], "NOT_ISSUED")
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                "INSERT INTO order_lines SELECT 101,person_id,item_id,1,8,unit_purchase_price_eur,item_name_snapshot,item_short_label_snapshot,admin_only_snapshot,consumed_date,event_open,created_at,updated_at FROM order_lines WHERE id=100"
            )
        loaded = self.store.read(request["request_id"])
        self.assertEqual(loaded["claims"], request["claims"])
        self.assertEqual(loaded["amount_cents"], 500)
        self.assertFalse(loaded["claim_drift"])
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT sum(quantity) FROM order_lines").fetchone()[0], 3)
            self.assertEqual(conn.execute("SELECT count(*) FROM transactions").fetchone()[0], 0)

    def test_replay_conflict_equivalent_and_overlap(self):
        original = self.create()
        before = self.path.read_bytes()
        self.assertEqual(self.create(), original)
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(self.create("equivalent")["request_id"], original["request_id"])
        with self.assertRaises(ValueError):
            self.create(validity_days=15)
        with self.assertRaises(ValueError):
            self.store.create(
                operation_id="different",
                member_id=100,
                order_line_ids=(100,),
                config_revision="other",
                provider="sumup",
                merchant_code="merchant",
            )

    def test_drift_invalidation_retention_and_expiry(self):
        original = self.create()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("UPDATE order_lines SET quantity=1,updated_at='changed' WHERE id=100")
        loaded = self.store.read(original["request_id"])
        self.assertTrue(loaded["claim_drift"])
        self.assertEqual(loaded["claims"], original["claims"])
        with self.assertRaises(ValueError):
            self.create("drift")
        self.now += timedelta(days=15)
        expired = self.store.read(original["request_id"])
        self.assertTrue(expired["expired"])
        self.assertTrue(expired["reconciliation_retained"])
        self.assertEqual(expired["provider_state"], "NOT_ISSUED")
        with self.assertRaises(ValueError):
            self.create("expired-overlap")
        self.store.invalidate(original["request_id"], operation_id="invalidate", reason="Local intent obsolete")
        retained = self.store.read(original["request_id"])
        self.assertEqual(retained["claims"], original["claims"])
        self.assertEqual(retained["local_state"], "INVALIDATED")
        self.assertEqual(len(retained["history"]), 2)
        self.assertEqual(self.create("replacement")["amount_cents"], 250)
        before = self.path.read_bytes()
        self.store.invalidate(original["request_id"], operation_id="invalidate", reason="Local intent obsolete")
        self.assertEqual(before, self.path.read_bytes())
        with self.assertRaises(ValueError):
            self.store.invalidate(original["request_id"], operation_id="invalidate", reason="Different")
        self.assertEqual(self.create()["request_id"], original["request_id"])

    def test_bounds_outstanding_and_no_rounding_inference(self):
        for kwargs in (
            {"validity_days": 0},
            {"validity_days": 91},
            {"reconciliation_minutes": 4},
            {"reconciliation_minutes": 1441},
            {"validity_days": True},
        ):
            with self.assertRaises(ValueError):
                self.create(**kwargs)
        for quantity, price in ((0, 2.5), (-1, 2.5), (1, 0), (1, 2.501), (1, 100000000)):
            with closing(sqlite3.connect(self.path)) as conn, conn:
                conn.execute("UPDATE order_lines SET quantity=?,unit_price_eur=? WHERE id=100", (quantity, price))
            with self.assertRaises(ValueError):
                self.create()

    def test_partial_overlap_foreign_missing_claims_and_source_drift(self):
        original = self.create()
        self.assertEqual(original["inputs"]["validity_days"], 14)
        self.assertEqual(original["inputs"]["reconciliation_minutes"], 60)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                "INSERT INTO order_lines SELECT 101,person_id,item_id,1,8,unit_purchase_price_eur,item_name_snapshot,item_short_label_snapshot,admin_only_snapshot,consumed_date,event_open,created_at,updated_at FROM order_lines WHERE id=100"
            )
        for lines in ((100, 101), (100, 100), (999,)):
            with self.assertRaises(ValueError):
                self.create("overlap", lines=lines)
        with self.assertRaises(ValueError):
            self.store.create(
                operation_id="foreign",
                member_id=101,
                order_line_ids=(100,),
                config_revision="revision",
                provider="sumup",
                merchant_code="merchant",
            )
        for field, value in (
            ("quantity", 0),
            ("unit_price_eur", 3),
            ("item_name_snapshot", "changed"),
            ("event_open", 0),
            ("updated_at", "changed"),
        ):
            with closing(sqlite3.connect(self.path)) as conn, conn:
                conn.execute(f"UPDATE order_lines SET {field}=? WHERE id=100", (value,))
            loaded = self.store.read("op")
            self.assertEqual(loaded["claims"], original["claims"])
            self.assertEqual(loaded["claim_drift"], [100])
            self.assertFalse(loaded["payable"])

    def test_concurrent_equivalence_and_fault_rollback(self):
        def fault(point, conn):
            raise RuntimeError("synthetic fault")

        failing = SQLitePaymentRequestStore(self.path, clock=lambda: self.now, fault=fault)
        with self.assertRaises(RuntimeError):
            failing.create(
                operation_id="fault",
                member_id=100,
                order_line_ids=(100,),
                config_revision="revision",
                provider="sumup",
                merchant_code="merchant",
            )
        with ThreadPoolExecutor(max_workers=4) as pool:
            ids = list(pool.map(lambda i: self.create(f"op-{i}")["request_id"], range(8)))
        self.assertEqual(len(set(ids)), 1)
        self.assertEqual(len(self.store.read(ids[0])["history"]), 1)

    def test_sql_immutable_and_tamper_fail_closed(self):
        self.create()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            for table in (
                "local_payment_requests",
                "local_payment_claims",
                "local_payment_history",
                "local_payment_operations",
            ):
                for sql in (
                    f"DELETE FROM {table}",
                    f"UPDATE {table} SET request_id='changed'",
                    f"INSERT OR REPLACE INTO {table} SELECT * FROM {table}",
                ):
                    with self.assertRaises(sqlite3.IntegrityError):
                        conn.execute(sql)
            conn.execute("DROP TRIGGER local_payment_requests_update")
            conn.execute("UPDATE local_payment_requests SET payload='{}'")
        with self.assertRaises(ValueError):
            self.store.read("op")

    def test_both_import_modes(self):
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "app"))
        code = "from services.payment_request_store import SQLitePaymentRequestStore; from db.payment_request_schema import SQL; assert SQL"
        result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
