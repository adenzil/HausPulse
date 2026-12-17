"""Capture the five-report film sequence through the real local app."""

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from uuid import uuid4

import httpx
from app.matching import atlas
from app.matching.voyage import Unavailable, Voyage, valid_vector
from app.storage.db import connect, seed
from playwright.sync_api import expect, sync_playwright
from pymongo import MongoClient
from pymongo.operations import SearchIndexModel

from scripts.seed import fixtures

ROOT = Path(__file__).resolve().parents[2]
CAPTURE = ROOT / ".local/film/screens"
ATLAS_URI = "mongodb://127.0.0.1:27019/?directConnection=true"
OLLAMA_URL = "http://127.0.0.1:11451"
MODEL = "voyage-4-nano"
OLLAMA_MODEL = f"hf.co/MongoDB/{MODEL}-GGUF:Q8_0"
INDEX = "incident_v1"


class FilmVoyage(Voyage):
    """Run the open-weight model in the film's loopback-only Ollama instance."""

    def __init__(self):
        self.client = httpx.AsyncClient(base_url=OLLAMA_URL, timeout=30, trust_env=False)

    async def embed(self, text, purpose):
        prompt = {
            "query": "Represent the query for retrieving supporting documents: ",
            "document": "Represent the document for retrieval: ",
        }[purpose]
        try:
            response = await self.client.post(
                "/api/embed",
                json={
                    "model": OLLAMA_MODEL,
                    "input": prompt + unicodedata.normalize("NFC", text),
                    "dimensions": 1024,
                    "options": {"num_ctx": 1024, "num_batch": 1024},
                },
            )
            response.raise_for_status()
            vector = response.json()["embeddings"][0]
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise Unavailable("provider") from exc
        if not valid_vector(vector):
            raise Unavailable("invalid_embedding")
        return vector


async def prepare():
    db = connect()
    try:
        tokens = await seed(db, {})
        await db.incidents.create_search_index(
            SearchIndexModel(
                definition=json.loads((ROOT / "infra/incident_v1.json").read_text()),
                name=INDEX,
                type="vectorSearch",
            )
        )
        for _ in range(60):
            indexes = await (await db.incidents.list_search_indexes(INDEX)).to_list()
            if any(atlas.compatible(index) for index in indexes):
                return tokens
            await asyncio.sleep(1)
        raise RuntimeError("The film database's Atlas index did not become queryable.")
    finally:
        await db.client.close()


def wait_for_anchor():
    with MongoClient(ATLAS_URI, serverSelectionTimeoutMS=5000) as client:
        incidents = client[os.environ["MONGODB_DB"]].incidents
        scope = {"buildingId": "A", "status": "open", "model": MODEL}
        for _ in range(45):
            anchor = incidents.find_one(scope)
            if anchor and list(incidents.aggregate(
                [atlas.vector_query(INDEX, scope, anchor["embedding"])]
            )):
                return
            time.sleep(1)
    raise TimeoutError("The first water report was not indexed for semantic search.")


async def check_storage():
    db = connect()
    try:
        assert await db.reports.count_documents({}) == 5
        assert await db.reports.count_documents({"incidentId": None}) == 0
        incidents = await db.incidents.find({}).to_list()
        assert {(item["category"], item["status"]) for item in incidents} == {
            ("hot_water", "resolved"),
            ("lift", "open"),
        }
        by_category = {item["category"]: item for item in incidents}
        water = by_category["hot_water"]
        lift = by_category["lift"]
        assert water["draft"]["approvedAt"]
        assert water["model"] == MODEL
        assert not lift["draft"]
        for incident, units in [(water, {"12", "24", "31", "16"}), (lift, {"08"})]:
            linked_units = await db.reports.distinct("unitCode", {"incidentId": incident["_id"]})
            assert set(linked_units) == units
    finally:
        await db.client.close()


async def clean_up():
    db = connect()
    try:
        await db.client.drop_database(db.name)
    finally:
        await db.client.close()


