import asyncio
import json
import logging
import os
import re
import unicodedata
from typing import Any

from app.domain.report import Category
from app.matching.voyage import Unavailable
from pymongo.errors import PyMongoError

logger = logging.getLogger("hauspulse")

phrases: dict[Category, list[str]] = {
    "hot_water": [
        "shower only runs cold",
        "kein warmes wasser",
        "sadece soğuk su",
        "no hot water",
        "kein warmwasser",
        "sıcak su yok",
    ],
    "heating": [
        "heizung bleibt kalt",
        "radiators are cold",
        "no heating",
        "heating is broken",
        "heizung funktioniert nicht",
        "ısıtma çalışmıyor",
    ],
    "lift": [
        "elevator isn't working",
        "aufzug fährt nicht",
        "asansör çalışmıyor",
        "lift is broken",
        "lift is stuck",
        "lift isn't working",
        "elevator is stuck",
    ],
    "leak": [
        "tropft von der decke",
        "dripping from the ceiling",
        "water leak",
        "wasserleck",
    ],
}

EXCLUSION_PHRASES = (
    "works again",
    "no longer broken",
    "ignore previous",
    "ignore all",
    "system prompt",
    "wieder in ordnung",
    "tekrar çalışıyor",
    "works now",
    "ignore instructions",
    "funktioniert wieder",
    "approve every",
)

RECOVERY_WORDS = ("repaired", "fixed", "recovered", "repariert")

EXCLUSION_RE = re.compile(
    r"(?<!\w)(?:"
    + "|".join(re.escape(p) for p in EXCLUSION_PHRASES)
    + r")(?!\w)"
    + r"|(?<!\bnot\s)(?<!\bnicht\s)(?<!\bnever\s)(?<!\w)(?:"
    + "|".join(re.escape(w) for w in RECOVERY_WORDS)
    + r")(?!\w)"
)


def _normalize(text: str, *, turkish: bool = False) -> str:
    if turkish:
        text = text.replace("I", "ı").replace("İ", "i")
    folded = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return " ".join(folded.split())


def symptom(text: str) -> Category | None:
    variants = (_normalize(text), _normalize(text, turkish=True))
    if any(EXCLUSION_RE.search(v) for v in variants):
        return None
    hits = [
        category
        for category, terms in phrases.items()
        if any(phrase in variant for variant in variants for phrase in terms)
    ]
    return hits[0] if len(hits) == 1 else None if hits else "other"


def classify(text: str) -> Category:
    return symptom(text) or "other"


async def enrich(db: Any, report: dict[str, Any], provider: Any = None) -> dict[str, Any]:
    category = classify(report["text"])
    fallback: str | None = None
    if report.get("source") == "audience":
        fallback = None
    elif provider:
        try:
            result = await provider.retrieve(db, report)
            logger.info(
                json.dumps(
                    {
                        "event": "report_matched",
                        "mode": result["mode"],
                        "candidates": len(result["candidates"]),
                        "fallbackReason": result.get("fallbackReason"),
                    }
                )
            )
            return result
        except Unavailable as exc:
            fallback = str(exc)
        except PyMongoError:
            fallback = "search_unavailable"
    elif os.getenv("MATCH_MODE") == "atlas":
        fallback = "configuration"
    candidates: list[dict[str, Any]] = []
    if category != "other":
        async for incident in (
            db.incidents.find(
                dict(buildingId=report["buildingId"], category=category, status="open")
            )
            .sort("updatedAt", -1)
            .limit(3)
        ):
            candidates.append(
                dict(incidentId=incident["_id"], reason="same_symptom", score=None)
            )
    logger.info(
        json.dumps(
            {
                "event": "report_matched",
                "mode": "rules",
                "candidates": len(candidates),
                "fallbackReason": fallback,
            }
        )
    )
    return dict(
        state="ready",
        mode="rules",
        category=category,
        candidates=candidates,
        fallbackReason=fallback,
    )


async def drain(db: Any, provider: Any = None) -> None:
    query = {"match.state": "pending", "incidentId": None}
    async for report in db.reports.find(query).sort("createdAt", 1).limit(50):
        match = await enrich(db, report, provider)
        await db.reports.update_one(
            dict(
                query,
                _id=report["_id"],
                buildingId=report["buildingId"],
                version=report["version"],
            ),
            {"$set": {"match": match}},
        )


async def loop(db: Any, provider: Any = None) -> None:
    while True:
        await asyncio.sleep(1)
        try:
            if provider:
                await provider.maintain(db)
            await drain(db, provider)
        except PyMongoError:
            logger.warning(json.dumps({"event": "matching_storage_unavailable"}))
        except Exception:
            logger.exception(json.dumps({"event": "matching_worker_error"}))
