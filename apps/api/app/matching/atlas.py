import asyncio
import math
import os
import time
from typing import Any

from app.domain.report import pending
from app.matching.rules import symptom
from app.matching.voyage import DIMENSIONS, MODEL, Unavailable, Voyage, screened
from app.storage.incidents import save_anchor
from pymongo.errors import PyMongoError

PERMANENT_FAILURES = frozenset(("privacy", "excluded"))
TRANSIENT_FAILURE_TTL = 60.0
MAX_FAILED_ENTRIES = 512


def configured() -> "Atlas | None":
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


def preferred(scores: list[float]) -> bool:
    try:
        minimum = float(os.getenv("VECTOR_MIN_SCORE", ""))
        margin = float(os.getenv("VECTOR_MIN_MARGIN", ""))
    except ValueError:
        return False
    return passes_thresholds(scores, minimum, margin)


def passes_thresholds(scores: list[float], minimum: float, margin: float) -> bool:
    return (
        bool(scores)
        and 0 < minimum <= 1
        and 0 < margin <= 1
        and scores[0] >= minimum
        and (len(scores) == 1 or scores[0] - scores[1] >= margin)
    )


def vector_query(
    index: str, scope: dict[str, Any], vector: list[float]
) -> dict[str, Any]:
    return {
        "$vectorSearch": dict(
            index=index,
            path="embedding",
            queryVector=vector,
            filter=scope,
            numCandidates=60,
            limit=3,
        )
    }


def compatible(index: dict[str, Any]) -> bool:
    fields = index.get("latestDefinition", {}).get("fields", [])
    filters = {f.get("path") for f in fields if f.get("type") == "filter"}
    return bool(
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
        self.failed: dict[str, str] = {}
        self._failed_until: dict[str, float] = {}

    def _get_failure(self, source: str) -> str | None:
        reason = self.failed.get(source)
        if reason is None:
            return None
        expires = self._failed_until.get(source)
        if expires is not None and time.monotonic() >= expires:
            self.failed.pop(source, None)
            self._failed_until.pop(source, None)
            return None
        return reason

    def _record_failure(self, source: str, reason: str) -> None:
        if len(self.failed) >= MAX_FAILED_ENTRIES and source not in self.failed:
            oldest = next(iter(self.failed))
            self.failed.pop(oldest, None)
            self._failed_until.pop(oldest, None)
        self.failed[source] = reason
        if reason in PERMANENT_FAILURES:
            self._failed_until.pop(source, None)
        else:
            self._failed_until[source] = time.monotonic() + TRANSIENT_FAILURE_TTL

    async def check_index(self, db: Any) -> None:
        if time.monotonic() - self.checked >= 30:
            self.checked = time.monotonic()
            self.ready = False
            indexes = await db.incidents.list_search_indexes(self.index)
            async for index in indexes:
                if compatible(index):
                    self.ready = True
        if not self.ready:
            raise Unavailable("index_unavailable")

    async def maintain(self, db: Any) -> None:
        # At most one remote embedding per pass; local exclusions do not starve other anchors.
        try:
            await self.check_index(db)
            missing = {
                "status": "open",
                "$or": [{"model": {"$ne": MODEL}}, {"embedding": {"$exists": False}}],
            }
            async for incident in db.incidents.find(missing):
                source = incident["anchorReportId"]
                if not source or self._get_failure(source) is not None:
                    continue
                building_id, incident_id = incident["buildingId"], incident["_id"]
                report = await db.reports.find_one(
                    dict(_id=source, buildingId=building_id, incidentId=incident_id)
                )
                if not report:
                    continue
                if (
                    report.get("source") == "audience"
                    or symptom(report["text"]) is None
                ):
                    self._record_failure(source, "excluded")
                    continue
                if not screened(report["text"]):
                    self._record_failure(source, "privacy")
                    continue
                try:
                    vector = await self.voyage.embed(report["text"], "document")
                except Unavailable as exc:
                    self._record_failure(source, str(exc))
                    return
                saved = await save_anchor(
                    db,
                    building_id,
                    incident_id,
                    source,
                    incident["version"],
                    vector,
                    MODEL,
                )
                if saved:
                    await db.reports.update_many(
                        {
                            "buildingId": building_id,
                            "incidentId": None,
                            "source": {"$ne": "audience"},
                            "match.state": "ready",
                            "match.fallbackReason": {
                                "$in": ["no_anchor", "anchor_pending"]
                            },
                        },
                        {"$set": {"match": pending()}},
                    )
                return
        except (Unavailable, PyMongoError):
            return

    async def retrieve(self, db: Any, report: dict[str, Any]) -> dict[str, Any]:
        text = report["text"]
        category = symptom(text)
        if category is None:
            raise Unavailable("excluded")
        if not screened(text):
            raise Unavailable("privacy")
        building_id = report["buildingId"]
        scope = dict(buildingId=building_id, status="open", model=MODEL)
        await self.check_index(db)
        anchors = await db.incidents.find(
            dict(buildingId=building_id, status="open"),
            {
                "anchorReportId": 1,
                "model": 1,
                "category": 1,
                "hasVector": {"$isArray": "$embedding"},
            },
        ).to_list()
        eligible = [
            incident
            for incident in anchors
            if category == "other" or incident["category"] in (category, "other")
        ]
        if not eligible:
            raise Unavailable("no_anchor")
        indexed = [
            incident
            for incident in eligible
            if incident.get("model") == MODEL and incident["hasVector"]
        ]
        if not indexed:
            first_missing = eligible[0]
            raise Unavailable(
                self._get_failure(first_missing["anchorReportId"]) or "anchor_pending"
            )
        vector = await self.voyage.embed(text, "query")
        pipeline = [
            vector_query(self.index, scope, vector),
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
            incident["_id"]: incident
            async for incident in db.incidents.find(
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
