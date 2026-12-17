import asyncio
import contextlib
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError
from starlette.exceptions import HTTPException

from app.matching.atlas import configured
from app.matching.rules import loop
from app.routes import access, incidents, reports
from app.storage.db import connect


@asynccontextmanager
async def lifespan(app):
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
app.include_router(reports.router, prefix="/api/v1")
app.include_router(incidents.router, prefix="/api/v1")


def error(status, code):
    return JSONResponse(
        {
            "error": {
                "code": code,
                "message": str(code).replace("_", " ").capitalize(),
                "requestId": secrets.token_hex(8),
            }
        },
        status_code=status,
    )


@app.middleware("http")
async def guard(request: Request, call_next):
    origin = request.headers.get("origin")
    if (origin or request.method != "GET") and origin != os.environ["APP_ORIGIN"]:
        response = error(403, "origin_failed")
    else:
        response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return error(exc.status_code, exc.detail)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return error(422, "invalid_input")


@app.exception_handler(PyMongoError)
async def unavailable(request, exc):
    return error(503, "storage_unavailable")


@app.get("/api/v1/health")
async def health(request: Request):
    try:
        await request.app.state.db.command("ping")
    except PyMongoError:
        return JSONResponse({"ready": False}, 503)
    return {"ready": True}


dist = Path("apps/web/dist")
if dist.exists():

    @app.get("/manage", include_in_schema=False)
    @app.get("/report", include_in_schema=False)
    async def frontend():
        return FileResponse(dist / "index.html")

    app.mount("/", StaticFiles(directory=dist, html=True))
