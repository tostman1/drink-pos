"""Served Chromium regressions for the DP-044 private individual/bulk
MANUAL_NO_LINK reminder preview and explicit synthetic confirmation
journey (RL-15).

Reuses the standard-checks browser harness pattern from
``scripts/browser_smoke.py``, ``tests/test_browser_privacy.py`` and
``tests/test_credit_controls_browser.py``: a disposable loopback-only
uvicorn server plus headless Chromium. It drives the real admin
reminder controls of the served UI against the existing
``/api/admin/reminders/synthetic`` endpoint ONLY and verifies:

* an individual row button and a bulk control over the currently
  filtered members with an explicit selection count (bounded 1..100),
* server-frozen exact EUR amounts and per-recipient eligibility
  (ELIGIBLE / NO_DEBT / MISSING_CONTACT) in the preview, with warnings
  for missing contact and no debt,
* explicit per-recipient simulated outcomes and an explicit confirm()
  before any confirm request; the confirm carries a fresh immutable
  operation ID distinct from the preview's,
* unmistakable simulation wording: the fixed
  "Simulation – kein E-Mail-Versand" banner, automation OFF, no links
  and no delivered/versendet claim anywhere in the DOM,
* that contact addresses never reach localStorage, sessionStorage,
  CacheStorage, console messages, page errors, the server log or any
  API response,
* stale-debt rejection: a debt change after the preview froze makes the
  confirm fail definitively and the UI requires a NEW preview,
* lost-response safety: an uncertain preview or confirm response keeps
  the exact operation payload/key for a safe replay (byte-identical
  body), blocks every new operation meanwhile, and the replay returns
  the durable server result exactly once,
* pagehide and logout invalidate a pending reminder operation and clear
  the dialog and pending state before a late response can mount stale
  data; a sync re-render neither duplicates the dialog nor retries.

No provider, mail, scheduler or off-origin network access is used; the
disposable server runs without SUMUP_/SMTP_ configuration.
"""

import json
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PIN = "1234"
REMINDER_PATH = "/api/admin/reminders/synthetic"
SYNC_PATH = "/api/sync-status"
ADD_DRINK_PATH = "/api/add-drink"
CONTACT_PATH = "/api/admin/people/contact"
PEOPLE_CREATE_PATH = "/api/admin/people/create"
REMINDER_HEADERS = {"Content-Type": "application/json", "Cache-Control": "no-store"}
BANNER = "Simulation – kein E-Mail-Versand"
REPLAY_BUTTON = "Erneut senden (gleiche Vorgangs-ID)"
ELIGIBLE_MARKER = "ReminderProbe@example.org"
NODEBT_MARKER = "SecondReminderProbe@example.org"
STALE_MARKER = "StaleDebtProbe@example.org"
LOST_PREVIEW_MARKER = "LostPreviewProbe@example.org"
LOST_CONFIRM_MARKER = "LostConfirmProbe@example.org"
PAGEHIDE_MARKER = "ReminderPageHideProbe@example.org"


