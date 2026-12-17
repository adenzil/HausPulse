import asyncio

from app.matching.rules import classify, drain, loop, symptom
from app.storage.incidents import save_anchor
from test_reports import submit

from scripts.seed import fixtures

base = "buildings/A/"


def test_rules():
    for row in fixtures()[:20]:
        assert classify(row["text"]) == (
            "other" if row["expected"] == "review" else row["expected"]
        )
    # Positive: negated/prefixed recovery words and uppercase Turkish still match.
    assert symptom("The lift is broken and still unrepaired.") == "lift"
    assert symptom("Not fixed yet, still no hot water.") == "hot_water"
    assert symptom("Immer noch nicht repariert, Aufzug fährt nicht.") == "lift"
    assert symptom("SICAK SU YOK") == "hot_water"
    # Negative: explicit recovery words still abstain.
    assert symptom("The lift was repaired yesterday.") is None
    assert symptom("Everything is fixed now.") is None


async def test_worker_survives_unexpected_error(manager):
    calls = 0
    recovered = asyncio.Event()

    class FlakyProvider:
        async def maintain(self, db):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise RuntimeError("boom")
            recovered.set()

        async def retrieve(self, db, report):
            return dict(
                state="ready", mode="rules", category="hot_water", candidates=[]
            )

    task = asyncio.create_task(loop(manager.db, FlakyProvider()))
    try:
        await asyncio.wait_for(recovered.wait(), timeout=5)
        assert calls >= 2
        assert not task.done()
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


async def report(c, n):
    r = (await submit(c, n)).json()["receipt"]
    await drain(c.db)
    return r


async def route(c, r, action="create", v=1, **kwargs):
    if action == "create":
        kwargs = dict(category="hot_water", title="No hot water") | kwargs
    return await c.post(
        base + f"reports/{r}/route", json=dict(action=action, reportVersion=v, **kwargs)
    )


async def create(c, n=1, **kwargs):
    r = await report(c, n)
    res = await route(c, r, **kwargs)
    assert res.status_code == 201, res.text
    return r, res.json()["incidentId"]


async def detail(c, i):
    return (await c.get(base + "incidents/" + i)).json()


async def link(c, r, i, version, action="attach", v=1):
    return await route(c, r, action, v, incidentId=i, incidentVersion=version)


async def test_story(manager):
    c = manager
    first, i = await create(c)
    for n in (2, 3, 4, 5, 6):
        r = await report(c, n)
        row = await c.db.reports.find_one({"_id": r})
        if n == 5:
            assert not row["match"]["candidates"]
            lift = r
            j = (await route(c, r, category="lift", title="Stuck lift")).json()[
                "incidentId"
            ]
        else:
            assert row["match"]["candidates"][0]["incidentId"] == i
            d = await detail(c, i)
            assert d["reports"] == min(n - 1, 4)
            assert (await link(c, r, i, d["version"])).status_code == 200
    assert (await c.get(base + "incidents")).json()["total"] == 2
    d = await detail(c, i)
    assert d["reports"] == 5 and d["unitCount"] == 4
    assert (await link(c, r, i, 5, "detach", 2)).status_code == 200
    assert (await detail(c, i))["unitCount"] == 4
    assert (await link(c, lift, j, 1, "detach", 2)).status_code == 200
    assert (await detail(c, j))["status"] == "archived"
    assert (await c.get(base + "reports")).json()["total"] == 2
    other = await report(c, 7)
    assert not (await c.db.reports.find_one({"_id": other}))["match"]["candidates"]
    assert (await link(c, other, i, 6)).status_code == 404


async def test_race(manager):
    c = manager
    r = await report(c, 1)
    results = await asyncio.gather(route(c, r), route(c, r, title="Another"))
    assert sorted(x.status_code for x in results) == [201, 409]
    assert await c.db.incidents.count_documents({}) == 1


async def test_anchor(manager):
    c = manager
    a, i = await create(c)
    b = await report(c, 2)
    assert (await route(c, b, "dismiss")).is_success
    assert (await c.db.reports.find_one({"_id": b}))["match"]["state"] == "dismissed"
    assert (await link(c, b, i, 1, v=2)).is_success
    assert (await link(c, a, i, 2, "detach", 2)).is_success
    assert not await save_anchor(c.db, "A", i, a, 2, [0.0] * 1024, "test")
    assert (await c.db.incidents.find_one({"_id": i}))["anchorReportId"] == b


async def test_two_destinations(manager):
    c = manager
    _, a = await create(c)
    _, b = await create(c, 2, title="Second incident")
    r = await report(c, 3)
    results = await asyncio.gather(link(c, r, a, 1), link(c, r, b, 1))
    assert sorted(x.status_code for x in results) == [200, 409]
    assert sorted([(await detail(c, i))["reports"] for i in [a, b]]) == [1, 2]


async def test_stale_and_forged(manager):
    c = manager
    r, i = await create(c)
    other = await report(c, 2)
    assert (await link(c, other, i, 99)).status_code == 409
    assert (await route(c, other, reports=99)).status_code == 422
    assert (await route(c, other, title=" ")).status_code == 422
    c.headers["X-CSRF-Token"] = "wrong"
    assert (await link(c, other, i, 1)).status_code == 403
    assert (await detail(c, i))["reports"] == 1
