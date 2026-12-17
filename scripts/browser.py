import asyncio
import os
import subprocess
import sys
import time

import httpx
from app.storage.db import connect, seed
from playwright.sync_api import expect, sync_playwright

from scripts.seed import fixtures

origin = "http://127.0.0.1:8011"


def browser_channel() -> str | None:
    channel = os.getenv("PLAYWRIGHT_CHANNEL", "chrome").strip()
    return channel or None


def launch_browser(playwright):
    channel = browser_channel()
    return (
        playwright.chromium.launch(channel=channel)
        if channel
        else playwright.chromium.launch()
    )


def configure_test_env(vector: bool = False) -> None:
    os.environ.update(
        MATCH_MODE="rules",
        ALLOW_HOSTED_EMBEDDINGS="false",
        VOYAGE_API_KEY="",
        PUBLIC_INTAKE="false",
        APP_ORIGIN=origin,
        MONGODB_DB="hauspulse_test",
        MONGODB_URI="mongodb://127.0.0.1:27019/?directConnection=true"
        if vector
        else "mongodb://127.0.0.1:27017/?replicaSet=rs0&directConnection=true",
        OPERATOR_PASSWORD="browser-test",
    )


async def setup():
    db = connect()
    assert db.name == "hauspulse_test"
    for name in ("reports", "incidents", "buildings", "operatorSessions"):
        await db[name].delete_many({})
    tokens = await seed(db, {})
    await db.client.close()
    return tokens


def start(vector=False):
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "scripts.vector_server:app" if vector else "app.main:app",
            "--port",
            "8011",
            "--no-access-log",
        ]
    )
    for _ in range(60):
        try:
            if httpx.get(origin + "/api/v1/health").is_success:
                return proc
        except httpx.ConnectError:
            time.sleep(0.1)
    proc.terminate()
    raise RuntimeError("API did not start")


def check(page):
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


def check_presentation(browser, desk, phone):
    with desk.expect_popup() as popup:
        desk.get_by_role("link", name="Projector").click()
    projector = popup.value
    expect(projector.get_by_text("No approved summaries yet.")).to_be_visible()
    projector.on("dialog", lambda dialog: dialog.dismiss())
    projector.evaluate("window.markupRan = false")

    anonymous = browser.new_page()
    anonymous.goto(projector.url)
    expect(
        anonymous.get_by_text("Open the maintenance desk", exact=False)
    ).to_be_visible()
    anonymous.close()

    markup = '<img src=x onerror="window.markupRan=true">'
    instruction = fixtures()[18]["text"]
    for text, unit in [(instruction, "09"), (markup, "27")]:
        phone.get_by_text("Report another issue").click()
        phone.get_by_label("Fictional unit").select_option(unit)
        phone.locator("textarea").fill(text)
        phone.get_by_text("Report issue").click()
        expect(phone.get_by_text("Report received")).to_be_visible()
        expect(desk.get_by_text(text, exact=True).first).to_be_visible()

    desk.get_by_text(markup, exact=True).first.click()
    desk.get_by_text("Create separate incident").click()
    desk.get_by_label("Symptom").select_option("leak")
    desk.get_by_label("Incident title").fill(markup)
    desk.get_by_text("Create incident", exact=True).click()
    desk.get_by_text("Generate draft").click()
    expect(projector.get_by_text("No approved summaries yet.")).to_be_visible()
    expect(desk.get_by_text("Resident acknowledgement preview")).to_have_count(0)
    desk.get_by_text("Approve draft").click()
    expect(projector.get_by_role("heading", name="Water leak")).to_be_visible()
    expect(projector.get_by_text("1 report · 1 unit")).to_be_visible()
    visible = projector.locator("main").inner_text().splitlines()
    assert [line.strip() for line in visible if line.strip()] == [
        "Lindenhof",
        "Approved incident summaries",
        "Rules mode",
        "Water leak",
        "1 report · 1 unit",
        "Open",
    ]
    assert not projector.evaluate("window.markupRan")
    expect(projector.locator("img")).to_have_count(0)
    check(projector)

    writes = []
    desk.on(
        "request",
        lambda request: writes.append(request.url) if request.method != "GET" else None,
    )
    desk.get_by_text("Resident acknowledgement preview").click()
    for language, copy in [
        ("de", "Vielen Dank für Ihre Meldung."),
        ("en", "Thank you for your report."),
        ("tr", "Bildiriminiz için teşekkür ederiz."),
    ]:
        desk.get_by_label("Reply language").select_option(language)
        expect(desk.locator(f"details p[lang={language}]")).to_contain_text(copy)
    assert writes == []

    desk.get_by_text("Return to review").click()
    expect(projector.get_by_text("No approved summaries yet.")).to_be_visible()
    print("T11 projector access and fixed summaries, T12 local replies passed")


