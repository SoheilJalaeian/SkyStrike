"""Optional end-to-end check. Run from the project root with Playwright and Chrome."""

import logging
import os
import threading
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from app import create_app


def exercise(page):
    loc = page.locator
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.goto("/")
    expect(loc("#planes b")).to_have_count(3)
    expect(loc("#health")).to_have_text("100%")
    for width in [320, 390, 768, 1024, 1440]:
        page.set_viewport_size({"width": width, "height": 1050})
        page.evaluate("document.fonts.ready")
        page.evaluate(
            "new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
        )
        assert page.evaluate("document.body.scrollWidth <= innerWidth"), width
        if os.getenv("CAPTURE_DOCS") and width in (390, 1440):
            image = "dashboard" if width == 1440 else "mobile"
            page.screenshot(path=f"docs/{image}.png", full_page=True)

    page.click("#layers")
    page.uncheck("#trails")
    expect(loc("#routes")).to_be_hidden()
    page.check("#trails")
    page.click("#expand")
    expect(loc("#airspace")).to_have_class("panel expanded")
    page.keyboard.press("Escape")
    page.click("#in")
    page.click("#recenter")
    page.click("#planes button:nth-child(2)")
    expect(loc("#callsign")).to_have_text("UAL456")
    page.click("#prev")
    expect(loc("#callsign")).to_have_text("AAL123")
    page.click("#run")
    page.select_option("#target", "aircraft_3")
    page.select_option("#attack", "spoof_altitude")
    page.click("#scenario [type=submit]")
    expect(loc("#callsign")).to_have_text("DLH789")
    expect(loc("#alt")).to_have_text("5,000 ft")
    expect(loc("#active")).to_have_text("1")
    page.click("#log summary")
    expect(loc("#log details p")).to_contain_text("Data validation")
    page.click("[data-system=adsb]")
    page.click("#repair")
    expect(loc("#alt")).to_have_text("41,000 ft")
    expect(loc("#active")).to_have_text("0")
    page.click("#encryption")
    expect(loc("#protected")).to_have_text("3 / 4")
    page.click("#run")
    page.select_option("#target", "fleet")
    page.select_option("#attack", "multi_vector_assault")
    page.click("#scenario [type=submit]")
    expect(loc("#active")).to_have_text("3")
    page.select_option("#filter", "threat")
    expect(loc("#log .event")).to_have_count(4)
    with page.expect_download() as download:
        page.click("#export")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "events.csv"
        download.value.save_as(path)
        assert len(path.read_text(encoding="utf8").splitlines()) == 5

    page.click("#recover")
    page.click("[data-action=emergency_protocol]")
    expect(loc("#active")).to_have_text("2")
    page.click("nav a[href='/analytics']")
    expect(loc("#total")).to_have_text("4")
    expect(loc("#coverage-value")).to_have_text("100%")
    expect(loc("#resolution-value")).to_have_text("50%")
    page.select_option("#window", "5")
    expect(loc("#by-plane progress")).to_have_count(3)
    expect(loc("#advice p")).to_have_count(3)
    if os.getenv("CAPTURE_DOCS"):
        page.set_viewport_size({"width": 1440, "height": 960})
        page.screenshot(path="docs/analytics.png", full_page=True)
    page.click("nav a[href='/documentation']")
    page.click("nav a[href='/']")
    expect(loc("#active")).to_have_text("2")
    page.set_viewport_size({"width": 390, "height": 844})
    page.click("#reset")
    page.click("#proceed")
    expect(loc("#health")).to_have_text("100%")
    page.click("#clear")
    page.click("#proceed")
    expect(loc("#log")).to_contain_text("No matching events")
    page.click("[data-system=communications]")
    page.click("#simulate-system")
    page.select_option("#attack", "jam_radio")
    page.click("#scenario [type=submit]")
    expect(loc("#active")).to_have_text("1")
    assert not errors, errors


def main():
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    server = make_server("127.0.0.1", 0, create_app({"MAX_LOG_ENTRIES": 1000}), threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(base_url=f"http://127.0.0.1:{server.server_port}")
            page.set_default_timeout(6000)
            exercise(page)
            browser.close()
    finally:
        server.shutdown()
    print("Dashboard checks passed.")


if __name__ == "__main__":
    main()
