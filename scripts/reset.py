import asyncio
import os
from urllib.parse import urlsplit

from app.config import load_env
from app.storage.db import connect

from scripts.seed import links


async def reset():
    load_env()
    name = os.environ["MONGODB_DB"]
    host = urlsplit(os.environ["MONGODB_URI"]).hostname
    if (
        os.environ.get("APP_ENV") != "demo"
        or name != "hauspulse_demo"
        or host not in ("127.0.0.1", "localhost")
    ):
        raise SystemExit("Refusing reset outside local demo")
    if (
        input(f"Clear demo data on {host} / {name}. Type database name to confirm: ")
        != name
    ):
        raise SystemExit("Cancelled")
    db = connect()
    try:
        if db.name != name or (await db.client.address)[0] != host:
            raise SystemExit("Unexpected database")
        async with db.client.start_session() as s:
            async with await s.start_transaction():
                for col in ["reports", "incidents", "operatorSessions", "buildings"]:
                    await db[col].delete_many({}, session=s)
        links.unlink(missing_ok=True)
    finally:
        await db.client.close()


if __name__ == "__main__":
    asyncio.run(reset())
