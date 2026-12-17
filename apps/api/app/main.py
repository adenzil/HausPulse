import asyncio
import contextlib
import json
import logging
import secrets
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError
from starlette.exceptions import HTTPException

from app.audience import (
    INTAKE_APIS,
    RateLimits,
    audience_origin,
    is_loopback_host,
    public_path,
    public_surface,
    same_host,
)
from app.config import DIST_DIR, app_origin, configure_logging, load_env
from app.matching.atlas import configured
from app.matching.rules import loop
from app.routes import access, audience, incidents, reports
from app.storage.db import connect

logger = logging.getLogger("hauspulse")

ERROR_MESSAGES: dict[str, str] = {
    "session_required": "Sign in to access the maintenance desk.",
    "invalid_invite": "This invitation is invalid or has expired.",
    "csrf_failed": "Security check failed. Reload and try again.",
    "origin_failed": "Request origin is not permitted.",
    "not_found": "The requested item was not found.",
    "stale_version": "This item changed. Refresh and review.",
    "key_reused": "This submission key was already used with different content.",
    "invalid_transition": "This action is not allowed for the current state.",
    "invalid_unit": "Choose a valid unit for this building.",
    "invalid_text": "Describe the issue in 5 to 1000 characters.",
    "invalid_preset": "Choose one of the listed example issues.",
    "invalid_cursor": "Invalid pagination cursor.",
    "invalid_input": "Check the submitted fields and try again.",
    "intake_closed": "Reports are currently disabled for this building.",
    "rate_limited": "Too many requests. Wait a minute and try again.",
    "storage_unavailable": "Database is temporarily unavailable. Keep your text and retry.",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_env()
    configure_logging()
    app.state.audience_origin = audience_origin()
    app.state.rate_limits = RateLimits()
    app.state.db = connect()
    provider = configured()
    app.state.hosted = provider is not None
    worker = asyncio.create_task(loop(app.state.db, provider))
    try:
        yield
    finally:
        worker.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await worker
        if provider:
            await provider.voyage.client.aclose()
        await app.state.db.client.close()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(access.router, prefix="/api/v1")
app.include_router(audience.router, prefix="/api/v1")
app.include_router(reports.router, prefix="/api/v1")
app.include_router(incidents.router, prefix="/api/v1")


def error(
    status: int,
    code: object,
    headers: dict[str, str] | None = None,
    request_id: str | None = None,
) -> JSONResponse:
    key = str(code)
    message = ERROR_MESSAGES.get(key, key.replace("_", " ").capitalize())
    return JSONResponse(
        {
            "error": {
                "code": key,
                "message": message,
                "requestId": request_id or f"req_{secrets.token_hex(8)}",
            }
        },
        status_code=status,
        headers=headers,
    )


@app.middleware("http")
async def guard(request: Request, call_next):
    started = time.perf_counter()
    request_id = f"req_{secrets.token_hex(8)}"
    request.state.request_id = request_id
    origin = request.headers.get("origin")
    public = public_surface(request)
    expected = request.app.state.audience_origin if public else app_origin()
    local_health = (
        not public
        and request.method in ("GET", "HEAD")
        and request.url.path == "/api/v1/health"
        and is_loopback_host(request)
    )
    if public and (request.url.scheme != "https" or not public_path(request)):
        response = error(404, "not_found", request_id=request_id)
    elif not public and not local_health and not same_host(request, expected):
        response = error(404, "not_found", request_id=request_id)
    elif (
        origin is not None or request.method not in ("GET", "HEAD")
    ) and origin != expected:
        response = error(403, "origin_failed", request_id=request_id)
    else:
        try:
            if public and request.url.path in INTAKE_APIS:
                request.app.state.rate_limits.check(
                    request.client.host if request.client else "unknown"
                )
        except HTTPException as exc:
            response = error(
                exc.status_code, exc.detail, exc.headers, request_id=request_id
            )
        else:
            response = await call_next(request)
    if request.url.path.startswith("/assets/") and response.status_code == 200:
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    else:
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Request-Id"] = request_id
    if public:
        response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        logger.info(
            json.dumps(
                {
                    "event": "http_request",
                    "requestId": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "durationMs": round((time.perf_counter() - started) * 1000, 2),
                }
            )
        )
    return response


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return error(
        exc.status_code,
        exc.detail,
        exc.headers,
        request_id=getattr(request.state, "request_id", None),
    )


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, exc: RequestValidationError):
    code = (
        "invalid_text"
        if any(err.get("loc") == ("body", "text") for err in exc.errors())
        else "invalid_input"
    )
    return error(422, code, request_id=getattr(request.state, "request_id", None))


@app.exception_handler(PyMongoError)
async def unavailable(request: Request, exc: PyMongoError):
    return error(
        503, "storage_unavailable", request_id=getattr(request.state, "request_id", None)
    )


@app.get("/api/v1/health")
async def health(request: Request):
    try:
        await request.app.state.db.command("ping")
    except PyMongoError:
        return JSONResponse({"ready": False}, 503)
    return {"ready": True}


if DIST_DIR.exists():

    @app.get("/manage", include_in_schema=False)
    @app.get("/manage/", include_in_schema=False)
    @app.get("/present", include_in_schema=False)
    @app.get("/present/", include_in_schema=False)
    @app.get("/report", include_in_schema=False)
    @app.get("/report/", include_in_schema=False)
    async def frontend():
        return FileResponse(DIST_DIR / "index.html")

    app.mount("/", StaticFiles(directory=DIST_DIR, html=True))
