"""Disposable Chromium regressions for the isolated RL-07a document, not PO acceptance."""

from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    entry = Path(__file__).resolve().parents[1] / "index.html"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        errors = []
        external = []
        page.route("http://**/*", lambda route: route.abort())
        page.route("https://**/*", lambda route: route.abort())
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request",
            lambda request: external.append(request.url) if request.url.startswith(("http:", "https:")) else None,
        )
        page.goto(entry.as_uri())
        page.locator("#roleSelect").select_option("admin")
        # Advanced mode is deliberately opt-in through the reminders journey.
        page.locator('#nav [data-view="erinnerungen"]').click()
        page.locator('[data-change="rem-advanced"]').check()
        views = page.locator("#nav [data-view]").evaluate_all("els => els.map(el => el.dataset.view)")
        for view in views:
            page.locator(f'#nav [data-view="{view}"]').click()
            assert page.locator("main").inner_text().strip(), view
        page.locator('#nav [data-view="auswahlen"]').click()
        assert page.locator('[data-action="cond-add-group"]').count()
        page.locator('[data-action="cond-add-leaf"]').first.click()
        node_ids = page.locator('[data-change="cond-field"]').evaluate_all("els => els.map(el => el.dataset.node)")
        assert len(node_ids) == len(set(node_ids)), node_ids
        page.locator('#nav [data-view="rechnung"]').click()
        page.locator('[data-action="inv-plus"]').first.click()
        page.locator("#invDesc").fill("Reinigung; Saal")
        page.locator("#invQty").fill("1")
        page.locator("#invUnit").fill("10,50")
        page.locator('[data-action="inv-add-manual"]').click()
        assert "Reinigung; Saal" in page.locator("main").inner_text()
        page.locator('[data-action="inv-show-csv"]').click()
        assert "10,50" in page.locator("main").inner_text()
        page.locator('#nav [data-view="sicherung"]').click()
        for action in ["backup-take", "backup-prepare", "backup-reconcile"]:
            page.locator(f'[data-action="{action}"]').click()
        page.locator('[data-action="backup-post"]').click()
        assert page.locator('[data-action="backup-activate"]').is_disabled()
        page.locator("#roleSelect").select_option("member")
        assert page.locator("#memberPick option").count() >= 40
        assert "example.org" not in page.locator("main").inner_text()
        assert "example.net" not in page.locator("main").inner_text()
        for scenario in ["sumup-incomplete", "cash-only", "provider-error", "offline"]:
            values = page.locator("#scenarioSelect option").evaluate_all("els => els.map(el => el.value)")
            if scenario not in values:
                # Match explicit synthetic provider-state values without assuming aliases.
                scenario = page.evaluate(
                    "label => RL07a.core.SCENARIOS.find(s => s.provider === label)?.id",
                    {"cash-only": "cashOnly", "provider-error": "error"}.get(scenario, scenario),
                )
            assert scenario
            page.locator("#scenarioSelect").select_option(scenario)
            page.locator('#nav [data-view="eigen"]').click()
            assert page.locator('[data-action="selfpay-card"]').is_disabled()
            assert page.locator('[data-action="topup-card"]').is_disabled()
        page.locator('#nav [data-view="bestellung"]').click()
        page.locator('[data-action="book"]').first.click()
        # Booking must remain clickable offline; core tests assert its ledger effects.
        assert not page.locator('[data-action="book"]').first.is_disabled()
        assert "Gebucht" in page.locator("#status").inner_text()
        page.locator("#roleSelect").select_option("cashier")
        page.locator('#nav [data-view="kassen"]').click()
        assert page.locator("tbody tr").count() >= 40
        for width, height in [(390, 844), (1024, 768), (1440, 900)]:
            page.set_viewport_size({"width": width, "height": height})
            # Linux and Windows system fonts have different intrinsic text widths.
            for font in ["system-ui", "Arial", "Verdana"]:
                page.evaluate("font => document.body.style.fontFamily = font", font)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, height, font)
        assert not external, external
        assert not errors, errors
        assert page.evaluate("document.cookie") == ""
        assert page.evaluate("localStorage.length === 0 && sessionStorage.length === 0")
        browser.close()
    print("RL-07a Chromium smoke passed: navigation/rules/gates/lists/3 viewports.")


if __name__ == "__main__":
    main()
