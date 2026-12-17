import asyncio
import time
from uuid import uuid4

import httpx
from playwright.sync_api import sync_playwright

from scripts.browser import configure_test_env, launch_browser, origin, setup, start

if __name__ == "__main__":
    configure_test_env()
    tokens = asyncio.run(setup())
    proc = start()
    try:
        with (
            httpx.Client(base_url=origin, headers={"Origin": origin}) as client,
            sync_playwright() as pw,
        ):
            desk = launch_browser(pw).new_page()
            desk.goto(origin + "/manage")
            desk.get_by_label("Operator password").fill("browser-test")
            desk.get_by_text("Sign in", exact=True).click()
            desk.get_by_text("Queue clear", exact=False).wait_for()
            samples = []
            sync = []
            for n in range(51):
                msg = f"Synthetic report {n:02}"
                before = time.monotonic()
                result = client.post(
                    "/api/v1/reports",
                    headers={"Idempotency-Key": str(uuid4())},
                    json=dict(invite=tokens["A"], unitCode="12", text=msg),
                )
                assert result.status_code == 201
                if n:
                    samples.append(time.monotonic() - before)
                if n > 30:
                    desk.get_by_text(msg, exact=True).wait_for(timeout=4000)
                    sync.append(time.monotonic() - before)
            print(
                "50 warm intake p95", sorted(samples)[47], "20 visible max", max(sync)
            )
    finally:
        proc.terminate()
        proc.wait()
