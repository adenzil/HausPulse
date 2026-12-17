import os
import secrets
from datetime import timedelta
from typing import Any

from app.audience import CHOICES, public_surface
from app.config import app_origin
from app.storage.db import digest, now
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict

router = APIRouter()


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Login(Input):
    password: str


class BuildingSummary(BaseModel):
    id: str
    name: str


class Session(BaseModel):
    buildingIds: list[str]
    buildings: list[BuildingSummary]
    csrfToken: str
    matching: str
    audienceEnabled: bool


class Context(Input):
    invite: str


class Building(BaseModel):
    name: str
    unitCodes: list[str]
    hosted: bool
    choices: dict[str, list[str]] | None = None


async def building_summaries(db: Any, building_ids: list[str]) -> list[BuildingSummary]:
    rows = {
        doc["_id"]: doc["name"]
        async for doc in db.buildings.find(
            {"_id": {"$in": building_ids}}, {"name": 1}
        )
    }
    return [
        BuildingSummary(id=bid, name=rows.get(bid, bid)) for bid in building_ids
    ]


async def invited(db: Any, code: str) -> dict[str, Any]:
    building = await db.buildings.find_one(
        dict(
            inviteHash=digest(code),
            acceptingReports=True,
            inviteExpiresAt={"$gt": now()},
        )
    )
    if not building:
        raise HTTPException(403, "invalid_invite")
    return building


def audience_invite(code: str) -> dict[str, Any]:
    return {
        "audienceInvite.hash": digest(code),
        "audienceInvite.expiresAt": {"$gt": now()},
        "acceptingReports": True,
    }


async def intake_building(request: Request, code: str) -> dict[str, Any]:
    db = request.app.state.db
    if not public_surface(request):
        return await invited(db, code)
    building = await db.buildings.find_one(audience_invite(code))
    if not building:
        raise HTTPException(403, "invalid_invite")
    request.app.state.rate_limits.check(
        building["audienceInvite"]["hash"], invitation=True
    )
    return building


@router.post("/intake/context")
async def context(body: Context, request: Request) -> Building:
    return Building(
        hosted=request.app.state.hosted,
        choices=CHOICES if public_surface(request) else None,
        **await intake_building(request, body.invite),
    )


async def authorised(request: Request) -> dict[str, Any]:
    session = await request.app.state.db.operatorSessions.find_one(
        {"_id": digest(request.cookies.get("hp", "")), "expiresAt": {"$gt": now()}}
    )
    if not session:
        raise HTTPException(401, "session_required")
    if request.method != "GET" and not secrets.compare_digest(
        request.headers.get("X-CSRF-Token", "").encode(), session["csrfToken"].encode()
    ):
        raise HTTPException(403, "csrf_failed")
    return session


async def scope(request: Request, buildingId: str) -> Any:
    if buildingId not in (await authorised(request))["buildingIds"]:
        raise HTTPException(404, "not_found")
    return request.app.state.db


def matching(request: Request) -> str:
    if request.app.state.hosted:
        return "Atlas configured"
    return "Rules fallback" if os.getenv("MATCH_MODE") == "atlas" else "Rules mode"


def secure_session(request: Request) -> bool:
    return app_origin().startswith("https:") or request.url.scheme == "https"


@router.post("/session")
async def login(body: Login, request: Request, response: Response) -> Session:
    secret = os.getenv("OPERATOR_PASSWORD")
    if not secret or not secrets.compare_digest(
        body.password.encode(), secret.encode()
    ):
        raise HTTPException(401, "session_required")
    db = request.app.state.db
    building_ids = [
        doc["_id"] async for doc in db.buildings.find({}, {"_id": 1}).sort("_id", 1)
    ] or ["A", "B"]
    token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    session = Session(
        matching=matching(request),
        audienceEnabled=bool(request.app.state.audience_origin),
        buildingIds=building_ids,
        buildings=await building_summaries(db, building_ids),
        csrfToken=csrf_token,
    )
    await db.operatorSessions.insert_one(
        dict(
            _id=digest(token),
            expiresAt=now() + timedelta(hours=4),
            buildingIds=building_ids,
            csrfToken=csrf_token,
        )
    )
    response.set_cookie(
        "hp",
        token,
        httponly=True,
        samesite="strict",
        secure=secure_session(request),
        max_age=14400,
    )
    return session


@router.get("/session")
async def restore(request: Request) -> Session:
    doc = await authorised(request)
    return Session(
        buildingIds=doc["buildingIds"],
        buildings=await building_summaries(request.app.state.db, doc["buildingIds"]),
        csrfToken=doc["csrfToken"],
        matching=matching(request),
        audienceEnabled=bool(request.app.state.audience_origin),
    )


@router.delete("/session", status_code=204)
async def logout(request: Request, response: Response) -> None:
    session = await authorised(request)
    await request.app.state.db.operatorSessions.delete_one({"_id": session["_id"]})
    response.delete_cookie(
        "hp", secure=secure_session(request), httponly=True, samesite="strict"
    )
