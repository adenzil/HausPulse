import math
import os
import time
from collections import deque
from urllib.parse import urlsplit

from fastapi import HTTPException, Request

from app.config import app_origin, positive_int_env

CHOICES = {
    "EN": [
        "My shower only runs cold.",
        "The elevator isn't working.",
        "The radiators are cold.",
    ],
    "DE": [
        "Ich habe kein warmes Wasser.",
        "Der Aufzug fährt nicht.",
        "Die Heizung bleibt kalt.",
    ],
    "TR": [
        "Duştan sadece soğuk su geliyor.",
        "Asansör çalışmıyor.",
        "Kaloriferler buz gibi.",
    ],
}
PRESETS = frozenset(text for messages in CHOICES.values() for text in messages)
INTAKE_APIS = frozenset(("/api/v1/intake/context", "/api/v1/reports"))
WINDOW_SECONDS = 60.0
MAX_BUCKETS = 4096


def normalized_host_port(url: str) -> tuple[str, int | None]:
    parsed = urlsplit(url)
    port = parsed.port
    if port is None:
        if parsed.scheme == "http":
            port = 80
        elif parsed.scheme == "https":
            port = 443
    return (parsed.hostname or "").lower(), port


def same_host(request: Request, origin: str) -> bool:
    req_host, req_port = normalized_host_port(str(request.url))
    exp_host, exp_port = normalized_host_port(origin)
    return req_host == exp_host and req_port == exp_port


def is_loopback_host(request: Request) -> bool:
    host = (request.url.hostname or "").lower()
    return host in ("127.0.0.1", "localhost")


def audience_origin() -> str | None:
    if os.getenv("PUBLIC_INTAKE", "false") != "true":
        return None
    raw = os.getenv("AUDIENCE_ORIGIN", "")
    public, private = urlsplit(raw), urlsplit(app_origin())
    if (
        public.scheme != "https"
        or not public.hostname
        or public.hostname == private.hostname
        or public.username is not None
        or raw != f"https://{public.netloc}"
        or os.getenv("MATCH_MODE") != "rules"
    ):
        raise RuntimeError(
            "Audience intake requires a separate HTTPS origin and rules mode"
        )
    return raw


class RateLimits:
    """Sliding 60-second window limits for the single app process."""

    def __init__(
        self, source_limit: int | None = None, invite_limit: int | None = None
    ):
        self.source_limit = (
            source_limit
            if source_limit is not None
            else positive_int_env("AUDIENCE_SOURCE_LIMIT", 10)
        )
        self.invite_limit = (
            invite_limit
            if invite_limit is not None
            else positive_int_env("AUDIENCE_INVITE_LIMIT", 60)
        )
        self.sources: dict[str, deque[float]] = {}
        self.invites: dict[str, deque[float]] = {}

    def _prune_key(self, buckets: dict[str, deque[float]], key: str, cutoff: float):
        window = buckets.get(key)
        if not window:
            return None
        while window and window[0] <= cutoff:
            window.popleft()
        if not window:
            del buckets[key]
            return None
        return window

    def _evict_expired(self, buckets: dict[str, deque[float]], cutoff: float) -> None:
        for key in list(buckets):
            self._prune_key(buckets, key, cutoff)

    def check(self, key: str, *, invitation: bool = False) -> None:
        now = time.monotonic()
        cutoff = now - WINDOW_SECONDS
        buckets, limit = (
            (self.invites, self.invite_limit)
            if invitation
            else (self.sources, self.source_limit)
        )
        window = self._prune_key(buckets, key, cutoff)
        if window is None and len(buckets) >= MAX_BUCKETS:
            self._evict_expired(buckets, cutoff)
            if len(buckets) >= MAX_BUCKETS:
                raise HTTPException(
                    429, "rate_limited", headers={"Retry-After": "60"}
                )
        if window is not None and len(window) >= limit:
            retry_after = max(1, min(60, math.ceil(WINDOW_SECONDS - (now - window[0]))))
            raise HTTPException(
                429, "rate_limited", headers={"Retry-After": str(retry_after)}
            )
        if window is None:
            window = deque()
            buckets[key] = window
        window.append(now)


def public_surface(request: Request) -> bool:
    origin = request.app.state.audience_origin
    if origin is None:
        return False
    req_host, req_port = normalized_host_port(str(request.url))
    exp_host, exp_port = normalized_host_port(origin)
    return req_host == exp_host and (
        req_port == exp_port or request.url.scheme != "https"
    )


def public_path(request: Request) -> bool:
    path, method = request.url.path, request.method
    return (
        method == "POST"
        and path in INTAKE_APIS
        or method in ("GET", "HEAD")
        and (
            path in ("/report", "/report/", "/street.svg")
            or path.startswith("/assets/")
        )
    )