if __name__ == "__main__":
    vector = "--vector" in sys.argv
    configure_test_env(vector=vector)
    tokens = asyncio.run(setup())
    proc = start(vector)
    try:
        with sync_playwright() as pw:
            browser = launch_browser(pw)
            desk = browser.new_page(viewport={"width": 1440, "height": 900})
            desk.goto(origin + "/manage")
            desk.screenshot(path=".local/login.png")
            desk.keyboard.press("Tab")
            expect(desk.get_by_label("Operator password")).to_be_focused()
            desk.get_by_label("Operator password").fill("browser-test")
            desk.get_by_text("Sign in", exact=True).click()
            phone = browser.new_page(viewport={"width": 390, "height": 844})
            phone.goto(origin + "/report#invite=" + tokens["A"])
            phone.get_by_label("Fictional unit").select_option("24")
            assert phone.url == origin + "/report"
            msg = fixtures()[1]["text"]
            phone.locator("textarea").fill(msg)
            check(phone)
            phone.get_by_text("Report issue").click()
            expect(phone.get_by_text("Report received")).to_be_visible()
            expect(desk.get_by_text(msg, exact=True).first).to_be_visible(timeout=4000)
            proc.terminate()
            proc.wait()
            proc = start(vector)
            desk.reload()
            expect(desk.get_by_text(msg, exact=True).first).to_be_visible()
            check(desk)
            if vector:
                expect(
                    desk.get_by_text("Rules fallback", exact=True).first
                ).to_be_visible(timeout=10000)
            desk.get_by_text(msg, exact=True).first.click()
            desk.get_by_text("Create separate incident").click()
            desk.get_by_label("Symptom").select_option("hot_water")
            desk.get_by_text("Create incident", exact=True).click()
            expect(desk.get_by_text("Confirmed reports", exact=True)).to_be_visible()
            if vector:
                expect(desk.get_by_text("Atlas configured")).to_be_visible()
                expect(
                    desk.get_by_text("Rules fallback", exact=True).first
                ).to_have_count(0)
                # Wait until mongot has indexed the newly confirmed anchor.
                from scripts.vector_smoke import wait_for_anchor

                wait_for_anchor()
            phone.get_by_text("Report another issue").click()
            phone.get_by_label("Fictional unit").select_option("12")
            english = fixtures()[0]["text"]
            phone.locator("textarea").fill(english)
            phone.get_by_text("Report issue").click()
            desk.get_by_text(english, exact=True).first.click()
            if vector:
                expect(desk.get_by_text("Similar reports · Atlas")).to_be_visible(
                    timeout=10000
                )
                expect(desk.get_by_text("Attach to this incident")).to_have_count(0)
                desk.locator(".alternatives button").click()
                expect(desk.get_by_text("Semantic similarity · Atlas")).to_be_visible()
                check(desk)
            desk.get_by_text("Attach to this incident").click()
            expect(desk.get_by_text("2 reports · 2 units").first).to_be_visible()
            desk.get_by_text("Generate draft").click()
            desk.get_by_text("Approve draft").click()
            expect(
                desk.get_by_text("Approved locally · Nothing sent", exact=True).last
            ).to_be_visible()
            desk.screenshot(path=".local/desk.png")
            desk.set_viewport_size({"width": 720, "height": 450})
            check(desk)
            desk.set_viewport_size({"width": 390, "height": 844})
            check(desk)
            desk.get_by_text("Return to review").last.click()
            expect(desk.get_by_text(english, exact=True).first).to_be_visible()
            desk.get_by_role("tab", name="Incidents", exact=True).click()
            desk.get_by_text("No hot water", exact=True).first.click()
            desk.once("dialog", lambda d: d.accept())
            desk.get_by_text("Resolve incident").click()
            expect(desk.get_by_text("Incident resolved.")).to_be_visible()
            print("Intake, poll, restart, route, approve, detach and resolve passed")
            if not vector:
                check_presentation(browser, desk, phone)
    finally:
        proc.terminate()
        proc.wait()
