"""DP-044 served policy configuration, durable proposal list and logout privacy.

The policy editor must seed only the exact versioned configuration fields the
strict save contract accepts; the unmodified displayed default stays savable.
"""

import unittest
import json

from playwright.sync_api import expect
import test_reminder_controls_browser as harness


class ReminderPolicyBrowserTests(unittest.TestCase):
    def test_unknown_intervention_ui_requires_reason_confirmation_and_fresh_pin(self):
        fixture = harness.ServedReminderControlsBrowserTests()
        with fixture._served_app_browser(()) as (browser, base):
            context = browser.new_context(service_workers="block")
            page, errors, _, _ = fixture._open_admin_without_worker(context, base)
            requests = []

            def synthetic_response(route):
                payload = route.request.post_data_json
                requests.append(payload)
                if payload["action"] == "list":
                    result = [
                        dict(
                            preview_id="original-unknown",
                            confirmed=True,
                            recipients=[dict(member_id=100, eligibility="ELIGIBLE")],
                            attempts=[dict(member_id=100, status="UNKNOWN")],
                        )
                    ]
                else:
                    result = dict(synthetic=True, real_delivery=False)
                route.fulfill(status=200, json=result)

            page.route("**" + harness.REMINDER_PATH, synthetic_response)
            page.evaluate("window.prompt = () => '1234'; window.confirm = () => true")
            page.get_by_role("button", name="Erinnerungsregeln und Vorschläge (Simulation)").click()
            expect(page.get_by_role("textbox", name="Versionierte Erinnerungsregeln")).to_be_visible()
            page.get_by_role("button", name="Dauerhafte Vorschläge laden").click()
            resend = page.get_by_role(
                "button", name="Ungewisses Ergebnis #100 prüfen und bewusst erneut simulieren", exact=True
            )
            expect(resend).to_be_visible()
            page.evaluate("window.prompt = () => ''; window.confirm = () => true")
            resend.click()
            self.assertEqual(len(requests), 1)
            page.evaluate("window.prompt = () => 'Explicit synthetic review'; window.confirm = () => false")
            resend.click()
            self.assertEqual(len(requests), 1)
            page.evaluate("window.prompt = () => ''; window.confirm = () => true")
            # A reason alone is insufficient: the separate action PIN may be cancelled.
            page.evaluate(
                "() => { window.prompt = text => text.startsWith('Grund') ? 'Explicit synthetic review' : ''; }"
            )
            resend.click()
            self.assertEqual(len(requests), 1)
            page.evaluate(
                "() => { window.prompt = text => text.startsWith('Grund') ? 'Explicit synthetic review' : '1234'; }"
            )
            with page.expect_response(lambda r: r.url.endswith(harness.REMINDER_PATH)):
                resend.click()
            self.assertEqual(len(requests), 2)
            payload = requests[-1]
            self.assertEqual(payload["action"], "intentional_resend")
            self.assertEqual(payload["preview_id"], "original-unknown")
            self.assertEqual(payload["member_id"], 100)
            self.assertIs(payload["confirmed"], True)
            self.assertEqual(payload["reason"], "Explicit synthetic review")
            self.assertEqual(payload["pin"], "1234")
            self.assertEqual(payload["outcome"], "SIMULATED_SUCCESS")
            self.assertTrue(payload["operation_id"])
            self.assertEqual(errors, [])
            context.close()

    def test_served_http200_unknown_result_holds_policy_without_second_operation(self):
        # An HTTP 200 whose result carries a held UNKNOWN attempt must set the
        # neutral held state and block every further operation for the identity;
        # no second request may be sent, and the state persists like the
        # existing network uncertainty until the lifecycle is discarded.
        fixture = harness.ServedReminderControlsBrowserTests()
        with fixture._served_app_browser(()) as (browser, base):
            context = browser.new_context(service_workers="block")
            page, errors, _, _ = fixture._open_admin_without_worker(context, base)
            requests = []

            def synthetic_response(route):
                payload = route.request.post_data_json
                requests.append(payload)
                if payload["action"] == "list":
                    result = [
                        dict(
                            preview_id="original-unknown",
                            confirmed=True,
                            recipients=[dict(member_id=100, eligibility="ELIGIBLE")],
                            attempts=[dict(member_id=100, status="UNKNOWN")],
                        )
                    ]
                else:
                    result = dict(
                        preview_id="resend-held",
                        mode="POLICY_NO_LINK",
                        automation_enabled=False,
                        synthetic=True,
                        real_delivery=False,
                        cooldown_seconds=86400,
                        cooldown_policy="SYNTHETIC_TECHNICAL_ONLY",
                        created_at="2026-12-14T12:00:00+00:00",
                        confirmed=True,
                        recipients=[dict(member_id=100, amount_cents=500, currency="EUR", eligibility="ELIGIBLE")],
                        attempts=[dict(member_id=100, status="UNKNOWN", at="2026-12-14T12:00:00+00:00")],
                    )
                route.fulfill(status=200, json=result)

            page.route("**" + harness.REMINDER_PATH, synthetic_response)
            page.evaluate("window.prompt = () => '1234'; window.confirm = () => true")
            page.get_by_role("button", name="Erinnerungsregeln und Vorschläge (Simulation)").click()
            expect(page.get_by_role("textbox", name="Versionierte Erinnerungsregeln")).to_be_visible()
            page.get_by_role("button", name="Dauerhafte Vorschläge laden").click()
            self.assertEqual(len(requests), 1)
            resend = page.get_by_role(
                "button", name="Ungewisses Ergebnis #100 prüfen und bewusst erneut simulieren", exact=True
            )
            expect(resend).to_be_visible()
            # Reason prompt answered separately from the action PIN prompt.
            page.evaluate(
                "() => { window.prompt = text => text.startsWith('Grund') ? 'Explicit synthetic review' : '1234'; }"
            )
            with page.expect_response(lambda r: r.url.endswith(harness.REMINDER_PATH)):
                resend.click()
            self.assertEqual(len(requests), 2)
            self.assertEqual(requests[-1]["action"], "intentional_resend")
            expect(page.locator("#reminderPolicyControls [role='status']")).to_have_text(
                "Ergebnis ungewiss – serverseitig gesperrt. Vorgang prüfen; keine neue Versandoperation starten."
            )
            # Second click: the held uncertainty gate must not send a new operation.
            resend.click()
            page.wait_for_timeout(300)
            self.assertEqual(len(requests), 2)
            self.assertEqual(errors, [])
            context.close()

    def test_configured_selected_proposal_dispatches_once_through_served_ui(self):
        fixture = harness.ServedReminderControlsBrowserTests()
        with fixture._served_app_browser(()) as (browser, base):
            member = fixture._first_person(base)
            fixture._seed_debt(base, member, 1)
            fixture._set_contact(base, member, "synthetic@example.org")
            fixture._post_json(
                base,
                harness.REMINDER_PATH,
                dict(
                    action="permission",
                    pin="1234",
                    operation_id="ui-permission",
                    member_id=member,
                    expected_revision=0,
                    confirmed=True,
                    reason="Synthetic permission",
                    status="approved",
                    purpose="reminder",
                    legal_basis="owner-recorded",
                    evidence="record-1",
                ),
            )
            context = browser.new_context(service_workers="block")
            page, errors, _, _ = fixture._open_admin_without_worker(context, base)
            page.evaluate("window.prompt = () => '1234'; window.confirm = () => true")
            page.get_by_role("button", name="Erinnerungsregeln und Vorschläge (Simulation)").click()
            editor = page.get_by_role("textbox", name="Versionierte Erinnerungsregeln")
            expect(editor).to_be_visible()
            expect(page.get_by_text("Geschützte serverseitige SMTP-Zugangsdaten fehlen.", exact=True)).to_be_visible()
            expect(page.get_by_text("Rechtliche Freigabe für echten Versand fehlt.", exact=True)).to_be_visible()
            # Edit the actual displayed JSON (the real administrator journey)
            # instead of replacing it with a clean fixture.
            values = json.loads(editor.input_value())
            values.update(
                cooldown_seconds=60,
                scheduling_enabled=True,
                schedule_interval_seconds=60,
                rule=dict(
                    schema_version=1,
                    rule_id="debt",
                    enabled=True,
                    root=dict(field="outstanding_cents", op="gte", value=1),
                ),
            )
            editor.fill(json.dumps(values))
            with page.expect_response(lambda r: r.url.endswith("/api/admin/reminders/configuration")) as saved:
                page.get_by_role("button", name="Regeln ausdrücklich speichern").click()
            self.assertEqual(saved.value.status, 200)
            page.wait_for_function(
                "(() => { const e = document.querySelector('[aria-label=\"Versionierte Erinnerungsregeln\"]'); return e && JSON.parse(e.value).scheduling_enabled === true; })()"
            )
            with page.expect_response(lambda r: r.url.endswith(harness.REMINDER_PATH)):
                page.get_by_role("button", name="Planungsintervall jetzt prüfen").click()
            with page.expect_response(lambda r: r.url.endswith(harness.REMINDER_PATH)):
                page.get_by_role("button", name="Dauerhafte Vorschläge laden").click()
            selected = page.locator('#reminderPolicyControls input[type="checkbox"]:enabled')
            expect(selected).to_have_count(1)
            selected.check()
            with page.expect_response(lambda r: r.url.endswith(harness.REMINDER_PATH)) as pending:
                page.get_by_role("button", name="Ausgewählte Vorschläge simulieren").click()
            self.assertEqual(pending.value.status, 200)
            result = pending.value.json()[0]
            self.assertTrue(result["confirmed"])
            self.assertEqual(len(result["attempts"]), 1)
            self.assertEqual(result["attempts"][0]["status"], "SIMULATED_SUCCESS")
            self.assertNotIn("synthetic@example.org", page.locator("body").inner_text())
            self.assertEqual(errors, [])
            context.close()

    def test_served_chromium_unmodified_default_configuration_saves_through_served_ui(self):
        fixture = harness.ServedReminderControlsBrowserTests()
        with fixture._served_app_browser(()) as (browser, base):
            context = browser.new_context(service_workers="block")
            page, errors, _, _ = fixture._open_admin_without_worker(context, base)
            page.evaluate("window.prompt = () => '1234'; window.confirm = () => true")
            page.get_by_role("button", name="Erinnerungsregeln und Vorschläge (Simulation)").click()
            editor = page.get_by_role("textbox", name="Versionierte Erinnerungsregeln")
            expect(editor).to_be_visible()
            displayed = editor.input_value()
            with page.expect_response(lambda r: r.url.endswith("/api/admin/reminders/configuration")) as saved:
                page.get_by_role("button", name="Regeln ausdrücklich speichern").click()
            self.assertEqual(saved.value.status, 200)
            # The unmodified displayed JSON is exactly the versioned configuration
            # contract: no revision and no display-only view fields.
            self.assertEqual(
                set(json.loads(displayed)),
                {
                    "schema_version",
                    "dispatch_mode",
                    "scheduling_enabled",
                    "direct_dispatch_enabled",
                    "cooldown_seconds",
                    "schedule_interval_seconds",
                    "schedule_timezone",
                    "rule_mode",
                    "rule",
                },
            )
            self.assertEqual(errors, [])
            context.close()

    def test_late_policy_response_cannot_restore_discarded_private_view(self):
        fixture = harness.ServedReminderControlsBrowserTests()
        with fixture._served_app_browser(()) as (browser, base):
            context = browser.new_context(service_workers="block")
            page, errors, _, _ = fixture._open_admin_without_worker(context, base)
            count = page.evaluate("""async () => {
                const original = window.fetch;
                let finish;
                window.fetch = () => new Promise(resolve => { finish = resolve; });
                const pending = openReminderPolicy();
                discardReminderState();
                finish({ok:true, json:async()=>({revision:0, scheduling_enabled:false})});
                await pending;
                window.fetch = original;
                return document.getElementById('reminderPolicyControls').childElementCount;
            }""")
            self.assertEqual(count, 0)
            self.assertEqual(errors, [])
            context.close()

    def test_policy_editor_defaults_and_proposal_list_are_private(self):
        fixture = harness.ServedReminderControlsBrowserTests()
        with fixture._served_app_browser(()) as (browser, base):
            context = browser.new_context(service_workers="block")
            page, errors, _, _ = fixture._open_admin_without_worker(context, base)
            page.get_by_role("button", name="Erinnerungsregeln und Vorschläge (Simulation)").click()
            editor = page.get_by_role("textbox", name="Versionierte Erinnerungsregeln")
            expect(editor).to_be_visible()
            self.assertIn('"scheduling_enabled": false', editor.input_value())
            self.assertIn('"direct_dispatch_enabled": false', editor.input_value())
            page.evaluate("window.prompt = () => '1234'")
            with page.expect_response(lambda r: r.url.endswith(harness.REMINDER_PATH)) as pending:
                page.get_by_role("button", name="Dauerhafte Vorschläge laden").click()
            self.assertEqual(pending.value.status, 200)
            self.assertEqual(pending.value.json(), [])
            page.evaluate("discardReminderState()")
            expect(editor).not_to_be_visible()
            self.assertEqual(errors, [])
            context.close()


if __name__ == "__main__":
    unittest.main()
