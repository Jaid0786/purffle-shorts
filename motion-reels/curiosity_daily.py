"""Review-only daily reservation; no publishing or scheduler side effects."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from curiosity_history import reserve, normalize
from topic_rotation import daily_category

IST = ZoneInfo("Asia/Kolkata")

def plan_review(state, briefs, now):
    if now.tzinfo is None:
        raise ValueError("Timezone required")
    now = now.astimezone(IST)
    day = now.date().isoformat()
    rotation = daily_category(now)
    rows = []
    for item in briefs:
        b = item["brief"]
        if b["category"] != rotation["category"]:
            raise ValueError("Wrong daily category")
        if item["audit"]["status"] != "automated_semantic_audit_passed_human_review_pending":
            raise ValueError("Missing automated audit")
        rows.append({"topic": b["topic"], "script": " ".join(
            p["text"] for s in b["scenes"] for p in s["speech"]), "verification": "verified"})
    state = Path(state)
    history = json.loads(state.read_text()) if state.exists() else {}
    if day in history:
        import hashlib
        expected = [(normalize(r["topic"]), hashlib.sha256(normalize(r["script"]).encode()).hexdigest()) for r in rows]
        actual = [(normalize(r["topic"]), r["script_sha256"]) for r in history[day]]
        if expected != actual:
            raise ValueError("Reserved batch differs")
        batch = history[day]
    else:
        batch = reserve(state, day, rows)
    return [{"slot": hour, **row} for hour, row in zip(rotation["slots"], batch, strict=True)]

def select_slot(plan, now):
    if now.tzinfo is None:
        raise ValueError("Timezone required")
    now = now.astimezone(IST)
    if now.minute > 44:
        raise ValueError("Outside dispatch window")
    return next(row for row in plan if row["slot"] == now.hour)
