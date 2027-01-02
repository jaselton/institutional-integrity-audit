"""Run with python web/history_smoke.py URL [DOI]."""

import json
import os
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

with sync_playwright() as driver:
    browser = driver.chromium.launch(executable_path=os.getenv("CHROME"))
    page = browser.new_page(viewport={"width": 390, "height": 844})
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append(r.url))
    page.set_default_timeout(150000)
    page.goto(sys.argv[1])
    page.wait_for_selector("#submit:enabled")
    page.click(".historyIntro summary")
    page.click("#tryHistory")
    page.wait_for_selector("#report>details[data-history]")
    assert "Eight public papers" in page.inner_text("#report")
    assert "1 comparisons" in page.inner_text(
        "#report"
    ) or "1 comparison" in page.inner_text("#report")
    page.click("#publicTab")
    page.context.set_offline(True)
    requests.clear()
    page.click("#fileTab")
    page.set_input_files(
        "#upload", Path(__file__).resolve().parents[1] / "examples/history.json"
    )
    page.click("#submit")
    page.locator("#status").filter(
        has_text=re.compile("Report ready|Could not")
    ).wait_for()
    print(page.inner_text("#status"), errors, flush=True)
    page.get_by_role("button", name="Publication history").click()
    assert page.locator("#report>details:visible").count() == 12
    page.locator("#report>details:visible").filter(
        has_text="Notice classification"
    ).locator("summary").first.click()
    assert "31324-6" in page.inner_text("#report")
    assert page.evaluate("document.body.scrollWidth") <= 390
    assert not requests, requests
    print("12 methods, notice evidence, mobile width, offline OK", flush=True)
    if len(sys.argv) > 2:
        page.context.set_offline(False)
        page.click("#publicTab")
        page.fill("#query", sys.argv[2])
        page.click("#submit")
        page.wait_for_selector("#report>details[data-history]", timeout=300000)
        print(
            page.locator("#report>details[data-history]").all_inner_texts(), flush=True
        )
        with page.expect_download() as event:
            page.get_by_role("button", name="Save JSON").click()
        report = json.loads(event.value.path().read_text())
        assert page.locator("#report>details[data-history]").count() == 12
        conflicts = next(
            e["details"]["matches"]
            for e in report["checks"]
            if e["check"] == "Notice classification"
        )
        assert any(
            c["notice"] == "10.1016/s0140-6736(20)31324-6"
            and {"erratum", "retraction"} <= set(c["labels"])
            for c in conflicts
        )
        assert report["history"]["papers"][0]["resources"]
        print("Verified notice DOI, labels and saved observation", flush=True)
    assert not errors, errors
    browser.close()
