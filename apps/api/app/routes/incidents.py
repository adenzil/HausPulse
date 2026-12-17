from datetime import datetime
from typing import Annotated, Any, Literal

from app.domain.report import Category
from app.routes.access import Input, matching, scope
from app.routes.reports import Limit, Report, page
from app.storage import incidents as repo
from fastapi import APIRouter, Body, Depends, Request, Response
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


class ProjectorSummary(BaseModel):
    category: Category
    status: Literal["open", "resolved"]
    reports: int
    unitCount: int


class ProjectorResponse(BaseModel):
    buildingName: str
    matching: str
    items: list[ProjectorSummary]


ScopedDb = Annotated[Any, Depends(scope)]


@router.get("/projector")
async def projector(
    buildingId: str, request: Request, db: ScopedDb
) -> ProjectorResponse:
    async def read(session: Any) -> tuple[str, list[ProjectorSummary]]:
        building = await db.buildings.find_one(
            {"_id": buildingId}, {"name": 1}, session=session
        )
        rows = await (
            db.incidents.find(
                {
                    "buildingId": buildingId,
                    "status": {"$in": ["open", "resolved"]},
                    "draft.approvedAt": {"$type": "date"},
                },
                {"category": 1, "status": 1},
                session=session,
            )
            .sort([("updatedAt", -1), ("_id", 1)])
            .limit(25)
            .to_list()
        )
        counts = await repo.counts(
            db, buildingId, [row["_id"] for row in rows], session
        )
        summaries = [
            ProjectorSummary(
                category=row["category"],
                status=row["status"],
                reports=counts[row["_id"]]["reports"],
                unitCount=counts[row["_id"]]["unitCount"],
            )
            for row in rows
            if row["_id"] in counts
        ]
        return (building["name"] if building else buildingId), summaries

    building_name, items = await repo.transaction(db, read)
    return ProjectorResponse(
        buildingName=building_name, matching=matching(request), items=items
    )


@router.post("/reports/{rid}/route", responses={201: {"model": Result}})
async def route(
    buildingId: str,
    rid: str,
    cmd: Annotated[Create | Link | Dismiss, Body(discriminator="action")],
    response: Response,
    db: ScopedDb,
) -> Result:
    if cmd.action == "create":
        response.status_code = 201
    return Result(**await repo.route(db, buildingId, rid, cmd))


@router.get("/incidents")
async def listing(
    buildingId: str,
    db: ScopedDb,
    status: Literal["open", "resolved", "archived"] = "open",
    cursor: str | None = None,
    limit: Limit = 25,
) -> Incidents:
    async def read(session: Any) -> Incidents:
        rows, next_cursor, total = await page(
            db.incidents,
            dict(buildingId=buildingId, status=status),
            "updatedAt",
            cursor,
            limit,
            session=session,
        )
        counts = await repo.counts(
            db, buildingId, [r["_id"] for r in rows], session=session
        )
        return Incidents(
            items=[r | counts.get(r["_id"], {}) for r in rows],
            nextCursor=next_cursor,
            total=total,
        )

    return await repo.transaction(db, read)


@router.get("/incidents/{iid}")
async def detail(buildingId: str, iid: str, db: ScopedDb) -> Detail:
    async def read(session: Any) -> Detail:
        incident = await repo.get(db, buildingId, iid, session)
        counts = await repo.counts(db, buildingId, [iid], session)
        timeline = (
            await db.reports.find(
                dict(buildingId=buildingId, incidentId=iid), session=session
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
    db: ScopedDb,
) -> Incident:
    return Incident(
        **await repo.transition(db, buildingId, iid, body.expectedVersion, action)
    )
