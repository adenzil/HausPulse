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
os.environ.update(
    MATCH_MODE="rules",
    ALLOW_HOSTED_EMBEDDINGS="false",
    VOYAGE_API_KEY="",
    APP_ORIGIN=origin,
    MONGODB_DB="hauspulse_test",
    MONGODB_URI="mongodb://127.0.0.1:27017/?replicaSet=rs0&directConnection=true",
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


if __name__ == "__main__":
    vector = "--vector" in sys.argv
    if vector:
        os.environ["MONGODB_URI"] = "mongodb://127.0.0.1:27019/?directConnection=true"
    tokens = asyncio.run(setup())
    proc = start(vector)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome")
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
            desk.get_by_role("button", name="Incidents", exact=True).click()
            desk.get_by_text("No hot water", exact=True).first.click()
            desk.once("dialog", lambda d: d.accept())
            desk.get_by_text("Resolve incident").click()
            expect(desk.get_by_text("Incident resolved.")).to_be_visible()
            print("Intake, poll, restart, route, approve, detach and resolve passed")
    finally:
        proc.terminate()
        proc.wait()
