import asyncio
from uuid import uuid4

from app.main import app
from app.storage.db import now

from scripts.seed import fixtures


async def submit(c, n=2, **changes):
    row = fixtures()[n - 1]
    body = dict(
        invite=c.tokens[row["building"]], text=row["text"], unitCode=row["unitCode"]
    )
    return await c.post(
        "reports",
        json=body | changes,
        headers={"Idempotency-Key": row["key"] if not changes else str(uuid4())},
    )


async def test_validation(api):
    for length in (0, 4, 5, 1000, 1001):
        res = await submit(api, text=" x".strip() * length + " ")
        assert res.status_code == (201 if length in (5, 1000) else 422)
        if res.status_code == 422:
            assert res.json()["error"]["code"] == "invalid_text"
    assert (await submit(api, 3)).status_code == 201
    assert (await api.db.reports.find_one({"unitCode": "31"}))["text"] == fixtures()[2][
        "text"
    ]
    bad_unit = await submit(api, unitCode="99")
    assert bad_unit.status_code == 422
    assert bad_unit.json()["error"]["code"] == "invalid_unit"
    assert (await submit(api, buildingId="B")).status_code == 422
    await api.db.buildings.update_many({}, {"$set": {"inviteExpiresAt": now()}})
    assert (await submit(api)).status_code == 403
    assert await api.db.reports.count_documents({}) == 3


async def test_retry(manager):
    a, b = await asyncio.gather(submit(manager), submit(manager))
    assert sorted([a.status_code, b.status_code]) == [200, 201]
    assert a.json() == b.json()
    await app.state.db.client.close()
    async with app.router.lifespan_context(app):
        assert (await submit(manager)).json() == a.json()
        rows = (await manager.get("buildings/A/reports")).json()
        assert rows["total"] == 1 and rows["items"][0]["text"] == fixtures()[1]["text"]
        conflict = await manager.post(
            "reports",
            json=dict(invite=manager.tokens["A"], unitCode="24", text="changed"),
            headers={"Idempotency-Key": fixtures()[1]["key"]},
        )
        assert conflict.status_code == 409


async def test_scope(manager):
    await manager.db.operatorSessions.update_many({}, {"$set": {"buildingIds": ["A"]}})
    assert (await manager.get("buildings/B/reports")).status_code == 404
    manager.cookies.clear()
    assert (await manager.get("buildings/A/reports")).status_code == 401


async def test_page_and_disable(manager):
    c = manager
    for n in range(1, 4):
        await submit(c, n)
    page = (await c.get("buildings/A/reports?limit=2")).json()
    rest = (
        await c.get("buildings/A/reports", params={"cursor": page["nextCursor"]})
    ).json()
    assert len({r["id"] for r in page["items"] + rest["items"]}) == 3
    assert rest["nextCursor"] is None
    assert (await c.get("buildings/A/reports?cursor=bad")).status_code == 422
    await c.db.buildings.update_many({}, {"$set": {"acceptingReports": False}})
    assert (await submit(c, 4)).status_code == 403
