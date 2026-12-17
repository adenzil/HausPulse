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

from scripts.browser import configure_test_env, launch_browser, setup

OPERATOR = "https://localhost:8012"
AUDIENCE = "https://127.0.0.1:8012"


def test_pages():
    with sync_playwright() as pw:
        browser = launch_browser(pw)
        desk = browser.new_page(ignore_https_errors=True)
        desk.goto(OPERATOR + "/manage")
        desk.get_by_label("Operator password").fill("browser-test")
        desk.get_by_role("button", name="Sign in").click()
        desk.get_by_text("Audience intake", exact=True).click()
        desk.get_by_role("button", name="Create QR code").click()
        image = desk.get_by_role("img", name="Scan to open the fictional issue form")
        expect(image).to_be_visible()
        image.screenshot(path=".local/audience-qr-browser.png")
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
        phone.get_by_label("Language").select_option("DE")
        phone.get_by_label("Fiktive Wohnung").select_option("24")
        phone.get_by_label("Was funktioniert nicht?").select_option(CHOICES["DE"][0])
        phone.get_by_role("button", name="Problem melden").click()
        expect(phone.get_by_text("Meldung erhalten")).to_be_visible()
        expect(desk.get_by_text(CHOICES["DE"][0], exact=True).first).to_be_visible()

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
