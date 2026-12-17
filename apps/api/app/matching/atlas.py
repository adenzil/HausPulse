import asyncio
import math
import os
import time

from app.matching.rules import symptom
from app.matching.voyage import DIMENSIONS, MODEL, Unavailable, Voyage, screened
from app.storage.incidents import save_anchor
from pymongo.errors import PyMongoError


def configured():
    key = os.getenv("VOYAGE_API_KEY", "").strip()
    if (
        os.getenv("MATCH_MODE") != "atlas"
        or os.getenv("ALLOW_HOSTED_EMBEDDINGS") != "true"
        or os.getenv("PUBLIC_INTAKE", "false") != "false"
        or not key
        or not key.isascii()
        or not key.isprintable()
        or os.getenv("VOYAGE_MODEL", MODEL) != MODEL
    ):
        return None
    return Atlas(Voyage(key), os.getenv("VECTOR_INDEX", "incident_v1"))


def preferred(scores):
    try:
        minimum = float(os.getenv("VECTOR_MIN_SCORE", ""))
        margin = float(os.getenv("VECTOR_MIN_MARGIN", ""))
    except ValueError:
        return False
    return (
        0 < minimum <= 1
        and 0 < margin <= 1
        and scores[0] >= minimum
        and (len(scores) == 1 or scores[0] - scores[1] >= margin)
    )


def compatible(index):
    fields = index.get("latestDefinition", {}).get("fields", [])
    filters = {f.get("path") for f in fields if f.get("type") == "filter"}
    return (
        index.get("queryable")
        and index.get("type") == "vectorSearch"
        and {"buildingId", "status", "model"} <= filters
        and any(
            f.get("type") == "vector"
            and f.get("path") == "embedding"
            and f.get("numDimensions") == DIMENSIONS
            and f.get("similarity") == "cosine"
            for f in fields
        )
    )


class Atlas:
    def __init__(self, voyage: Voyage, index: str):
        self.voyage = voyage
        self.index = index
        self.checked = -math.inf
        self.ready = False
        self.failed = {}

    async def check_index(self, db):
        if time.monotonic() - self.checked >= 30:
            self.checked = time.monotonic()
            self.ready = False
            indexes = await db.incidents.list_search_indexes(self.index)
            async for index in indexes:
                if compatible(index):
                    self.ready = True
        if not self.ready:
            raise Unavailable("index_unavailable")

    async def maintain(self, db):
        # One anchor per pass. Do not retry failed inputs on every polling tick.
        try:
            await self.check_index(db)
            missing = {
                "status": "open",
                "$or": [{"model": {"$ne": MODEL}}, {"embedding": {"$exists": False}}],
            }
            async for incident in db.incidents.find(missing):
                source = incident["anchorReportId"]
                if source in self.failed:
                    continue
                b, i = incident["buildingId"], incident["_id"]
                report = await db.reports.find_one(
                    dict(_id=source, buildingId=b, incidentId=i)
                )
                if not report:
                    continue
                try:
                    if symptom(report["text"]) is None:
                        raise Unavailable("excluded")
                    vector = await self.voyage.embed(report["text"], "document")
                except Unavailable as exc:
                    self.failed[source] = str(exc)
                    return
                await save_anchor(db, b, i, source, incident["version"], vector, MODEL)
                return
        except (Unavailable, PyMongoError):
            return

    async def retrieve(self, db, report):
        text = report["text"]
        category = symptom(text)
        if category is None:
            raise Unavailable("excluded")
        if not screened(text):
            raise Unavailable("privacy")
        b = report["buildingId"]
        scope = dict(buildingId=b, status="open", model=MODEL)
        await self.check_index(db)
        anchors = await db.incidents.find(
            dict(buildingId=b, status="open"),
            {
                "anchorReportId": 1,
                "model": 1,
                "category": 1,
                "hasVector": {"$isArray": "$embedding"},
            },
        ).to_list()
        eligible = [
            i
            for i in anchors
            if category == "other" or i["category"] in (category, "other")
        ]
        if not eligible:
            raise Unavailable("no_anchor")
        for i in eligible:
            if i.get("model") != MODEL or not i["hasVector"]:
                raise Unavailable(
                    self.failed.get(i["anchorReportId"], "anchor_pending")
                )
        vector = await self.voyage.embed(text, "query")
        pipeline = [
            {
                "$vectorSearch": dict(
                    index=self.index,
                    path="embedding",
                    queryVector=vector,
                    filter=scope,
                    numCandidates=60,
                    limit=3,
                )
            },
            {
                "$project": {
                    "anchorReportId": 1,
                    "score": {"$meta": "vectorSearchScore"},
                }
            },
        ]
        hits = await (await db.incidents.aggregate(pipeline)).to_list()
        if not hits:
            # Search indexes update asynchronously. Repeat only the database read.
            await asyncio.sleep(0.5)
            hits = await (await db.incidents.aggregate(pipeline)).to_list()
        valid = {
            i["_id"]: i
            async for i in db.incidents.find(
                dict(scope, _id={"$in": [h["_id"] for h in hits]}),
                {"category": 1, "anchorReportId": 1},
            )
        }
        candidates = []
        for hit in hits:
            incident = valid.get(hit["_id"])
            score = hit.get("score")
            if (
                not incident
                or incident["anchorReportId"] != hit.get("anchorReportId")
                or (
                    category != "other"
                    and incident["category"] not in ("other", category)
                )
                or type(score) not in (float, int)
                or not 0 <= score <= 1
            ):
                continue
            candidates.append(
                dict(
                    incidentId=hit["_id"],
                    anchorReportId=hit["anchorReportId"],
                    reason="semantic_similarity",
                    score=score,
                    preferred=False,
                )
            )
        if not candidates:
            raise Unavailable("no_indexed_match")
        candidates[0]["preferred"] = preferred([c["score"] for c in candidates])
        return dict(
            state="ready", mode="atlas", category=category, candidates=candidates
        )
