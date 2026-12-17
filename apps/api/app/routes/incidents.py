from datetime import datetime
from typing import Annotated, Literal

from app.routes.access import Input, scope
from app.routes.reports import Category, Limit, Report, page
from app.storage import incidents as repo
from fastapi import APIRouter, Body, Depends, Response
from pydantic import BaseModel, Field

router = APIRouter(prefix="/buildings/{buildingId}")


class Command(Input):
    reportVersion: int = Field(strict=True, ge=1)


class Create(Command):
    action: Literal["create"]
    category: Category
    title: str = Field(min_length=3, max_length=80)


class Link(Command):
    action: Literal["attach", "detach"]
    incidentId: str
    incidentVersion: int = Field(strict=True, ge=1)


class Dismiss(Command):
    action: Literal["dismiss"]


class Result(BaseModel):
    reportId: str
    incidentId: str | None
    reportVersion: int


class Draft(BaseModel):
    text: str
    createdAt: datetime
    basedOnVersion: int
    approvedAt: datetime | None


class Incident(BaseModel):
    id: str = Field(validation_alias="_id")
    buildingId: str
    version: int
    title: str
    category: Category
    status: str
    updatedAt: datetime
    reports: int = 0
    unitCount: int = 0
    firstSeen: datetime | None = None
    draft: Draft | None


class Detail(Incident):
    anchorReportId: str | None
    timeline: list[Report]


class Incidents(BaseModel):
    items: list[Incident]
    nextCursor: str | None
    total: int


@router.post("/reports/{rid}/route")
async def route(
    buildingId: str,
    rid: str,
    cmd: Annotated[Create | Link | Dismiss, Body(discriminator="action")],
    response: Response,
    db=Depends(scope),
) -> Result:
    if cmd.action == "create":
        response.status_code = 201
    return Result(**await repo.route(db, buildingId, rid, cmd))


@router.get("/incidents")
async def listing(
    buildingId: str,
    status: Literal["open", "resolved", "archived"] = "open",
    cursor: str | None = None,
    limit: Limit = 25,
    db=Depends(scope),
) -> Incidents:
    rows, next_cursor, total = await page(
        db.incidents,
        dict(buildingId=buildingId, status=status),
        "updatedAt",
        cursor,
        limit,
    )
    counts = await repo.counts(db, buildingId, [r["_id"] for r in rows])
    return Incidents(
        items=[r | counts.get(r["_id"], {}) for r in rows],
        nextCursor=next_cursor,
        total=total,
    )


@router.get("/incidents/{iid}")
async def detail(buildingId: str, iid: str, db=Depends(scope)) -> Detail:
    async def read(s):
        incident = await repo.get(db, buildingId, iid, s)
        counts = await repo.counts(db, buildingId, [iid], s)
        timeline = (
            await db.reports.find(
                dict(buildingId=buildingId, incidentId=iid), session=s
            )
            .sort([("createdAt", 1), ("_id", 1)])
            .to_list()
        )
        return Detail(**(incident | counts.get(iid, {})), timeline=timeline)

    return await repo.transaction(db, read)


class Revision(Input):
    expectedVersion: int = Field(strict=True, ge=1)


@router.post("/incidents/{iid}/{action}")
async def edit(
    buildingId: str,
    iid: str,
    action: Literal["draft", "approve", "resolve"],
    body: Revision,
    db=Depends(scope),
) -> Incident:
    return Incident(
        **await repo.transition(db, buildingId, iid, body.expectedVersion, action)
    )
