import os

import httpx
import pytest
from app.main import app
from app.storage.db import seed


@pytest.fixture
async def api(monkeypatch, request):
    monkeypatch.setenv("MATCH_MODE", "rules")
    monkeypatch.setenv("ALLOW_HOSTED_EMBEDDINGS", "false")
    monkeypatch.setenv("VOYAGE_API_KEY", "")
    monkeypatch.setenv("MONGODB_DB", "hauspulse_test")
    monkeypatch.setenv(
        "MONGODB_URI", "mongodb://127.0.0.1:27017/?replicaSet=rs0&directConnection=true"
    )
    monkeypatch.setenv("OPERATOR_PASSWORD", "test-pass")
    audience_enabled = getattr(request, "param", False)
    origin = "https://localhost:5173" if audience_enabled else "http://localhost:5173"
    monkeypatch.setenv("APP_ORIGIN", origin)
    monkeypatch.setenv("PUBLIC_INTAKE", "true" if audience_enabled else "false")
    monkeypatch.setenv("AUDIENCE_ORIGIN", "https://intake.example.test")
    async with app.router.lifespan_context(app):
        db = app.state.db
        assert db.name == "hauspulse_test"
        for col in ["buildings", "reports", "incidents", "operatorSessions"]:
            await db[col].delete_many({})
        tokens = await seed(db, {})
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url=origin + "/api/v1/",
            headers={"Origin": os.environ["APP_ORIGIN"]},
        ) as c:
            c.db = db
            c.tokens = tokens
            yield c


@pytest.fixture
async def manager(api):
    response = await api.post("session", json={"password": "test-pass"})
    api.headers["X-CSRF-Token"] = response.json()["csrfToken"]
    return api
