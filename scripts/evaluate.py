"""Reproducible, local-only rules baseline against fixed incident membership."""

import asyncio
import json
import os
import time
from pathlib import Path
from uuid import uuid4

from app.matching.rules import enrich
from pymongo import AsyncMongoClient

from scripts.seed import fixtures


def metrics(results):
    hits = sum(
        r["accepted"] == r["expected"] and r["accepted"] is not None for r in results
    )
    matches = sum(r["accepted"] is not None for r in results)
    positives = sum(r["expected"] is not None for r in results)
    return dict(
        correct=hits,
        incorrect=matches - hits,
        abstained=len(results) - matches,
        precision=hits / matches if matches else None,
        coverage=matches / len(results),
        recall=hits / positives if positives else None,
    )


async def evaluate(db):
    if db.name != "hauspulse_test":
        raise ValueError("Test database required")
    buildings = {"A": uuid4().hex, "B": uuid4().hex}
    rows = fixtures()
    anchors = {
        r["case"]: r["expected"]
        for r in rows
        if r["case"] in {"F01", "F05", "F08", "F10"}
    }
    ids = {uuid4().hex: case for case in anchors}
    results = {"development": [], "held_out": []}
    try:
        for i, case in ids.items():
            await db.incidents.insert_one(
                dict(
                    _id=i,
                    buildingId=buildings["A"],
                    status="open",
                    category=anchors[case],
                )
            )
        for n, r in enumerate(rows):
            if r["case"] in anchors:
                continue
            start = time.perf_counter()
            match = await enrich(
                db, dict(text=r["text"], buildingId=buildings[r["building"]])
            )
            elapsed = (time.perf_counter() - start) * 1000
            ranks = [ids[c["incidentId"]] for c in match["candidates"]]
            expected = (
                r["expected"]
                if r["building"] == "A" and r["expected"] != "review"
                else None
            )
            results["development" if n < 20 else "held_out"].append(
                dict(
                    case=r["case"],
                    expected=expected,
                    mode=match["mode"],
                    ranks=ranks,
                    topScore=None,
                    runnerUp=None,
                    accepted=anchors[ranks[0]] if ranks else None,
                    elapsedMs=round(elapsed, 3),
                )
            )
    finally:
        await db.incidents.delete_many(
            {"buildingId": buildings["A"], "_id": {"$in": list(ids)}}
        )
    return {k: dict(metrics=metrics(v), cases=v) for k, v in results.items()}


async def main():
    os.environ["MATCH_MODE"] = "rules"
    async with AsyncMongoClient(
        "mongodb://127.0.0.1:27017/?replicaSet=rs0&directConnection=true"
    ) as client:
        results = await evaluate(client.hauspulse_test)
    for k, v in results.items():
        print(k, v["metrics"])
    Path(".local/rules-evaluation.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
