import asyncio
import math
import re
import unicodedata
from collections import OrderedDict
from typing import Literal

import httpx
from app.storage.db import digest

DIMENSIONS = 1024
MODEL = "voyage-4-lite"
PRIVATE = re.compile(
    r"@|(?:\d[\s()./+\-]*){6}|https?://|www\.|\b(?:unit|wohnung|apt|daire|flat|zimmer|apartment)\s*#?\s*\d|"
    r"\b(?:lindenhof|hofgarten|my name is|ich heiße|mein name|adım|phone|telefon|address|adresse|email)\b|"
    r"(?:straße|strasse|street|avenue|weg|platz)\s*\d",
    re.I,
)


class Unavailable(Exception):
    """Short fallback code only. Provider bodies may contain private input."""


def screened(text: str) -> bool:
    return not PRIVATE.search(unicodedata.normalize("NFKC", text))


def valid_vector(value):
    return (
        isinstance(value, list)
        and len(value) == DIMENSIONS
        and all(
            type(x) in (float, int) and -1e20 < x < 1e20 and math.isfinite(x)
            for x in value
        )
        and any(value)
    )


class Voyage:
    def __init__(self, key: str, transport=None):
        self.client = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {key}"},
            timeout=2,
            trust_env=False,
            transport=transport,
        )
        self.cache = OrderedDict()

    async def embed(
        self, text: str, purpose: Literal["query", "document"]
    ) -> list[float]:
        if not screened(text):
            raise Unavailable("privacy")
        cache_key = (purpose, MODEL, digest(text))
        if cache_key in self.cache:
            self.cache.move_to_end(cache_key)
            return self.cache[cache_key]
        payload = dict(
            input=[text], model=MODEL, input_type=purpose, output_dimension=DIMENSIONS
        )
        for attempt in range(2):
            try:
                async with asyncio.timeout(2):
                    response = await self.client.post(
                        "https://api.voyageai.com/v1/embeddings", json=payload
                    )
                if (
                    response.status_code not in (408, 429)
                    and response.status_code < 500
                ):
                    break
            except (TimeoutError, httpx.TransportError):
                pass
            if attempt:
                raise Unavailable("provider")
            await asyncio.sleep(0.1)
        if response.status_code != 200:
            raise Unavailable("provider")
        try:
            body = response.json()
            data = body["data"]
            vector = data[0]["embedding"]
            if (
                body.get("model") != MODEL
                or len(data) != 1
                or data[0].get("index") != 0
                or not valid_vector(vector)
            ):
                raise Unavailable("invalid_embedding")
        except (ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
            raise Unavailable("invalid_embedding") from exc
        self.cache[cache_key] = [float(x) for x in vector]
        if len(self.cache) > 256:
            self.cache.popitem(last=False)
        return self.cache[cache_key]
