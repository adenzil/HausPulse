import httpx
from app.main import app
from app.storage.db import now, seed

from scripts.seed import fixtures


async def test_bootstrap(api):
    health = await api.get("health")
    assert health.json()["ready"]
    assert health.headers["X-Request-Id"].startswith("req_")
    assert health.headers["Cache-Control"] == "no-store"
    assert await seed(api.db, api.tokens.copy()) == api.tokens
    assert await api.db.buildings.count_documents({}) == 2
    indexes = await api.db.buildings.index_information()
    assert any(
        spec["key"] == [("audienceInvite.hash", 1)] for spec in indexes.values()
    )
    assert len(fixtures()) == 30
    bad_invite = await api.post("intake/context", json={"invite": "bad"})
    assert bad_invite.status_code == 403
    assert bad_invite.json()["error"]["requestId"] == bad_invite.headers["X-Request-Id"]
    assert (await api.post("intake/context", json={"invite": api.tokens["B"]})).json()[
        "name"
    ] == "Hofgarten"
    assert (await api.get("session")).status_code == 401
    assert (await api.post("session", json={"password": "x"})).status_code == 401


async def test_loopback_health_and_origin_guard(api):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://127.0.0.1:8000/api/v1/",
    ) as local:
        assert (await local.get("health")).status_code == 200
        assert (
            await local.get("health", headers={"Origin": "http://evil.invalid"})
        ).status_code == 403
        assert (await local.get("session")).status_code == 404


async def test_auth(manager):
    session = await manager.get("session")
    assert session.status_code == 200
    assert session.json()["buildings"] == [
        {"id": "A", "name": "Lindenhof"},
        {"id": "B", "name": "Hofgarten"},
    ]
    assert (
        await manager.delete("session", headers={"Origin": "http://wrong"})
    ).status_code == 403
    assert (
        await manager.delete("session", headers={"X-CSRF-Token": "wrong"})
    ).status_code == 403
    assert (await manager.delete("session")).status_code == 204
    assert (await manager.get("session")).status_code == 401


async def test_expired(manager):
    await manager.db.operatorSessions.update_many({}, {"$set": {"expiresAt": now()}})
    assert (await manager.get("session")).status_code == 401
