from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from app.domain.report import pending
from app.matching.voyage import MODEL
from app.routes.access import Context, invited, scope
from app.storage.db import digest, now
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

router = APIRouter()
Category = Literal["hot_water", "heating", "lift", "leak", "other"]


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


@router.post("/reports", status_code=201)
async def submit(
    body: Submission,
    request: Request,
    response: Response,
    idempotency_key: Annotated[UUID, Header()],
) -> Receipt:
    db = request.app.state.db
    b = await invited(db, body.invite)
    if body.unitCode not in b["unitCodes"]:
        raise HTTPException(422, "invalid_unit")
    key = dict(buildingId=b["_id"], requestKey=str(idempotency_key))
    payload = digest(body.unitCode + body.text)
    doc = dict(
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
    try:
        await db.reports.insert_one(doc)
    except DuplicateKeyError:
        doc = await db.reports.find_one(key)
        if not doc or doc["payloadHash"] != payload:
            raise HTTPException(409, "key_reused")
        response.status_code = 200
    return Receipt(receipt=doc["_id"], receivedAt=doc["createdAt"])


Limit = Annotated[int, Query(ge=1, le=100)]


async def page(collection, filters, field, cursor, limit):
    query = filters.copy()
    if cursor:
        try:
            stamp, key = cursor.split("|")
            date = datetime.fromisoformat(stamp)
        except ValueError:
            raise HTTPException(422, "invalid_cursor")
        query["$or"] = [{field: {"$lt": date}}, {field: date, "_id": {"$lt": key}}]
    rows = (
        await collection.find(query)
        .sort([(field, -1), ("_id", -1)])
        .limit(limit + 1)
        .to_list()
    )
    last = rows[limit - 1] if len(rows) > limit else None
    return (
        rows[:limit],
        f"{last[field].isoformat()}|{last['_id']}" if last else None,
        await collection.count_documents(filters),
    )


@router.get("/buildings/{buildingId}/reports")
async def reports(
    buildingId: str,
    db=Depends(scope),
    unassigned: bool = True,
    cursor: str | None = None,
    limit: Limit = 25,
) -> Reports:
    filters = dict(buildingId=buildingId)
    if unassigned:
        filters["incidentId"] = None
    rows, next_cursor, total = await page(
        db.reports, filters, "createdAt", cursor, limit
    )
    ids = {c["incidentId"] for r in rows for c in r["match"]["candidates"]}
    if ids:
        valid = {
            i["_id"]: i
            async for i in db.incidents.find(
                {"_id": {"$in": list(ids)}, "buildingId": buildingId, "status": "open"},
                {"anchorReportId": 1, "model": 1},
            )
        }
        for r in rows:
            r["match"]["candidates"] = [
                c
                for c in r["match"]["candidates"]
                if c["incidentId"] in valid
                and (
                    c["reason"] == "same_symptom"
                    or (
                        valid[c["incidentId"]].get("model") == MODEL
                        and valid[c["incidentId"]]["anchorReportId"]
                        == c.get("anchorReportId")
                    )
                )
            ]
    return Reports(items=rows, nextCursor=next_cursor, total=total)
