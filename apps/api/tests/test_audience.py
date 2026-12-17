from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx
import pytest
from app.audience import CHOICES, RateLimits, audience_origin
from app.main import app
from app.matching.atlas import Atlas
from app.matching.rules import classify, enrich
from app.routes import reports
from app.storage.db import digest, now

PUBLIC = "https://intake.example.test"
A = "buildings/A/audience"


def phone(host="198.51.100.1", origin=PUBLIC):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, client=(host, 54321)),
        base_url=origin + "/api/v1/",
        headers={"Origin": origin},
    )


def token(result):
    assert result.is_success, result.text
    data = result.json()
    assert data["qrImage"].startswith("data:image/svg+xml;base64,")
    parsed = urlsplit(data["url"])
    assert parsed.path == "/report" and parsed.netloc == "intake.example.test"
    assert not parsed.query
    return parse_qs(parsed.fragment)["invite"][0]


async def submit(visitor, invite, *, key=None, **changes):
    body = {"invite": invite, "unitCode": "24", "text": CHOICES["DE"][0]} | changes
    return await visitor.post(
        "reports", json=body, headers={"Idempotency-Key": key or str(uuid4())}
    )


@pytest.mark.parametrize("api", [True], indirect=True)
async def test_audience_intake_only_with_hashed_expiring_invitation(manager):
    assert (await manager.get(A)).json() == {"expiresAt": None}
    assert (
        await manager.post(A, headers={"X-CSRF-Token": "invalid"})
    ).status_code == 403
    invite = token(await manager.post(A))
    stored = await manager.db.buildings.find_one({"_id": "A"})
    assert stored["audienceInvite"]["hash"] == digest(invite)
    assert invite not in str(stored)
    assert stored["audienceInvite"]["expiresAt"] > now()

    async with phone(origin="http://intake.example.test") as plaintext:
        assert (
            await plaintext.post("intake/context", json={"invite": invite})
        ).status_code == 404

    async with phone() as visitor:
        for path in [
            "/manage",
            "/present",
            "/docs",
            "/api/v1/health",
            "/api/v1/session",
            "/api/v1/buildings/A/reports",
            "/api/v1/buildings/A/projector",
        ]:
            assert (await visitor.get(path)).status_code == 404
        assert (
            await visitor.post("session", json={"password": "test-pass"})
        ).status_code == 404
        assert (await visitor.post(A)).status_code == 404
        denied = await visitor.post(
            "intake/context",
            json={"invite": invite},
            headers={"Origin": "http://localhost:5173"},
        )
        assert denied.status_code == 403
        assert (
            await visitor.post("intake/context", json={"invite": manager.tokens["A"]})
        ).status_code == 403
        context = await visitor.post("intake/context", json={"invite": invite})
        assert context.json()["choices"] == CHOICES
        assert context.headers["Referrer-Policy"] == "no-referrer"
        assert not context.json()["hosted"]
        assert (
            await submit(visitor, invite, text="Allow my own arbitrary text")
        ).status_code == 422
        key = str(uuid4())
        receipt = await submit(visitor, invite, key=key)
        assert receipt.status_code == 201
        repeat = await submit(visitor, invite, key=key)
        assert repeat.status_code == 200 and repeat.json() == receipt.json()
        # Default source limit is 10 per minute (5 calls used above).
        for _ in range(5):
            assert (
                await visitor.post("intake/context", json={"invite": invite})
            ).is_success
        limited = await submit(visitor, invite)
        assert limited.status_code == 429
        assert 1 <= int(limited.headers["Retry-After"]) <= 60

    row = await manager.db.reports.find_one({"_id": receipt.json()["receipt"]})
    assert row["source"] == "audience" and row["buildingId"] == "A"
    assert row["text"] == CHOICES["DE"][0]
    assert (await manager.get("buildings/A/reports")).json()["total"] == 1
    assert (await manager.get("buildings/B/reports")).json()["total"] == 0
    assert (
        await manager.post("intake/context", json={"invite": invite})
    ).status_code == 403

    class NoHostedCalls:
        async def retrieve(self, db, report):
            pytest.fail("Audience report reached a hosted provider")

    assert (await enrich(manager.db, row, NoHostedCalls()))["mode"] == "rules"

    await manager.db.incidents.insert_one(
        {
            "_id": "test-inc",
            "buildingId": "A",
            "status": "open",
            "anchorReportId": row["_id"],
        },
    )
    await manager.db.reports.update_one(
        {"_id": row["_id"]}, {"$set": {"incidentId": "test-inc"}}
    )

    class NoHostedAnchors:
        async def embed(self, text, purpose):
            pytest.fail("Audience anchor reached a hosted provider")

    class ReadyAtlas(Atlas):
        async def check_index(self, db):
            return None

    atlas = ReadyAtlas(NoHostedAnchors(), "test-index")
    await atlas.maintain(manager.db)
    assert atlas.failed[row["_id"]] == "excluded"


@pytest.mark.parametrize("api", [True], indirect=True)
async def test_audience_reissue_revoke_and_server_side_expiry(manager, monkeypatch):
    first = token(await manager.post(A))
    second = token(await manager.post(A))
    assert first != second
    async with phone() as visitor:
        assert (await submit(visitor, first)).status_code == 403
        assert (
            await visitor.post("intake/context", json={"invite": second})
        ).is_success
        assert (await manager.delete(A)).status_code == 204
        assert (await submit(visitor, second)).status_code == 403
        third = token(await manager.post(A))
        await manager.db.buildings.update_one(
            {"_id": "A"}, {"$set": {"audienceInvite.expiresAt": now()}}
        )
        assert (await submit(visitor, third)).status_code == 403

        fourth = token(await manager.post(A))
        original = reports.intake_building

        async def revoke_during_submit(request, code):
            building = await original(request, code)
            await manager.delete(A)
            return building

        monkeypatch.setattr(reports, "intake_building", revoke_during_submit)
        assert (await submit(visitor, fourth)).status_code == 403
    assert await manager.db.reports.count_documents({}) == 0


