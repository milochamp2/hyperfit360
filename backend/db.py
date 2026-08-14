import os
from pathlib import Path
from datetime import datetime, timezone

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

# Strip Mongo internal id everywhere
NO_ID = {"_id": 0}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def audit(actor_id: str, actor_role: str, action: str, record: str, details: dict | None = None):
    """Append an immutable audit event for sensitive actions."""
    await db.audit_events.insert_one({
        "actor_id": actor_id,
        "actor_role": actor_role,
        "action": action,
        "record": record,
        "details": details or {},
        "timestamp": now_iso(),
    })


def compute_checkin_flags(c: dict) -> list[dict]:
    """Rule-based risk flags for a submitted check-in. Non-punitive labels."""
    flags = []
    if c.get("help_requested"):
        flags.append({"code": "help_requested", "label": "Help requested", "severity": "high"})
    sore = c.get("soreness") or {}
    if (sore.get("severity") or 0) >= 3:
        flags.append({"code": "pain", "label": f"Pain: {sore.get('area', 'area')}", "severity": "high"})
    lows = [k for k in ("energy", "sleep", "stress", "nutrition") if (c.get(k) or 5) <= 2]
    if lows:
        flags.append({"code": "low_wellbeing", "label": "Low wellbeing (" + ", ".join(lows) + ")", "severity": "medium"})
    if (c.get("training_pct") or 100) < 50:
        flags.append({"code": "low_training", "label": "Low training", "severity": "medium"})
    return flags
