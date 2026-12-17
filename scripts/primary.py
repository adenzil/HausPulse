import time

from pymongo import MongoClient
from pymongo.errors import AutoReconnect, OperationFailure

db = MongoClient(
    "mongodb://127.0.0.1:27017/?directConnection=true", serverSelectionTimeoutMS=1000
).admin
for _ in range(60):
    try:
        if (
            db.command("hello")["isWritablePrimary"]
            and db.command("hello").get("setName") == "rs0"
        ):
            break
        if not db.command("hello").get("setName"):
            db.command(
                "replSetInitiate",
                {"_id": "rs0", "members": [{"_id": 0, "host": "localhost:27017"}]},
            )
    except OperationFailure as e:
        if e.code != 23:
            raise
    except AutoReconnect:
        pass
    time.sleep(1)
else:
    raise SystemExit("No rs0 primary")