def capture(browser, origin, invite):
    states = {}

    def snap(page, name, target=None):
        page.mouse.move(0, 0)
        page.evaluate("window.scrollTo(0, 0)")
        if target is not None:
            target.scroll_into_view_if_needed()
            box = target.bounding_box()
            states[name] = [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2]
        page.screenshot(path=CAPTURE / f"{name}.png", animations="disabled")

    desk = browser.new_page(viewport={"width": 1240, "height": 1040})
    desk.goto(origin + "/manage")
    desk.get_by_label("Operator password").fill(os.environ["OPERATOR_PASSWORD"])
    desk.get_by_role("button", name="Sign in").click()
    expect(desk.get_by_text("0 unassigned · 0 open incidents")).to_be_visible()
    expect(desk.get_by_text("Atlas configured", exact=True)).to_be_visible()
    phone = browser.new_page(viewport={"width": 376, "height": 650})
    reports = fixtures()[:5]
    submit = ["Report issue", "Problem melden", "Sorunu bildir", "Report issue", "Report issue"]
    receipt = ["Report received", "Meldung erhalten", "Bildirim alındı", "Report received",
               "Report received"]

    def report_card(index):
        return desk.locator(".columns section").first.get_by_role(
            "button", name=reports[index]["text"], exact=False
        )

    def create(index, symptom, state):
        report_card(index).click()
        desk.get_by_role("button", name="Create separate incident").click()
        desk.get_by_label("Symptom").select_option(symptom)
        button = desk.get_by_role("button", name="Create incident", exact=True)
        snap(desk, state, button)
        button.click()
        expect(desk.get_by_role("status")).to_have_text("Incident created.")

    languages = ["EN", "DE", "TR", "EN", "EN"]
    for index, (report, language) in enumerate(zip(reports, languages, strict=True)):
        phone.goto(origin + "/report#invite=" + invite)
        phone.get_by_label("Language").select_option(language)
        phone.locator("form select").select_option(report["unitCode"])
        field = phone.locator("textarea")
        field.focus()
        message = report["text"]
        for step in range(13):
            field.fill(message[:round(step * len(message) / 12)])
            snap(phone, f"phone-{index}-{step}")
        button = phone.get_by_role("button", name=submit[index], exact=True)
        snap(phone, f"phone-{index}-send", button)
        button.click()
        expect(phone.get_by_role("heading", name=receipt[index])).to_be_visible()
        snap(phone, f"phone-{index}-receipt")
        expect(desk.get_by_text(message, exact=True).first).to_be_visible()
        phone.goto("about:blank")
        if index == 0:
            expect(report_card(0)).to_contain_text("Needs review")
            create(0, "hot_water", "create")
            wait_for_anchor()

    expect(desk.get_by_text("4 unassigned · 1 open incident")).to_be_visible()
    try:
        expect(desk.get_by_text("Compare · Atlas", exact=True)).to_have_count(3, timeout=15000)
    except AssertionError:
        with MongoClient(ATLAS_URI, serverSelectionTimeoutMS=5000) as client:
            reports_db = client[os.environ["MONGODB_DB"]].reports
            print(list(reports_db.find(
                {"incidentId": None},
                {"_id": False, "unitCode": True, "match.state": True, "match.mode": True,
                 "match.fallbackReason": True},
            )), flush=True)
        raise
    expect(report_card(4)).to_contain_text("Needs review")
    snap(desk, "queue")
    for index in (1, 2, 3):
        report_card(index).click()
        expect(desk.get_by_text("Similar reports · Atlas", exact=True)).to_be_visible()
        candidate = desk.locator(".alternatives").get_by_role("button", name="No hot water")
        button = desk.get_by_role("button", name="Attach to this incident")
        expect(button).to_have_count(0)
        if index == 1:
            snap(desk, "candidate", candidate)
        candidate.click()
        expect(desk.get_by_text("Semantic similarity · Atlas", exact=True)).to_be_visible()
        expect(desk.locator(".compare").get_by_text(reports[0]["text"], exact=True)
               ).to_be_visible()
        expect(button).to_be_enabled()
        snap(desk, f"attach-{index}", button)
        button.click()
        expect(desk.get_by_role("status")).to_have_text("Report attached.")
        group_size = index + 1
        expect(
            desk.get_by_text(f"{group_size} reports · {group_size} units", exact=True).first
        ).to_be_visible()
    create(4, "lift", "separate")
    desk.locator(".columns section").nth(1).get_by_text("No hot water", exact=True).click()
    expect(desk.get_by_text("4 reports · 4 units", exact=True).first).to_be_visible()
    expect(desk.get_by_text("1 report · 1 unit", exact=True)).to_be_visible()
    expect(desk.get_by_text("Approve draft", exact=True)).to_have_count(0)
    build = desk.get_by_role("button", name="Generate draft")
    snap(desk, "grouped", build)
    build.click()
    approve = desk.get_by_role("button", name="Approve draft")
    expect(approve).to_be_enabled()
    snap(desk, "draft", approve)
    approve.click()
    expect(desk.get_by_role("status")).to_have_text("Approved locally · Nothing sent")
    resolve = desk.get_by_role("button", name="Resolve incident")
    expect(resolve).to_be_enabled()
    snap(desk, "approved", resolve)
    desk.once("dialog", lambda dialog: dialog.accept())
    resolve.click()
    expect(desk.get_by_role("status")).to_have_text("Incident resolved.")
    expect(desk.get_by_text("0 unassigned · 1 open incident")).to_be_visible()
    expect(desk.get_by_text("No hot water", exact=True)).to_have_count(0)
    snap(desk, "resolved")
    (CAPTURE / "targets.json").write_text(json.dumps(states))