class ServedReminderControlsBrowserTests(unittest.TestCase):
    @contextmanager
    def _served_app_browser(self, log_markers: tuple[str, ...]) -> Iterator[tuple[object, str]]:
        with tempfile.TemporaryDirectory(prefix="drink-pos-reminder-controls-") as directory:
            from scripts.standard_checks import test_environment

            environment = test_environment(Path(directory))
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            base = f"http://127.0.0.1:{port}"
            # Drain a pipe rather than an inherited log file handle. Windows subprocess
            # descendants can otherwise retain that file past TemporaryDirectory cleanup.
            lines: list[str] = []
            with subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                    "--workers",
                    "1",
                ],
                cwd=ROOT,
                env=environment,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
            ) as server:
                assert server.stdout is not None
                reader = threading.Thread(target=lambda: lines.extend(server.stdout), daemon=True)
                reader.start()
                try:
                    self._wait_ready(base, server)
                    with sync_playwright() as playwright:
                        browser = playwright.chromium.launch(headless=True)
                        try:
                            yield browser, base
                        finally:
                            browser.close()
                    server_log = "".join(lines)
                    for marker in log_markers:
                        self.assertNotIn(marker, server_log)
                except Exception:
                    print("".join(lines))
                    raise
                finally:
                    server.terminate()
                    try:
                        server.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        server.kill()
                        server.wait(timeout=5)
                    reader.join(timeout=5)

    @staticmethod
    def _wait_ready(base: str, server: subprocess.Popen) -> None:
        deadline = time.monotonic() + 30
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        while True:
            if server.poll() is not None:
                raise RuntimeError("Disposable reminder-controls server exited")
            try:
                with opener.open(base + "/health", timeout=1) as response:
                    assert response.status == 200
                return
            except (urllib.error.URLError, TimeoutError):
                if time.monotonic() >= deadline:
                    raise RuntimeError("Disposable reminder-controls server did not become ready")
                time.sleep(0.2)

    def _open_admin(self, context, base: str) -> tuple[object, list[str], list[str], list[tuple[str, str]]]:
        """Register the loopback-only routing, load the admin UI and log in as admin."""
        errors: list[str] = []
        console: list[str] = []
        api_bodies: list[tuple[str, str]] = []
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: console.append(message.text))
        page.on("response", lambda response: api_bodies.append((response.url, self._api_body(response))))
        page.on("dialog", lambda dialog: dialog.accept())
        context.route(
            "**/*",
            lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort(),
        )
        page.goto(base + "/admin")
        page.evaluate("async () => { await navigator.serviceWorker.ready; }")
        expect(page.locator("#loginCard")).to_be_visible()
        page.locator("#pinInput").fill(PIN)
        with page.expect_response(
            lambda response: response.url.endswith("/api/admin-login") and response.status == 200
        ):
            page.get_by_role("button", name="Einloggen", exact=True).click()
        expect(page.locator("#adminContent")).to_be_visible()
        expect(page.locator("#loginCard")).not_to_be_visible()
        # Wait for the overview the login call loads; callers read `overview` directly.
        expect(page.locator("#peopleList .person-row").first).to_be_visible()
        return page, errors, console, api_bodies

    def _open_admin_without_worker(self, context, base):
        # The owned original helper also checks real worker cache privacy. These
        # safety tests block workers and reuse the same login without waiting on one.
        page = context.new_page()
        errors, console, bodies = [], [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: console.append(message.text))
        page.on("response", lambda response: bodies.append((response.url, self._api_body(response))))
        page.on("dialog", lambda dialog: dialog.accept())
        context.route(
            "**/*", lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort()
        )
        page.goto(base + "/admin")
        page.locator("#pinInput").fill(PIN)
        page.get_by_role("button", name="Einloggen", exact=True).click()
        expect(page.locator("#peopleList .person-row").first).to_be_visible()
        return page, errors, console, bodies

    def _hold_sync(self, context) -> list[object]:
        """Hold the admin 5s sync tick so committed writes cannot re-render the
        people list (and detach mounted dialogs) in the middle of a test."""
        held: list[object] = []
        context.route(f"**{SYNC_PATH}*", lambda route: held.append(route))
        return held

    def _hold_reminder_writes(self, context, base: str, held: list[object]) -> None:
        context.route(
            f"{base}{REMINDER_PATH}",
            lambda route: route.continue_()
            if route.request.post_data_json.get("action") == "read"
            else held.append(route),
        )

    def test_served_chromium_individual_reminder_simulation_roundtrip_stays_out_of_storage(self):
        with self._served_app_browser((ELIGIBLE_MARKER,)) as (browser, base):
            self._run_individual_roundtrip_checks(browser, base)
        print(
            "Browser reminder privacy passed: served Chromium individual simulation preview/confirm "
            "with exact amount and eligibility, explicit confirmation, readable history by ID, "
            "no contact data in storage/console/log/API, no delivery claim."
        )

    def test_served_chromium_bulk_reminder_missing_contact_and_no_debt_outcomes(self):
        with self._served_app_browser((ELIGIBLE_MARKER, NODEBT_MARKER)) as (browser, base):
            self._run_bulk_outcome_checks(browser, base)
        print(
            "Browser reminder bulk passed: served Chromium bulk preview over the currently "
            "filtered members shows the explicit selection count, exact amounts and "
            "MISSING_CONTACT/NO_DEBT warnings; only ELIGIBLE recipients receive explicit outcomes."
        )

    def test_served_chromium_stale_debt_rejects_confirm_and_requires_new_preview(self):
        with self._served_app_browser((STALE_MARKER,)) as (browser, base):
            self._run_stale_debt_checks(browser, base)
        print(
            "Browser reminder drift passed: a debt change after the frozen preview makes the "
            "confirm fail definitively; the stale preview is never silently mutated and a "
            "new preview shows the current debt."
        )

    def test_served_chromium_lost_preview_response_retains_exact_key_and_blocks_new_operations(self):
        with self._served_app_browser((LOST_PREVIEW_MARKER,)) as (browser, base):
            self._run_lost_preview_checks(browser, base)
        print(
            "Browser reminder replay passed: a lost preview response retains the exact "
            "operation payload, blocks new operations and replays byte-identically to the "
            "durable preview; the rerender neither duplicates nor auto-retries."
        )

    def test_served_chromium_lost_confirm_response_replays_durable_result_once(self):
        with self._served_app_browser((LOST_CONFIRM_MARKER,)) as (browser, base):
            self._run_lost_confirm_checks(browser, base)
        print(
            "Browser reminder confirm replay passed: a lost confirm response keeps the exact "
            "key and replays it; the durable result is committed exactly once."
        )

    def test_served_chromium_pagehide_and_logout_invalidate_late_reminder_responses(self):
        with self._served_app_browser((PAGEHIDE_MARKER,)) as (browser, base):
            self._run_pagehide_logout_checks(browser, base)
        print(
            "Browser reminder lifecycle passed: pagehide and logout clear the reminder dialog "
            "and pending state; late preview responses mount nothing and reach no storage."
        )

    def test_served_chromium_invalid_contact_preview_is_readable_and_not_uncertain(self):
        with self._served_app_browser(()) as (browser, base):
            person_id = self._first_person(base)
            self._seed_debt(base, person_id, 1)
            context = browser.new_context(service_workers="block")
            try:
                page, errors, _, _ = self._open_admin_without_worker(context, base)
                self._hold_sync(context)

                def invalid_contact_preview(route):
                    response = route.fetch()
                    view = response.json()
                    # Exercise the existing server eligibility contract, including
                    # legacy invalid contacts that the current contact editor rejects.
                    view["recipients"][0]["eligibility"] = "INVALID_CONTACT"
                    route.fulfill(response=response, json=view)

                context.route("**" + REMINDER_PATH, invalid_contact_preview)
                page.locator("#peopleList .person-row").first.get_by_role(
                    "button", name="Erinnerung", exact=True
                ).click()
                page.get_by_role("button", name="Vorschau erstellen", exact=True).click()
                expect(page.locator("[data-reminder-eligibility]")).to_have_text("Ungültige E-Mail hinterlegt")
                expect(page.locator("[data-reminder-pending]")).to_have_count(0)
                expect(page.locator("[data-reminder-outcome]")).to_have_count(0)
                expect(page.get_by_role("button", name="Simulation bestätigen", exact=True)).to_be_disabled()
                self.assertEqual(errors, [])
            finally:
                context.close()

    def _run_individual_roundtrip_checks(self, browser, base: str) -> None:
        context = browser.new_context(viewport={"width": 1024, "height": 768}, service_workers="allow")
        try:
            # Seed debt and a private contact before the admin UI exists so the
            # contact response itself is never observed by the page.
            self._set_contact(base, self._first_person(base), ELIGIBLE_MARKER)
            self._seed_debt(base, self._first_person(base), 2)
            page, errors, console, api_bodies = self._open_admin(context, base)
            self._hold_sync(context)
            row = page.locator("#peopleList .person-row").first
            person_id = int(row.get_attribute("data-person-id"))

            row.get_by_role("button", name="Erinnerung", exact=True).click()
            expect(page.locator("[data-reminder-banner]")).to_contain_text(BANNER)
            expect(page.locator("[data-reminder-selection]")).to_contain_text("1 Name ausgewählt")
            # No delivery affordance, no link, automation off.
            self.assertNotIn("<a ", page.locator("[data-reminder-dialog]").inner_html().lower())
            expect(page.locator("[data-reminder-policy]")).to_contain_text("Automatische Erinnerungen sind aus")

            with page.expect_response(self._reminder_ok_response) as preview_response:
                page.get_by_role("button", name="Vorschau erstellen", exact=True).click()
            payload = preview_response.value.request.post_data_json
            self.assertEqual(set(payload), {"action", "pin", "operation_id", "member_ids", "mode"})
            self.assertEqual(payload["action"], "preview")
            self.assertEqual(payload["pin"], PIN)
            self.assertEqual(payload["member_ids"], [person_id])
            self.assertEqual(payload["mode"], "MANUAL_NO_LINK")
            self.assertTrue(payload["operation_id"])
            view = preview_response.value.json()
            self.assertEqual(view["preview_id"], payload["operation_id"])
            self.assertIs(view["automation_enabled"], False)
            self.assertIs(view["synthetic"], True)
            self.assertIs(view["real_delivery"], False)
            self.assertIs(view["confirmed"], False)
            self.assertEqual(
                view["recipients"],
                [{"member_id": person_id, "amount_cents": 200, "currency": "EUR", "eligibility": "ELIGIBLE"}],
            )
            expect(page.locator("[data-reminder-recipient]")).to_have_count(1)
            expect(page.locator("[data-reminder-amount]")).to_have_text("€ 2,00")
            expect(page.locator("[data-reminder-eligibility]")).to_have_text("Erinnerung möglich")

            # The admin PIN proves the storage stores are exercised while the
            # private contact must stay out of every one of them.
            storage = self._storage_snapshot(page)
            self.assertEqual(storage["session"].get("drinkPosAdminPin"), PIN)
            self.assertIn("drink-pos-shell-v116", storage["cacheNames"])
            for store in (storage["local"], storage["session"]):
                for key, value in store.items():
                    self.assertNotIn(ELIGIBLE_MARKER, key)
                    self.assertNotIn(ELIGIBLE_MARKER, value)
            self._assert_cache_excludes(page, storage["cacheNames"], ELIGIBLE_MARKER)

            # Explicit per-recipient simulated outcome, then explicit confirmation.
            page.locator("[data-reminder-outcome]").select_option("SIMULATED_SUCCESS")
            with page.expect_response(self._reminder_ok_response) as confirm_response:
                page.get_by_role("button", name="Simulation bestätigen", exact=True).click()
            confirm_payload = confirm_response.value.request.post_data_json
            self.assertEqual(
                set(confirm_payload),
                {"action", "pin", "operation_id", "preview_id", "confirmed", "synthetic_outcomes"},
            )
            self.assertEqual(confirm_payload["action"], "confirm")
            self.assertEqual(confirm_payload["pin"], PIN)
            self.assertEqual(confirm_payload["preview_id"], payload["operation_id"])
            self.assertIs(confirm_payload["confirmed"], True)
            self.assertNotEqual(confirm_payload["operation_id"], payload["operation_id"])
            self.assertEqual(confirm_payload["synthetic_outcomes"], {str(person_id): "SIMULATED_SUCCESS"})
            confirm_view = confirm_response.value.json()
            self.assertIs(confirm_view["confirmed"], True)
            self.assertEqual(len(confirm_view["attempts"]), 1)
            self.assertEqual(confirm_view["attempts"][0]["member_id"], person_id)
            self.assertEqual(confirm_view["attempts"][0]["status"], "SIMULATED_SUCCESS")

            expect(page.locator("[data-reminder-result]")).to_contain_text("keine E-Mail gesendet")
            expect(page.locator("[data-reminder-attempt]")).to_have_count(1)
            expect(page.locator("[data-reminder-attempt]")).to_contain_text("Simuliert: Erfolg")
            content = page.content().lower()
            for word in ("versendet", "versandt", "zugestellt", "delivered"):
                self.assertNotIn(word, content)

            # Readable history with a durable read-by-ID of the confirmed preview.
            expect(page.locator("[data-reminder-history-entry]")).to_have_count(1)
            with page.expect_response(self._reminder_ok_response) as read_response:
                page.get_by_role("button", name="Vorgang laden", exact=True).click()
            self.assertEqual(
                read_response.value.request.post_data_json,
                {"action": "read", "pin": PIN, "preview_id": payload["operation_id"]},
            )
            self.assertIs(read_response.value.json()["confirmed"], True)
            expect(page.locator("[data-reminder-pending]")).to_have_count(0)
            page.get_by_role("button", name="Schließen", exact=True).click()
            expect(page.locator("[data-reminder-dialog]")).to_have_count(0)
            self._assert_no_reminder_echo(errors, console, api_bodies, (ELIGIBLE_MARKER,))
        finally:
            context.close()

    def _run_bulk_outcome_checks(self, browser, base: str) -> None:
        context = browser.new_context(viewport={"width": 1024, "height": 768}, service_workers="allow")
        try:
            alpha = self._create_person(base, "Sim", "Alpha")
            beta = self._create_person(base, "Sim", "Beta")
            gamma = self._create_person(base, "Sim", "Gamma")
            self._set_contact(base, alpha, ELIGIBLE_MARKER)
            self._seed_debt(base, alpha, 1)
            self._seed_debt(base, beta, 1)
            self._set_contact(base, gamma, NODEBT_MARKER)
            page, errors, console, api_bodies = self._open_admin(context, base)
            self._hold_sync(context)
            page.locator("#peopleSearch").fill("sim")
            rows = page.locator("#peopleList .person-row")
            expect(rows).to_have_count(3)
            filtered_ids = [int(row.get_attribute("data-person-id")) for row in rows.all()]
            self.assertEqual(filtered_ids, [alpha, beta, gamma])

            page.get_by_role("button", name="Erinnerungen (Simulation)", exact=True).click()
            expect(page.locator("[data-reminder-banner]")).to_contain_text(BANNER)
            expect(page.locator("[data-reminder-selection]")).to_contain_text("3 Namen ausgewählt")

            with page.expect_response(self._reminder_ok_response) as preview_response:
                page.get_by_role("button", name="Vorschau erstellen", exact=True).click()
            payload = preview_response.value.request.post_data_json
            self.assertEqual(payload["member_ids"], filtered_ids)
            self.assertEqual(payload["mode"], "MANUAL_NO_LINK")
            view = preview_response.value.json()
            self.assertEqual(
                view["recipients"],
                [
                    {"member_id": alpha, "amount_cents": 100, "currency": "EUR", "eligibility": "ELIGIBLE"},
                    {"member_id": beta, "amount_cents": 100, "currency": "EUR", "eligibility": "MISSING_CONTACT"},
                    {"member_id": gamma, "amount_cents": 0, "currency": "EUR", "eligibility": "NO_DEBT"},
                ],
            )
            expect(page.locator("[data-reminder-recipient]")).to_have_count(3)
            self.assertEqual(
                [locator.text_content() for locator in page.locator("[data-reminder-amount]").all()],
                ["€ 1,00", "€ 1,00", "€ 0,00"],
            )
            self.assertEqual(
                [locator.text_content() for locator in page.locator("[data-reminder-eligibility]").all()],
                ["Erinnerung möglich", "Keine E-Mail hinterlegt", "Keine offenen Posten"],
            )
            # Only the ELIGIBLE recipient receives an outcome selection.
            expect(page.locator("[data-reminder-outcome]")).to_have_count(1)
            self.assertEqual(page.locator("[data-reminder-outcome]").get_attribute("data-member-id"), str(alpha))

            page.locator("[data-reminder-outcome]").select_option("SIMULATED_FAILURE")
            with page.expect_response(self._reminder_ok_response) as confirm_response:
                page.get_by_role("button", name="Simulation bestätigen", exact=True).click()
            confirm_payload = confirm_response.value.request.post_data_json
            self.assertEqual(confirm_payload["synthetic_outcomes"], {str(alpha): "SIMULATED_FAILURE"})
            self.assertNotEqual(confirm_payload["operation_id"], payload["operation_id"])
            expect(page.locator("[data-reminder-attempt]")).to_have_count(1)
            expect(page.locator("[data-reminder-attempt]")).to_contain_text("Simuliert: Fehlschlag")
            expect(page.locator("[data-reminder-result]")).to_contain_text("keine E-Mail gesendet")
            storage = self._storage_snapshot(page)
            for store in (storage["local"], storage["session"]):
                for key, value in store.items():
                    for marker in (ELIGIBLE_MARKER, NODEBT_MARKER):
                        self.assertNotIn(marker, key)
                        self.assertNotIn(marker, value)
            self._assert_no_reminder_echo(errors, console, api_bodies, (ELIGIBLE_MARKER, NODEBT_MARKER))
        finally:
            context.close()

    def _run_stale_debt_checks(self, browser, base: str) -> None:
        context = browser.new_context(service_workers="block")
        try:
            person_id = self._first_person(base)
            self._set_contact(base, person_id, STALE_MARKER)
            self._seed_debt(base, person_id, 1)
            page, errors, console, api_bodies = self._open_admin_without_worker(context, base)
            self._hold_sync(context)
            page.locator("#peopleList .person-row").first.get_by_role("button", name="Erinnerung", exact=True).click()
            with page.expect_response(self._reminder_ok_response) as preview_response:
                page.get_by_role("button", name="Vorschau erstellen", exact=True).click()
            payload = preview_response.value.request.post_data_json
            self.assertEqual(preview_response.value.json()["recipients"][0]["amount_cents"], 100)
            expect(page.locator("[data-reminder-amount]")).to_have_text("€ 1,00")

            # Another administrator books further debt after the preview froze.
            self._seed_debt(base, person_id, 1)
            page.locator("[data-reminder-outcome]").select_option("SIMULATED_SUCCESS")
            with page.expect_response(self._reminder_error_response) as rejected:
                page.get_by_role("button", name="Simulation bestätigen", exact=True).click()
            self.assertEqual(rejected.value.status, 400)
            self.assertIn("Vorschau prüfen", rejected.value.json()["detail"])
            expect(page.locator("[data-reminder-note]")).to_contain_text("Vorschau prüfen")
            expect(page.locator("[data-reminder-pending]")).to_have_count(0)
            expect(page.get_by_role("button", name="Simulation bestätigen")).to_be_disabled()

            # A NEW preview is required and shows the current debt.
            with page.expect_response(self._reminder_ok_response) as new_preview:
                page.get_by_role("button", name="Vorschau erstellen", exact=True).click()
            new_payload = new_preview.value.request.post_data_json
            self.assertEqual(new_payload["action"], "preview")
            self.assertNotEqual(new_payload["operation_id"], payload["operation_id"])
            self.assertEqual(new_preview.value.json()["recipients"][0]["amount_cents"], 200)
            expect(page.locator("[data-reminder-amount]")).to_have_text("€ 2,00")
            self._assert_no_reminder_echo(errors, console, api_bodies, (STALE_MARKER,))
        finally:
            context.close()

    def _run_lost_preview_checks(self, browser, base: str) -> None:
        context = browser.new_context(service_workers="block")
        try:
            first = self._first_person(base)
            second = self._second_person(base)
            self._set_contact(base, first, LOST_PREVIEW_MARKER)
            self._seed_debt(base, first, 1)
            self._seed_debt(base, second, 1)
            page, errors, console, api_bodies = self._open_admin_without_worker(context, base)
            self._hold_sync(context)
            rows = page.locator("#peopleList .person-row")
            rows.first.get_by_role("button", name="Erinnerung", exact=True).click()
            expect(page.locator("[data-reminder-dialog]")).to_have_count(1)
            held: list[object] = []
            self._hold_reminder_writes(context, base, held)
            page.get_by_role("button", name="Vorschau erstellen", exact=True).click()
            self._wait_until(page, lambda: len(held) == 1)
            original = held[0].request.post_data_json
            original_body = held[0].request.post_data
            expect(rows.nth(1).get_by_role("button", name="Erinnerung", exact=True)).to_be_disabled()
            expect(page.get_by_role("button", name="Erinnerungen (Simulation)", exact=True)).to_be_disabled()
            page.evaluate("startReminderPreview(); startReminderConfirm(); openBulkReminderDialog()")
            self.assertEqual(len(held), 1)
            self.assertEqual(held[0].fetch().status, 200)  # server committed the preview
            held[0].fulfill(status=502, content_type="text/html", body="Proxy response lost")
            expect(page.locator("[data-reminder-pending]")).to_have_count(1)
            expect(page.locator("[data-reminder-pending-message]")).to_contain_text("ungewiss")

            # New operations are blocked while the key is unresolved: DOM buttons
            # are disabled and programmatic entry points must not fetch either.
            requests: list[str] = []
            page.on("request", lambda request: requests.append(request.url))
            rows.nth(1).get_by_role("button", name="Erinnerung", exact=True).evaluate("button => button.onclick()")
            page.get_by_role("button", name="Erinnerungen (Simulation)", exact=True).evaluate(
                "button => button.onclick()"
            )
            page.evaluate(
                "startReminderPreview(); openBulkReminderDialog(); "
                "openReminderDialog([overview.people[1].id]); startReminderConfirm()"
            )
            page.wait_for_timeout(300)
            self.assertEqual(len(held), 1)
            self.assertFalse(any(url.endswith(REMINDER_PATH) for url in requests))

            # A sync re-render neither duplicates the dialog nor auto-retries.
            page.evaluate("renderPeople()")
            expect(page.locator("[data-reminder-pending]")).to_have_count(1)
            expect(page.locator("[data-reminder-dialog]")).to_have_count(1)
            self.assertEqual(len(held), 1)

            # The explicit replay sends the byte-identical original body.
            page.get_by_role("button", name=REPLAY_BUTTON, exact=True).click()
            self._wait_until(page, lambda: len(held) == 2)
            self.assertEqual(held[1].request.post_data_json, original)
            self.assertEqual(held[1].request.post_data, original_body)
            replay = held[1].fetch()
            self.assertEqual(replay.status, 200)
            self.assertEqual(replay.json()["preview_id"], original["operation_id"])
            held[1].fulfill(response=replay)
            expect(page.locator("[data-reminder-pending]")).to_have_count(0)
            expect(page.locator("[data-reminder-recipient]")).to_have_count(1)
            self.assertEqual(len(held), 2)  # no automatic retry or new operation
            context.unroute(f"{base}{REMINDER_PATH}")
            self._assert_no_reminder_echo(errors, console, api_bodies, (LOST_PREVIEW_MARKER,))
        finally:
            context.close()

    def _run_lost_confirm_checks(self, browser, base: str) -> None:
        context = browser.new_context(service_workers="block")
        try:
            person_id = self._first_person(base)
            self._set_contact(base, person_id, LOST_CONFIRM_MARKER)
            self._seed_debt(base, person_id, 1)
            page, errors, console, api_bodies = self._open_admin_without_worker(context, base)
            self._hold_sync(context)
            page.locator("#peopleList .person-row").first.get_by_role("button", name="Erinnerung", exact=True).click()
            with page.expect_response(self._reminder_ok_response):
                page.get_by_role("button", name="Vorschau erstellen", exact=True).click()
            expect(page.locator("[data-reminder-outcome]")).to_have_count(1)
            held: list[object] = []
            self._hold_reminder_writes(context, base, held)
            page.locator("[data-reminder-outcome]").select_option("SIMULATED_SUCCESS")
            page.get_by_role("button", name="Simulation bestätigen", exact=True).click()
            self._wait_until(page, lambda: len(held) == 1)
            original = held[0].request.post_data_json
            original_body = held[0].request.post_data
            self.assertEqual(original["action"], "confirm")
            self.assertEqual(held[0].fetch().status, 200)  # server committed the confirm
            held[0].fulfill(status=503, content_type="application/json", body='{"detail":"Unavailable"}')
            expect(page.locator("[data-reminder-pending]")).to_have_count(1)

            # New operations stay blocked while the confirm key is unresolved.
            page.evaluate("startReminderPreview(); startReminderConfirm(); openBulkReminderDialog()")
            self.assertEqual(len(held), 1)

            page.get_by_role("button", name=REPLAY_BUTTON, exact=True).click()
            self._wait_until(page, lambda: len(held) == 2)
            self.assertEqual(held[1].request.post_data_json, original)
            self.assertEqual(held[1].request.post_data, original_body)
            # A rejected replay cannot disprove the original committed confirmation.
            held[1].fulfill(status=400, content_type="application/json", body='{"detail":"Proxy rejection"}')
            expect(page.locator("[data-reminder-pending]")).to_have_count(1)
            expect(page.get_by_role("button", name=REPLAY_BUTTON, exact=True)).to_be_enabled()
            page.get_by_role("button", name=REPLAY_BUTTON, exact=True).click()
            self._wait_until(page, lambda: len(held) == 3)
            self.assertEqual(held[2].request.post_data, original_body)
            replay = held[2].fetch()
            body = replay.json()
            self.assertIs(body["confirmed"], True)
            self.assertEqual(len(body["attempts"]), 1)
            held[2].fulfill(response=replay)
            expect(page.locator("[data-reminder-attempt]")).to_have_count(1)
            expect(page.locator("[data-reminder-pending]")).to_have_count(0)
            context.unroute(f"{base}{REMINDER_PATH}")

            # Durability: the replayed confirm committed exactly one attempt.
            status, view = self._post_reminder_status(
                base, {"action": "read", "pin": PIN, "preview_id": original["preview_id"]}
            )
            self.assertEqual(status, 200)
            self.assertIs(view["confirmed"], True)
            self.assertEqual(len(view["attempts"]), 1)
            self._assert_no_reminder_echo(errors, console, api_bodies, (LOST_CONFIRM_MARKER,))
        finally:
            context.close()

    def _run_pagehide_logout_checks(self, browser, base: str) -> None:
        context = browser.new_context(service_workers="block")
        try:
            person_id = self._first_person(base)
            self._set_contact(base, person_id, PAGEHIDE_MARKER)
            self._seed_debt(base, person_id, 1)
            page, errors, console, api_bodies = self._open_admin_without_worker(context, base)
            self._hold_sync(context)

            # pagehide with a pending preview: the late response must not mount.
            page.evaluate("openReminderDialog([overview.people[0].id])")
            expect(page.locator("[data-reminder-dialog]")).to_have_count(1)
            held: list[object] = []
            self._hold_reminder_writes(context, base, held)
            page.get_by_role("button", name="Vorschau erstellen", exact=True).click()
            self._wait_until(page, lambda: len(held) == 1)
            preview_payload = held[0].request.post_data_json
            page.evaluate("window.dispatchEvent(new Event('pagehide'))")
            self.assertIsNone(page.evaluate("reminderPending"))
            expect(page.locator("[data-reminder-dialog]")).to_have_count(0)
            held[0].fulfill(
                status=200,
                headers=REMINDER_HEADERS,
                body=json.dumps(self._preview_view(preview_payload["operation_id"], person_id)),
            )
            page.wait_for_timeout(200)
            self.assertIsNone(page.evaluate("reminderPending"))
            expect(page.locator("[data-reminder-dialog]")).to_have_count(0)

            # logout with a pending preview: state is cleared before the reload.
            page.evaluate("openReminderDialog([overview.people[0].id])")
            self._wait_until(page, lambda: page.locator("[data-reminder-dialog]").count() == 1)
            page.get_by_role("button", name="Vorschau erstellen", exact=True).click()
            self._wait_until(page, lambda: len(held) == 2)
            page.evaluate(
                """() => window.addEventListener('pagehide', () => {
                    sessionStorage.setItem('__reminderLogoutProbe', JSON.stringify({
                        pending: reminderPending === null ? 0 : 1,
                        dom: document.querySelectorAll('[data-reminder-dialog]').length,
                    }));
                })"""
            )
            page.get_by_role("button", name="Admin abmelden").click()
            expect(page.locator("#loginCard")).to_be_visible()
            self.assertEqual(
                json.loads(page.evaluate("sessionStorage.getItem('__reminderLogoutProbe')")),
                {"pending": 0, "dom": 0},
            )
            held[1].abort()
            page.wait_for_timeout(150)
            self.assertIsNone(page.evaluate("reminderPending"))
            expect(page.locator("[data-reminder-dialog]")).to_have_count(0)
            self.assertNotIn(PAGEHIDE_MARKER, page.content())
            self._assert_no_reminder_echo(errors, console, api_bodies, (PAGEHIDE_MARKER,))
        finally:
            context.close()

    @staticmethod
    def _preview_view(preview_id: str, member_id: int) -> dict:
        return {
            "preview_id": preview_id,
            "mode": "MANUAL_NO_LINK",
            "automation_enabled": False,
            "synthetic": True,
            "real_delivery": False,
            "cooldown_seconds": 86400,
            "cooldown_policy": "SYNTHETIC_TECHNICAL_ONLY",
            "created_at": "2026-12-14T12:00:00+00:00",
            "confirmed": False,
            "recipients": [{"member_id": member_id, "amount_cents": 100, "currency": "EUR", "eligibility": "ELIGIBLE"}],
            "attempts": [],
        }

    def _storage_snapshot(self, page) -> dict:
        return page.evaluate(
            """async () => {
                const grab = (store) => {
                    const out = {};
                    for (const key of Object.keys(store)) out[key] = store.getItem(key);
                    return out;
                };
                return { local: grab(localStorage), session: grab(sessionStorage), cacheNames: await caches.keys() };
            }"""
        )

    def _assert_cache_excludes(self, page, cache_names: list[str], marker: str) -> None:
        for cache_name in cache_names:
            entries = page.evaluate(
                """async (name) => {
                    const cache = await caches.open(name);
                    const texts = [];
                    for (const request of await cache.keys()) {
                        texts.push(request.url);
                        texts.push(await (await cache.match(request)).text());
                    }
                    return texts;
                }""",
                cache_name,
            )
            for text in entries:
                self.assertNotIn(marker, text)

    def _assert_no_reminder_echo(
        self, errors: list[str], console: list[str], api_bodies: list[tuple[str, str]], markers: tuple[str, ...]
    ) -> None:
        self.assertEqual(errors, [])
        for text in console:
            for marker in markers:
                self.assertNotIn(marker, text)
        for url, body in api_bodies:
            for marker in markers:
                self.assertNotIn(marker, body)

    def _first_person(self, base: str) -> int:
        return self._post_json(base, "/api/admin/overview", {"pin": PIN})["people"][0]["id"]

    def _second_person(self, base: str) -> int:
        return self._post_json(base, "/api/admin/overview", {"pin": PIN})["people"][1]["id"]

    def _create_person(self, base: str, first_name: str, last_name: str) -> int:
        response = self._post_json(
            base, PEOPLE_CREATE_PATH, {"pin": PIN, "first_name": first_name, "last_name": last_name}
        )
        return response["id"]

    def _set_contact(self, base: str, person_id: int, email: str) -> None:
        self._post_json(base, CONTACT_PATH, {"pin": PIN, "person_id": person_id, "email": email})

    def _seed_debt(self, base: str, person_id: int, count: int) -> None:
        for _ in range(count):
            self._post_json(base, ADD_DRINK_PATH, {"person_id": person_id, "drink": "Limo"})

    def _post_reminder_status(self, base: str, payload: dict) -> tuple[int, dict]:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        request = urllib.request.Request(
            base + REMINDER_PATH,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with opener.open(request, timeout=10) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8"))

    def _post_json(self, base: str, path: str, payload: dict) -> dict:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        request = urllib.request.Request(
            base + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(request, timeout=10) as response:
            self.assertEqual(response.status, 200)
            return json.loads(response.read().decode("utf-8"))

    def _wait_until(self, page, condition: Callable[[], bool], timeout: float = 15.0) -> None:
        deadline = time.monotonic() + timeout
        while not condition():
            if time.monotonic() >= deadline:
                raise AssertionError("Timed out waiting for a deterministic test condition")
            # Dispatch synchronous Playwright route callbacks while waiting;
            # sleeping Python alone can starve the event that satisfies this wait.
            page.wait_for_timeout(50)

    def _reminder_ok_response(self, response) -> bool:
        return response.url.endswith(REMINDER_PATH) and response.status == 200

    def _reminder_error_response(self, response) -> bool:
        return response.url.endswith(REMINDER_PATH) and response.status == 400

    @staticmethod
    def _api_body(response) -> str:
        if "/api/" not in response.url:
            return ""
        try:
            return response.text()
        except Exception:
            return ""


if __name__ == "__main__":
    unittest.main()
