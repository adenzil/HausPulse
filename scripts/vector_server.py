"""Isolated test server for scripts/browser.py --vector. Never use hosted keys."""

import os

import httpx
from app import main
from app.matching.atlas import Atlas
from app.matching.voyage import MODEL, Voyage

if (
    os.environ.get("MONGODB_DB") != "hauspulse_test"
    or os.environ.get("MONGODB_URI")
    != "mongodb://127.0.0.1:27019/?directConnection=true"
):
    raise RuntimeError("Only the Atlas Local browser test may use this module")


def provider():
    def respond(request):
        return httpx.Response(
            200,
            json=dict(
                model=MODEL, data=[dict(index=0, embedding=[1.0] + [0.0] * 1023)]
            ),
        )

    return Atlas(Voyage("test", httpx.MockTransport(respond)), "incident_v1")


main.configured = provider
app = main.app
