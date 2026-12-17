"""Evaluate fixed synthetic incident membership in rules or opt-in Atlas mode."""

import argparse
import asyncio
import json
import math
import os
import time
from pathlib import Path
from uuid import uuid4

import httpx
from app.config import load_env
from app.matching.atlas import Atlas, configured, passes_thresholds, vector_query
from app.matching.rules import enrich
from app.matching.voyage import DIMENSIONS, MODEL, Voyage
from pymongo import AsyncMongoClient

from scripts.seed import fixtures
from scripts.vector_smoke import ensure_local_index

ANCHOR_CASES = {"F01", "F05", "F08", "F10"}
# Explicit pairs for reporting cross-language successes on the synthetic corpus.
CROSS_LANGUAGE = {
    "F02": "F01",
    "F03": "F01",
    "F09": "F05",
    "F11": "F08",
    "F12": "F05",
    "F13": "F10",
    "F21": "F01",
    "F23": "F08",
    "F24": "F10",
}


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


def accepted(row, thresholds):
    if (
        row["mode"] == "atlas"
        and thresholds
        and passes_thresholds(row["scores"], *thresholds)
    ):
        return row["topCategory"]
    return None


def calibrate(development):
    ranked = [row for row in development if row["mode"] == "atlas" and row["scores"]]
    minima = {r["scores"][0] for r in ranked}
    # Single-candidate development matches give no evidence for a wider margin.
    margins = {
        math.nextafter(0.0, 1.0),
        *(r["scores"][0] - r["scores"][1] for r in ranked if len(r["scores"]) > 1),
    }
    best = None
    max_correct = 0
    for minimum in sorted(minima, reverse=True):
        for margin in sorted(margins, reverse=True):
            selected = [(r, accepted(r, (minimum, margin))) for r in ranked]
            matches = [r for r, category in selected if category is not None]
            if len(matches) > max_correct and all(
                r["topCategory"] == r["expected"] for r in matches
            ):
                best, max_correct = (minimum, margin), len(matches)
    return best


async def wait_for_anchors(db, provider, building, vectors):
    scope = dict(buildingId=building, status="open", model=MODEL)
    async with asyncio.timeout(90):
        while True:
            for incident, vector in vectors.items():
                query = vector_query(provider.index, scope, vector)
                query["$vectorSearch"]["limit"] = len(vectors)
                hits = await (await db.incidents.aggregate([query])).to_list()
                if not any(hit["_id"] == incident for hit in hits):
                    break
            else:
                return
            await asyncio.sleep(1)


async def evaluate(db, provider=None):
    if db.name != ("hauspulse_eval" if provider else "hauspulse_test"):
        raise ValueError("Dedicated evaluation database required")
    if provider:
        await provider.check_index(db)
    buildings = {"A": uuid4().hex, "B": uuid4().hex}
    rows = fixtures()
    anchors = {uuid4().hex: r for r in rows if r["case"] in ANCHOR_CASES}
    results = {"development": [], "held_out": []}
    thresholds = None
    try:
        vectors = {}
        for incident, row in anchors.items():
            document = dict(
                _id=incident,
                buildingId=buildings["A"],
                status="open",
                category=row["expected"],
                anchorReportId=uuid4().hex,
            )
            if provider:
                vectors[incident] = await provider.voyage.embed(row["text"], "document")
                document.update(embedding=vectors[incident], model=MODEL)
            await db.incidents.insert_one(document)
        if provider:
            await wait_for_anchors(db, provider, buildings["A"], vectors)
        for n, row in enumerate(rows):
            if row["case"] in ANCHOR_CASES:
                continue
            if provider and n == 20:
                thresholds = calibrate(results["development"])
            start = time.perf_counter()
            match = await enrich(
                db,
                dict(text=row["text"], buildingId=buildings[row["building"]]),
                provider,
            )
            elapsed = (time.perf_counter() - start) * 1000
            candidates = match["candidates"]
            ranks = [anchors[c["incidentId"]]["case"] for c in candidates]
            scores = (
                [c["score"] for c in candidates] if match["mode"] == "atlas" else []
            )
            top = (
                anchors[candidates[0]["incidentId"]]["expected"] if candidates else None
            )
            expected = (
                row["expected"]
                if row["building"] == "A" and row["expected"] != "review"
                else None
            )
            results["development" if n < 20 else "held_out"].append(
                dict(
                    case=row["case"],
                    expected=expected,
                    mode=match["mode"],
                    fallbackReason=match.get("fallbackReason"),
                    ranks=ranks,
                    scores=scores,
                    topScore=scores[0] if scores else None,
                    runnerUp=scores[1] if len(scores) > 1 else None,
                    topCategory=top,
                    accepted=top if not provider else None,
                    elapsedMs=round(elapsed, 3),
                )
            )
    finally:
        await db.incidents.delete_many(
            {"buildingId": buildings["A"], "_id": {"$in": list(anchors)}}
        )
    report = {}
    for split, cases in results.items():
        if provider:
            for row in cases:
                row["accepted"] = accepted(row, thresholds)
        report[split] = dict(metrics=metrics(cases), cases=cases)
    if provider:
        cross_language = [
            dict(query=r["case"], anchor=r["ranks"][0], score=r["topScore"])
            for r in results["held_out"]
            if r["accepted"] is not None
            and r["accepted"] == r["expected"]
            and CROSS_LANGUAGE.get(r["case"]) == r["ranks"][0]
        ]
        report.update(
            model=MODEL, thresholds=thresholds, heldOutCrossLanguage=cross_language
        )
    return report


