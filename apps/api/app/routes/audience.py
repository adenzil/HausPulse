from base64 import b64encode
from datetime import datetime, timedelta
from io import BytesIO
from secrets import token_urlsafe
from typing import Annotated, Any

import qrcode
from app.routes.access import scope
from app.storage.db import digest, now
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from qrcode.image.svg import SvgPathFillImage

router = APIRouter(prefix="/buildings/{buildingId}/audience")


class AudienceStatus(BaseModel):
    expiresAt: datetime | None


class AudienceInvite(BaseModel):
    expiresAt: datetime
    url: str
    qrImage: str


def enabled(request: Request) -> str:
    if not request.app.state.audience_origin:
        raise HTTPException(404, "not_found")
    return request.app.state.audience_origin


ScopedDb = Annotated[Any, Depends(scope)]
AudienceOrigin = Annotated[str, Depends(enabled)]


@router.get("")
async def status(
    buildingId: str, db: ScopedDb, origin: AudienceOrigin
) -> AudienceStatus:
    building = await db.buildings.find_one(
        {
            "_id": buildingId,
            "acceptingReports": True,
            "audienceInvite.expiresAt": {"$gt": now()},
        },
        {"audienceInvite.expiresAt": 1},
    )
    return AudienceStatus(
        expiresAt=building["audienceInvite"]["expiresAt"] if building else None
    )


@router.post("")
async def issue(
    buildingId: str, db: ScopedDb, origin: AudienceOrigin
) -> AudienceInvite:
    token = token_urlsafe(32)
    expires = now() + timedelta(hours=1)
    url = f"{origin}/report#invite={token}"
    buffer = BytesIO()
    qrcode.make(url, image_factory=SvgPathFillImage).save(buffer)
    result = await db.buildings.update_one(
        {"_id": buildingId, "acceptingReports": True},
        {"$set": {"audienceInvite": {"hash": digest(token), "expiresAt": expires}}},
    )
    if not result.matched_count:
        raise HTTPException(409, "intake_closed")
    return AudienceInvite(
        expiresAt=expires,
        url=url,
        qrImage="data:image/svg+xml;base64," + b64encode(buffer.getvalue()).decode(),
    )


@router.delete("", status_code=204)
async def revoke(buildingId: str, db: ScopedDb, origin: AudienceOrigin) -> None:
    await db.buildings.update_one(
        {"_id": buildingId}, {"$unset": {"audienceInvite": ""}}
    )
