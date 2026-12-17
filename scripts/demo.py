import json
import os

import httpx
from app.config import load_env

from scripts.seed import fixtures, links


def replay():
    load_env()
    origin = os.environ["APP_ORIGIN"]
    if origin not in ("http://localhost:5173", "http://127.0.0.1:8000"):
        raise SystemExit("Local replay only")
    tokens = json.loads(links.read_text())
    with httpx.Client(
        base_url=origin, headers={"Origin": origin}, trust_env=False
    ) as client:
        for row in fixtures()[:7]:
            if (
                input(f"{row['case']} · {row['text']} [Enter to submit, q to pause] ")
                .strip()
                .lower()
                == "q"
            ):
                break
            response = client.post(
                "/api/v1/reports",
                headers={"Idempotency-Key": row["key"]},
                json=dict(
                    invite=tokens[row["building"]],
                    text=row["text"],
                    unitCode=row["unitCode"],
                ),
            )
            response.raise_for_status()
            print("Received" if response.status_code == 201 else "Already received")


if __name__ == "__main__":
    replay()
