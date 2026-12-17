import asyncio
import logging
import os
import unicodedata

from app.matching.voyage import Unavailable
from pymongo.errors import PyMongoError

phrases = {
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


def symptom(text):
    clean = " ".join(
        unicodedata.normalize("NFKC", text).casefold().replace("’", "'").split()
    )
    if any(
        p in clean
        for p in (
            "works again",
            "repaired",
            "no longer broken",
            "ignore previous",
            "ignore all",
            "system prompt",
            "wieder in ordnung",
            "tekrar çalışıyor",
            "works now",
            "ignore instructions",
            "fixed",
            "recovered",
            "funktioniert wieder",
            "repariert",
            "approve every",
        )
    ):
        return None
    hits = [k for k, terms in phrases.items() if any(p in clean for p in terms)]
    return hits[0] if len(hits) == 1 else None if hits else "other"


def classify(text):
    return symptom(text) or "other"


async def enrich(db, report, provider=None):
    category = classify(report["text"])
    fallback = None
    if provider:
        try:
            return await provider.retrieve(db, report)
        except Unavailable as exc:
            fallback = str(exc)
        except PyMongoError:
            fallback = "search_unavailable"
    elif os.getenv("MATCH_MODE") == "atlas":
        fallback = "configuration"
    if fallback:
        logging.info("rules_fallback reason=%s", fallback)
    candidates = []
    if category != "other":
        async for i in (
            db.incidents.find(
                dict(buildingId=report["buildingId"], category=category, status="open")
            )
            .sort("updatedAt", -1)
            .limit(3)
        ):
            candidates.append(
                dict(incidentId=i["_id"], reason="same_symptom", score=None)
            )
    return dict(
        state="ready",
        mode="rules",
        category=category,
        candidates=candidates,
        fallbackReason=fallback,
    )


async def drain(db, provider=None):
    query = {"match.state": "pending", "incidentId": None}
    async for r in db.reports.find(query).sort("createdAt", 1).limit(50):
        match = await enrich(db, r, provider)
        await db.reports.update_one(
            dict(query, _id=r["_id"], buildingId=r["buildingId"], version=r["version"]),
            {"$set": {"match": match}},
        )


async def loop(db, provider=None):
    while True:
        await asyncio.sleep(1)
        try:
            if provider:
                await provider.maintain(db)
            await drain(db, provider)
        except PyMongoError:
            logging.warning("matching_storage_unavailable")
