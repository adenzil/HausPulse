from uuid import uuid4

from app.domain.draft import render
from app.domain.report import pending
from app.storage.db import now
from fastapi import HTTPException


async def transaction(db, callback):
    async with db.client.start_session() as session:
        return await session.with_transaction(callback)


async def counts(db, b, ids, session=None):
    pipeline = [
        {"$match": {"buildingId": b, "incidentId": {"$in": ids}}},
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


async def get(db, b, i, session=None):
    incident = await db.incidents.find_one(dict(_id=i, buildingId=b), session=session)
    if not incident:
        raise HTTPException(404, "not_found")
    return incident


def check(incident, version):
    if incident["version"] != version:
        raise HTTPException(409, "stale_version")
    if incident["status"] != "open":
        raise HTTPException(409, "invalid_transition")


async def update(db, incident, changes, s):
    query = {k: incident[k] for k in ("_id", "buildingId", "version", "status")}
    result = await db.incidents.update_one(
        query,
        {
            "$set": dict(updatedAt=now(), **changes),
            "$inc": {"version": 1},
            "$unset": {"embedding": "", "model": ""}
            if "anchorReportId" in changes
            else {},
        },
        session=s,
    )
    if not result.modified_count:
        raise HTTPException(409, "stale_version")


async def route(db, b, r, cmd):
    async def apply(s):
        action = cmd.action
        link = None
        incident = None
        if action in ("attach", "detach"):
            incident = await get(db, b, cmd.incidentId, s)
            check(incident, cmd.incidentVersion)
            if action == "attach":
                link = cmd.incidentId
        if action == "create":
            link = uuid4().hex
        query = dict(
            _id=r,
            buildingId=b,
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
            session=s,
        )
        if not result.modified_count:
            if not await db.reports.find_one(dict(_id=r, buildingId=b), session=s):
                raise HTTPException(404, "not_found")
            raise HTTPException(409, "stale_version")
        if action == "create":
            await db.incidents.insert_one(
                dict(
                    _id=link,
                    buildingId=b,
                    title=cmd.title,
                    category=cmd.category,
                    status="open",
                    version=1,
                    createdAt=now(),
                    updatedAt=now(),
                    anchorReportId=r,
                    draft=None,
                    resolvedAt=None,
                ),
                session=s,
            )
            await db.reports.update_many(
                {
                    "buildingId": b,
                    "incidentId": None,
                    "match.category": cmd.category,
                    "match.state": "ready",
                },
                {"$set": {"match": pending()}},
                session=s,
            )
        if incident:
            changes = {"draft": None}
            if action == "detach" and incident["anchorReportId"] == r:
                first = await db.reports.find_one(
                    dict(buildingId=b, incidentId=cmd.incidentId),
                    sort=[("createdAt", 1), ("_id", 1)],
                    session=s,
                )
                changes["anchorReportId"] = first["_id"] if first else None
                if not first:
                    changes["status"] = "archived"
            await update(db, incident, changes, s)
        return dict(reportId=r, incidentId=link, reportVersion=cmd.reportVersion + 1)

    return await transaction(db, apply)


async def save_anchor(db, b, i, source, version, vector, model):
    result = await db.incidents.update_one(
        dict(
            _id=i, buildingId=b, status="open", anchorReportId=source, version=version
        ),
        {"$set": dict(embedding=vector, model=model)},
    )
    return result.modified_count


async def transition(db, b, i, version, action):
    async def apply(s):
        incident = await get(db, b, i, s)
        check(incident, version)
        evidence = (await counts(db, b, [i], s)).get(i)
        if not evidence:
            raise HTTPException(409, "invalid_transition")
        draft = incident["draft"]
        if action == "draft":
            building = await db.buildings.find_one({"_id": b}, session=s)
            changes = dict(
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
        await update(db, incident, changes, s)
        return (await get(db, b, i, s)) | evidence

    return await transaction(db, apply)
