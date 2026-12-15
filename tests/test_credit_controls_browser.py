"""Served Chromium privacy/stale/lost-response regressions for the DP-043
private admin credit journey.

Reuses the standard-checks browser harness pattern from
``scripts/browser_smoke.py`` and ``tests/test_browser_privacy.py``: a
disposable loopback-only uvicorn server plus headless Chromium. It drives the
real admin credit controls of the served UI against the existing credit API
and verifies:

* private balance/history reads rendered in German EUR with decimal comma,
  and explicit confirmed reason-bearing integer-cent adjustments with the
  expected balance and a durable operation ID,
* exact source-linked compensation through the served UI,
* that credit data never reaches localStorage, sessionStorage, CacheStorage,
  console messages, page errors, the server log, or any API response except
   the authorized credit endpoint and existing PIN-only financial audit history,
* delayed-response staleness: out-of-order credit reads for different members
  and a read pending across pagehide must never mount a stale or populated
  credit editor,
* lost-response safety: an uncertain adjustment retains its exact operation
  payload and ID for safe retry (changing visible inputs must not silently
  create another operation), and the backend replay returns the original
  balance so the UI refreshes the actual state,
* client-side and server-side validation rejection, and clearing of
   populated editors at member switch and all pending retry state at pagehide
   and logout (member switch preserves unresolved operation identity).

No provider, mail or off-origin network access is used; the disposable server
runs without SUMUP_/SMTP_ configuration.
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
CREDIT_PATH = "/api/admin/people/credit"
SYNC_PATH = "/api/sync-status"
CREDIT_HEADERS = {"Content-Type": "application/json", "Cache-Control": "no-store"}
ADJUST_MARKER = "DP043 UI Anpassung"
CORRECT_MARKER = "DP043 UI Korrektur"
STALE_MARKER = "DP043 UI Stale"
PAGEHIDE_MARKER = "DP043 UI PageHide"
LOST_MARKER = "DP043 UI Ungewiss"


class ServedCreditControlsBrowserTests(unittest.TestCase):
    def test_proxy_failure_after_commit_blocks_new_writes_and_replays_after_rerender(self):
        self._check_uncertain_response(502, "text/html", "Proxy response lost")

    def test_json_server_failure_after_commit_keeps_exact_operation(self):
        self._check_uncertain_response(503, "application/json", '{"detail":"Unavailable"}')

    def test_nonjson_success_after_commit_keeps_exact_operation(self):
        self._check_uncertain_response(200, "text/html", "Proxy success page")

    def test_logout_during_inflight_write_removes_private_state_before_reload(self):
        with self._served_app_browser((LOST_MARKER,)) as (browser, base):
            context = browser.new_context(service_workers="block")
            try:
                page, _, _, _ = self._open_admin_without_worker(context, base)
                self._hold_sync(context)
                page.evaluate("editCredit(overview.people[0].id, document.querySelector('.person-row'))")
                expect(page.locator("[data-credit-balance]")).to_be_visible()
                held = []
                context.route(
                    f"{base}{CREDIT_PATH}",
                    lambda route: route.continue_()
                    if route.request.post_data_json.get("action") == "read"
                    else held.append(route),
                )
                page.locator("[data-credit-amount]").fill("1,00")
                page.locator("[data-credit-reason]").fill(LOST_MARKER)
                page.locator("[data-credit-adjust-confirm]").click()
                self._wait_until(page, lambda: len(held) == 1)
                self.assertEqual(held[0].fetch().status, 200)
                page.evaluate("""() => window.addEventListener('pagehide', () => {
                    sessionStorage.setItem('__logoutCreditProbe', JSON.stringify({
                        pending: pendingCreditOperations.size,
                        dom: document.querySelectorAll('[data-credit-editor], [data-credit-pending]').length,
                    }));
                })""")
                page.get_by_role("button", name="Admin abmelden").click()
                expect(page.locator("#loginCard")).to_be_visible()
                held[0].abort()
                page.wait_for_timeout(150)
                self.assertEqual(
                    json.loads(page.evaluate("sessionStorage.getItem('__logoutCreditProbe')")), {"pending": 0, "dom": 0}
                )
                self.assertEqual(page.evaluate("pendingCreditOperations.size"), 0)
                expect(page.locator("[data-credit-editor], [data-credit-pending]")).to_have_count(0)
            finally:
                context.close()

    def _check_uncertain_response(self, status, content_type, body):
        with self._served_app_browser((LOST_MARKER,)) as (browser, base):
            context = browser.new_context(service_workers="block")
            try:
                page, errors, console, bodies = self._open_admin_without_worker(context, base)
                self._hold_sync(context)
                person_id = page.evaluate("overview.people[0].id")
                page.evaluate("editCredit(overview.people[0].id, document.querySelector('.person-row'))")
                expect(page.locator("[data-credit-balance]")).to_be_visible()
                held = []
                context.route(
                    f"{base}{CREDIT_PATH}",
                    lambda route: route.continue_()
                    if route.request.post_data_json.get("action") == "read"
                    else held.append(route),
                )
                page.locator("[data-credit-amount]").fill("7,50")
                page.locator("[data-credit-reason]").fill(LOST_MARKER)
                page.locator("[data-credit-adjust-confirm]").click()
                self._wait_until(page, lambda: len(held) == 1)
                payload = held[0].request.post_data_json
                self.assertEqual(held[0].fetch().status, 200)
                held[0].fulfill(status=status, content_type=content_type, body=body)
                expect(page.locator("[data-credit-pending]")).to_have_count(1)
                # Exercise the real revision-driven sync lifecycle as well as
                # direct rerender in the separate in-flight regression.
                context.unroute(f"**{SYNC_PATH}*")
                page.evaluate("checkSyncStatus({resyncOnChange:true})")
                expect(page.locator("[data-credit-pending]")).to_have_count(1)
                with page.expect_response(self._credit_read_response):
                    page.get_by_role("button", name="Guthaben", exact=True).first.click()
                expect(page.locator("[data-credit-adjust-confirm]")).to_be_disabled()
                expect(page.locator("[data-credit-compensate]")).to_be_disabled()
                # Another administrator changes the balance after the original commit.
                self._post_credit(
                    base,
                    {**payload, "operation_id": "external-change", "amount_cents": 100, "expected_balance_cents": 750},
                )
                page.get_by_role("button", name="Erneut senden (gleiche Vorgangs-ID)").click()
                self._wait_until(page, lambda: len(held) == 2)
                self.assertEqual(held[1].request.post_data_json, payload)
                replay = held[1].fetch()
                self.assertEqual(replay.json()["balance_cents"], 750)
                held[1].fulfill(response=replay)
                expect(page.locator("[data-credit-balance]")).to_have_text("Guthaben: € 8,50")
                expect(page.locator("[data-credit-pending]")).to_have_count(0)
                self.assertEqual(len(self._credit_state(base, person_id)["entries"]), 2)
                self._assert_no_credit_echo(errors, console, bodies, LOST_MARKER)
            finally:
                context.close()

    def test_inflight_rerender_and_late_pagehide_write_cannot_restore_pending_state(self):
        with self._served_app_browser((LOST_MARKER,)) as (browser, base):
            context = browser.new_context(service_workers="block")
            try:
                page, _, _, _ = self._open_admin_without_worker(context, base)
                self._hold_sync(context)
                page.evaluate("editCredit(overview.people[0].id, document.querySelector('.person-row'))")
                expect(page.locator("[data-credit-balance]")).to_be_visible()
                held = []
                context.route(
                    f"{base}{CREDIT_PATH}",
                    lambda route: route.continue_()
                    if route.request.post_data_json.get("action") == "read"
                    else held.append(route),
                )
                page.locator("[data-credit-amount]").fill("1,00")
                page.locator("[data-credit-reason]").fill(LOST_MARKER)
                page.locator("[data-credit-adjust-confirm]").click()
                self._wait_until(page, lambda: len(held) == 1)
                page.evaluate("renderPeople()")
                with page.expect_response(self._credit_read_response):
                    page.get_by_role("button", name="Guthaben", exact=True).first.click()
                expect(page.locator("[data-credit-adjust-confirm]")).to_be_disabled()
                expect(page.get_by_role("button", name="Erneut senden (gleiche Vorgangs-ID)")).to_be_disabled()
                # Programmatic double clicks must be guarded as well as DOM-disabled.
                page.evaluate(
                    "document.querySelector('[data-credit-adjust-confirm]').onclick(); retryPendingCredit(overview.people[0].id)"
                )
                self.assertEqual(len(held), 1)
                page.evaluate("window.dispatchEvent(new Event('pagehide'))")
                held[0].abort()
                page.wait_for_timeout(150)
                self.assertEqual(page.evaluate("pendingCreditOperations.size"), 0)
                expect(page.locator("[data-credit-pending], [data-credit-editor]")).to_have_count(0)
            finally:
                context.close()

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

    def test_served_chromium_private_credit_roundtrip_stays_out_of_browser_storage(self):
        with self._served_app_browser((ADJUST_MARKER, CORRECT_MARKER)) as (browser, base):
            self._run_roundtrip_checks(browser, base)
        print(
            "Browser credit privacy passed: served Chromium read/adjust/compensate in German "
            "EUR, confirmed integer-cent payload, no credit data in storage/console/log/public API, "
            "validation rejection and logout clearing."
        )

    def test_served_chromium_lost_response_retains_exact_operation_for_retry(self):
        with self._served_app_browser((LOST_MARKER,)) as (browser, base):
            self._run_lost_response_checks(browser, base)
        print(
            "Browser credit retry passed: served Chromium lost adjustment response retains the "
            "exact operation payload and ID; the replay refreshes the actual committed state."
        )

    def test_served_chromium_out_of_order_credit_reads_do_not_mount_stale_editor(self):
        with self._served_app_browser((STALE_MARKER,)) as (browser, base):
            self._run_stale_read_checks(browser, base)
        print(
            "Browser credit privacy passed: out-of-order credit reads leave only the newest "
            "editor mounted; the stale balance never reaches the DOM, storage, console or log."
        )

    def test_served_chromium_pagehide_clears_populated_credit_state(self):
        with self._served_app_browser((PAGEHIDE_MARKER,)) as (browser, base):
            self._run_pagehide_checks(browser, base)
        print(
            "Browser credit privacy passed: pagehide removes the populated credit editor, "
            "clears inputs and discards the pending retry payload; a late read mounts nothing."
        )

    @contextmanager
    def _served_app_browser(self, log_markers: tuple[str, ...]) -> Iterator[tuple[object, str]]:
        with tempfile.TemporaryDirectory(prefix="drink-pos-credit-controls-") as directory:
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
                raise RuntimeError("Disposable credit-controls server exited")
            try:
                with opener.open(base + "/health", timeout=1) as response:
                    assert response.status == 200
                return
            except (urllib.error.URLError, TimeoutError):
                if time.monotonic() >= deadline:
                    raise RuntimeError("Disposable credit-controls server did not become ready")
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

    def _hold_sync(self, context) -> list[object]:
        """Hold the admin 5s sync tick so committed credit writes cannot re-render
        the people list (and detach mounted editors) in the middle of a test."""
        held: list[object] = []
        context.route(f"**{SYNC_PATH}*", lambda route: held.append(route))
        return held

    def _release_sync(self, context, held: list[object], base: str) -> None:
        context.unroute(f"**{SYNC_PATH}*")
        revision = self._get_json(base, SYNC_PATH)["db_revision"]
        for route in held:
            route.fulfill(
                status=200,
                headers={"Content-Type": "application/json"},
                body=json.dumps({"status": "ok", "db_revision": revision}),
            )

    def _run_roundtrip_checks(self, browser, base: str) -> None:
        context = browser.new_context(viewport={"width": 1024, "height": 768}, service_workers="allow")
        try:
            page, errors, console, api_bodies = self._open_admin(context, base)
            sync_held = self._hold_sync(context)
            row = page.locator("#peopleList .person-row").first
            expect(row).to_be_visible()

            # --- Private read: zero balance, German EUR with decimal comma. ---
            with page.expect_response(self._credit_read_response) as initial:
                row.get_by_role("button", name="Guthaben", exact=True).click()
            person_id = initial.value.json()["person_id"]
            self.assertEqual(initial.value.headers["cache-control"], "no-store")
            self.assertEqual(initial.value.json()["balance_cents"], 0)
            balance = page.locator("[data-credit-balance]")
            expect(balance).to_have_text("Guthaben: € 0,00")
            expect(page.locator("[data-credit-entry]")).to_have_count(0)

            # The admin PIN proves the storage stores themselves are exercised
            # while the private credit data must stay out of every one of them.
            storage = self._storage_snapshot(page)
            self.assertEqual(storage["session"].get("drinkPosAdminPin"), PIN)
            self.assertIn("drink-pos-shell-v119", storage["cacheNames"])

            # --- Confirmed adjustment: integer cents, reason, durable ID, expected balance. ---
            with page.expect_response(self._credit_write_response) as saved:
                page.locator("[data-credit-amount]").fill("10,00")
                page.locator("[data-credit-reason]").fill(ADJUST_MARKER)
                page.locator("[data-credit-adjust-confirm]").click()
            payload1 = saved.value.request.post_data_json
            self.assertEqual(payload1["pin"], PIN)
            self.assertEqual(payload1["person_id"], person_id)
            self.assertEqual(payload1["action"], "adjust")
            self.assertEqual(payload1["amount_cents"], 1000)
            self.assertEqual(payload1["reason"], ADJUST_MARKER)
            self.assertTrue(payload1["operation_id"])
            self.assertEqual(payload1["expected_balance_cents"], 0)
            self.assertIs(payload1["confirmed"], True)
            self.assertEqual(saved.value.json()["balance_cents"], 1000)
            entry_id = saved.value.json()["entry_id"]
            expect(balance).to_have_text("Guthaben: € 10,00")
            entry = page.locator(f'[data-credit-entry][data-entry-id="{entry_id}"]')
            expect(entry).to_contain_text(ADJUST_MARKER)
            expect(entry).to_contain_text("Anpassung")

            # While the credit data is visible in the admin DOM, no browser
            # storage may retain it.
            storage = self._storage_snapshot(page)
            for store in (storage["local"], storage["session"]):
                for key, value in store.items():
                    self.assertNotIn(ADJUST_MARKER, key)
                    self.assertNotIn(ADJUST_MARKER, value)
            self._assert_cache_excludes(page, storage["cacheNames"], ADJUST_MARKER)

            # --- Exact compensation linked to the adjust entry. ---
            with page.expect_response(self._credit_write_response) as corrected:
                entry.get_by_role("button", name="Ausgleichen", exact=True).click()
                page.locator("[data-credit-correct-reason]").fill(CORRECT_MARKER)
                page.locator("[data-credit-correct-confirm]").click()
            payload2 = corrected.value.request.post_data_json
            self.assertEqual(payload2["action"], "correct")
            self.assertEqual(payload2["amount_cents"], -1000)
            self.assertEqual(payload2["reason"], CORRECT_MARKER)
            self.assertEqual(payload2["source_entry_id"], entry_id)
            self.assertNotEqual(payload2["operation_id"], payload1["operation_id"])
            self.assertEqual(payload2["expected_balance_cents"], 1000)
            self.assertEqual(corrected.value.json()["balance_cents"], 0)
            expect(balance).to_have_text("Guthaben: € 0,00")
            expect(page.locator("[data-credit-compensate]")).to_have_count(0)
            state = self._credit_state(base, person_id)
            self.assertEqual(state["balance_cents"], 0)
            self.assertEqual(len(state["entries"]), 2)

            # --- Server-side validation: insufficient balance is rejected and
            # leaves no uncertain retry state behind. ---
            with page.expect_response(self._credit_conflict_response) as rejected:
                page.locator("[data-credit-amount]").fill("-1,00")
                page.locator("[data-credit-reason]").fill("Ungültige Entnahme")
                page.locator("[data-credit-adjust-confirm]").click()
            self.assertIn("Guthaben", rejected.value.json()["detail"])
            expect(page.locator("[data-credit-pending]")).to_have_count(0)
            expect(balance).to_have_text("Guthaben: € 0,00")

            # --- Client-side validation sends no request at all. ---
            requests = []
            page.on("request", lambda request: requests.append(request.url))
            page.locator("[data-credit-amount]").fill("12,345")
            page.locator("[data-credit-reason]").fill("Keine Anfrage")
            page.locator("[data-credit-adjust-confirm]").click()
            page.wait_for_timeout(300)
            self.assertFalse(any(url.endswith(CREDIT_PATH) for url in requests))
            expect(page.locator("[data-credit-note]")).to_contain_text("Cent")

            # --- Logout clears a populated editor before the document goes away.
            # The reload's pagehide is the deterministic pre-teardown observation
            # point, so record the private DOM state there. ---
            self._release_sync(context, sync_held, base)
            with page.expect_response(self._credit_read_response):
                row.get_by_role("button", name="Guthaben", exact=True).click()
            expect(page.locator("[data-credit-entry]")).to_have_count(2)
            page.evaluate(
                """() => {
                    window.addEventListener('pagehide', () => {
                        sessionStorage.setItem('__creditPagehideProbe', JSON.stringify({
                            editors: document.querySelectorAll('[data-credit-editor]').length,
                            pendings: document.querySelectorAll('[data-credit-pending]').length,
                            values: [...document.querySelectorAll('[data-credit-amount], [data-credit-reason], [data-credit-correct-reason]')]
                                .map(el => el.value),
                        }));
                    });
                }"""
            )
            page.get_by_role("button", name="Admin abmelden").click()
            expect(page.locator("#loginCard")).to_be_visible()
            probe = json.loads(page.evaluate("() => sessionStorage.getItem('__creditPagehideProbe')") or "null")
            self.assertEqual(probe, {"editors": 0, "pendings": 0, "values": []})
            self.assertIsNone(page.evaluate("sessionStorage.getItem('drinkPosAdminPin')"))
            self.assertEqual(page.locator("[data-credit-editor]").count(), 0)
            self.assertNotIn(ADJUST_MARKER, page.content())
            self._assert_no_credit_echo(errors, console, api_bodies, ADJUST_MARKER)
            self._assert_no_credit_echo(errors, console, api_bodies, CORRECT_MARKER)
        finally:
            context.close()

    def _run_lost_response_checks(self, browser, base: str) -> None:
        context = browser.new_context(viewport={"width": 1024, "height": 768}, service_workers="allow")
        try:
            page, errors, console, api_bodies = self._open_admin(context, base)
            sync_held = self._hold_sync(context)
            row = page.locator("#peopleList .person-row").first
            with page.expect_response(self._credit_read_response) as initial:
                row.get_by_role("button", name="Guthaben", exact=True).click()
            person_id = initial.value.json()["person_id"]
            expect(page.locator("[data-credit-balance]")).to_have_text("Guthaben: € 0,00")

            # Hold the mutating write: the server commits, then the response is
            # lost on the wire.
            held: list[object] = []

            def _hold_credit(route):
                data = json.loads(route.request.post_data or "{}")
                if data.get("action") == "read":
                    route.continue_()
                else:
                    held.append(route)

            context.route(f"{base}{CREDIT_PATH}", _hold_credit)
            page.locator("[data-credit-amount]").fill("7,50")
            page.locator("[data-credit-reason]").fill(LOST_MARKER)
            page.locator("[data-credit-adjust-confirm]").click()
            self._wait_until(page, lambda: len(held) == 1)
            payload1 = json.loads(held[0].request.post_data)
            self.assertEqual(payload1["action"], "adjust")
            self.assertEqual(payload1["amount_cents"], 750)
            self.assertEqual(payload1["reason"], LOST_MARKER)
            self.assertEqual(payload1["expected_balance_cents"], 0)
            self.assertTrue(payload1["operation_id"])
            self.assertEqual(held[0].fetch().status, 200)
            held[0].abort()
            context.unroute(f"{base}{CREDIT_PATH}")

            # Uncertain state: the exact operation is retained for retry and is
            # visible next to the row, not silently re-created.
            self._wait_until(
                page,
                lambda: "ungewiss" in (page.locator("[data-credit-pending-message]").first.text_content() or ""),
            )
            # Changed visible inputs cannot replace the unresolved payload.
            page.locator("[data-credit-amount]").fill("9,99")
            page.locator("[data-credit-reason]").fill("Nicht erneut anwenden")
            with page.expect_response(self._credit_write_response) as retry:
                page.get_by_role("button", name="Erneut senden (gleiche Vorgangs-ID)").click()
            self.assertEqual(retry.value.request.post_data_json, payload1)

            # Backend replay returns the original balance; the UI refreshes the
            # actual committed state instead of a second, edited write.
            self.assertEqual(retry.value.json()["balance_cents"], 750)
            expect(page.locator("[data-credit-balance]")).to_have_text("Guthaben: € 7,50")
            expect(page.locator("[data-credit-pending]")).to_have_count(0)
            state = self._credit_state(base, person_id)
            self.assertEqual(state["balance_cents"], 750)
            self.assertEqual(len(state["entries"]), 1)
            self.assertEqual(state["entries"][0]["reason"], LOST_MARKER)
            replay = self._post_credit(base, payload1)
            self.assertEqual(replay["balance_cents"], 750)
            self.assertEqual(self._credit_state(base, person_id)["entries"], state["entries"])
            self._release_sync(context, sync_held, base)
            self._assert_no_credit_echo(errors, console, api_bodies, LOST_MARKER)
        finally:
            context.close()

    def _run_stale_read_checks(self, browser, base: str) -> None:
        context = browser.new_context(viewport={"width": 1024, "height": 768}, service_workers="allow")
        try:
            # Seed before the admin UI logs in: the page resyncs (and re-renders
            # the people list) whenever the DB revision changes on its 5s tick,
            # which would detach mounted editors out from under the assertions.
            overview = self._post_json(base, "/api/admin/overview", {"pin": PIN})
            person_ids = [person["id"] for person in overview["people"][:2]]
            first, second = person_ids
            seeded = self._seed_credit(base, first, 500, STALE_MARKER, "stale-seed")
            self.assertEqual(seeded["balance_cents"], 500)
            page, errors, console, api_bodies = self._open_admin(context, base)
            rows = page.locator("#peopleList .person-row")
            expect(rows.nth(1)).to_be_visible()
            held: list[object] = []

            def _hold_credit(route):
                data = json.loads(route.request.post_data or "{}")
                if data.get("action") == "read":
                    held.append(route)
                else:
                    route.continue_()

            context.route(f"{base}{CREDIT_PATH}", _hold_credit)
            rows.nth(0).get_by_role("button", name="Guthaben", exact=True).click()
            rows.nth(1).get_by_role("button", name="Guthaben", exact=True).click()
            self._wait_until(page, lambda: len(held) == 2)
            pending = {json.loads(route.request.post_data)["person_id"]: route for route in held}
            # The newer read (second member) resolves before the older one...
            pending[second].fulfill(
                status=200,
                headers=CREDIT_HEADERS,
                body=json.dumps({"person_id": second, "currency": "EUR", "balance_cents": 0, "entries": []}),
            )
            expect(page.locator("[data-credit-editor]")).to_have_count(1)
            # ...and the stale first-member response must not mount a second editor.
            pending[first].fulfill(
                status=200,
                headers=CREDIT_HEADERS,
                body=json.dumps(
                    {
                        "person_id": first,
                        "currency": "EUR",
                        "balance_cents": 500,
                        "entries": [
                            {
                                "id": 1,
                                "amount_cents": 500,
                                "balance_cents": 500,
                                "action": "adjust",
                                "reason": STALE_MARKER,
                                "operator": "sharedadmin",
                                "source_entry_id": None,
                                "created_at": "2026-12-14T12:00:00",
                            }
                        ],
                    }
                ),
            )
            expect(page.locator("[data-credit-editor]")).to_have_count(1)
            self.assertEqual(rows.nth(0).locator("[data-credit-editor]").count(), 0)
            self.assertEqual(rows.nth(1).locator("[data-credit-editor]").count(), 1)
            expect(page.locator("[data-credit-balance]")).to_have_text("Guthaben: € 0,00")
            self.assertNotIn(STALE_MARKER, page.locator("[data-credit-editor]").inner_text())
            context.unroute(f"{base}{CREDIT_PATH}")
            self._assert_no_credit_echo(errors, console, api_bodies, STALE_MARKER)
        finally:
            context.close()

    def _run_pagehide_checks(self, browser, base: str) -> None:
        context = browser.new_context(viewport={"width": 1024, "height": 768}, service_workers="allow")
        try:
            # Seed before the admin UI logs in (see the stale-read check).
            overview = self._post_json(base, "/api/admin/overview", {"pin": PIN})
            person_id = overview["people"][0]["id"]
            seeded = self._seed_credit(base, person_id, 500, PAGEHIDE_MARKER, "pagehide-seed")
            self.assertEqual(seeded["balance_cents"], 500)
            page, errors, console, api_bodies = self._open_admin(context, base)
            row = page.locator("#peopleList .person-row").first
            expect(row).to_be_visible()

            # A pending read followed by pagehide: the late response must not
            # repopulate the private inputs or mount an editor.
            held: list[object] = []

            def _hold_credit(route):
                data = json.loads(route.request.post_data or "{}")
                if data.get("action") == "read":
                    held.append(route)
                else:
                    route.continue_()

            context.route(f"{base}{CREDIT_PATH}", _hold_credit)
            row.get_by_role("button", name="Guthaben", exact=True).click()
            self._wait_until(page, lambda: len(held) == 1)
            page.evaluate("() => window.dispatchEvent(new Event('pagehide'))")
            held[0].fulfill(
                status=200,
                headers=CREDIT_HEADERS,
                body=json.dumps(
                    {
                        "person_id": person_id,
                        "currency": "EUR",
                        "balance_cents": 500,
                        "entries": [
                            {
                                "id": 1,
                                "amount_cents": 500,
                                "balance_cents": 500,
                                "action": "adjust",
                                "reason": PAGEHIDE_MARKER,
                                "operator": "sharedadmin",
                                "source_entry_id": None,
                                "created_at": "2026-12-14T12:00:00",
                            }
                        ],
                    }
                ),
            )
            expect(page.locator("[data-credit-editor]")).to_have_count(0)
            self.assertEqual(page.locator("[data-credit-amount]").count(), 0)
            self.assertEqual(page.locator("[data-credit-editor]").count(), 0)
            context.unroute(f"{base}{CREDIT_PATH}")

            # An already mounted editor with a populated balance plus an
            # uncertain pending operation is cleared by pagehide, including the
            # retained retry payload.
            with page.expect_response(self._credit_read_response):
                row.get_by_role("button", name="Guthaben", exact=True).click()
            expect(page.locator("[data-credit-balance]")).to_have_text("Guthaben: € 5,00")
            held_writes: list[object] = []

            def _hold_writes(route):
                data = json.loads(route.request.post_data or "{}")
                if data.get("action") == "read":
                    route.continue_()
                else:
                    held_writes.append(route)

            context.route(f"{base}{CREDIT_PATH}", _hold_writes)
            page.locator("[data-credit-amount]").fill("1,00")
            page.locator("[data-credit-reason]").fill(PAGEHIDE_MARKER)
            page.locator("[data-credit-adjust-confirm]").click()
            self._wait_until(page, lambda: len(held_writes) == 1)
            self.assertEqual(held_writes[0].fetch().status, 200)
            held_writes[0].abort()
            context.unroute(f"{base}{CREDIT_PATH}")
            self._wait_until(page, lambda: page.locator("[data-credit-pending]").count() == 1)
            page.evaluate("() => window.dispatchEvent(new Event('pagehide'))")
            expect(page.locator("[data-credit-editor]")).to_have_count(0)
            expect(page.locator("[data-credit-pending]")).to_have_count(0)
            self.assertEqual(page.locator("[data-credit-amount]").count(), 0)
            self.assertEqual(page.locator("[data-credit-editor]").count(), 0)
            self._assert_no_credit_echo(errors, console, api_bodies, PAGEHIDE_MARKER)
        finally:
            context.close()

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

    def _assert_no_credit_echo(
        self, errors: list[str], console: list[str], api_bodies: list[tuple[str, str]], marker: str
    ) -> None:
        self.assertEqual(errors, [])
        for text in console:
            self.assertNotIn(marker, text)
        for url, body in api_bodies:
            # Existing PIN-only financial audit history deliberately includes
            # credit reasons; this UI must not alter that immutable API contract.
            if url.endswith(CREDIT_PATH) or url.endswith("/api/admin/transactions/filter"):
                continue
            self.assertNotIn(marker, body)

    def _seed_credit(self, base: str, person_id: int, amount_cents: int, reason: str, operation_id: str) -> dict:
        return self._post_credit(
            base,
            {
                "pin": PIN,
                "person_id": person_id,
                "action": "adjust",
                "amount_cents": amount_cents,
                "reason": reason,
                "operation_id": operation_id,
                "expected_balance_cents": 0,
                "confirmed": True,
            },
        )

    def _credit_state(self, base: str, person_id: int) -> dict:
        return self._post_credit(base, {"pin": PIN, "person_id": person_id, "action": "read"})

    def _post_credit(self, base: str, payload: dict) -> dict:
        return self._post_json(base, CREDIT_PATH, payload)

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

    def _get_json(self, base: str, path: str) -> dict:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(base + path, timeout=10) as response:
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

    def _credit_read_response(self, response) -> bool:
        return response.url.endswith(CREDIT_PATH) and response.status == 200

    def _credit_write_response(self, response) -> bool:
        return response.url.endswith(CREDIT_PATH) and response.status == 200

    def _credit_conflict_response(self, response) -> bool:
        return response.url.endswith(CREDIT_PATH) and response.status == 409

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
