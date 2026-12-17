import os
import secrets
from datetime import timedelta

from app.storage.db import digest, now
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict

router = APIRouter()


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Login(Input):
    password: str


class Session(BaseModel):
    buildingIds: list[str]
    csrfToken: str
    matching: str


class Context(Input):
    invite: str


class Building(BaseModel):
    name: str
    unitCodes: list[str]
    hosted: bool


async def invited(db, code):
    b = await db.buildings.find_one(
        dict(
            inviteHash=digest(code),
            acceptingReports=True,
            inviteExpiresAt={"$gt": now()},
        )
    )
    if not b:
        raise HTTPException(403, "invalid_invite")
    return b


@router.post("/intake/context")
async def context(body: Context, request: Request) -> Building:
    return Building(
        hosted=request.app.state.hosted,
        **await invited(request.app.state.db, body.invite),
    )


async def authorised(request: Request):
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


async def scope(request: Request, buildingId: str):
    if buildingId not in (await authorised(request))["buildingIds"]:
        raise HTTPException(404, "not_found")
    return request.app.state.db


def matching(request):
    if request.app.state.hosted:
        return "Atlas configured"
    return "Rules fallback" if os.getenv("MATCH_MODE") == "atlas" else "Rules mode"


@router.post("/session")
async def login(body: Login, request: Request, response: Response) -> Session:
    secret = os.getenv("OPERATOR_PASSWORD")
    if not secret or not secrets.compare_digest(
        body.password.encode(), secret.encode()
    ):
        raise HTTPException(401, "session_required")
    token = secrets.token_urlsafe(32)
    session = Session(
        matching=matching(request),
        buildingIds=["A", "B"],
        csrfToken=secrets.token_urlsafe(32),
    )
    await request.app.state.db.operatorSessions.insert_one(
        dict(
            _id=digest(token),
            expiresAt=now() + timedelta(hours=4),
            **session.model_dump(exclude={"matching"}),
        )
    )
    response.set_cookie(
        "hp",
        token,
        httponly=True,
        samesite="strict",
        secure=os.environ["APP_ORIGIN"].startswith("https:"),
        max_age=14400,
    )
    return session


@router.get("/session")
async def restore(request: Request) -> Session:
    return Session(**await authorised(request), matching=matching(request))


@router.delete("/session", status_code=204)
async def logout(request: Request, response: Response):
    session = await authorised(request)
    await request.app.state.db.operatorSessions.delete_one({"_id": session["_id"]})
    response.delete_cookie("hp")
