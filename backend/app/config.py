import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).resolve().parent.parent   # backend/
DATA_DIR = BASE_DIR / "data"
DATABASE_URL = f"sqlite:///{BASE_DIR / 'netracare.db'}"

CLINIC_TZ = ZoneInfo("Asia/Kolkata")


def get_now() -> datetime:
    """The one clock for the whole app.

    Set CLINIC_NOW=2026-11-02T10:00 in the environment to freeze time for tests.
    """
    frozen = os.getenv("CLINIC_NOW")
    if frozen:
        return datetime.fromisoformat(frozen).replace(tzinfo=CLINIC_TZ)
    return datetime.now(CLINIC_TZ)
