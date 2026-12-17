"""Exercise a real MongoDB Atlas Local index with deterministic transport doubles."""

import asyncio
import json
import time
from pathlib import Path
from uuid import uuid4

import httpx
from app.matching.atlas import Atlas
from app.matching.rules import enrich
from app.matching.voyage import MODEL, Voyage
from pymongo import AsyncMongoClient, MongoClient
from pymongo.operations import SearchIndexModel

from scripts.seed import fixtures


async def ensure_local_index(db):
    if db.name not in {"hauspulse_test", "hauspulse_eval"}:
        raise ValueError("Test database required")
    name = "incident_v1"
    if "incidents" not in await db.list_collection_names():
        await db.create_collection("incidents")
    existing = await (await db.incidents.list_search_indexes(name)).to_list()
    if not existing:
        await db.incidents.create_search_index(
            SearchIndexModel(
                definition=json.loads(Path("infra/incident_v1.json").read_text()),
                name=name,
                type="vectorSearch",
            )
        )
    for _ in range(90):
        indexes = await (await db.incidents.list_search_indexes(name)).to_list()
        if indexes and indexes[0].get("queryable"):
            break
        await asyncio.sleep(1)
    else:
        raise RuntimeError("Index did not become queryable")
    return name


async def smoke(db):
    if db.name != "hauspulse_test":
        raise ValueError("Test database required")
    name = await ensure_local_index(db)
    a, b = uuid4().hex, uuid4().hex
    source = uuid4().hex
    rows = fixtures()

    def embed(request):
        payload = json.loads(request.content)
        # Foreign/resolved vectors are closer to the query than the valid anchor.
        vector = ([1.0, 0.0] if payload["input_type"] == "query" else [0.8, 0.6]) + [
            0.0
        ] * 1022
        return httpx.Response(
            200, json=dict(model=MODEL, data=[dict(index=0, embedding=vector)])
        )

    provider = Atlas(Voyage("test", httpx.MockTransport(embed)), name)
    try:
        await db.reports.insert_one(
            dict(_id=source, buildingId=a, incidentId=source, text=rows[0]["text"])
        )
        incident = dict(
            category="hot_water", status="open", anchorReportId=source, version=1
        )
        await db.incidents.insert_one(dict(incident, _id=source, buildingId=a))
        for building, status in [(b, "open"), (a, "resolved")]:
            await db.incidents.insert_one(
                dict(
                    incident,
                    _id=uuid4().hex,
                    buildingId=building,
                    status=status,
                    model=MODEL,
                    embedding=[1.0] + [0.0] * 1023,
                )
            )
        await provider.maintain(db)
        assert (await db.incidents.find_one({"_id": source})).get("model") == MODEL
        for _ in range(45):
            result = await enrich(
                db, dict(buildingId=a, text=rows[1]["text"]), provider
            )
            if result["mode"] == "atlas":
                break
            await asyncio.sleep(1)
        assert result["mode"] == "atlas", result
        assert [c["incidentId"] for c in result["candidates"]] == [source]
        print(
            "Real local vector search passed with synthetic vectors. Foreign and resolved matches excluded."
        )
    finally:
        await provider.voyage.client.aclose()
        await db.incidents.delete_many({"buildingId": {"$in": [a, b]}})
        await db.reports.delete_one({"_id": source, "buildingId": a})


async def main():
    async with AsyncMongoClient(
        "mongodb://127.0.0.1:27019/?directConnection=true",
        serverSelectionTimeoutMS=5000,
    ) as client:
        await smoke(client.hauspulse_test)


if __name__ == "__main__":
    asyncio.run(main())


def wait_for_anchor():
    with MongoClient("mongodb://127.0.0.1:27019/?directConnection=true") as client:
        for _ in range(45):
            cursor = client.hauspulse_test.incidents.aggregate(
                [
                    {
                        "$vectorSearch": dict(
                            index="incident_v1",
                            path="embedding",
                            queryVector=[1.0] + [0.0] * 1023,
                            filter={
                                "buildingId": "A",
                                "status": "open",
                                "model": MODEL,
                            },
                            limit=1,
                            numCandidates=20,
                        )
                    }
                ]
            )
            if cursor.to_list():
                return
            time.sleep(1)
        raise TimeoutError("No indexed anchor")
