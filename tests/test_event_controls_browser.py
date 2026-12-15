"""Served Chromium regressions for the DP-046 minimal admin event controls.

Reuses the standard-checks browser harness pattern from
``scripts/browser_smoke.py`` and ``tests/test_browser_privacy.py``: a disposable
loopback-only uvicorn server plus headless Chromium. It drives the real
"Veranstaltung beenden" dialog of the served UI and verifies:

* source-linked integer drink-quantity adjustments with reason, expected source
  revision and durable per-action operation IDs (an uncertain failed attempt is
  retried with the same operation ID and applied exactly once),
* preserved original bookings next to the effective quantity projection,
* additive manual positions with description/unit, positive decimal quantity and
  canonical unit price (``manual:<id>`` keys, no truncation),
* the overall fixed-EUR versus percentage discount selector with a
  server-authoritative preview before close,
* rejection of invalid input without creating requests, and
* preserved invoice options and close behavior (server final total, CSV).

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
EVENT_NAME = "DP046 UI-Pruefung"
ADJUST_PATH = "/api/admin/event/adjust-quantity"
MANUAL_PATH = "/api/admin/event/manual-position"
PREVIEW_PATH = "/api/admin/event/preview-end"
END_PATH = "/api/admin/event/end"
ACTIVE_PATH = "/api/event/active"


class ServedEventControlsBrowserTests(unittest.TestCase):
    def test_served_chromium_dp046_event_controls_roundtrip(self):
        with self._served_app_browser(()) as (browser, base):
            self._run_event_controls_checks(browser, base)
        print(
            "Browser event controls passed: served Chromium adjustment/manual/fixed-EUR "
            "preview roundtrip, durable operation-ID retry, invalid rejection and close."
        )

    @contextmanager
    def _served_app_browser(self, log_markers: tuple[str, ...]) -> Iterator[tuple[object, str]]:
        with tempfile.TemporaryDirectory(prefix="drink-pos-event-controls-") as directory:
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
                raise RuntimeError("Disposable event-controls server exited")
            try:
                with opener.open(base + "/health", timeout=1) as response:
                    assert response.status == 200
                return
            except (urllib.error.URLError, TimeoutError):
                if time.monotonic() >= deadline:
                    raise RuntimeError("Disposable event-controls server did not become ready")
                time.sleep(0.2)

    def _run_event_controls_checks(self, browser, base: str) -> None:
        context = browser.new_context(viewport={"width": 1200, "height": 900}, service_workers="allow")
        try:
            errors: list[str] = []
            console_errors: list[str] = []
            page = context.new_page()
            page.on("dialog", lambda dialog: dialog.accept(PIN))
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on(
                "console",
                lambda message: console_errors.append(message.text) if message.type == "error" else None,
            )
            page.goto(base + "/")
            page.evaluate("async () => { await navigator.serviceWorker.ready; }")
            expect(page.locator(".person-row").first).to_be_visible()

            # Loopback-only routing; intercept the two mutating admin endpoints.
            adjust_behavior = ["hold"]
            held_adjust: list[object] = []

            def _hold_adjust(route):
                held_adjust.append(route)
                if adjust_behavior[0] == "auto":
                    route.continue_()

            held_manual: list[object] = []
            manual_behavior = ["hold"]

            def _hold_manual(route):
                held_manual.append(route)
                if manual_behavior[0] == "auto":
                    route.continue_()

            context.route(
                "**/*",
                lambda route: route.continue_() if route.request.url.startswith(base + "/") else route.abort(),
            )
            context.route(base + ADJUST_PATH, _hold_adjust)
            context.route(base + MANUAL_PATH, _hold_manual)

            page.locator("#adminButton").click()
            expect(page.locator("#eventModeButton")).to_be_visible()
            with page.expect_response(
                lambda response: response.url.endswith("/api/admin/event/start") and response.status == 200
            ):
                page.locator("#eventModeButton").click()
                page.locator("#eventStartName").fill(EVENT_NAME)
                page.locator("#actionConfirmButton").click()
            expect(page.locator("#eventModeView")).to_be_visible()

            # Each add is an immutable source, not an aggregate. Seed one source
            # with quantity 2; keep the next booking on the actual UI path.
            first_item_id = page.evaluate("userItems[0].id")
            seeded = context.request.post(
                base + "/api/event/add-drink",
                data={"item_id": first_item_id, "event_id": 1, "quantity": 2},
            )
            self.assertEqual(seeded.status, 200)
            with page.expect_response(
                lambda response: response.url.endswith("/api/event/add-drink") and response.status == 200
            ):
                page.locator(".event-drink-tile").nth(1).locator(".event-add-button").click()

            page.locator("#adminButton").click()
            expect(page.locator("#eventModeButton")).to_be_visible()
            with page.expect_response(lambda response: response.url.endswith(PREVIEW_PATH) and response.status == 200):
                page.locator("#eventModeButton").click()
            expect(page.locator("#actionDialog")).to_be_visible()
            self.assertEqual(page.locator("#actionTitle").text_content(), "Veranstaltung beenden")

            # --- Initial server preview: 2x 2.50 + 1x 1.80 = 6.80 EUR. ---
            expect(page.locator("#eventEndSubtotal")).to_have_text("€ 6,80")
            expect(page.locator("#eventEndFinal")).to_have_text("€ 6,80")
            row1 = page.locator('[data-event-end-line][data-line-id="1"]')
            row2 = page.locator('[data-event-end-line][data-line-id="2"]')
            expect(row1).to_have_attribute("data-revision", "0")
            expect(row1.locator("td").nth(1)).to_have_text("2")
            expect(row1.locator("td").nth(2)).to_have_text("€ 2,50")
            expect(row1.locator("td").nth(3)).to_have_text("€ 5,00")
            expect(row2.locator("td").nth(1)).to_have_text("1")

            # --- Source-linked integer adjustment with reason and durable
            # per-action operation ID. The first attempt fails with an unknown
            # outcome (aborted on the wire); the retry must reuse the ID. ---
            adjust1 = page.locator('[data-adjust-row][data-adjust-line-id="1"]')
            expect(adjust1).to_be_visible()
            adjust1.locator("[data-adjust-qty]").fill("5")
            adjust1.locator("[data-adjust-reason]").fill("DP046 UI Korrektur")
            adjust1.locator("[data-adjust-button]").click()
            self._wait_until(page, lambda: len(held_adjust) == 1)
            payload1 = json.loads(held_adjust[0].request.post_data)
            self.assertEqual(payload1["event_id"], 1)
            self.assertEqual(payload1["line_id"], 1)
            self.assertEqual(payload1["quantity"], 5)
            self.assertEqual(payload1["expected_revision"], 0)
            self.assertEqual(payload1["reason"], "DP046 UI Korrektur")
            self.assertTrue(payload1["operation_id"])
            # Commit on the server, then lose the response. Retry must replay
            # the stored receipt, even after the operator edits visible inputs.
            self.assertEqual(held_adjust[0].fetch().status, 200)
            held_adjust[0].abort()
            self._wait_until(
                page,
                lambda: "Offline" in (page.locator("#eventEndNotice").text_content() or ""),
            )
            # Changed visible inputs cannot replace the unresolved payload.
            adjust_behavior[0] = "auto"
            adjust1.locator("[data-adjust-qty]").fill("7")
            adjust1.locator("[data-adjust-reason]").fill("Nicht erneut anwenden")
            adjust1.locator("[data-adjust-button]").click()
            self._wait_until(page, lambda: len(held_adjust) == 2)
            payload2 = json.loads(held_adjust[1].request.post_data)
            self.assertEqual(payload2, payload1)
            expect(row1).to_have_attribute("data-revision", "1", timeout=20000)

            # Original booking preserved; effective projection updated.
            line1 = self._active_line(base, 1)
            self.assertEqual(line1["original_quantity"], 2)
            self.assertEqual(line1["quantity"], 5)
            self.assertEqual(line1["revision"], 1)
            expect(row1.locator("td").nth(1)).to_contain_text("5")
            expect(row1.locator("td").nth(1)).to_contain_text("2")

            # Durable replay: the same request returns the stored receipt and
            # must not apply the adjustment a second time.
            replay = context.request.post(base + ADJUST_PATH, data=payload1)
            self.assertEqual(replay.status, 200)
            self.assertEqual(replay.json()["line"]["quantity"], 5)
            self.assertEqual(replay.json()["line"]["revision"], 1)
            line1 = self._active_line(base, 1)
            self.assertEqual(line1["quantity"], 5)
            self.assertEqual(line1["revision"], 1)

            # --- Entered line discounts survive the next mutation's re-render. ---
            page.locator('[data-event-end-line][data-line-id="1"] [data-event-line-discount]').fill("10,00")
            page.locator('[data-event-end-line][data-line-id="2"] [data-event-line-discount]').fill("5,00")
            adjust2 = page.locator('[data-adjust-row][data-adjust-line-id="2"]')
            adjust2.locator("[data-adjust-qty]").fill("0")
            adjust2.locator("[data-adjust-reason]").fill("DP046 Position geleert")
            adjust_behavior[0] = "hold"
            adjust2.locator("[data-adjust-button]").click()
            self._wait_until(page, lambda: len(held_adjust) == 3)
            zero_payload = json.loads(held_adjust[2].request.post_data)
            self.assertEqual(held_adjust[2].fetch().status, 200)
            held_adjust[2].abort()
            self._wait_until(page, lambda: "Offline" in (page.locator("#eventEndNotice").text_content() or ""))
            # Even a programmatic refresh must not remove the only exact-retry
            # control when the committed source disappeared from the projection.
            page.evaluate("async () => { await previewEventEnd(); }")
            expect(adjust2.locator("[data-adjust-button]")).to_be_visible()
            expect(page.locator("#eventEndPreviewButton")).to_be_disabled()
            expect(page.locator("#actionConfirmButton")).to_be_disabled()
            adjust_behavior[0] = "auto"
            with page.expect_response(
                lambda response: response.url.endswith(ADJUST_PATH) and response.status == 200
            ) as adjust2_response:
                adjust2.locator("[data-adjust-button]").click()
            payload_second = adjust2_response.value.request.post_data_json
            self.assertEqual(payload_second, zero_payload)
            self.assertEqual(payload_second["line_id"], 2)
            self.assertEqual(payload_second["quantity"], 0)
            self.assertEqual(payload_second["expected_revision"], 0)
            self.assertNotEqual(payload_second["operation_id"], payload1["operation_id"])
            # The emptied line leaves the invoice; its entered discount is
            # explicitly removed with a warning instead of being silently kept.
            expect(page.locator('[data-event-end-line][data-line-id="2"]')).to_have_count(0)
            notice = page.locator("#eventEndNotice").text_content() or ""
            self.assertIn("Bier klein", notice)
            self.assertIn("nicht mehr vorhanden", notice)
            self.assertEqual(
                page.locator('[data-event-end-line][data-line-id="1"] [data-event-line-discount]').input_value(),
                "10,00",
            )

            # --- Additive manual position: manual:<id> key, decimal quantity and
            # unit, canonical price without truncation. ---
            page.locator("#eventManualDescription").fill("Catering")
            page.locator("#eventManualUnit").fill("Stk")
            page.locator("#eventManualQuantity").fill("2,5")
            page.locator("#eventManualPrice").fill("12,345")
            page.locator("#eventManualAdd").click()
            self._wait_until(page, lambda: len(held_manual) == 1)
            original_manual = json.loads(held_manual[0].request.post_data)
            self.assertEqual(held_manual[0].fetch().status, 200)
            held_manual[0].abort()
            self._wait_until(
                page,
                lambda: "Offline" in (page.locator("#eventEndNotice").text_content() or ""),
            )
            page.locator("#eventManualQuantity").fill("99")
            manual_behavior[0] = "auto"
            with page.expect_response(
                lambda response: response.url.endswith(MANUAL_PATH) and response.status == 200
            ) as manual_response:
                page.locator("#eventManualAdd").click()
            manual_payload = manual_response.value.request.post_data_json
            self.assertEqual(manual_payload, original_manual)
            self.assertEqual(manual_payload["event_id"], 1)
            self.assertEqual(manual_payload["description"], "Catering")
            self.assertEqual(manual_payload["unit"], "Stk")
            self.assertEqual(manual_payload["quantity"], "2,5")
            self.assertEqual(manual_payload["unit_price_eur"], "12,345")
            self.assertTrue(manual_payload["operation_id"])
            manual_row = page.locator('[data-event-end-line][data-line-id="manual:1"]')
            expect(manual_row).to_be_visible()
            expect(manual_row).to_have_attribute("data-subtotal", "30.86")
            expect(manual_row.locator("td").nth(1)).to_have_text("2,5 Stk")
            expect(manual_row.locator("td").nth(2)).to_have_text("€ 12,345")
            expect(manual_row.locator("td").nth(3)).to_have_text("€ 30,86")

            # Percentage and fixed selectors use mutually exclusive server fields.
            page.locator("#eventTotalDiscount").fill("10,00")
            with page.expect_response(
                lambda response: response.url.endswith(PREVIEW_PATH) and response.status == 200
            ) as percent_preview:
                page.locator("#eventEndPreviewButton").click()
            self.assertEqual(percent_preview.value.request.post_data_json["total_discount_percent"], 10)
            self.assertIsNone(percent_preview.value.request.post_data_json["total_discount_eur"])
            self.assertEqual(percent_preview.value.json()["event"]["final_total_eur"], 37.9)
            expect(page.locator("#eventEndFinal")).to_have_text("€ 37,90")

            # --- Overall fixed-EUR discount with server-authoritative preview.
            # Subtotal 12.50 + 30.86 = 43.36; line discount 1.25; fixed 1.00.
            page.locator("#eventTotalDiscountKindFixed").check()
            page.locator("#eventTotalDiscountEur").fill("1,00")
            with page.expect_response(
                lambda response: response.url.endswith(PREVIEW_PATH) and response.status == 200
            ) as preview:
                page.locator("#eventEndPreviewButton").click()
            preview_payload = preview.value.request.post_data_json
            self.assertEqual(preview_payload["total_discount_percent"], 0)
            self.assertEqual(preview_payload["total_discount_eur"], "1,00")
            self.assertEqual(preview_payload["line_discounts"], {"1": 10.0})
            preview_event = preview.value.json()["event"]
            self.assertEqual(preview_event["total_discount_kind"], "fixed")
            self.assertEqual(preview_event["subtotal_eur"], 43.36)
            self.assertEqual(preview_event["discount_total_eur"], 2.25)
            self.assertEqual(preview_event["final_total_eur"], 41.11)
            expect(page.locator("#eventEndSubtotal")).to_have_text("€ 43,36")
            expect(page.locator("#eventEndDiscounts")).to_have_text("- € 2,25")
            expect(page.locator("#eventEndFinal")).to_have_text("€ 41,11")
            expect(page.locator("#eventEndPreviewSource")).to_contain_text("serverseitig")
            expect(row1.locator("[data-event-line-total]")).to_have_text("€ 11,25")

            # --- Invalid input is rejected without creating a request. ---
            page.locator("#eventManualQuantity").fill("0")
            page.locator("#eventManualAdd").click()
            self._wait_until(
                page,
                lambda: "positiv" in (page.locator("#eventEndNotice").text_content() or ""),
            )
            self.assertEqual(len(held_manual), 2)
            adjust1b = page.locator('[data-adjust-row][data-adjust-line-id="1"]')
            adjust1b.locator("[data-adjust-qty]").fill("2,5")
            adjust1b.locator("[data-adjust-reason]").fill("Ungültige Menge")
            adjust1b.locator("[data-adjust-button]").click()
            self._wait_until(
                page,
                lambda: "ganze Zahl" in (page.locator("#eventEndNotice").text_content() or ""),
            )
            self.assertEqual(len(held_adjust), 4)

            # Fixed total discount above the sum: the server preview fails closed
            # and the event stays ACTIVE; stale server sums stay visible.
            page.locator("#eventTotalDiscountEur").fill("999,99")
            with page.expect_response(
                lambda response: response.url.endswith(PREVIEW_PATH) and response.status == 400
            ) as bad_preview:
                page.locator("#eventEndPreviewButton").click()
            self.assertIn("überschreiten", bad_preview.value.json()["detail"])
            expect(page.locator("#eventEndFinal")).to_have_text("€ 41,11")
            self.assertIsNotNone(self._get_json(base, ACTIVE_PATH)["event"])
            page.locator("#eventTotalDiscountEur").fill("1,00")

            # --- Preserved invoice options and close behavior. ---
            expect(page.locator("#eventCreateInvoice")).to_be_attached()
            self.assertFalse(page.locator("#eventCreateInvoice").is_checked())
            expect(page.locator("#eventEmailInvoice")).to_be_attached()
            expect(page.locator("#eventInvoiceQr")).to_be_attached()
            # A changed/rejected preview cannot silently be refreshed by Confirm.
            page.locator("#actionConfirmButton").click()
            expect(page.locator("#actionDialog")).to_be_visible()
            self.assertIsNotNone(self._get_json(base, ACTIVE_PATH)["event"])
            with page.expect_response(
                lambda response: response.url.endswith(PREVIEW_PATH) and response.status == 200
            ) as confirmed_preview:
                page.locator("#eventEndPreviewButton").click()
            # Another operator appends even a zero-priced manual position after
            # this preview. Confirm must send the old token, not silently preview.
            concurrent = context.request.post(
                base + MANUAL_PATH,
                data={
                    "pin": PIN,
                    "event_id": 1,
                    "description": "Parallel",
                    "unit": "Stk",
                    "quantity": "1",
                    "unit_price_eur": "0",
                    "operation_id": "concurrent-manual",
                },
            )
            self.assertEqual(concurrent.status, 200)
            with page.expect_response(
                lambda response: response.url.endswith(END_PATH) and response.status == 409
            ) as stale_end:
                page.locator("#actionConfirmButton").click()
            self.assertEqual(
                stale_end.value.request.post_data_json["expected_revision"], confirmed_preview.value.json()["revision"]
            )
            expect(page.locator("#actionDialog")).to_be_visible()
            self.assertEqual(self._get_json(base, ACTIVE_PATH)["event"]["status"], "ACTIVE")
            with page.expect_response(
                lambda response: response.url.endswith(PREVIEW_PATH) and response.status == 200
            ) as confirmed_preview:
                page.locator("#eventEndPreviewButton").click()
            with page.expect_response(
                lambda response: response.url.endswith(END_PATH) and response.status == 200
            ) as end:
                page.locator("#actionConfirmButton").click()
            end_payload = end.value.request.post_data_json
            self.assertEqual(end_payload["expected_event_id"], confirmed_preview.value.json()["event"]["id"])
            self.assertEqual(end_payload["expected_revision"], confirmed_preview.value.json()["revision"])
            self.assertEqual(end_payload["total_discount_percent"], 0)
            self.assertEqual(end_payload["total_discount_eur"], "1,00")
            self.assertEqual(end_payload["line_discounts"], {"1": 10.0})
            self.assertFalse(end_payload["create_invoice"])
            self.assertFalse(end_payload["email_invoice"])
            end_event = end.value.json()["event"]
            self.assertEqual(end_event["final_total_eur"], 41.11)
            csv_path = end.value.json()["artifacts"]["csv_path"]
            self.assertTrue(csv_path)
            csv_text = Path(csv_path).read_text(encoding="utf-8-sig")
            self.assertIn("Manuell: Catering [Stk]", csv_text)
            self.assertIn("30.86", csv_text)
            self.assertIn("41.11", csv_text)
            self.assertIsNone(self._get_json(base, ACTIVE_PATH)["event"])
            expect(page.locator("#actionDialog")).to_be_hidden()
            self.assertEqual(errors, [])
            # A replacement event must not be adopted by the still-open dialog,
            # including through its explicit Refresh action.
            replacement_start = context.request.post(
                base + "/api/admin/event/start", data={"pin": PIN, "name": "Erstes Folgeevent"}
            )
            self.assertEqual(replacement_start.status, 200)
            original_dialog_event_id = replacement_start.json()["event"]["id"]
            page.evaluate("async () => { adminMode = true; adminPin = '1234'; await openEndEventDialog(); }")
            expect(page.locator("#actionDialog")).to_be_visible()
            replacement_close = context.request.post(base + END_PATH, data={"pin": PIN})
            self.assertEqual(replacement_close.status, 200)
            replacement_start = context.request.post(
                base + "/api/admin/event/start", data={"pin": PIN, "name": "Zweites Folgeevent"}
            )
            self.assertEqual(replacement_start.status, 200)
            page.locator("#eventEndPreviewButton").click()
            expect(page.locator("#eventEndNotice")).to_contain_text("Veranstaltung geändert")
            page.locator("#eventManualDescription").fill("Nicht ins Folgeevent")
            page.locator("#eventManualUnit").fill("Stk")
            page.locator("#eventManualQuantity").fill("1")
            page.locator("#eventManualPrice").fill("5")
            with page.expect_response(lambda response: response.url.endswith(MANUAL_PATH)) as rejected_manual:
                page.locator("#eventManualAdd").click()
            self.assertEqual(rejected_manual.value.status, 400)
            self.assertEqual(rejected_manual.value.request.post_data_json["event_id"], original_dialog_event_id)
            self.assertEqual(self._get_json(base, ACTIVE_PATH)["event"]["lines"], [])
            page.locator("#actionConfirmButton").click()
            expect(page.locator("#actionDialog")).to_be_visible()
            self.assertEqual(self._get_json(base, ACTIVE_PATH)["event"]["id"], replacement_start.json()["event"]["id"])
            # Chromium reports the three deliberately lost mutation responses
            # and rejected preview. No other console errors are expected.
            self.assertCountEqual(
                console_errors,
                [
                    "Failed to load resource: net::ERR_FAILED",
                    "Failed to load resource: net::ERR_FAILED",
                    "Failed to load resource: net::ERR_FAILED",
                    "Failed to load resource: the server responded with a status of 400 (Bad Request)",
                    "Failed to load resource: the server responded with a status of 409 (Conflict)",
                    "Failed to load resource: the server responded with a status of 400 (Bad Request)",
                ],
            )
            cache_names = page.evaluate("async () => (await caches.keys())")
            self.assertIn("drink-pos-shell-v117", cache_names)
        finally:
            context.close()

    def _active_line(self, base: str, line_id: int) -> dict:
        event = self._get_json(base, ACTIVE_PATH)["event"]
        return next(line for line in event["lines"] if line["line_id"] == line_id)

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


if __name__ == "__main__":
    unittest.main()
