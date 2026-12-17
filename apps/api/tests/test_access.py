from app.storage.db import now, seed

from scripts.seed import fixtures


async def test_bootstrap(api):
    assert (await api.get("health")).json()["ready"]
    assert await seed(api.db, api.tokens.copy()) == api.tokens
    assert await api.db.buildings.count_documents({}) == 2
    assert len(fixtures()) == 30
    assert (await api.post("intake/context", json={"invite": "bad"})).status_code == 403
    assert (await api.post("intake/context", json={"invite": api.tokens["B"]})).json()[
        "name"
    ] == "Hofgarten"
    assert (await api.get("session")).status_code == 401
    assert (await api.post("session", json={"password": "x"})).status_code == 401


async def test_auth(manager):
    assert (await manager.get("session")).status_code == 200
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
