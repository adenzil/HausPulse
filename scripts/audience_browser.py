"""Rehearse the operator and audience flows over separate loopback HTTPS origins."""

import asyncio
import os
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from app.audience import CHOICES
from playwright.sync_api import expect, sync_playwright

from scripts.browser import check, configure_test_env, launch_browser, setup

OPERATOR = "https://localhost:8012"
AUDIENCE = "https://127.0.0.1:8012"


def test_pages():
    with sync_playwright() as pw:
        browser = launch_browser(pw)
        desk = browser.new_page(
            ignore_https_errors=True, viewport={"width": 1440, "height": 900}
        )
        desk.goto(OPERATOR + "/manage")
        desk.get_by_label("Operator password").fill("browser-test")
        desk.get_by_role("button", name="Sign in").click()
        desk.get_by_text("Audience intake", exact=True).click()
        desk.get_by_role("button", name="Create QR code").click()
        image = desk.get_by_role("img", name="Scan to open the fictional issue form")
        expect(image).to_be_visible()
        check(desk)
        image.screenshot(path=".local/audience-qr-browser.png")
        desk.screenshot(path=".local/audience-desk.png")
        link = desk.get_by_role("link", name="Open intake link").get_attribute("href")
        assert link and link.startswith(AUDIENCE + "/report#invite=")

        phone = browser.new_page(
            ignore_https_errors=True,
            viewport={"width": 390, "height": 844},
            has_touch=True,
            is_mobile=True,
        )
        assert phone.goto(AUDIENCE + "/manage").status == 404
        assert (
            phone.request.get(AUDIENCE + "/api/v1/buildings/A/projector").status == 404
        )
        assert phone.goto(link).status == 200
        expect(phone.get_by_label("Fictional unit")).to_be_visible()
        assert phone.url == AUDIENCE + "/report"
        expect(phone.locator("textarea")).to_have_count(0)
        check(phone)
        phone.get_by_label("Language").select_option("DE")
        phone.get_by_label("Fiktive Wohnung").select_option("24")
        phone.get_by_label("Was funktioniert nicht?").select_option(CHOICES["DE"][0])
        phone.get_by_role("button", name="Problem melden").click()
        expect(phone.get_by_text("Meldung erhalten")).to_be_visible()
        expect(desk.get_by_text(CHOICES["DE"][0], exact=True).first).to_be_visible()
        expect(desk.get_by_text("Checking…")).to_have_count(0)

        desk.get_by_text(CHOICES["DE"][0], exact=True).first.click()
        desk.get_by_text("Create separate incident").click()
        expect(desk.get_by_label("Symptom")).to_have_value("hot_water")
        desk.get_by_role("button", name="Create incident", exact=True).click()
        expect(desk.get_by_text("1 report · 1 unit").first).to_be_visible()

        phone.get_by_role("button", name="Weiteres Problem melden").click()
        phone.get_by_label("Language").select_option("TR")
        phone.get_by_label("Hayali daire").select_option("31")
        phone.get_by_label("Ne çalışmıyor?").select_option(CHOICES["TR"][0])
        phone.get_by_role("button", name="Sorunu bildir").click()
        expect(phone.get_by_text("Bildirim alındı")).to_be_visible()
        expect(desk.get_by_text(CHOICES["TR"][0], exact=True).first).to_be_visible()
        expect(desk.get_by_text("Checking…")).to_have_count(0)
        desk.get_by_text(CHOICES["TR"][0], exact=True).first.click()
        expect(desk.get_by_text("Same symptom · Rules")).to_be_visible()
        desk.get_by_role("button", name="Attach to this incident").click()
        expect(desk.get_by_text("2 reports · 2 units").first).to_be_visible()

        phone.get_by_role("button", name="Başka sorun bildir").click()
        phone.get_by_label("Hayali daire").select_option("12")
        phone.get_by_label("Ne çalışmıyor?").select_option(CHOICES["TR"][2])
        phone.get_by_role("button", name="Sorunu bildir").click()
        expect(phone.get_by_text("Bildirim alındı")).to_be_visible()
        expect(desk.get_by_text(CHOICES["TR"][2], exact=True).first).to_be_visible()
        expect(desk.get_by_text("Checking…")).to_have_count(0)
        desk.get_by_text(CHOICES["TR"][2], exact=True).first.click()
        expect(desk.get_by_text("Same symptom · Rules")).to_have_count(0)
        desk.get_by_text("Create separate incident").click()
        expect(desk.get_by_label("Symptom")).to_have_value("heating")
        desk.get_by_role("button", name="Create incident", exact=True).click()
        expect(desk.get_by_text("No heating", exact=True).first).to_be_visible()

        desk.get_by_role("button", name="Close audience intake").click()
        expect(image).to_have_count(0)
        phone.goto(link)
        expect(phone.get_by_role("alert")).to_have_text(
            "Check the invitation and form."
        )
        expect(phone.get_by_label("Fictional unit")).to_have_count(0)
        browser.close()


def main():
    configure_test_env()
    os.environ.update(
        APP_ORIGIN=OPERATOR, PUBLIC_INTAKE="true", AUDIENCE_ORIGIN=AUDIENCE
    )
    asyncio.run(setup())
    with TemporaryDirectory() as work:
        cert, key = Path(work) / "cert.pem", Path(work) / "key.pem"
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-nodes",
                "-newkey",
                "rsa:2048",
                "-keyout",
                str(key),
                "-out",
                str(cert),
                "-days",
                "1",
                "-subj",
                "/CN=localhost",
                "-addext",
                "subjectAltName=DNS:localhost,IP:127.0.0.1",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--port",
                "8012",
                "--ssl-keyfile",
                str(key),
                "--ssl-certfile",
                str(cert),
                "--no-access-log",
            ]
        )
        try:
            with httpx.Client(verify=str(cert), trust_env=False) as https:
                for _ in range(60):
                    try:
                        if https.get(OPERATOR + "/api/v1/health").is_success:
                            break
                    except httpx.ConnectError:
                        time.sleep(0.1)
                else:
                    raise RuntimeError("HTTPS test server did not start")
            test_pages()
        finally:
            proc.terminate()
            proc.wait(timeout=10)
    print(
        "Audience HTTPS invitation, mobile preset submission, desk receipt and revocation passed."
    )


if __name__ == "__main__":
    main()
