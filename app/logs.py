import json
import logging
import os
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_DIR = Path(os.getenv("AGENT_LOG_DIR", "logs"))
LOG_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("agent")
logger.setLevel(logging.INFO)
logger.propagate = False

if not logger.handlers:
    handler = RotatingFileHandler(
        LOG_DIR / "agent.jsonl", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)


def short(value, limit=300):
    """Turn anything into text and cut it, so log lines stay small."""
    text = "" if value is None else str(value)
    return text if len(text) <= limit else text[:limit] + "..."


def log_event(event, level="info", **fields):
    """Write one JSON line to the log file."""
    record = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "event": event,
        "level": level,
        **fields,
    }
    logger.info(json.dumps(record, ensure_ascii=False))