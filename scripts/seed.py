import asyncio
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, uuid5

from app.config import ROOT, load_env
from app.storage.db import connect, seed

links = ROOT / ".local" / "invites.json"


def fixtures():
    rows = []
    for line in (ROOT / "docs" / "FIXTURES.md").read_text().splitlines():
        if line.startswith("| F"):
            case, b, unit, expected, text = map(str.strip, line.strip("|").split("|"))
            rows.append(
                dict(
                    case=case,
                    building=b,
                    unitCode=unit,
                    expected=expected,
                    text=text,
                    key=str(uuid5(NAMESPACE_URL, "hauspulse/demo/" + case)),
                    createdAt=datetime(2026, 12, 17, 9, tzinfo=UTC)
                    + timedelta(minutes=len(rows)),
                )
            )
    assert len(rows) == 30
    return rows


def print_links():
    load_env()
    for key, value in json.loads(links.read_text()).items():
        print(key, os.environ["APP_ORIGIN"] + "/report#invite=" + value)


async def main():
    load_env()
    db = connect()
    before = json.loads(links.read_text()) if links.exists() else {}
    tokens = await seed(db, before.copy())
    links.parent.mkdir(mode=0o700, exist_ok=True)
    links.touch(mode=0o600)
    links.write_text(json.dumps(tokens))
    for key, value in tokens.items():
        if before.get(key) != value:
            print(key, os.environ["APP_ORIGIN"] + "/report#invite=" + value)
    print(len(fixtures()), "test cases loaded separately")
    await db.client.close()


if __name__ == "__main__":
    if "--links" in sys.argv:
        print_links()
    else:
        asyncio.run(main())
