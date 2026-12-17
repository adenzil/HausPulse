import os
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Any

from pymongo import AsyncMongoClient


def now() -> datetime:
    dt = datetime.now(UTC)
    return dt.replace(microsecond=dt.microsecond // 1000 * 1000)


def digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def connect() -> Any:
    return AsyncMongoClient(
        os.environ["MONGODB_URI"],
        tz_aware=True,
        serverSelectionTimeoutMS=2000,
        timeoutMS=5000,
    )[os.environ["MONGODB_DB"]]


async def seed(db: Any, tokens: dict[str, str]) -> dict[str, str]:
    await db.buildings.create_index("inviteHash", unique=True)
    await db.buildings.create_index("audienceInvite.hash", sparse=True)
    await db.reports.create_index(["buildingId", "requestKey"], unique=True)
    await db.reports.create_index(["buildingId", "incidentId", "createdAt"])
    await db.reports.create_index(["match.state", "incidentId", "createdAt"])
    await db.incidents.create_index(
        [("buildingId", 1), ("status", 1), ("updatedAt", -1)]
    )
    await db.operatorSessions.create_index("expiresAt", expireAfterSeconds=0)
    for key, name in zip("AB", ["Lindenhof", "Hofgarten"], strict=True):
        old = await db.buildings.find_one({"_id": key})
        if (
            old
            and old["inviteExpiresAt"] > now()
            and digest(tokens.get(key, "")) == old["inviteHash"]
        ):
            continue
        tokens[key] = token_urlsafe(32)
        await db.buildings.update_one(
            {"_id": key},
            {
                "$set": dict(
                    name=name,
                    unitCodes=[f"{n:02}" for n in range(1, 41)],
                    inviteHash=digest(tokens[key]),
                    inviteExpiresAt=now() + timedelta(hours=24),
                ),
                "$setOnInsert": {"acceptingReports": True},
            },
            upsert=True,
        )
    return tokens
