"""Schedule review slots and durably reserve a unique platform upload."""
from contextlib import closing
from datetime import UTC, date, datetime, time
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo

from platform_assets import PLATFORMS

IST = ZoneInfo("Asia/Kolkata")
SLOT_HOURS = (9, 12, 15, 18, 21)


def review_slots(day: date, topic_ids: list[str]) -> list[dict]:
    if len(topic_ids) != len(SLOT_HOURS) or len(set(topic_ids)) != len(SLOT_HOURS):
        raise ValueError("The review schedule needs five distinct topic IDs.")
    schedule = []
    for hour, topic_id in zip(SLOT_HOURS, topic_ids, strict=True):
        slot = datetime.combine(day, time(hour), tzinfo=IST)
        for platform in PLATFORMS:
            schedule.append({
                "platform": platform, "topic_id": topic_id, "status": "awaiting_approval",
                "scheduled_ist": slot.isoformat(), "scheduled_utc": slot.astimezone(UTC).isoformat(),
            })
    return schedule


class PublishState:
    """A pending reservation survives crashes and needs remote reconciliation."""

    def __init__(self, database: Path):
        self.database = database
        with self.connect() as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS uploads (
                    platform TEXT NOT NULL, account TEXT NOT NULL,
                    topic_id TEXT NOT NULL, video_sha256 TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('pending', 'published', 'rejected')),
                    remote_id TEXT,
                    PRIMARY KEY (platform, account, topic_id),
                    UNIQUE (platform, account, video_sha256)
                )
            """)

    def connect(self):
        return closing(sqlite3.connect(self.database))

    def reserve(self, platform: str, account: str, topic_id: str, video_sha256: str) -> bool:
        if platform not in PLATFORMS:
            raise ValueError("Unknown publishing destination")
        with self.connect() as db, db:
            result = db.execute("""
                INSERT INTO uploads VALUES (?, ?, ?, ?, 'pending', NULL)
                ON CONFLICT DO NOTHING
            """, (platform, account, topic_id, video_sha256))
            return result.rowcount == 1

    def record(self, platform: str, account: str, topic_id: str,
               status: str, remote_id: str | None = None) -> None:
        if status not in {"published", "rejected"} or (status == "published" and not remote_id):
            raise ValueError("A successful result needs the platform's post ID.")
        with self.connect() as db, db:
            result = db.execute("""
                UPDATE uploads SET status = ?, remote_id = ?
                WHERE platform = ? AND account = ? AND topic_id = ? AND status = 'pending'
            """, (status, remote_id, platform, account, topic_id))
            if result.rowcount != 1:
                raise ValueError("No pending upload matches the result.")
