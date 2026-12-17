import logging
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
DIST_DIR = ROOT / "apps" / "web" / "dist"
ENV_FILE = ROOT / ".env"


def load_env() -> None:
    load_dotenv(ENV_FILE)


def app_origin() -> str:
    return os.environ["APP_ORIGIN"]


def positive_int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a positive integer") from exc
    if value < 1:
        raise RuntimeError(f"{name} must be a positive integer")
    return value


def configure_logging() -> None:
    logger = logging.getLogger("hauspulse")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
