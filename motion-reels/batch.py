"""Render a review-only batch of exactly five previously verified reel briefs."""
import argparse
from datetime import date, datetime
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit

from editorial import speech_parts, validate_brief
from platform_assets import write_assets
from prepare import ROOT, prepare
from publishing_state import IST, review_slots


def normalized_topic(text: str) -> str:
    return re.sub(r"[^\w]+", " ", text.casefold()).strip()


def script_digest(brief: dict) -> str:
    script = " ".join(speech_parts(phrase)[0] for scene in brief["scenes"] for phrase in scene["speech"])
    return hashlib.sha256(" ".join(script.casefold().split()).encode()).hexdigest()


def read_batch(paths: list[Path]) -> list[tuple[Path, str]]:
    if len(paths) != 5:
        raise ValueError("Provide exactly five reel briefs.")
    topics, scripts, batch = set(), set(), []
    for path in paths:
        brief = json.loads(path.read_text())
        validate_brief(brief)
        topic = normalized_topic(brief["topic"])
        digest = script_digest(brief)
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


def verify_video(path: Path) -> None:
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)
    ], text=True))
    video = next((s for s in probe["streams"] if s["codec_type"] == "video"), {})
    audio = next((s for s in probe["streams"] if s["codec_type"] == "audio"), {})
    duration = float(probe["format"]["duration"])
    if ((video.get("width"), video.get("height"), video.get("r_frame_rate"))
            != (1080, 1920, "30/1") or video.get("codec_name") != "h264" or audio.get("codec_name") != "aac"
            or not 30 <= duration <= 60.1):
        raise ValueError(f"Unexpected video format or duration: {path}")


def render_batch(paths: list[Path], destination: Path, day: date, slot: int | None = None) -> None:
    batch = read_batch(paths)
    destination.mkdir(parents=True, exist_ok=True)
    for path, topic_id in (batch if slot is None else [batch[slot]]):
        video = destination / f"{topic_id}.mp4"
        brief_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        receipt = destination / topic_id / "rendered-brief.sha256"
        if video.exists():
            if not receipt.is_file() or receipt.read_text().strip() != brief_hash:
                raise ValueError(f"Existing video does not match this brief: {topic_id}")
            verify_video(video)
            continue
        prepare(path)
        temporary = video.with_suffix(".partial.mp4")
        browser = os.environ.get("REMOTION_BROWSER_EXECUTABLE")
        browser_flags = [f"--browser-executable={browser}"] if browser else []
        try:
            args = [
                str(ROOT / "node_modules/.bin/remotion"), "render", "src/index.jsx",
                "MotionReel", str(temporary), "--concurrency=100%", *browser_flags
            ]
            for attempt in range(2):
                try:
                    subprocess.run(args, check=True, cwd=ROOT, timeout=600)
                    break
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                    temporary.unlink(missing_ok=True)
                    if attempt == 1:
                        raise
                    print("Render failed; retrying once.", flush=True)
                    time.sleep(5)
            verify_video(temporary)
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(temporary),
                            "-f", "null", "-"], check=True, timeout=90)
            write_assets(json.loads(path.read_text()), destination / topic_id, temporary)
            receipt.write_text(brief_hash + "\n")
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