def fixture_transport():
    categories = {
        category: index
        for index, category in enumerate(
            ("hot_water", "lift", "heating", "leak", "review")
        )
    }
    inputs = {row["text"]: categories[row["expected"]] for row in fixtures()}

    def respond(request):
        (text,) = json.loads(request.content)["input"]
        embedding = [0.0] * DIMENSIONS
        embedding[inputs[text]] = 1.0
        return httpx.Response(
            200, json=dict(model=MODEL, data=[dict(index=0, embedding=embedding)])
        )

    return httpx.MockTransport(respond)


async def main(args):
    load_env()
    provider = None
    uri = "mongodb://127.0.0.1:27017/?replicaSet=rs0&directConnection=true"
    database = "hauspulse_test"
    if args.atlas:
        if os.getenv("MONGODB_DB") != "hauspulse_eval" or not os.getenv("MONGODB_URI"):
            raise SystemExit(
                "Set MONGODB_URI and MONGODB_DB=hauspulse_eval for evaluation."
            )
        provider = configured()
        if not provider:
            raise SystemExit("Explicit hosted embedding configuration is required.")
        uri, database = os.environ["MONGODB_URI"], "hauspulse_eval"
    elif args.atlas_local:
        uri, database = (
            "mongodb://127.0.0.1:27019/?directConnection=true",
            "hauspulse_eval",
        )
    else:
        os.environ["MATCH_MODE"] = "rules"
    try:
        async with AsyncMongoClient(uri, serverSelectionTimeoutMS=5000) as client:
            db = client[database]
            if args.atlas_local:
                index = await ensure_local_index(db)
                provider = Atlas(Voyage("test", fixture_transport()), index)
            results = await evaluate(db, provider)
    finally:
        if provider:
            await provider.voyage.client.aclose()
    for split in ("development", "held_out"):
        print(split, results[split]["metrics"])
    mode = "atlas-local" if args.atlas_local else "atlas" if args.atlas else "rules"
    if provider:
        results["embeddingSource"] = "fixture-derived" if args.atlas_local else "Voyage"
    path = Path(".local") / f"{mode}-evaluation.json"
    path.parent.mkdir(mode=0o700, exist_ok=True)
    path.write_text(json.dumps(results, indent=2))
    if provider and (
        not results["heldOutCrossLanguage"]
        or results["held_out"]["metrics"]["incorrect"]
    ):
        raise SystemExit(f"Atlas gate failed. See {path} for the outcome.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--atlas",
        action="store_true",
        help="Use explicitly authorized Voyage and Atlas services",
    )
    modes.add_argument(
        "--atlas-local",
        action="store_true",
        help="Use fixture vectors and loopback Atlas Local",
    )
    asyncio.run(main(parser.parse_args()))
