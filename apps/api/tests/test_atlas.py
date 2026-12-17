import json
from unittest.mock import AsyncMock

import httpx
import pytest
from app.matching.atlas import Atlas, configured, preferred
from app.matching.rules import drain, enrich
from app.matching.voyage import MODEL, Unavailable, Voyage, valid_vector
from app.storage.incidents import save_anchor
from pymongo.errors import OperationFailure
from test_reports import submit
from test_review import base, create, link

from scripts.seed import fixtures

vector = [1.0] + [0.0] * 1023


def response():
    return httpx.Response(
        200, json={"model": MODEL, "data": [{"index": 0, "embedding": vector}]}
    )


@pytest.fixture
async def atlas(monkeypatch):
    monkeypatch.setenv("VECTOR_MIN_MARGIN", "")
    monkeypatch.setenv("VECTOR_MIN_SCORE", "")
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return response()

    provider = Atlas(Voyage("test", httpx.MockTransport(handler)), "incident_v1")
    provider.requests = requests
    monkeypatch.setattr(provider, "check_index", AsyncMock())
    yield provider
    await provider.voyage.client.aclose()


async def test_opt_in(manager, monkeypatch):
    monkeypatch.setenv("VOYAGE_API_KEY", "test")
    assert configured() is None
    monkeypatch.setenv("MATCH_MODE", "atlas")
    assert configured() is None
    assert (await manager.get("session")).json()["matching"] == "Rules fallback"
    monkeypatch.setenv("ALLOW_HOSTED_EMBEDDINGS", "true")
    monkeypatch.setenv("PUBLIC_INTAKE", "false")
    monkeypatch.setenv("VOYAGE_MODEL", MODEL)
    provider = configured()
    assert provider is not None
    await provider.voyage.client.aclose()
    monkeypatch.setenv("PUBLIC_INTAKE", "true")
    assert configured() is None


async def test_cache(atlas):
    for purpose in ["document", "document", "query", "query"]:
        assert await atlas.voyage.embed("No hot water", purpose) == vector
    assert [r["input_type"] for r in atlas.requests] == ["document", "query"]
    assert atlas.requests[0] == dict(
        input=["No hot water"],
        input_type="document",
        output_dimension=1024,
        model=MODEL,
    )
    for value in ([], [0] * 1024, [True] * 1024, [float("inf")] * 1024, ["1"] * 1024):
        assert not valid_vector(value)


@pytest.mark.parametrize(
    "status,count", [(401, 1), (429, 2), (503, 2), (200, 1), (0, 2)]
)
async def test_bad_provider(status, count):
    calls = []

    def handler(request):
        calls.append(request)
        if not status:
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(
            status, json={"model": MODEL, "data": [{"index": 0, "embedding": [1, 2]}]}
        )

    voyage = Voyage("test", httpx.MockTransport(handler))
    async with voyage.client:
        with pytest.raises(Unavailable):
            await voyage.embed("No hot water", "query")
    assert len(calls) == count


async def test_privacy_and_abstention(manager, atlas):
    await create(manager)
    await atlas.maintain(manager.db)
    assert len(atlas.requests) == 1
    for text in [
        "No hot water, test@example.invalid",
        "Call +49 123 1234567",
        "Unit 22 has no hot water",
        "Lindenhof no hot water",
        fixtures()[15]["text"],
        fixtures()[18]["text"],
        "Lift is broken but works again",
    ]:
        result = await enrich(manager.db, dict(buildingId="A", text=text), atlas)
        assert result["fallbackReason"] in ("privacy", "excluded")
        if result["fallbackReason"] == "excluded":
            assert not result["candidates"]
    assert len(atlas.requests) == 1


async def test_privacy_anchor(manager, atlas):
    r, i = await create(manager)
    await manager.db.reports.update_one(
        {"_id": r}, {"$set": {"text": "No hot water test@example.invalid"}}
    )
    await atlas.maintain(manager.db)
    assert not atlas.requests
    assert "embedding" not in await manager.db.incidents.find_one({"_id": i})


async def test_index_failure(manager, atlas, monkeypatch):
    _, i = await create(manager)
    atlas.check_index.side_effect = OperationFailure("missing")
    result = await enrich(
        manager.db, dict(buildingId="A", text="kein warmes Wasser"), atlas
    )
    assert not atlas.requests and result["mode"] == "rules"
    assert result["candidates"] == [
        dict(incidentId=i, score=None, reason="same_symptom")
    ]
    assert result["fallbackReason"] == "search_unavailable"


async def test_results(manager, atlas, monkeypatch):
    db = manager.db
    r, i = await create(manager)
    _, j = await create(manager, 5, category="lift")
    await atlas.maintain(db)
    await atlas.maintain(db)
    for fake, status, building in [
        ("foreign", "open", "B"),
        ("closed", "resolved", "A"),
    ]:
        await db.incidents.insert_one(
            dict(
                _id=fake,
                buildingId=building,
                status=status,
                model=MODEL,
                anchorReportId=r,
                category="hot_water",
            )
        )

    async def search(collection, pipeline, **kwargs):
        assert pipeline[0]["$vectorSearch"] == dict(
            index="incident_v1",
            path="embedding",
            queryVector=vector,
            filter=dict(buildingId="A", status="open", model=MODEL),
            numCandidates=60,
            limit=3,
        )
        return AsyncMock(
            to_list=AsyncMock(
                return_value=[
                    dict(_id=k, anchorReportId=r, score=0.9)
                    for k in ["foreign", "closed", j, i]
                ]
            )
        )

    second = (await submit(manager, 2)).json()["receipt"]
    with monkeypatch.context() as patch:
        patch.setattr(type(db.incidents), "aggregate", search)
        await drain(db, atlas)
    row = (await manager.get(base + "reports")).json()["items"][0]
    assert row["match"]["mode"] == "atlas"
    assert row["match"]["candidates"] == [
        dict(incidentId=i, reason="semantic_similarity", score=0.9, preferred=False)
    ]
    assert row["incidentId"] is None and "embedding" not in row
    assert (await link(manager, second, i, 1)).is_success
    assert (await link(manager, r, i, 2, "detach", 2)).is_success
    assert not await save_anchor(db, "A", i, r, 1, vector, MODEL)
    await atlas.maintain(db)
    updated = await db.incidents.find_one({"_id": i})
    assert updated["anchorReportId"] == second and updated["embedding"] == vector
    assert atlas.requests[-1]["input_type"] == "document"


