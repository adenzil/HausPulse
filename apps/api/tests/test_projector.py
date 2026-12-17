import httpx
from app.main import app
from app.storage.db import digest
from test_completion import edit
from test_reports import submit
from test_review import base, link, report, route


async def test_projector_approval_and_scope(manager):
    endpoint = base + "projector"
    assert (await manager.get(endpoint)).json() == dict(
        buildingName="Lindenhof", matching="Rules mode", items=[]
    )
    rid = (await submit(manager, 19)).json()["receipt"]
    incident = (await route(manager, rid, title="<img src=x onerror=alert(1)>")).json()[
        "incidentId"
    ]
    assert (await edit(manager, incident, "draft", 1)).is_success
    assert (await manager.get(endpoint)).json()["items"] == []
    assert (await edit(manager, incident, "approve", 2)).is_success
    summary = dict(category="hot_water", status="open", reports=1, unitCount=1)
    assert (await manager.get(endpoint)).json() == dict(
        buildingName="Lindenhof", matching="Rules mode", items=[summary]
    )
    assert (await manager.get("buildings/B/projector")).json()["items"] == []

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url=manager.base_url,
        headers={"Origin": manager.headers["Origin"]},
    ) as audience:
        assert (
            await audience.post("intake/context", json={"invite": manager.tokens["A"]})
        ).status_code == 200
        assert (await audience.get(endpoint)).status_code == 401
        assert (await audience.get(base + "reports")).status_code == 401
        assert (await edit(audience, incident, "resolve", 3)).status_code == 401

    second = await report(manager, 20)
    assert (await link(manager, second, incident, 3)).is_success
    assert (await manager.get(endpoint)).json()["items"] == []
    assert (await edit(manager, incident, "draft", 4)).is_success
    assert (await edit(manager, incident, "approve", 5)).is_success
    assert (await edit(manager, incident, "resolve", 6)).is_success
    assert (await manager.get(endpoint)).json()["items"] == [
        summary | dict(status="resolved", reports=2, unitCount=2)
    ]

    await manager.db.operatorSessions.update_one(
        {"_id": digest(manager.cookies["hp"])}, {"$set": {"buildingIds": ["B"]}}
    )
    assert (await manager.get(endpoint)).status_code == 404
