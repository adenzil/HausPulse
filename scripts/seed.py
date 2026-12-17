import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from app.storage.db import connect, seed

links = Path(".local/invites.json")


def fixtures():
    rows = []
    for line in Path("docs/FIXTURES.md").read_text().splitlines():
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


async def main():
    db = connect()
    before = json.loads(links.read_text()) if links.exists() else {}
    tokens = await seed(db, before.copy())
    links.touch(mode=0o600)
    links.write_text(json.dumps(tokens))
    for key, value in tokens.items():
        if before.get(key) != value:
            print(key, os.environ["APP_ORIGIN"] + "/report#invite=" + value)
    print(len(fixtures()), "test cases loaded separately")
    await db.client.close()


if __name__ == "__main__":
    asyncio.run(main())
