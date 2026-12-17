from collections.abc import Awaitable, Callable
from typing import Any
from uuid import uuid4

from app.domain.draft import render
from app.domain.report import pending
from app.storage.db import now
from fastapi import HTTPException


async def transaction[T](db: Any, callback: Callable[[Any], Awaitable[T]]) -> T:
    async with db.client.start_session() as session:
        return await session.with_transaction(callback)


async def counts(
    db: Any, building_id: str, incident_ids: list[str], session: Any = None
) -> dict[str, dict[str, Any]]:
    if not incident_ids:
        return {}
    pipeline = [
        {"$match": {"buildingId": building_id, "incidentId": {"$in": incident_ids}}},
        {
            "$group": {
                "_id": "$incidentId",
                "units": {"$addToSet": "$unitCode"},
                "reports": {"$sum": 1},
                "firstSeen": {"$min": "$createdAt"},
            }
        },
        {"$project": {"reports": 1, "firstSeen": 1, "unitCount": {"$size": "$units"}}},
    ]
    return {
        row["_id"]: row
        async for row in await db.reports.aggregate(pipeline, session=session)
    }


async def get(
    db: Any, building_id: str, incident_id: str, session: Any = None
) -> dict[str, Any]:
    incident = await db.incidents.find_one(
        dict(_id=incident_id, buildingId=building_id), session=session
    )
    if not incident:
        raise HTTPException(404, "not_found")
    return incident


def check(incident: dict[str, Any], version: int) -> None:
    if incident["version"] != version:
        raise HTTPException(409, "stale_version")
    if incident["status"] != "open":
        raise HTTPException(409, "invalid_transition")


async def update(
    db: Any, incident: dict[str, Any], changes: dict[str, Any], session: Any
) -> None:
    query = {k: incident[k] for k in ("_id", "buildingId", "version", "status")}
    ops: dict[str, Any] = {
        "$set": dict(updatedAt=now(), **changes),
        "$inc": {"version": 1},
    }
    if "anchorReportId" in changes:
        ops["$unset"] = {"embedding": "", "model": ""}
    result = await db.incidents.update_one(query, ops, session=session)
    if not result.modified_count:
        raise HTTPException(409, "stale_version")


async def route(
    db: Any, building_id: str, report_id: str, cmd: Any
) -> dict[str, Any]:
    async def apply(session: Any) -> dict[str, Any]:
        action = cmd.action
        link: str | None = None
        incident: dict[str, Any] | None = None
        if action in ("attach", "detach"):
            incident = await get(db, building_id, cmd.incidentId, session)
            check(incident, cmd.incidentVersion)
            if action == "attach":
                link = cmd.incidentId
        if action == "create":
            link = uuid4().hex
        query = dict(
            _id=report_id,
            buildingId=building_id,
            version=cmd.reportVersion,
            incidentId=cmd.incidentId if action == "detach" else None,
        )
        state = {"dismiss": "dismissed", "detach": "pending"}.get(action, "skipped")
        result = await db.reports.update_one(
            query,
            {
                "$set": dict(incidentId=link, match=pending(state)),
                "$inc": {"version": 1},
            },
            session=session,
        )
        if not result.modified_count:
            if not await db.reports.find_one(
                dict(_id=report_id, buildingId=building_id), session=session
            ):
                raise HTTPException(404, "not_found")
            raise HTTPException(409, "stale_version")
        if action == "create":
            timestamp = now()
            await db.incidents.insert_one(
                dict(
                    _id=link,
                    buildingId=building_id,
                    title=cmd.title,
                    category=cmd.category,
                    status="open",
                    version=1,
                    createdAt=timestamp,
                    updatedAt=timestamp,
                    anchorReportId=report_id,
                    draft=None,
                    resolvedAt=None,
                ),
                session=session,
            )
            await db.reports.update_many(
                {
                    "buildingId": building_id,
                    "incidentId": None,
                    "match.state": "ready",
                    "$or": [
                        {"match.category": cmd.category},
                        {
                            "match.fallbackReason": {
                                "$in": [
                                    "no_anchor",
                                    "anchor_pending",
                                    "no_indexed_match",
                                ]
                            }
                        },
                    ],
                },
                {"$set": {"match": pending()}},
                session=session,
            )
        if incident:
            changes: dict[str, Any] = {"draft": None}
            if action == "detach" and incident["anchorReportId"] == report_id:
                first = await db.reports.find_one(
                    dict(buildingId=building_id, incidentId=cmd.incidentId),
                    sort=[("createdAt", 1), ("_id", 1)],
                    session=session,
                )
                changes["anchorReportId"] = first["_id"] if first else None
                if not first:
                    changes["status"] = "archived"
            await update(db, incident, changes, session)
        return dict(
            reportId=report_id, incidentId=link, reportVersion=cmd.reportVersion + 1
        )

    return await transaction(db, apply)


async def save_anchor(
    db: Any,
    building_id: str,
    incident_id: str,
    source: str,
    version: int,
    vector: list[float],
    model: str,
) -> int:
    result = await db.incidents.update_one(
        dict(
            _id=incident_id,
            buildingId=building_id,
            status="open",
            anchorReportId=source,
            version=version,
        ),
        {"$set": dict(embedding=vector, model=model)},
    )
    return result.modified_count


async def transition(
    db: Any, building_id: str, incident_id: str, version: int, action: str
) -> dict[str, Any]:
    async def apply(session: Any) -> dict[str, Any]:
        incident = await get(db, building_id, incident_id, session)
        check(incident, version)
        evidence = (await counts(db, building_id, [incident_id], session)).get(
            incident_id
        )
        if not evidence:
            raise HTTPException(409, "invalid_transition")
        draft = incident["draft"]
        if action == "draft":
            building = await db.buildings.find_one(
                {"_id": building_id}, session=session
            )
            changes: dict[str, Any] = dict(
                draft=dict(
                    text=render(building["name"], incident["category"], evidence),
                    createdAt=now(),
                    basedOnVersion=version + 1,
                    approvedAt=None,
                )
            )
        elif action == "approve":
            if not draft or draft["approvedAt"] or draft["basedOnVersion"] != version:
                raise HTTPException(409, "invalid_transition")
            changes = dict(draft=dict(draft, approvedAt=now()))
        elif action == "resolve":
            changes = dict(status="resolved", resolvedAt=now())
        else:
            raise HTTPException(409, "invalid_transition")
        await update(db, incident, changes, session)
        return (await get(db, building_id, incident_id, session)) | evidence

    return await transaction(db, apply)
