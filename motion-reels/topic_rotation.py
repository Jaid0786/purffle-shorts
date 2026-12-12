from datetime import datetime
from zoneinfo import ZoneInfo

ROTATION = (
    ("🔬", "Amazing Science Facts"),
    ("🧠", "Human Psychology & Body"),
    ("🚀", "Space & Universe"),
    ("⚙️", "How Things Work"),
    ("🌍", "What If Scenarios"),
    ("🏛️", "Hidden History & Mysteries"),
    ("🤯", "Amazing World Facts"),
)
SLOTS = (9, 12, 15, 18, 21)

def daily_category(now=None):
    now = now or datetime.now(ZoneInfo("Asia/Kolkata"))
    if now.tzinfo is None:
        raise ValueError("Timezone-aware datetime required")
    emoji, category = ROTATION[now.astimezone(ZoneInfo("Asia/Kolkata")).weekday()]
    return {"emoji": emoji, "category": category, "slots": SLOTS, "count": 5}

if __name__ == "__main__":
    from datetime import timezone
    for i, expected in enumerate(ROTATION):
        result = daily_category(datetime(2026, 12, 14+i, 3, tzinfo=timezone.utc))
        assert (result["emoji"], result["category"]) == expected
    print("Seven-day rotation checks passed")
