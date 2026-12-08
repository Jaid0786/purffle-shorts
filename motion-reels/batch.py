"""Render a review-only batch of exactly five previously verified reel briefs."""
import argparse
from datetime import date, datetime
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from editorial import speech_parts, validate_brief
from platform_assets import write_assets
from prepare import ROOT, prepare
from publishing_state import IST, review_slots


def read_batch(paths: list[Path]) -> list[tuple[Path, str]]:
    if len(paths) != 5:
        raise ValueError("Provide exactly five reel briefs.")
    topics, scripts, batch = set(), set(), []
    for path in paths:
        brief = json.loads(path.read_text())
        validate_brief(brief)
        topic = re.sub(r"[^\w]+", " ", brief["topic"].casefold()).strip()
        script = " ".join(speech_parts(phrase)[0] for scene in brief["scenes"] for phrase in scene["speech"])
        digest = hashlib.sha256(script.encode()).hexdigest()
        brief_id = hashlib.sha256(topic.encode()).hexdigest()[:20]
        sources = brief.get("sources", [])
        if not topic or topic in topics or digest in scripts:
            raise ValueError(f"Duplicate or empty topic or script: {path}")
        if not sources or any(urlsplit(url).scheme != "https" or not urlsplit(url).hostname for url in sources):
            raise ValueError(f"Source URLs are required for {path}")
        topics.add(topic)
        scripts.add(digest)
        batch.append((path, brief_id))
    return batch


def render_batch(paths: list[Path], destination: Path, day: date) -> None:
    batch = read_batch(paths)
    destination.mkdir(parents=True, exist_ok=True)
    for _, topic_id in batch:
        if (destination / f"{topic_id}.mp4").exists():
            raise FileExistsError(f"Topic was already rendered: {topic_id}")
    for path, topic_id in batch:
        prepare(path)
        video = destination / f"{topic_id}.mp4"
        temporary = video.with_suffix(".partial.mp4")
        try:
            subprocess.run([
                str(ROOT / "node_modules/.bin/remotion"), "render", "src/index.jsx",
                "MotionReel", str(temporary), "--concurrency=4"
            ], check=True, cwd=ROOT)
            write_assets(json.loads(path.read_text()), destination / topic_id)
            temporary.replace(video)
        finally:
            temporary.unlink(missing_ok=True)
    slots = review_slots(day, [topic_id for _, topic_id in batch])
    (destination / f"review-{day.isoformat()}.json").write_text(
        json.dumps(slots, indent=2) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("briefs", type=Path, nargs=5)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--date", type=date.fromisoformat, default=datetime.now(IST).date())
    args = parser.parse_args()
    render_batch(args.briefs, args.output.resolve(), args.date)
