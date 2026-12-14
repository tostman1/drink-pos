"""Served Chromium privacy regressions for the DP-042 private contact editor.

Reuses the standard-checks browser harness pattern from ``scripts/browser_smoke.py``:
a disposable loopback-only uvicorn server plus headless Chromium. It drives the
real admin UI to save, read and clear a private member address and verifies the
address never reaches localStorage, sessionStorage, CacheStorage, console
messages, page errors, the server log, or any API response except the
authorized contact endpoint itself. It also regresses delayed-response
staleness: out-of-order contact reads for different members, a read pending
across pagehide, and a populated editor at logout must never leave a stale or
populated private contact editor in the DOM.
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
MARKER = "BrowserProbe@example.org"
STALE_MEMBER_MARKER = "StaleMemberProbe@example.org"
PAGEHIDE_MARKER = "PageHideProbe@example.org"
CONTACT_PATH = "/api/admin/people/contact"
CONTACT_HEADERS = {"Content-Type": "application/json", "Cache-Control": "no-store"}


class ServedContactPrivacyBrowserTests(unittest.TestCase):
    def test_served_chromium_contact_lifecycle_stays_out_of_browser_storage(self):
        with self._served_app_browser((MARKER,)) as (browser, base):
            self._run_privacy_checks(browser, base)
        print(
            "Browser contact privacy passed: served Chromium save/read/clear, "
            "localStorage/sessionStorage/CacheStorage exclusion, logout clearing, "
            "no private console/log/API echo."
        )

    def test_served_chromium_out_of_order_contact_reads_do_not_mount_stale_editor(self):
        with self._served_app_browser((STALE_MEMBER_MARKER,)) as (browser, base):
            self._run_stale_member_switch_checks(browser, base)
        print(
            "Browser contact privacy passed: out-of-order contact reads leave only the newest "
            "editor mounted; the stale address never reaches the DOM, storage, console or log."
        )

    def test_served_chromium_pagehide_invalidates_and_removes_private_contact_editor(self):
        with self._served_app_browser((PAGEHIDE_MARKER,)) as (browser, base):
            self._run_pagehide_checks(browser, base)
        print(
            "Browser contact privacy passed: pagehide removes the private contact editor, "
            "clears populated inputs and invalidates a pending contact read."
        )

    @contextmanager
    def _served_app_browser(self, log_markers: tuple[str, ...]) -> Iterator[tuple[object, str]]:
        with tempfile.TemporaryDirectory(prefix="drink-pos-browser-privacy-") as directory:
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
                raise RuntimeError("Disposable privacy server exited")
            try:
                with opener.open(base + "/health", timeout=1) as response:
                    assert response.status == 200
                return
            except (urllib.error.URLError, TimeoutError):
                if time.monotonic() >= deadline:
                    raise RuntimeError("Disposable privacy server did not become ready")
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

    def _run_privacy_checks(self, browser, base: str) -> None:
        context = browser.new_context(viewport={"width": 1024, "height": 768}, service_workers="allow")
        try:
            page, errors, console, api_bodies = self._open_admin(context, base)
            row = page.locator("#peopleList .person-row").first
            expect(row).to_be_visible()

            # Initial read: editor opens, nothing stored yet.
            with page.expect_response(self._contact_response) as initial:
                row.get_by_role("button", name="Private E-Mail", exact=True).click()
            self.assertIsNone(initial.value.json()["email"])
            self.assertEqual(initial.value.headers["cache-control"], "no-store")
            editor_input = page.locator("[data-private-email]")
            expect(editor_input).to_be_visible()
            self.assertEqual(editor_input.input_value(), "")

            # Save through the served editor; the UI must not keep a copy.
            with page.expect_response(self._contact_response) as saved:
                editor_input.fill(MARKER)
                page.get_by_role("button", name="E-Mail speichern", exact=True).click()
            self.assertEqual(saved.value.json()["email"], MARKER)
            self.assertEqual(saved.value.headers["cache-control"], "no-store")
            expect(page.locator("[data-contact-editor]")).to_have_count(0)

            # Read back: the served API returns the address to the admin UI only.
            with page.expect_response(self._contact_response) as read:
                row.get_by_role("button", name="Private E-Mail", exact=True).click()
            self.assertEqual(read.value.json()["email"], MARKER)
            editor_input = page.locator("[data-private-email]")
            self.assertEqual(editor_input.input_value(), MARKER)

            # While the address is visible in the admin DOM, no browser storage may
            # retain it; the admin PIN proves the stores themselves are exercised.
            storage = page.evaluate(
                """async () => {
                    const grab = (store) => {
                        const out = {};
                        for (const key of Object.keys(store)) out[key] = store.getItem(key);
                        return out;
                    };
                    return { local: grab(localStorage), session: grab(sessionStorage), cacheNames: await caches.keys() };
                }"""
            )
            self.assertEqual(storage["session"].get("drinkPosAdminPin"), PIN)
            self.assertIn("drink-pos-shell-v110", storage["cacheNames"])
            for store in (storage["local"], storage["session"]):
                for key, value in store.items():
                    self.assertNotIn(MARKER, key)
                    self.assertNotIn(MARKER, value)
            for cache_name in storage["cacheNames"]:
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
                    self.assertNotIn(MARKER, text)

            # Clear via the confirm dialog; the served API reports null.
            with page.expect_response(self._contact_response) as cleared:
                page.get_by_role("button", name="E-Mail entfernen", exact=True).click()
            self.assertIsNone(cleared.value.json()["email"])
            expect(page.locator("[data-contact-editor]")).to_have_count(0)

            # Read after clear: the editor starts empty again.
            with page.expect_response(self._contact_response) as reread:
                row.get_by_role("button", name="Private E-Mail", exact=True).click()
            self.assertIsNone(reread.value.json()["email"])
            self.assertEqual(page.locator("[data-private-email]").input_value(), "")

            # Repopulate a real address so the logout regression exercises a
            # populated editor instead of an already-cleared one.
            with page.expect_response(self._contact_response) as repopulated:
                page.locator("[data-private-email]").fill(MARKER)
                page.get_by_role("button", name="E-Mail speichern", exact=True).click()
            self.assertEqual(repopulated.value.json()["email"], MARKER)
            with page.expect_response(self._contact_response) as shown:
                row.get_by_role("button", name="Private E-Mail", exact=True).click()
            self.assertEqual(shown.value.json()["email"], MARKER)
            self.assertEqual(page.locator("[data-private-email]").input_value(), MARKER)

            # Logout must clear the populated private editor before the document
            # goes away. The reload's pagehide is the deterministic pre-teardown
            # observation point, so record the private DOM state there; the value
            # survives the navigation in sessionStorage.
            page.evaluate(
                """() => {
                    window.addEventListener('pagehide', () => {
                        sessionStorage.setItem('__pagehideProbe', JSON.stringify({
                            editors: document.querySelectorAll('[data-contact-editor]').length,
                            values: [...document.querySelectorAll('[data-private-email]')].map(el => el.value),
                        }));
                    });
                }"""
            )
            page.get_by_role("button", name="Admin abmelden").click()
            expect(page.locator("#loginCard")).to_be_visible()
            probe = json.loads(page.evaluate("() => sessionStorage.getItem('__pagehideProbe')") or "null")
            self.assertEqual(probe, {"editors": 0, "values": []})
            self.assertIsNone(page.evaluate("sessionStorage.getItem('drinkPosAdminPin')"))
            self.assertEqual(page.locator("[data-private-email]").count(), 0)
            expect(page.locator("#loginCard")).to_be_visible()
            expect(page.locator("#adminContent")).not_to_be_visible()
            self.assertIsNone(page.evaluate("sessionStorage.getItem('drinkPosAdminPin')"))
            self.assertEqual(page.locator("[data-private-email]").count(), 0)

            self._assert_no_private_echo(errors, console, api_bodies, MARKER)
        finally:
            context.close()

    def _run_stale_member_switch_checks(self, browser, base: str) -> None:
        context = browser.new_context(viewport={"width": 1024, "height": 768}, service_workers="allow")
        try:
            # Seed before the admin UI logs in: the page resyncs (and re-renders
            # the people list) whenever the DB revision changes on its 5s tick,
            # which would detach mounted editors out from under the assertions.
            overview = self._post_json(base, "/api/admin/overview", {"pin": PIN})
            person_ids = [person["id"] for person in overview["people"][:2]]
            first, second = person_ids
            # The first member already has a private address; the second does not.
            seeded = self._post_contact(base, {"pin": PIN, "person_id": first, "email": STALE_MEMBER_MARKER})
            self.assertEqual(seeded["email"], STALE_MEMBER_MARKER)
            page, errors, console, api_bodies = self._open_admin(context, base)
            rows = page.locator("#peopleList .person-row")
            expect(rows.nth(1)).to_be_visible()
            held: list[object] = []
            context.route(f"{base}{CONTACT_PATH}", lambda route: held.append(route))
            rows.nth(0).get_by_role("button", name="Private E-Mail", exact=True).click()
            rows.nth(1).get_by_role("button", name="Private E-Mail", exact=True).click()
            self._wait_until(page, lambda: len(held) == 2)
            pending = {json.loads(route.request.post_data)["person_id"]: route for route in held}
            # The newer read (second member) resolves before the older one...
            pending[second].fulfill(
                status=200,
                headers=CONTACT_HEADERS,
                body=json.dumps({"status": "ok", "person_id": second, "email": None}),
            )
            expect(page.locator("[data-contact-editor]")).to_have_count(1)
            # ...and the stale first-member response must not mount a second editor.
            pending[first].fulfill(
                status=200,
                headers=CONTACT_HEADERS,
                body=json.dumps({"status": "ok", "person_id": first, "email": STALE_MEMBER_MARKER}),
            )
            expect(page.locator("[data-contact-editor]")).to_have_count(1)
            self.assertEqual(rows.nth(0).locator("[data-contact-editor]").count(), 0)
            self.assertEqual(rows.nth(1).locator("[data-contact-editor]").count(), 1)
            self.assertEqual(page.eval_on_selector_all("[data-private-email]", "els => els.map(el => el.value)"), [""])
            self.assertNotIn(STALE_MEMBER_MARKER, page.content())
            context.unroute(f"{base}{CONTACT_PATH}")
            self._assert_no_private_echo(errors, console, api_bodies, STALE_MEMBER_MARKER)
        finally:
            context.close()

    def _run_pagehide_checks(self, browser, base: str) -> None:
        context = browser.new_context(viewport={"width": 1024, "height": 768}, service_workers="allow")
        try:
            # Seed before the admin UI logs in: the page resyncs (and re-renders
            # the people list) whenever the DB revision changes on its 5s tick,
            # which would detach mounted editors out from under the assertions.
            overview = self._post_json(base, "/api/admin/overview", {"pin": PIN})
            person_id = overview["people"][0]["id"]
            seeded = self._post_contact(base, {"pin": PIN, "person_id": person_id, "email": PAGEHIDE_MARKER})
            self.assertEqual(seeded["email"], PAGEHIDE_MARKER)
            page, errors, console, api_bodies = self._open_admin(context, base)
            row = page.locator("#peopleList .person-row").first
            expect(row).to_be_visible()

            # A pending read followed by pagehide: the late response must not
            # repopulate the private input or mount an editor.
            held: list[object] = []
            context.route(f"{base}{CONTACT_PATH}", lambda route: held.append(route))
            row.get_by_role("button", name="Private E-Mail", exact=True).click()
            self._wait_until(page, lambda: len(held) == 1)
            page.evaluate("() => window.dispatchEvent(new Event('pagehide'))")
            held[0].fulfill(
                status=200,
                headers=CONTACT_HEADERS,
                body=json.dumps({"status": "ok", "person_id": person_id, "email": PAGEHIDE_MARKER}),
            )
            expect(page.locator("[data-contact-editor]")).to_have_count(0)
            self.assertEqual(page.locator("[data-private-email]").count(), 0)
            self.assertNotIn(PAGEHIDE_MARKER, page.content())
            context.unroute(f"{base}{CONTACT_PATH}")

            # An already mounted editor with a populated address is removed by pagehide.
            with page.expect_response(self._contact_response):
                row.get_by_role("button", name="Private E-Mail", exact=True).click()
            self.assertEqual(page.locator("[data-private-email]").input_value(), PAGEHIDE_MARKER)
            page.evaluate("() => window.dispatchEvent(new Event('pagehide'))")
            expect(page.locator("[data-contact-editor]")).to_have_count(0)
            self.assertEqual(page.locator("[data-private-email]").count(), 0)

            self._assert_no_private_echo(errors, console, api_bodies, PAGEHIDE_MARKER)
        finally:
            context.close()

    def _assert_no_private_echo(
        self, errors: list[str], console: list[str], api_bodies: list[tuple[str, str]], marker: str
    ) -> None:
        self.assertEqual(errors, [])
        for text in console:
            self.assertNotIn(marker, text)
        for url, body in api_bodies:
            if url.endswith(CONTACT_PATH):
                continue
            self.assertNotIn(marker, body)

    def _post_contact(self, base: str, payload: dict) -> dict:
        return self._post_json(base, CONTACT_PATH, payload)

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

    def _wait_until(self, page, condition: Callable[[], bool], timeout: float = 10.0) -> None:
        deadline = time.monotonic() + timeout
        while not condition():
            if time.monotonic() >= deadline:
                raise AssertionError("Timed out waiting for a deterministic test condition")
            # Dispatch synchronous Playwright route callbacks while waiting;
            # sleeping Python alone can starve the event that satisfies this wait.
            page.wait_for_timeout(50)

    def _contact_response(self, response) -> bool:
        return response.url.endswith(CONTACT_PATH) and response.status == 200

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
