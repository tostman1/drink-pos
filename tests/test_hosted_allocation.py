"""DP-045 explicit disposable SYNTHETIC allocation, not live-payment proof."""

import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import timedelta

import test_hosted_reconciliation as hosted
from fastapi import HTTPException
from app.services import credit_ledger
from app.services.statistics import log_transaction, log_transaction_item


class HostedAllocationTests(unittest.TestCase):
    def setUp(self):
        self.base = hosted.HostedReconciliationTests()
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)
        self.path = self.base.path
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.row_factory = sqlite3.Row
            line = conn.execute("SELECT * FROM order_lines WHERE id=100").fetchone()
            for quantity in (1, 1):
                tx = log_transaction(conn, 100, "DRINK_ADDED", 2.5, "Synthetic original", "2026-01-01")
                log_transaction_item(conn, tx, 100, line, quantity, "CONSUME", "2026-01-01")
                source = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                conn.execute("INSERT INTO booking_sources VALUES(?,100,'2026-01-01')", (source,))
        self.base.exact()
        self.base.store.reconcile("intent", owner="worker")

    def allocate(self, operation_id="allocate", store=None, **overrides):
        values = dict(operation_id=operation_id, request_id="op", provider_transaction_id="transaction")
        values.update(overrides)
        return (store or self.base.store).allocate_synthetic_receipt("intent", **values)

    def test_exact_full_source_closes_once_and_preserves_originals(self):
        with closing(sqlite3.connect(self.path)) as conn:
            originals = conn.execute("SELECT * FROM transaction_items").fetchall()
        result = self.allocate()
        self.assertTrue(result["synthetic_only"])
        self.assertEqual(result["amount_cents"], 500)
        self.assertEqual([a["amount_cents"] for a in result["allocations"]], [250, 250])
        self.assertEqual([a["source_transaction_item_id"] for a in result["allocations"]], [1, 2])
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT quantity FROM order_lines WHERE id=100").fetchone()[0], 0)
            self.assertEqual(
                conn.execute("SELECT type,total FROM transactions WHERE type='PAID_SUMUP'").fetchall(),
                [("PAID_SUMUP", 5.0)],
            )
            self.assertEqual(conn.execute("SELECT * FROM transaction_items WHERE kind='CONSUME'").fetchall(), originals)
        request = self.base.base.store.read("op")
        self.assertEqual(request["local_state"], "INVALIDATED")
        self.assertEqual(request["provider_state"], "NOT_ISSUED")
        self.assertFalse(request["payable"])
        before = self.path.read_bytes()
        self.assertEqual(self.allocate(store=self.base.new_store()), result)
        self.assertEqual(self.path.read_bytes(), before)
        for override in (
            dict(operation_id="different"),
            dict(request_id="wrong"),
            dict(provider_transaction_id="wrong"),
        ):
            with self.subTest(override=override), self.assertRaises(ValueError):
                self.allocate(**override)
        self.assertTrue(self.base.store.read("intent")["allocated"])

    def test_duplicate_concurrency_has_one_financial_transaction(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.allocate(store=self.base.new_store()), range(2)))
        self.assertEqual(results[0], results[1])
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM transactions WHERE type='PAID_SUMUP'").fetchone()[0], 1)

    def test_faults_rollback_every_write_and_restart_replays(self):
        for stage in ("after-allocation-financial", "after-allocation-evidence", "after-allocation-release"):

            def fault(point, conn):
                if point == stage:
                    raise OSError("synthetic fault")

            before = self.path.read_bytes()
            with self.subTest(stage=stage), self.assertRaises(OSError):
                self.allocate(store=self.base.new_store(fault=fault))
            self.assertEqual(self.path.read_bytes(), before)
            self.assertEqual(self.base.base.store.read("op")["local_state"], "ACTIVE")
        result = self.allocate(store=self.base.new_store())
        self.assertEqual(self.allocate(store=self.base.new_store()), result)

    def test_drift_invalidation_expiry_and_ambiguous_sources_fail_without_writes(self):
        mutations = (
            "UPDATE order_lines SET quantity=3 WHERE id=100",
            "UPDATE order_lines SET updated_at='changed' WHERE id=100",
            "UPDATE transaction_items SET unit_price_eur=2.501 WHERE id=1",
            "UPDATE transaction_items SET quantity=2 WHERE id=1",
            "DELETE FROM transaction_items WHERE id=1",
        )
        for mutation in mutations:
            with closing(sqlite3.connect(self.path)) as conn:
                conn.execute("BEGIN")
                # A backup gives each destructive fixture its own disposable state.
                target = self.path.with_name("mutation.db")
                with closing(sqlite3.connect(target)) as dest:
                    conn.backup(dest)
            with closing(sqlite3.connect(target)) as conn, conn:
                conn.execute(mutation)
            store = hosted.SQLiteHostedReconciliationStore(
                target, lookup=hosted.Lookup(), clock=lambda: self.base.base.now
            )
            before = target.read_bytes()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.allocate(store=store)
            self.assertEqual(target.read_bytes(), before)
            target.unlink()
        self.base.base.now += timedelta(days=15)
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self.allocate()
        self.assertEqual(self.path.read_bytes(), before)

    def test_unrelated_new_booking_preserved(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                "INSERT INTO order_lines SELECT 101,person_id,item_id,1,8,unit_purchase_price_eur,item_name_snapshot,item_short_label_snapshot,admin_only_snapshot,consumed_date,event_open,created_at,updated_at FROM order_lines WHERE id=100"
            )
        self.allocate()
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT quantity FROM order_lines WHERE id=101").fetchone()[0], 1)

    def test_invalidation_after_receipt_retains_receipt_without_allocation(self):
        self.base.base.store.invalidate("op", operation_id="invalid", reason="Synthetic local invalidation")
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self.allocate()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.base.store.read("intent")["receipt"]["hold_reason"], "NO_ALLOCATION")

    def test_pending_correction_round_unknown_provider_and_historical_payment_guards(self):
        mutations = (
            "INSERT INTO change_requests(person_id,order_line_id,quantity_to_remove,requested_at) VALUES(100,100,1,'synthetic')",
            "INSERT INTO round_requests(person_id,requested_at) VALUES(100,'synthetic')",
            "INSERT INTO self_payment_sessions(person_id,status,amount_eur,amount_cents,revision,created_at,updated_at) VALUES(100,'UNKNOWN',5,500,'synthetic','synthetic','synthetic')",
            "INSERT INTO paid_round_units(payer_person_id,payer_name_snapshot,round_price_eur,created_at) VALUES(100,'synthetic',5,'synthetic')",
            "INSERT INTO transaction_items SELECT 99,transaction_id,person_id,item_id,item_name_snapshot,item_short_label_snapshot,quantity,unit_price_eur,unit_purchase_price_eur,total_eur,purchase_total_eur,profit_eur,'PAID_CASH',timestamp FROM transaction_items WHERE id=1",
        )
        for mutation in mutations:
            target = self.path.with_name("guard.db")
            with closing(sqlite3.connect(self.path)) as src, closing(sqlite3.connect(target)) as dest:
                src.backup(dest)
            with closing(sqlite3.connect(target)) as conn, conn:
                conn.execute(mutation)
            store = hosted.SQLiteHostedReconciliationStore(
                target, lookup=hosted.Lookup(), clock=lambda: self.base.base.now
            )
            before = target.read_bytes()
            with self.subTest(mutation=mutation), self.assertRaises((ValueError, HTTPException)):
                self.allocate(store=store)
            self.assertEqual(target.read_bytes(), before)
            target.unlink()

    def test_partial_credit_allocation_after_receipt_rejects_atomically(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.row_factory = sqlite3.Row
            credit_ledger.append_in_transaction(
                conn,
                dict(
                    person_id=100,
                    amount_cents=100,
                    action="adjust",
                    source_entry_id=None,
                    confirmed=True,
                    reason="Synthetic funding",
                    operation_id="fund",
                ),
            )
            result = credit_ledger.append_in_transaction(
                conn,
                dict(
                    person_id=100,
                    amount_cents=-100,
                    action="adjust",
                    source_entry_id=None,
                    confirmed=True,
                    reason="Synthetic settlement",
                    operation_id="credit",
                ),
                transaction_type="CREDIT_SETTLEMENT",
            )
            conn.execute(
                "INSERT INTO credit_settlements VALUES(?,'manual-admin-pin',NULL,'synthetic')", (result["entry_id"],)
            )
            conn.execute(
                "INSERT INTO credit_allocations(credit_entry_id,source_transaction_item_id,original_order_line_id,amount_cents) VALUES(?,1,100,100)",
                (result["entry_id"],),
            )
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self.allocate()
        self.assertEqual(self.path.read_bytes(), before)

    def test_allocation_evidence_sql_immutable_and_replace_rejected(self):
        self.allocate()
        with closing(sqlite3.connect(self.path)) as conn:
            for table in ("hosted_allocations", "hosted_allocation_sources"):
                for statement in (
                    f"DELETE FROM {table}",
                    f"UPDATE {table} SET intent_id=intent_id",
                    f"INSERT OR REPLACE INTO {table} SELECT * FROM {table}",
                ):
                    with self.subTest(statement=statement), self.assertRaises(sqlite3.IntegrityError):
                        conn.execute(statement)
                    conn.rollback()

    def test_subsequent_credit_correction_round_cannot_reuse_settled_original_source(self):
        self.allocate()
        # Exercise BEFORE guards with foreign keys disabled: rejection is from
        # source conservation, not unrelated fixture ownership constraints.
        with closing(sqlite3.connect(self.path)) as conn:
            for statement in (
                "INSERT INTO credit_allocations(credit_entry_id,source_transaction_item_id,original_order_line_id,amount_cents) VALUES(999,1,100,1)",
                "INSERT INTO correction_details(operation_id,original_order_line_id,source_transaction_item_id,transaction_item_id,purpose,reason,authorized_by,consumed_date,corrected_at) VALUES('other',100,1,999,'erroneous_booking','synthetic','synthetic','2026-01-01','synthetic')",
                "INSERT INTO credit_round_sources VALUES(999,1)",
            ):
                with (
                    self.subTest(statement=statement),
                    self.assertRaisesRegex(sqlite3.IntegrityError, "hosted settled source"),
                ):
                    conn.execute(statement)
                conn.rollback()

    def test_other_unresolved_hosted_claim_and_own_claim_distinguished(self):
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                "INSERT INTO order_lines SELECT 101,person_id,item_id,2,2.5,unit_purchase_price_eur,item_name_snapshot,item_short_label_snapshot,admin_only_snapshot,consumed_date,event_open,created_at,updated_at FROM order_lines WHERE id=100"
            )
        self.base.base.create("other", lines=(101,))
        self.base.bind("other-intent", "other", "other-checkout")
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "Other unresolved hosted"):
            self.allocate()
        self.assertEqual(self.path.read_bytes(), before)

    def test_multiple_exact_lines_oldest_source_order_and_quantity_conservation(self):
        # Reuse an explicitly invalidated old intent only as retained history;
        # a separate disposable fixture starts an exact two-line request.
        fresh = hosted.HostedReconciliationTests()
        fresh.base = hosted.local_requests.PaymentRequestStoreTests()
        fresh.base.setUp()
        self.addCleanup(fresh.base.doCleanups)
        fresh.path = fresh.base.path
        fresh.lookup = hosted.Lookup()
        fresh.store = fresh.new_store()
        with closing(sqlite3.connect(fresh.path)) as conn, conn:
            conn.row_factory = sqlite3.Row
            conn.execute(
                "INSERT INTO order_lines SELECT 101,person_id,item_id,1,5,unit_purchase_price_eur,item_name_snapshot,item_short_label_snapshot,admin_only_snapshot,'2025-12-31',event_open,created_at,updated_at FROM order_lines WHERE id=100"
            )
            for line_id in (100, 101):
                line = conn.execute("SELECT * FROM order_lines WHERE id=?", (line_id,)).fetchone()
                tx = log_transaction(
                    conn, 100, "DRINK_ADDED", line["quantity"] * line["unit_price_eur"], "Synthetic original"
                )
                log_transaction_item(conn, tx, 100, line, line["quantity"], "CONSUME")
                source = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                conn.execute("INSERT INTO booking_sources VALUES(?,?,?)", (source, line_id, line["consumed_date"]))
        fresh.base.create(lines=(100, 101))
        fresh.bind(amount_cents=1000)
        fresh.exact()
        fresh.lookup.fixture._queues["checkout"]["checkout"][0]["amount"] = 10
        fresh.lookup.fixture._queues["transaction"]["transaction"][0]["amount"] = 10
        fresh.store.reconcile("intent", owner="worker")
        result = fresh.store.allocate_synthetic_receipt(
            "intent", operation_id="allocate", request_id="op", provider_transaction_id="transaction"
        )
        self.assertEqual([a["line_id"] for a in result["allocations"]], [101, 100])
        self.assertEqual([a["quantity"] for a in result["allocations"]], [1, 2])
        self.assertEqual(sum(a["amount_cents"] for a in result["allocations"]), 1000)

    def test_claim_invalidation_vs_allocation_serializes_without_double_payment(self):
        def invalidate():
            try:
                return self.base.base.store.invalidate("op", operation_id="invalidate", reason="Synthetic race")
            except ValueError:
                return None

        def allocate():
            try:
                return self.allocate(store=self.base.new_store())
            except ValueError:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [f.result() for f in (pool.submit(invalidate), pool.submit(allocate))]
        with closing(sqlite3.connect(self.path)) as conn:
            count = conn.execute("SELECT count(*) FROM transactions WHERE type='PAID_SUMUP'").fetchone()[0]
            self.assertIn(count, (0, 1))
            self.assertEqual(
                conn.execute("SELECT quantity FROM order_lines WHERE id=100").fetchone()[0], 0 if count else 2
            )
        self.assertIsNotNone(results[0] or results[1])

    def test_unknown_and_source_drift_held_receipts_never_allocate(self):
        fresh = hosted.HostedReconciliationTests()
        fresh.setUp()
        self.addCleanup(fresh.doCleanups)
        fresh.store.reconcile("intent", owner="unknown")
        before = fresh.path.read_bytes()
        with self.assertRaises(ValueError):
            fresh.store.allocate_synthetic_receipt(
                "intent", operation_id="allocate", request_id="op", provider_transaction_id="transaction"
            )
        self.assertEqual(fresh.path.read_bytes(), before)
        fresh.base.store.invalidate("op", operation_id="invalid", reason="Synthetic invalidation")
        fresh.exact()
        fresh.store.reconcile("intent", owner="late")
        before = fresh.path.read_bytes()
        with self.assertRaises(ValueError):
            fresh.store.allocate_synthetic_receipt(
                "intent", operation_id="allocate", request_id="op", provider_transaction_id="transaction"
            )
        self.assertEqual(fresh.path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
