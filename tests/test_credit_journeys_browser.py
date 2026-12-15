"""DP-043 served cashup-only credit, explicit partial-settlement and
manual funding/payout record journeys."""

import unittest

from playwright.sync_api import expect

import test_credit_controls_browser as harness

CREDIT_PATH = harness.CREDIT_PATH
FUND_CASH_MARKER = "DP043 UI Barer Geldeingang"
FUND_CARD_MARKER = "DP043 UI Karteneingang manuell"
PAYOUT_MARKER = "DP043 UI Auszahlung manuell"


class CreditJourneysBrowserTests(unittest.TestCase):
    def setUp(self):
        # Composition deliberately avoids rediscovering the existing safety matrix.
        self.h = harness.ServedCreditControlsBrowserTests()

    def _member_page(self, context, base):
        page = context.new_page()
        context.route(
            "**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort()
        )
        page.goto(base + "/")
        page.wait_for_function("people.length > 0")
        return page

    def test_member_popup_visibility_and_server_omission(self):
        with self.h._served_app_browser(()) as (browser, base):
            person_id = self.h._get_json(base, "/api/people")[0]["id"]
            self.h._seed_credit(base, person_id, 123, "Privater Grund", "seed")
            public = self.h._get_json(base, "/api/people")[0]
            self.assertEqual(public["credit_balance_cents"], 123)
            self.assertNotIn("entries", public)
            self.assertNotIn("Privater Grund", str(public))
            context = browser.new_context(service_workers="block")
            try:
                page = self._member_page(context, base)
                page.evaluate("openPerson(people[0])")
                expect(page.locator("#dialogCredit")).to_have_text("Guthaben: € 1,23")
                self.h._post_json(
                    base, "/api/admin/settings/update", {"pin": harness.PIN, "show_person_popup_total": False}
                )
                for person in self.h._get_json(base, "/api/people"):
                    self.assertNotIn("credit_balance_cents", person)
                # Reload exercises the real config/API combination, not a local flag.
                page.reload()
                page.wait_for_function("people.length > 0")
                page.evaluate("openPerson(people[0])")
                expect(page.locator("#dialogCredit")).to_be_hidden()
                expect(page.locator("#dialogCredit")).to_have_text("")
            finally:
                context.close()

    def test_cashup_sufficient_and_insufficient_credit_via_ui(self):
        with self.h._served_app_browser(()) as (browser, base):
            overview = self.h._post_json(base, "/api/admin/overview", {"pin": harness.PIN})
            item = overview["items"][0]
            unit = round(item["price"] * 100)
            first, second = [p["id"] for p in overview["people"][:2]]
            for person_id, amount in ((first, unit + 100), (second, 37)):
                self.h._seed_credit(base, person_id, amount, "Testguthaben", f"seed-{person_id}")
                self.h._post_credit(
                    base,
                    {
                        "pin": harness.PIN,
                        "person_id": person_id,
                        "action": "configure_auto_use",
                        "enabled": True,
                        "reason": "Testregel",
                        "confirmed": True,
                        "operation_id": f"policy-{person_id}",
                    },
                )
                self.h._post_json(base, "/api/add-drink", {"person_id": person_id, "item_id": item["id"]})
                self.assertEqual(self.h._credit_state(base, person_id)["balance_cents"], amount)
            context = browser.new_context(service_workers="block")
            try:
                page = self._member_page(context, base)
                page.evaluate("adminMode = true; adminPin = '1234'; updateAdminUi();")
                page.locator("#cashupButton").click()
                expect(page.locator("#actionBody")).to_contain_text("Guthaben")
                with page.expect_response(lambda r: r.url.endswith("/api/admin/cashup")) as response:
                    page.locator("#actionConfirmButton").click()
                result = response.value.json()
                self.assertEqual(result["credit_used_cents"], unit + 37)
                self.assertTrue(response.value.request.post_data_json["expected_revision"])
                self.assertTrue(response.value.request.post_data_json["operation_id"])
                expect(page.locator("#actionDialog")).not_to_be_visible()
                self.assertEqual(self.h._credit_state(base, first)["balance_cents"], 100)
                self.assertEqual(self.h._credit_state(base, second)["balance_cents"], 0)
                self.assertEqual(self.h._get_json(base, f"/api/kassa/person/{first}")["total"], 0)
                self.assertEqual(round(self.h._get_json(base, f"/api/kassa/person/{second}")["total"] * 100), unit - 37)
            finally:
                context.close()

    def test_lost_cashup_commit_response_exact_retry_and_latest_state(self):
        with self.h._served_app_browser(()) as (browser, base):
            overview = self.h._post_json(base, "/api/admin/overview", {"pin": harness.PIN})
            person_id, item = overview["people"][0]["id"], overview["items"][0]
            unit = round(item["price"] * 100)
            self.h._seed_credit(base, person_id, unit + 100, "Testguthaben", "seed")
            self.h._post_credit(
                base,
                {
                    "pin": harness.PIN,
                    "person_id": person_id,
                    "action": "configure_auto_use",
                    "enabled": True,
                    "reason": "Testregel",
                    "confirmed": True,
                    "operation_id": "policy",
                },
            )
            self.h._post_json(base, "/api/add-drink", {"person_id": person_id, "item_id": item["id"]})
            context = browser.new_context(service_workers="block")
            try:
                page = self._member_page(context, base)
                page.evaluate("adminMode = true; adminPin = '1234'; updateAdminUi();")
                held = []
                context.route(base + "/api/admin/cashup", lambda route: held.append(route))
                page.locator("#cashupButton").click()
                page.locator("#actionConfirmButton").click()
                self.h._wait_until(page, lambda: len(held) == 1)
                body = held[0].request.post_data
                committed = held[0].fetch()
                self.assertEqual(committed.status, 200)
                held[0].fulfill(status=502, content_type="text/html", body="Lost response")
                expect(page.locator("#actionBody")).to_contain_text("Ungewisser Kassensturz")
                expect(page.locator("#actionCancelButton")).to_be_disabled()
                page.keyboard.press("Escape")
                expect(page.locator("#actionDialog")).to_be_visible()
                page.evaluate("cashupEvent()")
                self.assertEqual(len(held), 1)
                # New activity must remain open after the original successful replay.
                self.h._post_json(base, "/api/add-drink", {"person_id": person_id, "item_id": item["id"]})
                page.locator("#actionConfirmButton").click()
                self.h._wait_until(page, lambda: len(held) == 2)
                self.assertEqual(held[1].request.post_data, body)
                held[1].fulfill(status=409, content_type="application/json", body='{"detail":"Replay rejected"}')
                expect(page.locator("#actionBody")).to_contain_text("Ungewisser Kassensturz")
                expect(page.locator("#actionCancelButton")).to_be_disabled()
                page.evaluate("openActionDialog('Andere Aktion', 'Nicht ersetzen', 'OK', '', () => true)")
                expect(page.locator("#actionTitle")).to_have_text("Kassensturz")
                page.locator("#actionConfirmButton").click()
                self.h._wait_until(page, lambda: len(held) == 3)
                self.assertEqual(held[2].request.post_data, body)
                replay = held[2].fetch()
                self.assertEqual(replay.json(), committed.json())
                held[2].fulfill(response=replay)
                expect(page.locator("#actionDialog")).not_to_be_visible()
                self.assertEqual(self.h._credit_state(base, person_id)["balance_cents"], 100)
                self.assertEqual(round(self.h._get_json(base, f"/api/kassa/person/{person_id}")["total"] * 100), unit)
                self.assertEqual(len(self.h._credit_state(base, person_id)["entries"]), 2)
                self.assertEqual(page.evaluate("pendingCashup"), None)
            finally:
                context.close()

    def test_uncertain_policy_replay_uses_action_specific_validator(self):
        with self.h._served_app_browser(()) as (browser, base):
            context = browser.new_context(service_workers="block")
            try:
                page, errors, _, _ = self.h._open_admin_without_worker(context, base)
                self.h._hold_sync(context)
                page.get_by_role("button", name="Guthaben", exact=True).first.click()
                expect(page.locator("[data-credit-auto-use]")).to_be_visible()
                held = []
                context.route(
                    base + CREDIT_PATH,
                    lambda route: route.continue_()
                    if route.request.post_data_json.get("action") == "read"
                    else held.append(route),
                )
                page.locator("[data-credit-auto-use]").check()
                page.locator("[data-credit-policy-reason]").fill("Testregel")
                page.locator("[data-credit-policy-confirm]").click()
                self.h._wait_until(page, lambda: len(held) == 1)
                body = held[0].request.post_data
                self.assertEqual(held[0].fetch().status, 200)
                held[0].fulfill(status=200, content_type="application/json", body='{"status":"ok"}')
                expect(page.locator("[data-credit-policy-confirm]")).to_be_disabled()
                expect(page.locator("[data-credit-settle-confirm]")).to_be_disabled()
                page.evaluate("renderPeople()")
                page.get_by_role("button", name="Guthaben", exact=True).first.click()
                expect(page.locator("[data-credit-auto-use]")).to_be_checked()
                page.get_by_role("button", name="Erneut senden (gleiche Vorgangs-ID)").click()
                self.h._wait_until(page, lambda: len(held) == 2)
                self.assertEqual(held[1].request.post_data, body)
                held[1].fulfill(response=held[1].fetch())
                expect(page.locator("[data-credit-pending]")).to_have_count(0)
                expect(page.locator("[data-credit-policy-confirm]")).to_be_enabled()
                page.evaluate("window.dispatchEvent(new Event('pagehide'))")
                expect(page.locator("[data-credit-editor]")).to_have_count(0)
                self.assertEqual(errors, [])
            finally:
                context.close()

    def test_policy_and_manual_partial_settlement(self):
        with self.h._served_app_browser(()) as (browser, base):
            people = self.h._get_json(base, "/api/people")
            person_id = people[0]["id"]
            item = self.h._post_json(base, "/api/admin/overview", {"pin": harness.PIN})["items"][0]
            self.h._seed_credit(base, person_id, 500, "Testguthaben", "seed")
            self.h._post_json(base, "/api/add-drink", {"person_id": person_id, "item_id": item["id"]})
            self.assertEqual(self.h._credit_state(base, person_id)["balance_cents"], 500)
            context = browser.new_context(service_workers="block")
            try:
                page, errors, _, _ = self.h._open_admin_without_worker(context, base)
                self.h._hold_sync(context)
                page.get_by_role("button", name="Guthaben", exact=True).first.click()
                expect(page.locator("[data-credit-auto-use]")).to_be_visible()
                page.locator("[data-credit-auto-use]").check()
                page.locator("[data-credit-policy-reason]").fill("Beim Kassensturz verwenden")
                with page.expect_response(
                    lambda r: r.url.endswith(CREDIT_PATH)
                    and r.request.post_data_json.get("action") == "configure_auto_use"
                ) as configured:
                    page.locator("[data-credit-policy-confirm]").click()
                self.assertTrue(configured.value.json()["auto_use_at_cashup"])
                expect(page.locator("[data-credit-pending]")).to_have_count(0)
                before = self.h._get_json(base, f"/api/kassa/person/{person_id}")
                page.locator("[data-credit-settle-amount]").fill("0,37")
                page.locator("[data-credit-settle-reason]").fill("Teilbetrag verrechnen")
                with page.expect_response(
                    lambda r: r.url.endswith(CREDIT_PATH) and r.request.post_data_json.get("action") == "settle"
                ) as settled:
                    page.locator("[data-credit-settle-confirm]").click()
                payload = settled.value.request.post_data_json
                self.assertEqual(payload["expected_revision"], before["revision"])
                self.assertEqual(payload["expected_balance_cents"], 500)
                self.assertEqual(payload["amount_cents"], 37)
                self.assertTrue(payload["confirmed"])
                self.assertTrue(payload["operation_id"])
                expect(page.locator("[data-credit-balance]")).to_have_text("Guthaben: € 4,63")
                entry = page.locator("[data-credit-entry]").filter(has_text="Verrechnung")
                expect(entry).to_have_count(1)
                expect(entry.locator("[data-credit-compensate]")).to_have_count(0)
                after = self.h._get_json(base, f"/api/kassa/person/{person_id}")
                self.assertEqual(round(after["total"] * 100), round(before["total"] * 100) - 37)
                self.assertEqual(errors, [])
            finally:
                context.close()

    def test_cashup_pagehide_invalidates_late_committed_response(self):
        with self.h._served_app_browser(()) as (browser, base):
            overview = self.h._post_json(base, "/api/admin/overview", {"pin": harness.PIN})
            self.h._post_json(
                base,
                "/api/add-drink",
                {"person_id": overview["people"][0]["id"], "item_id": overview["items"][0]["id"]},
            )
            context = browser.new_context(service_workers="block")
            try:
                page = self._member_page(context, base)
                page.evaluate("adminMode = true; adminPin = '1234'; updateAdminUi();")
                held = []
                context.route(base + "/api/admin/cashup", lambda route: held.append(route))
                page.locator("#cashupButton").click()
                page.locator("#actionConfirmButton").click()
                self.h._wait_until(page, lambda: len(held) == 1)
                committed = held[0].fetch()
                self.assertEqual(committed.status, 200)
                page.evaluate("window.dispatchEvent(new Event('pagehide'))")
                held[0].fulfill(response=committed)
                page.wait_for_timeout(150)
                self.assertIsNone(page.evaluate("pendingCashup"))
                expect(page.locator("#actionDialog")).not_to_be_visible()
                expect(page.locator("#actionBody")).to_have_text("")
            finally:
                context.close()

    def test_manual_record_uncertain_result_rejected_replay_and_lifecycle(self):
        for action, selector in (("fund_cash", "fund-cash"), ("fund_card", "fund-card"), ("payout_record", "payout")):
            with self.subTest(action=action), self.h._served_app_browser(()) as (browser, base):
                person_id = self.h._get_json(base, "/api/people")[0]["id"]
                self.h._seed_credit(base, person_id, 500, "Testguthaben", "seed")
                context = browser.new_context(service_workers="block")
                try:
                    page, errors, _, _ = self.h._open_admin_without_worker(context, base)
                    self.h._hold_sync(context)
                    page.get_by_role("button", name="Guthaben", exact=True).first.click()
                    held = []
                    context.route(
                        base + CREDIT_PATH,
                        lambda route: route.continue_()
                        if route.request.post_data_json.get("action") == "read"
                        else held.append(route),
                    )
                    page.locator(f"[data-credit-{selector}-amount]").fill("1,00")
                    page.locator(f"[data-credit-{selector}-reason]").fill("Manueller Test")
                    page.locator(f"[data-credit-{selector}-confirm]").click()
                    self.h._wait_until(page, lambda: len(held) == 1)
                    body = held[0].request.post_data
                    committed = held[0].fetch()
                    self.assertEqual(committed.status, 200)
                    # An otherwise well-formed ledger result cannot prove a
                    # manual operation without its action-specific flags.
                    result = committed.json()
                    result.pop("manual_record")
                    held[0].fulfill(status=200, json=result)
                    expect(page.locator("[data-credit-manual-confirm]")).to_have_count(3)
                    for button in page.locator("[data-credit-manual-confirm]").all():
                        expect(button).to_be_disabled()
                    page.get_by_role("button", name="Erneut senden (gleiche Vorgangs-ID)").click()
                    self.h._wait_until(page, lambda: len(held) == 2)
                    self.assertEqual(held[1].request.post_data, body)
                    held[1].fulfill(status=409, json={"detail": "Replay rejected"})
                    expect(page.locator("[data-credit-pending]")).to_have_count(1)
                    page.get_by_role("button", name="Erneut senden (gleiche Vorgangs-ID)").click()
                    self.h._wait_until(page, lambda: len(held) == 3)
                    self.assertEqual(held[2].request.post_data, body)
                    replay = held[2].fetch()
                    self.assertEqual(replay.json(), committed.json())
                    held[2].fulfill(response=replay)
                    expect(page.locator("[data-credit-pending]")).to_have_count(0)
                    self.assertEqual(len(self.h._credit_state(base, person_id)["entries"]), 2)
                    page.evaluate("window.dispatchEvent(new Event('pagehide'))")
                    expect(page.locator("[data-credit-editor]")).to_have_count(0)
                    self.assertEqual(errors, [])
                finally:
                    context.close()

    def test_manual_funding_and_payout_records_with_german_warnings(self):
        with self.h._served_app_browser((FUND_CASH_MARKER, FUND_CARD_MARKER, PAYOUT_MARKER)) as (browser, base):
            people = self.h._get_json(base, "/api/people")
            person_id = people[0]["id"]
            # Funding/payout records must never create or consume beverage debt.
            debt_before = self.h._get_json(base, f"/api/kassa/person/{person_id}")["total"]
            context = browser.new_context(service_workers="block")
            try:
                page, errors, console, bodies = self.h._open_admin_without_worker(context, base)
                self.h._hold_sync(context)
                dialogs = []
                page.on("dialog", lambda dialog: dialogs.append(dialog.message))
                page.get_by_role("button", name="Guthaben", exact=True).first.click()
                expect(page.locator("[data-credit-balance]")).to_have_text("Guthaben: € 0,00")

                # --- Cash deposit: confirmed, reason-bearing, positive cents. ---
                with page.expect_response(
                    lambda r: r.url.endswith(CREDIT_PATH) and r.request.post_data_json.get("action") == "fund_cash"
                ) as cash:
                    page.locator("[data-credit-fund-cash-amount]").fill("2,50")
                    page.locator("[data-credit-fund-cash-reason]").fill(FUND_CASH_MARKER)
                    page.locator("[data-credit-fund-cash-confirm]").click()
                payload = cash.value.request.post_data_json
                self.assertEqual(payload["person_id"], person_id)
                self.assertEqual(payload["amount_cents"], 250)
                self.assertEqual(payload["expected_balance_cents"], 0)
                self.assertTrue(payload["confirmed"])
                self.assertTrue(payload["operation_id"])
                cash_id = payload["operation_id"]
                self.assertEqual(cash.value.json()["balance_cents"], 250)
                self.assertEqual(cash.value.json()["manual_record"], True)
                expect(page.locator("[data-credit-balance]")).to_have_text("Guthaben: € 2,50")
                cash_entry = page.locator("[data-credit-entry]").filter(has_text=FUND_CASH_MARKER)
                expect(cash_entry).to_have_count(1)
                expect(cash_entry).to_contain_text("Barer Geldeingang")
                expect(cash_entry.locator("[data-credit-compensate]")).to_have_count(1)
                self.assertIn("Barer Geldeingang", dialogs[-1])
                self.assertIn("nur gebucht", dialogs[-1])

                # --- Manual card deposit: explicit no-provider-verification warning. ---
                with page.expect_response(
                    lambda r: r.url.endswith(CREDIT_PATH) and r.request.post_data_json.get("action") == "fund_card"
                ) as card:
                    page.locator("[data-credit-fund-card-amount]").fill("1,00")
                    page.locator("[data-credit-fund-card-reason]").fill(FUND_CARD_MARKER)
                    page.locator("[data-credit-fund-card-confirm]").click()
                payload = card.value.request.post_data_json
                self.assertEqual(payload["amount_cents"], 100)
                self.assertEqual(payload["expected_balance_cents"], 250)
                card_id = payload["operation_id"]
                card_body = card.value.json()
                self.assertEqual(card_body["balance_cents"], 350)
                self.assertIs(card_body["provider_verified"], False)
                expect(page.locator("[data-credit-balance]")).to_have_text("Guthaben: € 3,50")
                expect(page.locator("[data-credit-entry]").filter(has_text=FUND_CARD_MARKER)).to_contain_text(
                    "Karteneingang (manuell)"
                )
                self.assertIn("keine Verifikation", dialogs[-1])

                # --- Manual payout: positive API amount, ledger debit, no transfer. ---
                with page.expect_response(
                    lambda r: r.url.endswith(CREDIT_PATH) and r.request.post_data_json.get("action") == "payout_record"
                ) as payout:
                    page.locator("[data-credit-payout-amount]").fill("1,25")
                    page.locator("[data-credit-payout-reason]").fill(PAYOUT_MARKER)
                    page.locator("[data-credit-payout-confirm]").click()
                payload = payout.value.request.post_data_json
                self.assertEqual(payload["amount_cents"], 125)
                self.assertEqual(payload["expected_balance_cents"], 350)
                payout_id = payload["operation_id"]
                payout_body = payout.value.json()
                self.assertEqual(payout_body["balance_cents"], 225)
                self.assertIs(payout_body["transfer_executed"], False)
                expect(page.locator("[data-credit-balance]")).to_have_text("Guthaben: € 2,25")
                payout_entry = page.locator("[data-credit-entry]").filter(has_text=PAYOUT_MARKER)
                expect(payout_entry).to_contain_text("Auszahlung (manuell)")
                expect(payout_entry).to_contain_text("-€ 1,25")
                self.assertIn("keine automatische", dialogs[-1])

                # --- Distinct operation identities and mapped history entries. ---
                self.assertEqual(len({cash_id, card_id, payout_id}), 3)
                expect(page.locator("[data-credit-entry]")).to_have_count(3)
                state = self.h._credit_state(base, person_id)
                self.assertEqual(state["balance_cents"], 225)
                self.assertEqual([e["action"] for e in state["entries"]], ["fund_cash", "fund_card", "payout_record"])
                self.assertEqual([e["amount_cents"] for e in state["entries"]], [250, 100, -125])
                self.assertEqual(self.h._get_json(base, f"/api/kassa/person/{person_id}")["total"], debt_before)
                self.h._assert_no_credit_echo(errors, console, bodies, FUND_CASH_MARKER)
                self.h._assert_no_credit_echo(errors, console, bodies, FUND_CARD_MARKER)
                self.h._assert_no_credit_echo(errors, console, bodies, PAYOUT_MARKER)
            finally:
                context.close()


if __name__ == "__main__":
    unittest.main()