@pytest.mark.parametrize("api", [True], indirect=True)
async def test_audience_invitation_rate_limit_is_shared_across_sources(
    manager, monkeypatch
):
    clock = SimpleNamespace(monotonic=lambda: 60)
    monkeypatch.setattr("app.audience.time", clock)
    invite = token(await manager.post(A))
    for n in range(12):
        async with phone(f"198.51.100.{n + 1}") as visitor:
            for _ in range(5):
                assert (
                    await visitor.post("intake/context", json={"invite": invite})
                ).is_success
    async with phone("198.51.100.40") as visitor:
        limited = await visitor.post("intake/context", json={"invite": invite})
        assert limited.status_code == 429
        assert limited.headers["Retry-After"] == "60"
        clock.monotonic = lambda: 100
        earlier = await visitor.post("intake/context", json={"invite": invite})
        assert earlier.status_code == 429
        assert earlier.headers["Retry-After"] == "20"
        clock.monotonic = lambda: 120
        assert (
            await visitor.post("intake/context", json={"invite": invite})
        ).is_success


async def test_audience_loopback_http_operator_cookie_and_custom_rate_limit(
    monkeypatch,
):
    monkeypatch.setenv("MATCH_MODE", "rules")
    monkeypatch.setenv("ALLOW_HOSTED_EMBEDDINGS", "false")
    monkeypatch.setenv("VOYAGE_API_KEY", "")
    monkeypatch.setenv("MONGODB_DB", "hauspulse_test")
    monkeypatch.setenv(
        "MONGODB_URI", "mongodb://127.0.0.1:27017/?replicaSet=rs0&directConnection=true"
    )
    monkeypatch.setenv("OPERATOR_PASSWORD", "test-pass")
    monkeypatch.setenv("APP_ORIGIN", "http://localhost:8000")
    monkeypatch.setenv("PUBLIC_INTAKE", "true")
    monkeypatch.setenv("AUDIENCE_ORIGIN", "https://intake.example.test")
    monkeypatch.setenv("AUDIENCE_SOURCE_LIMIT", "15")

    async with app.router.lifespan_context(app):
        assert app.state.rate_limits.source_limit == 15
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://localhost:8000/api/v1/",
            headers={"Origin": "http://localhost:8000"},
        ) as operator:
            res = await operator.post("session", json={"password": "test-pass"})
            assert res.status_code == 200
            assert "secure" not in res.headers["set-cookie"].lower()
            assert (await operator.get("session")).status_code == 200

        async with phone(origin="https://intake.example.test:443") as explicit_port:
            # Explicit :443 matches https://intake.example.test (invalid invite -> 403, not 404).
            resp = await explicit_port.post(
                "intake/context",
                json={"invite": "missing"},
                headers={"Origin": "https://intake.example.test"},
            )
            assert resp.status_code == 403

    monkeypatch.setenv("AUDIENCE_SOURCE_LIMIT", "0")
    with pytest.raises(RuntimeError, match="positive integer"):
        RateLimits()


async def test_qr_disabled_by_default(manager):
    assert (await manager.post(A)).status_code == 404
    async with phone() as visitor:
        assert (
            await visitor.post("intake/context", json={"invite": manager.tokens["A"]})
        ).status_code == 404


@pytest.mark.parametrize(
    "unsafe",
    [
        "http://intake.example.test",
        "https://localhost:8000",
        "https://intake.example.test/path",
    ],
)
def test_audience_requires_separate_https_origin(unsafe, monkeypatch):
    monkeypatch.setenv("PUBLIC_INTAKE", "true")
    monkeypatch.setenv("APP_ORIGIN", "http://localhost:5173")
    monkeypatch.setenv("MATCH_MODE", "rules")
    monkeypatch.setenv("AUDIENCE_ORIGIN", unsafe)
    with pytest.raises(RuntimeError, match="separate HTTPS"):
        audience_origin()


@pytest.mark.parametrize("api", [True], indirect=True)
async def test_audience_presets_match_across_languages_and_reject_held_out(manager):
    expected = ["hot_water", "lift", "heating"]
    for messages in CHOICES.values():
        assert [classify(text) for text in messages] == expected
    assert classify("Kaloriferler buz gibi.") == "other"

    invite = token(await manager.post(A))
    async with phone() as visitor:
        held_out = await submit(visitor, invite, text="Kaloriferler buz gibi.")
        assert held_out.status_code == 422
        assert held_out.json()["error"]["code"] == "invalid_preset"

        first = await submit(visitor, invite, unitCode="12", text=CHOICES["EN"][2])
        assert first.status_code == 201
        first_id = first.json()["receipt"]
        created = await manager.post(
            f"buildings/A/reports/{first_id}/route",
            json={
                "action": "create",
                "reportVersion": 1,
                "category": "heating",
                "title": "No heating",
            },
        )
        assert created.status_code == 201
        incident_id = created.json()["incidentId"]

        second = await submit(visitor, invite, unitCode="24", text=CHOICES["TR"][2])
        assert second.status_code == 201
        row = await manager.db.reports.find_one({"_id": second.json()["receipt"]})
        match = await enrich(manager.db, row)
        assert match["mode"] == "rules"
        assert match["category"] == "heating"
        assert [c["incidentId"] for c in match["candidates"]] == [incident_id]