def serve(port):
    import uvicorn
    from app import main as web
    from app.routes import reports

    if os.environ["MONGODB_URI"] != ATLAS_URI or not os.environ["MONGODB_DB"].startswith(
        "hauspulse_film_"
    ):
        raise RuntimeError("Film capture requires an isolated local Atlas database.")
    atlas.MODEL = MODEL
    reports.MODEL = MODEL
    web.configured = lambda: atlas.Atlas(FilmVoyage(), INDEX)
    uvicorn.run(web.app, host="127.0.0.1", port=port, access_log=False, log_level="warning")


def main():
    os.chdir(ROOT)
    if not (ROOT / "apps/web/dist/index.html").exists():
        raise SystemExit("Run npm --prefix apps/web run build before capture.")
    CAPTURE.mkdir(parents=True, exist_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    os.environ.update(
        APP_ENV="demo",
        APP_ORIGIN=origin,
        MATCH_MODE="atlas",
        ALLOW_HOSTED_EMBEDDINGS="false",
        PUBLIC_INTAKE="false",
        VOYAGE_API_KEY="",
        MONGODB_URI=ATLAS_URI,
        MONGODB_DB="hauspulse_film_" + uuid4().hex,
        OPERATOR_PASSWORD=uuid4().hex,
        VECTOR_MIN_SCORE="",
        VECTOR_MIN_MARGIN="",
    )
    proc = None
    try:
        invite = asyncio.run(prepare())["A"]
        proc = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "--serve", str(port)]
        )
        for _ in range(60):
            try:
                if httpx.get(origin + "/api/v1/health", timeout=1).is_success:
                    break
            except httpx.ConnectError:
                time.sleep(0.1)
        else:
            raise RuntimeError("The local film API did not become ready.")
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome")
            capture(browser, origin, invite)
        asyncio.run(check_storage())
        print("Captured Voyage AI embeddings and real Atlas matches, manual review and approval.")
    finally:
        if proc is not None:
            proc.terminate()
            proc.wait()
        asyncio.run(clean_up())


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--serve":
        serve(int(sys.argv[2]))
    else:
        main()
