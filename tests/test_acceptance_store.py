"""RL-08 DP-035/036/037 durable store, not live authorization."""

import sqlite3
import tempfile
import unittest
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.db.acceptance_schema import initialize
from app.services.acceptance_store import AcceptanceOperation, SQLiteAcceptanceStore
from app.services.payment_acceptance import (
    AcceptanceConfigIdentity,
    AcceptanceEvidence,
    AcceptanceKind,
    ObservedOutcome,
    AcceptancePolicy,
    evaluate_initial_activation,
)


class AcceptanceStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "store.db"
        with closing(sqlite3.connect(self.path)) as conn, conn:
            initialize(conn)
        self.now = datetime.now(timezone.utc)
        self.config = AcceptanceConfigIdentity("revision-1", "sumup", "merchant-1", "reader-1")
        self.operation = AcceptanceOperation("operation-1", self.config, AcceptanceKind.TIMEOUT, self.now)
        self.store = SQLiteAcceptanceStore(self.path)

    def evidence(self, **changes):
        return replace(
            AcceptanceEvidence(
                self.operation.kind,
                self.config,
                self.operation.operation_id,
                ObservedOutcome.UNKNOWN,
                0,
                "EUR",
                self.now,
            ),
            **changes,
        )

    def test_begin_exact_replay_and_conflict_before_evidence(self):
        self.assertEqual(self.store.begin(self.operation), self.operation)
        before = self.path.read_bytes()
        self.assertEqual(self.store.begin(self.operation), self.operation)
        self.assertEqual(before, self.path.read_bytes())
        for field in ("config", "kind", "synthetic", "created_at"):
            value = dict(
                config=replace(self.config, reader_id="other"),
                kind=AcceptanceKind.SUCCESS,
                synthetic=True,
                created_at=self.now - timedelta(seconds=1),
            )[field]
            with self.assertRaises(ValueError):
                self.store.begin(replace(self.operation, **{field: value}))
        self.assertEqual(self.store.load_unresolved_operation_ids(), ("operation-1",))

    def test_receipt_keys_reject_whitespace_atomically_and_keep_reads_usable(self):
        self.store.begin(self.operation)
        first = self.evidence(outcome=ObservedOutcome.SUCCESS, amount_cents=100, provider_transaction_ref="receipt")
        self.store.append_observation("first", first)
        other = replace(self.operation, operation_id="other")
        self.store.begin(other)
        for reference in ("\u00a0receipt\u00a0", " receipt ", "\treceipt\t"):
            with self.subTest(reference=reference):
                before = self.path.read_bytes()
                with self.assertRaises(ValueError):
                    self.store.append_observation(
                        "other-observation", replace(first, operation_id="other", provider_transaction_ref=reference)
                    )
                self.assertEqual(self.path.read_bytes(), before)
                self.assertEqual(self.store.load_evidence(self.config), (first,))
                self.assertEqual(self.store.load_unresolved_operation_ids(), ("other",))

    def test_unknown_ack_then_verified_same_operation_append_without_rewrite(self):
        self.store.begin(self.operation)
        unknown = self.evidence()
        self.store.append_observation("observation-1", unknown)
        self.store.append_observation("observation-2", self.evidence(outcome=ObservedOutcome.TERMINATE_ACK))
        self.assertEqual(self.store.load_unresolved_operation_ids(), ("operation-1",))
        success = self.evidence(outcome=ObservedOutcome.SUCCESS, amount_cents=100, provider_transaction_ref="receipt-1")
        self.store.append_observation("observation-3", success)
        self.assertEqual(self.store.load_evidence(self.config), (success,))
        self.assertEqual(self.store.load_observations("operation-1")[0], unknown)
        self.assertEqual(len(self.store.load_observations("operation-1")), 3)
        self.assertEqual(self.store.load_unresolved_operation_ids(), ())
        before = self.path.read_bytes()
        self.store.append_observation("observation-3", success)
        self.assertEqual(before, self.path.read_bytes())
        with self.assertRaises(ValueError):
            self.store.append_observation("observation-3", unknown)
        with self.assertRaises(ValueError):
            self.store.append_observation("late-unknown", unknown)

    def test_validate_before_writes_and_exact_identity(self):
        with self.assertRaises(ValueError):
            self.store.save_evidence(self.evidence())
        self.store.begin(self.operation)
        bad = [
            self.evidence(config=replace(self.config, config_revision="changed")),
            self.evidence(currency="USD"),
            self.evidence(synthetic=True),
            self.evidence(observed_at=self.now + timedelta(days=1)),
            self.evidence(outcome=ObservedOutcome.SUCCESS, amount_cents=101, provider_transaction_ref="ref"),
        ]
        for evidence in bad:
            with self.assertRaises(ValueError):
                self.store.save_evidence(evidence)
        self.assertEqual(self.store.load_observations("operation-1"), ())

    def test_receipt_reuse_global_and_synthetic_isolation(self):
        self.store.begin(self.operation)
        success = self.evidence(outcome=ObservedOutcome.SUCCESS, amount_cents=100, provider_transaction_ref="receipt")
        self.store.save_evidence(success)
        second = replace(self.operation, operation_id="second", config=replace(self.config, config_revision="new"))
        self.store.begin(second)
        with self.assertRaises(ValueError):
            self.store.save_evidence(replace(success, operation_id="second", config=second.config))
        synthetic = replace(second, operation_id="synthetic", synthetic=True)
        self.store.begin(synthetic)
        self.store.save_evidence(replace(success, operation_id="synthetic", config=second.config, synthetic=True))
        self.assertEqual(self.store.load_unresolved_operation_ids(), ("second",))
        self.assertEqual(self.store.load_evidence(second.config)[0].synthetic, True)

    def test_restart_global_holds_and_fault_rollback(self):
        def fault(point, conn):
            raise RuntimeError("fault")

        with self.assertRaises(RuntimeError):
            SQLiteAcceptanceStore(self.path, fault=fault).begin(self.operation)
        self.assertEqual(self.store.load_unresolved_operation_ids(), ())
        self.store.begin(self.operation)
        with self.assertRaises(RuntimeError):
            SQLiteAcceptanceStore(self.path, fault=fault).save_evidence(self.evidence())
        restarted = SQLiteAcceptanceStore(self.path)
        self.assertEqual(restarted.load_observations("operation-1"), ())
        self.assertEqual(restarted.load_evidence(replace(self.config, reader_id="disabled")), ())
        self.assertEqual(restarted.load_unresolved_operation_ids(), ("operation-1",))

    def test_sql_immutable_replacement_guards(self):
        self.store.begin(self.operation)
        self.store.save_evidence(self.evidence())
        with closing(sqlite3.connect(self.path)) as conn, conn:
            for table in ("acceptance_operations", "acceptance_observations"):
                for query in (
                    f"DELETE FROM {table}",
                    f"UPDATE {table} SET operation_id='changed'",
                    f"INSERT OR REPLACE INTO {table} SELECT * FROM {table}",
                ):
                    with self.assertRaises(sqlite3.IntegrityError):
                        conn.execute(query)

    def test_concurrent_exact_begin_and_observation_single_append(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(lambda _: self.store.begin(self.operation), range(8))), [self.operation] * 8)
            list(pool.map(lambda _: self.store.save_evidence(self.evidence()), range(8)))
        self.assertEqual(self.store.load_observations("operation-1"), (self.evidence(),))

    def test_reconciliation_receipt_mismatch_and_unsafe_hold_never_waived(self):
        self.store.begin(self.operation)
        self.store.save_evidence(self.evidence(provider_transaction_ref="original", holds_preserved=False))
        for ref in ("", "other"):
            with self.assertRaises(ValueError):
                self.store.save_evidence(
                    self.evidence(outcome=ObservedOutcome.SUCCESS, amount_cents=100, provider_transaction_ref=ref)
                )
        self.store.save_evidence(
            self.evidence(outcome=ObservedOutcome.SUCCESS, amount_cents=100, provider_transaction_ref="original")
        )
        self.assertEqual(self.store.load_unresolved_operation_ids(), ("operation-1",))

    def test_pure_policy_projection_and_global_unresolved_boundary(self):
        self.store.begin(self.operation)
        self.store.save_evidence(self.evidence())
        self.store.save_evidence(
            self.evidence(outcome=ObservedOutcome.SUCCESS, amount_cents=100, provider_transaction_ref="verified")
        )
        assessment = evaluate_initial_activation(
            datetime.now(timezone.utc),
            config=self.config,
            evidence=self.store.load_evidence(self.config),
            policy=AcceptancePolicy(required_kinds=frozenset({AcceptanceKind.TIMEOUT})),
            readiness_ok=True,
            available=True,
            activation_authorized=True,
            unresolved_operation_ids=self.store.load_unresolved_operation_ids(),
        )
        self.assertTrue(assessment.allowed)
        self.assertEqual(len(self.store.load_observations("operation-1")), 2)
        other = replace(self.operation, operation_id="old-reader", config=replace(self.config, reader_id="disabled"))
        self.store.begin(other)
        assessment = evaluate_initial_activation(
            datetime.now(timezone.utc),
            config=self.config,
            evidence=self.store.load_evidence(self.config),
            policy=AcceptancePolicy(required_kinds=frozenset({AcceptanceKind.TIMEOUT})),
            readiness_ok=True,
            available=True,
            activation_authorized=True,
            unresolved_operation_ids=self.store.load_unresolved_operation_ids(),
        )
        self.assertFalse(assessment.allowed)
        self.assertIn("old-reader", assessment.unresolved_operations)

    def test_cancellation_charge_remains_held_and_synthetic_never_activates(self):
        cancellation = replace(self.operation, kind=AcceptanceKind.CANCELLATION)
        self.store.begin(cancellation)
        self.store.save_evidence(
            self.evidence(
                kind=AcceptanceKind.CANCELLATION,
                outcome=ObservedOutcome.SUCCESS,
                amount_cents=100,
                provider_transaction_ref="charge",
            )
        )
        self.assertEqual(self.store.load_unresolved_operation_ids(), ("operation-1",))
        synthetic = replace(self.operation, operation_id="synthetic", synthetic=True)
        self.store.begin(synthetic)
        self.store.save_evidence(
            self.evidence(
                operation_id="synthetic",
                synthetic=True,
                outcome=ObservedOutcome.SUCCESS,
                amount_cents=100,
                provider_transaction_ref="synthetic-ref",
            )
        )
        assessment = evaluate_initial_activation(
            datetime.now(timezone.utc),
            config=self.config,
            evidence=self.store.load_evidence(self.config),
            policy=AcceptancePolicy(required_kinds=frozenset({AcceptanceKind.TIMEOUT})),
            readiness_ok=True,
            available=True,
            activation_authorized=True,
            unresolved_operation_ids=self.store.load_unresolved_operation_ids(),
        )
        self.assertFalse(assessment.allowed)

    def test_both_import_modes(self):
        environment = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "app"))
        code = "from services.acceptance_store import SQLiteAcceptanceStore; from db.acceptance_schema import SQL; assert SQL"
        result = subprocess.run([sys.executable, "-c", code], env=environment, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_malformed_sql_payload_fails_closed_globally(self):
        self.store.begin(self.operation)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                "INSERT INTO acceptance_observations VALUES('forged','operation-1',1,1,'cancellation',0,'EUR','',1,'now','{}')"
            )
        with self.assertRaises(ValueError):
            self.store.load_unresolved_operation_ids()


if __name__ == "__main__":
    unittest.main()
