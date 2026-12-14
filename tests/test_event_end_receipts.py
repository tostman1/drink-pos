"""DP-046 durable explicitly no-mail close, through both served imports."""

from pathlib import Path
import sqlite3
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import test_event_invoice_revision as revision_tests


class EventEndReceiptTests(revision_tests.EventInvoiceRevisionTests):
    def request(self, **options):
        preview = self.post("preview-end", **options)
        return self.bound(preview, operation_id="close-once", **options)

    def test_replay_after_close_preserves_every_byte_and_original_result(self):
        payload = self.request(create_invoice=True)
        result = self.post("end", **payload)
        database = Path(self.legacy.DB_PATH).read_bytes()
        artifacts = {p: p.read_bytes() for p in (self.directory / "events").rglob("*") if p.is_file()}
        with patch.object(self.legacy.event_service, "close_event") as close:
            self.assertEqual(self.post("end", **payload), result)
            close.assert_not_called()
        self.assertEqual(Path(self.legacy.DB_PATH).read_bytes(), database)
        self.assertEqual({p: p.read_bytes() for p in artifacts}, artifacts)

    def test_restart_uncertain_after_commit_and_fresh_pin(self):
        from app import application
        from fastapi.testclient import TestClient

        payload = self.request()
        result = self.post("end", **payload)  # response may be lost to the caller
        app, _ = application.create_app(self.package)
        with TestClient(app) as restarted:
            denied = restarted.post("/api/admin/event/end", json={"pin": "wrong", **payload})
            self.assertEqual(denied.status_code, 403)
            replay = restarted.post("/api/admin/event/end", json={"pin": "1234", **payload})
            self.assertEqual(replay.status_code, 200, replay.text)
            self.assertEqual(replay.json(), result)

    def test_conflicts_and_new_key_cannot_close_twice(self):
        payload = self.request()
        self.post("end", **payload)
        for delta in (
            {"expected_event_id": 999},
            {"expected_revision": "foreign"},
            {"create_invoice": True},
            {"operation_id": "other-close"},
        ):
            with patch.object(self.legacy.event_service, "close_event") as close:
                response = self.client.post("/api/admin/event/end", json={"pin": "1234", **payload, **delta})
                self.assertEqual(response.status_code, 409, response.text)
                close.assert_not_called()
        self.post("start", name="Replacement")
        self.assertEqual(self.post("end", **payload)["event"]["id"], self.event["id"])

    def test_email_and_unbound_keys_reject_before_effects(self):
        payload = self.request()
        for delta in (
            {"email_invoice": True},
            {"copy_invoice_to_sender": True},
            {"expected_revision": None},
            {"operation_id": " bad "},
            {"operation_id": "bad\u0000key"},
        ):
            with patch.object(self.legacy.event_service, "close_event") as close:
                response = self.client.post("/api/admin/event/end", json={"pin": "1234", **payload, **delta})
                self.assertEqual(response.status_code, 400, response.text)
                close.assert_not_called()
        self.assertFalse((self.directory / "events").exists())

    def test_failure_rolls_back_and_retry_never_overwrites_orphan(self):
        payload = self.request(create_invoice=True)
        with patch.object(self.legacy.event_service, "generate_event_invoice_pdf", side_effect=OSError("fault")):
            response = self.client.post("/api/admin/event/end", json={"pin": "1234", **payload})
            self.assertEqual(response.status_code, 500)
        with self.legacy.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM event_end_receipts").fetchone()[0], 0)
            self.assertEqual(
                conn.execute("SELECT count(*) FROM transactions WHERE type='EVENT_CLOSED'").fetchone()[0], 0
            )
        orphan = {p: p.read_bytes() for p in (self.directory / "events").rglob("*.csv")}
        self.assertEqual(len(orphan), 1)
        result = self.post("end", **payload)
        self.assertNotIn(Path(result["artifacts"]["csv_path"]), orphan)
        self.assertEqual({p: p.read_bytes() for p in orphan}, orphan)

    def test_same_and_different_key_concurrency(self):
        payload = self.request()
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(
                pool.map(lambda _: self.client.post("/api/admin/event/end", json={"pin": "1234", **payload}), range(2))
            )
        self.assertEqual([r.status_code for r in responses], [200, 200])
        self.assertEqual(responses[0].json(), responses[1].json())
        self.post("start", name="Second")
        payload = self.request()
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(
                pool.map(
                    lambda key: self.client.post(
                        "/api/admin/event/end", json={"pin": "1234", **payload, "operation_id": key}
                    ),
                    ("a", "b"),
                )
            )
        self.assertEqual(sorted(r.status_code for r in responses), [200, 409])
        with self.legacy.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM event_end_receipts").fetchone()[0], 2)

    def test_immutable_receipt_sql_guards(self):
        self.post("end", **self.request())
        with self.legacy.get_conn() as conn:
            for sql in (
                "UPDATE event_end_receipts SET result='{}'",
                "DELETE FROM event_end_receipts",
                "INSERT OR REPLACE INTO event_end_receipts SELECT * FROM event_end_receipts",
            ):
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(sql)

    def test_receipt_failure_rolls_back_close_and_audit(self):
        payload = self.request()
        with self.legacy.get_conn() as conn:
            conn.execute(
                "CREATE TRIGGER synthetic_close_failure BEFORE INSERT ON event_end_receipts "
                "BEGIN SELECT RAISE(ABORT,'synthetic failure'); END"
            )
            conn.commit()
            before = conn.execute("SELECT count(*) FROM transactions").fetchone()[0]
        with self.assertRaises(sqlite3.IntegrityError):
            self.client.post("/api/admin/event/end", json={"pin": "1234", **payload})
        with self.legacy.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM transactions").fetchone()[0], before)
            self.assertEqual(conn.execute("SELECT count(*) FROM event_end_receipts").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT status FROM event_sessions").fetchone()[0], "ACTIVE")
            conn.execute("DROP TRIGGER synthetic_close_failure")
            conn.commit()
        self.post("end", **payload)

    def test_corrupt_receipt_fails_closed_without_regeneration(self):
        payload = self.request()
        self.post("end", **payload)
        with self.legacy.get_conn() as conn:
            conn.execute("DROP TRIGGER event_end_receipts_update")
            conn.execute("UPDATE event_end_receipts SET result='{}'")
            conn.commit()
        with patch.object(self.legacy.event_service, "close_event") as close:
            response = self.client.post("/api/admin/event/end", json={"pin": "1234", **payload})
            self.assertEqual(response.status_code, 409)
            close.assert_not_called()

    def test_populated_whole_state_restore_retains_receipt_and_artifacts(self):
        from app import application_recovery as recovery

        payload = self.request(create_invoice=True)
        result = self.post("end", **payload)
        database = Path(self.legacy.DB_PATH)
        messages = self.directory / "recovery-messages.json"
        messages.write_text("{}", encoding="utf-8")
        bundle = recovery.create_backup(
            database,
            messages,
            self.directory / "backup",
            deployment_id="end-receipt",
            app_commit="a" * 40,
            quiesced=True,
        )
        manifest = recovery.verify_application_bundle(bundle)
        restored = recovery.restore_application(
            bundle,
            self.directory / "restored",
            expected_commit="a" * 40,
            expected_schema=manifest["database"]["schema_sha256"],
        )
        target = restored / "state/database.db"
        self.assertEqual(
            recovery.database_metadata(target, original_references=manifest["event_references"]),
            recovery.database_metadata(database),
        )
        with closing(sqlite3.connect(target)) as conn:
            import json

            receipt = conn.execute("SELECT payload,result FROM event_end_receipts").fetchone()
            self.assertEqual(json.loads(receipt[1]), result)
            for csv, pdf in conn.execute("SELECT csv_path,pdf_path FROM event_sessions"):
                self.assertEqual(Path(csv).read_bytes(), Path(result["artifacts"]["csv_path"]).read_bytes())
                self.assertEqual(Path(pdf).read_bytes(), Path(result["artifacts"]["pdf_path"]).read_bytes())


class EventEndReceiptMainTests(EventEndReceiptTests):
    package = None