def test_calibration(monkeypatch):
    monkeypatch.setenv("VECTOR_MIN_SCORE", "")
    assert not preferred([0.99])
    monkeypatch.setenv("VECTOR_MIN_SCORE", "0.8")
    monkeypatch.setenv("VECTOR_MIN_MARGIN", "0.05")
    assert not preferred([0.79])
    assert not preferred([0.94, 0.93])
    assert preferred([0.91, 0.73])


def test_index_definition():
    from pathlib import Path

    from app.matching.atlas import compatible

    definition = json.loads(Path("infra/incident_v1.json").read_text())
    index = dict(queryable=True, type="vectorSearch", latestDefinition=definition)
    assert compatible(index)
    assert not compatible(dict(index, queryable=False))
    definition["fields"][0]["numDimensions"] = 256
    assert not compatible(index)
    definition["fields"][0]["numDimensions"] = 1024
    definition["fields"].pop()
    assert not compatible(index)


async def test_no_anchor_or_foreign(manager, atlas):
    await create(manager)
    await atlas.maintain(manager.db)
    r = fixtures()[6]
    result = await enrich(manager.db, dict(buildingId="B", text=r["text"]), atlas)
    assert result["mode"] == "rules" and result["fallbackReason"] == "no_anchor"
    assert not result["candidates"]
    assert len(atlas.requests) == 1


async def test_transient_recovery():
    responses = iter([httpx.Response(503), response()])
    voyage = Voyage("test", httpx.MockTransport(lambda req: next(responses)))
    async with voyage.client:
        assert await voyage.embed("No hot water", "query") == vector


async def test_late_query_cannot_restore_dismissed_hint(manager, atlas):
    from test_review import route

    await create(manager)
    await atlas.maintain(manager.db)
    r = (await submit(manager, 2)).json()["receipt"]

    async def delayed(db, report):
        assert (await route(manager, r, "dismiss")).is_success
        return dict(state="ready", mode="atlas", category="hot_water", candidates=[])

    atlas.retrieve = delayed
    await drain(manager.db, atlas)
    assert (await manager.db.reports.find_one({"_id": r}))["match"][
        "state"
    ] == "dismissed"


async def test_one_excluded_incident_does_not_block_valid_anchors(
    manager, atlas, monkeypatch
):
    db = manager.db
    r1, i1 = await create(manager)
    await atlas.maintain(db)
    r2, i2 = await create(manager, 2, title="Audience hot water")
    await db.reports.update_one({"_id": r2}, {"$set": {"source": "audience"}})
    await atlas.maintain(db)
    assert atlas.failed[r2] == "excluded"

    async def search(collection, pipeline, **kwargs):
        return AsyncMock(
            to_list=AsyncMock(
                return_value=[dict(_id=i1, anchorReportId=r1, score=0.92)]
            )
        )

    with monkeypatch.context() as patch:
        patch.setattr(type(db.incidents), "aggregate", search)
        result = await enrich(
            db, dict(buildingId="A", text=fixtures()[20]["text"]), atlas
        )
    assert result["mode"] == "atlas"
    assert [c["incidentId"] for c in result["candidates"]] == [i1]


async def test_transient_anchor_failure_expires_and_requeues_waiting_reports(
    manager, atlas, monkeypatch
):
    from types import SimpleNamespace

    clock = SimpleNamespace(monotonic=lambda: 100.0)
    monkeypatch.setattr("app.matching.atlas.time", clock)

    # Unseen paraphrase F21 arrives before any anchor exists -> category=other, no_anchor.
    paraphrase_id = (await submit(manager, 21)).json()["receipt"]
    await drain(manager.db, atlas)
    waiting = await manager.db.reports.find_one({"_id": paraphrase_id})
    assert waiting["match"]["category"] == "other"
    assert waiting["match"]["fallbackReason"] == "no_anchor"

    # Creating a hot_water incident requeues the waiting 'other' report.
    first_id, incident_id = await create(manager, 1)
    requeued = await manager.db.reports.find_one({"_id": paraphrase_id})
    assert requeued["match"]["state"] == "pending"

    # Simulate a transient provider error while maintaining the anchor.
    original_embed = atlas.voyage.embed

    async def fail_once(text, purpose):
        raise Unavailable("provider")

    monkeypatch.setattr(atlas.voyage, "embed", fail_once)
    await atlas.maintain(manager.db)
    assert atlas.failed[first_id] == "provider"

    # Drain while anchor is still missing -> falls back with provider.
    await drain(manager.db, atlas)
    # Restore provider and advance monotonic clock past transient TTL.
    monkeypatch.setattr(atlas.voyage, "embed", original_embed)
    clock.monotonic = lambda: 165.0
    await atlas.maintain(manager.db)
    updated = await manager.db.incidents.find_one({"_id": incident_id})
    assert updated.get("embedding") == vector

    # Verify permanent privacy failures do NOT expire after TTL.
    atlas._record_failure("priv-report", "privacy")
    clock.monotonic = lambda: 500.0
    assert atlas._get_failure("priv-report") == "privacy"
