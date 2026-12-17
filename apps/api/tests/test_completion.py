import pytest
from app.domain.draft import render
from app.main import app
from app.matching.rules import drain
from test_reports import submit
from test_review import base, create, detail, link, report, route

from scripts.reset import reset
from scripts.seed import fixtures


async def edit(c, i, action, version):
    return await c.post(
        base + f"incidents/{i}/{action}", json={"expectedVersion": version}
    )


async def test_draft(manager):
    c = manager
    first, i = await create(c)
    assert (await edit(c, i, "approve", 1)).status_code == 409
    draft = (await edit(c, i, "draft", 1)).json()["draft"]
    assert draft["basedOnVersion"] == 2 and "Lindenhof" in draft["text"]
    second = await report(c, 2)
    assert (await link(c, second, i, 2)).is_success
    assert (await edit(c, i, "approve", 2)).status_code == 409
    assert (await detail(c, i))["draft"] is None
    d = (await edit(c, i, "draft", 3)).json()
    assert "Wohnungen laut Meldungen: 2" in d["draft"]["text"]
    assert (await edit(c, i, "approve", 4)).json()["draft"]["approvedAt"]
    assert (await edit(c, i, "approve", 5)).status_code == 409
    assert (await link(c, second, i, 5, "detach", 2)).is_success
    assert (await detail(c, i))["draft"] is None
    assert (await edit(c, i, "resolve", 6)).is_success
    third = await report(c, 3)
    assert all(
        not r["match"]["candidates"]
        for r in (await c.get(base + "reports")).json()["items"]
    )
    assert (await link(c, third, i, 7)).status_code == 409
    assert (await edit(c, i, "draft", 7)).status_code == 409
    assert (await c.get(base + "incidents")).json()["total"] == 0


def test_time():
    assert "17.12.2026 um 10:00" in render(
        "Lindenhof",
        "lift",
        dict(firstSeen=fixtures()[0]["createdAt"], reports=2, unitCount=1),
    )


async def test_timeout(manager):
    from app.matching.voyage import Unavailable

    class Timeout:
        async def retrieve(self, db, report):
            raise Unavailable("provider") from TimeoutError()

    r = (await submit(manager)).json()["receipt"]
    await drain(manager.db, Timeout())
    assert (await manager.db.reports.find_one({"_id": r}))["match"]["mode"] == "rules"
    assert (await route(manager, r)).is_success


async def test_resume(manager):
    import asyncio

    r = (await submit(manager)).json()["receipt"]
    assert (await manager.db.reports.find_one({"_id": r}))["match"][
        "state"
    ] == "pending"
    async with app.router.lifespan_context(app):
        await asyncio.sleep(1.3)
        assert (await manager.db.reports.find_one({"_id": r}))["match"][
            "state"
        ] == "ready"
        assert (await submit(manager)).status_code == 200


@pytest.mark.parametrize(
    "env,name,answer",
    [
        ("prod", "hauspulse_demo", ""),
        ("demo", "hauspulse_test", ""),
        ("demo", "hauspulse_demo", "wrong"),
    ],
)
async def test_guard(env, name, answer, monkeypatch):
    monkeypatch.setenv("APP_ENV", env)
    monkeypatch.setenv("MONGODB_DB", name)
    monkeypatch.setattr("builtins.input", lambda _: answer)
    with pytest.raises(SystemExit):
        await reset()
