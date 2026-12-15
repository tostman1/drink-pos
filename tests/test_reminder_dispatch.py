"""DP-044 approved dispatch modes: private configuration, never live mail."""

import unittest

from fastapi.testclient import TestClient

import test_backend as backend


class ReminderDispatchTests(unittest.TestCase):
    def setUp(self):
        self.fixture = backend.BackendFlowTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.client = TestClient(self.fixture.main.app)

    def request(self, **payload):
        return self.client.post("/api/admin/reminders/configuration", json=dict(pin=backend.PIN, **payload))

    def test_default_approval_mode_has_scheduling_and_direct_delivery_off(self):
        response = self.request(action="read")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        data = response.json()
        self.assertEqual(data["dispatch_mode"], "approval")
        self.assertFalse(data["scheduling_enabled"])
        self.assertFalse(data["direct_dispatch_enabled"])
        self.assertFalse(data["live_delivery_ready"])

    def test_live_readiness_exposes_exact_blockers_without_credentials(self):
        response = self.request(action="read")
        self.assertEqual(response.status_code, 200, response.text)
        readiness = response.json()["live_readiness"]
        self.assertFalse(readiness["ready"])
        self.assertFalse(readiness["sending_enabled"])
        self.assertEqual(
            [blocker["code"] for blocker in readiness["blockers"]],
            ["PROTECTED_SMTP_SECRETS", "INDEPENDENT_SECRET_RECOVERY", "LEGAL_SENDING_VALIDATION", "LIVE_ACCEPTANCE"],
        )
        self.assertTrue(
            all(type(blocker["message"]) is str and blocker["message"] for blocker in readiness["blockers"])
        )
        self.assertNotIn("password", response.text.lower())
        self.assertNotIn("api_key", response.text.lower())
        self.assertEqual(response.headers.get("cache-control"), "no-store")

    def test_private_configuration_requires_server_verified_pin(self):
        response = self.client.post("/api/admin/reminders/configuration", json=dict(action="read", pin="incorrect"))
        self.assertEqual(response.status_code, 403, response.text)
        self.assertEqual(response.headers.get("cache-control"), "no-store")

    def test_intentional_resend_requires_fresh_pin_and_exact_confirmed_fields(self):
        fields = dict(
            action="intentional_resend",
            operation_id="intervention",
            preview_id="unknown",
            member_id=100,
            confirmed=True,
            reason="Authorized review",
            outcome="SIMULATED_SUCCESS",
        )
        denied = self.client.post("/api/admin/reminders/synthetic", json=dict(pin="incorrect", **fields))
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.headers.get("cache-control"), "no-store")
        missing = self.client.post("/api/admin/reminders/synthetic", json=dict(pin=backend.PIN, **fields))
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.headers.get("cache-control"), "no-store")

    def test_mode_change_without_explicit_confirmation_is_rejected(self):
        response = self.request(
            action="configure",
            dispatch_mode="direct",
            scheduling_enabled=True,
            direct_dispatch_enabled=True,
            operation_id="unconfirmed-direct-mode",
            confirmed=False,
            reason="Nicht bestätigte Aktivierung",
        )
        self.assertEqual(response.status_code, 400, response.text)
        current = self.request(action="read")
        self.assertEqual(current.status_code, 200, current.text)
        self.assertEqual(current.json()["dispatch_mode"], "approval")
        self.assertFalse(current.json()["scheduling_enabled"])

    def test_policy_actions_are_private_and_schedule_defaults_off(self):
        for action in ("schedule", "permission_read"):
            fields = dict(member_id=100) if action == "permission_read" else {}
            response = self.client.post(
                "/api/admin/reminders/synthetic", json=dict(action=action, pin="incorrect", **fields)
            )
            self.assertEqual(response.status_code, 403, response.text)
            self.assertEqual(response.headers.get("cache-control"), "no-store")
        response = self.client.post("/api/admin/reminders/synthetic", json=dict(action="schedule", pin=backend.PIN))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), {"scheduled": False, "proposals": []})
        self.assertEqual(response.headers.get("cache-control"), "no-store")

    def test_permission_write_requires_confirmation_and_does_not_expose_evidence(self):
        person, _ = self.fixture.first_person_and_item()
        payload = dict(
            action="permission",
            pin=backend.PIN,
            operation_id="permission-api",
            member_id=person["id"],
            expected_revision=0,
            confirmed=False,
            reason="Synthetic permission",
            status="approved",
            purpose="reminder",
            legal_basis="owner-recorded",
            evidence="record-private-123",
        )
        response = self.client.post("/api/admin/reminders/synthetic", json=payload)
        self.assertEqual(response.status_code, 400, response.text)
        payload["confirmed"] = True
        response = self.client.post("/api/admin/reminders/synthetic", json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn("record-private-123", response.text)
        self.assertEqual(response.headers.get("cache-control"), "no-store")

    def test_batch_list_requires_pin_and_explicit_approval(self):
        for action, extra in (
            ("list", {}),
            (
                "dispatch_batch",
                dict(operation_id="selected", preview_ids=["missing"], confirmed=True, outcome="UNKNOWN"),
            ),
        ):
            response = self.client.post(
                "/api/admin/reminders/synthetic", json=dict(action=action, pin="wrong", **extra)
            )
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.headers.get("cache-control"), "no-store")
        response = self.client.post("/api/admin/reminders/synthetic", json=dict(action="list", pin=backend.PIN))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), [])
        response = self.client.post(
            "/api/admin/reminders/synthetic",
            json=dict(
                action="dispatch_batch",
                pin=backend.PIN,
                operation_id="selected",
                preview_ids=["missing"],
                confirmed=False,
                outcome="SIMULATED_SUCCESS",
            ),
        )
        self.assertEqual(response.status_code, 400)

    def test_served_lifecycle_starts_and_drains_synthetic_worker(self):
        with TestClient(self.fixture.main.app) as client:
            worker = self.fixture.main.app.state.reminder_scheduler
            self.assertEqual(worker.status()["state"], "running")
            self.assertEqual(client.get("/health").status_code, 200)
        self.assertEqual(worker.status()["state"], "stopped")


if __name__ == "__main__":
    unittest.main()
