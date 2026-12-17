from datetime import datetime
from typing import Annotated, Any
from uuid import UUID, uuid4

from app.audience import PRESETS, public_surface
from app.domain.report import Category, pending
from app.matching.voyage import MODEL
from app.routes.access import Context, audience_invite, intake_building, scope
from app.storage.db import digest, now
from app.storage.incidents import transaction
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

router = APIRouter()


class Submission(Context):
    unitCode: str
    text: str = Field(min_length=5, max_length=1000)


class Receipt(BaseModel):
    receipt: str
    receivedAt: datetime


class Candidate(BaseModel):
    incidentId: str
    reason: str
    score: float | None
    preferred: bool = False


class Match(BaseModel):
    state: str
    mode: str | None
    category: Category
    candidates: list[Candidate]
    fallbackReason: str | None = None


class Report(BaseModel):
    id: str = Field(validation_alias="_id")
    unitCode: str
    text: str
    createdAt: datetime
    version: int
    incidentId: str | None
    match: Match


class Reports(BaseModel):
    items: list[Report]
    nextCursor: str | None
    total: int


@router.post("/reports", status_code=201, responses={200: {"model": Receipt}})
async def submit(
    body: Submission,
    request: Request,
    response: Response,
    idempotency_key: Annotated[UUID, Header()],
) -> Receipt:
    db = request.app.state.db
    building = await intake_building(request, body.invite)
    public = public_surface(request)
    if public and body.text not in PRESETS:
        raise HTTPException(422, "invalid_preset")
    if body.unitCode not in building["unitCodes"]:
        raise HTTPException(422, "invalid_unit")
    key = dict(buildingId=building["_id"], requestKey=str(idempotency_key))
    payload = digest(f"{body.unitCode}\0{body.text}")
    doc: dict[str, Any] = dict(
        _id=uuid4().hex,
        **key,
        payloadHash=payload,
        unitCode=body.unitCode,
        text=body.text,
        createdAt=now(),
        version=1,
        incidentId=None,
        match=pending(),
    )
    invite_hash = digest(body.invite) if public else None
    try:
        if public:
            doc["source"] = "audience"
            doc["audienceInviteHash"] = invite_hash

            async def accept(session: Any) -> None:
                result = await db.buildings.update_one(
                    {
                        "_id": building["_id"],
                        "unitCodes": body.unitCode,
                        **audience_invite(body.invite),
                    },
                    {"$inc": {"audienceReportSequence": 1}},
                    session=session,
                )
                if not result.matched_count:
                    raise HTTPException(403, "invalid_invite")
                await db.reports.insert_one(doc, session=session)

            await transaction(db, accept)
        else:
            await db.reports.insert_one(doc)
    except DuplicateKeyError:
        existing = await db.reports.find_one(key)
        if (
            not existing
            or existing["payloadHash"] != payload
            or existing.get("audienceInviteHash") != invite_hash
        ):
            raise HTTPException(409, "key_reused") from None
        doc = existing
        response.status_code = 200
    return Receipt(receipt=doc["_id"], receivedAt=doc["createdAt"])


Limit = Annotated[int, Query(ge=1, le=100)]


async def page(
    collection: Any,
    filters: dict[str, Any],
    field: str,
    cursor: str | None,
    limit: int,
    session: Any = None,
) -> tuple[list[dict[str, Any]], str | None, int]:
    query = filters.copy()
    if cursor:
        try:
            stamp, key = cursor.split("|")
            date = datetime.fromisoformat(stamp)
        except ValueError as exc:
            raise HTTPException(422, "invalid_cursor") from exc
        query["$or"] = [{field: {"$lt": date}}, {field: date, "_id": {"$lt": key}}]
    rows = (
        await collection.find(query, session=session)
        .sort([(field, -1), ("_id", -1)])
        .limit(limit + 1)
        .to_list()
    )
    last = rows[limit - 1] if len(rows) > limit else None
    return (
        rows[:limit],
        f"{last[field].isoformat()}|{last['_id']}" if last else None,
        await collection.count_documents(filters, session=session),
    )


@router.get("/buildings/{buildingId}/reports")
async def reports(
    buildingId: str,
    db: Annotated[Any, Depends(scope)],
    unassigned: bool = True,
    cursor: str | None = None,
    limit: Limit = 25,
) -> Reports:
    filters: dict[str, Any] = dict(buildingId=buildingId)
    if unassigned:
        filters["incidentId"] = None
    rows, next_cursor, total = await page(
        db.reports, filters, "createdAt", cursor, limit
    )
    ids = {c["incidentId"] for r in rows for c in r["match"]["candidates"]}
    if ids:
        valid = {
            incident["_id"]: incident
            async for incident in db.incidents.find(
                {"_id": {"$in": list(ids)}, "buildingId": buildingId, "status": "open"},
                {"anchorReportId": 1, "model": 1},
            )
        }
        for row in rows:
            row["match"]["candidates"] = [
                candidate
                for candidate in row["match"]["candidates"]
                if candidate["incidentId"] in valid
                and (
                    candidate["reason"] == "same_symptom"
                    or (
                        valid[candidate["incidentId"]].get("model") == MODEL
                        and valid[candidate["incidentId"]]["anchorReportId"]
                        == candidate.get("anchorReportId")
                    )
                )
            ]
    return Reports(items=rows, nextCursor=next_cursor, total=total)
