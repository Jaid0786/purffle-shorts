"""Select five evidence-backed reels and create an approval-only daily batch."""
import argparse
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from batch import normalized_topic, read_batch, render_batch, script_digest
from publishing_state import IST

TREND_FEED = "https://trends.google.com/trending/rss?geo=IN"
TREND_PAGE = "https://trends.google.com/trending?geo=IN"


def research(now: datetime) -> tuple[list[dict], str]:
    request = Request(TREND_FEED, headers={"User-Agent": "KatariaVerseReview/1.0"})
    try:
        with urlopen(request, timeout=12) as response:
            data = response.read(512_000)
        root = ElementTree.fromstring(data)
    except (OSError, ValueError, ElementTree.ParseError) as error:
        return [], f"feed_unavailable:{type(error).__name__}"
    if root.find("channel") is None:
        return [], "feed_invalid"
    return [
        {"keyword": title.text.strip(), "source": TREND_PAGE, "observed_at": now.isoformat()}
        for title in root.findall("./channel/item/title") if title.text and title.text.strip()
    ], "checked"


def normalize(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def plan(catalog: Path, out: Path, day: date, trends: list[dict], status: str) -> list[Path]:
    current = out / str(day)
    current.mkdir(parents=True, exist_ok=True)
    prior_days = [directory for directory in out.iterdir()
                  if directory.is_dir() and directory != current]
    previous_topics = {
        path.stem for directory in prior_days for path in directory.glob("*.mp4")
        if not path.name.endswith(".partial.mp4")
    }
    previous_scripts = set()
    for directory in prior_days:
        for saved_brief in (directory / "briefs").glob("*.json"):
            brief = json.loads(saved_brief.read_text())
            topic_id = sha256(normalized_topic(brief["topic"]).encode()).hexdigest()[:20]
            if (directory / f"{topic_id}.mp4").is_file():
                previous_scripts.add(script_digest(brief))
    keep = current / "research.json"
    if keep.exists():
        paths = [current / "briefs" / name for name in json.loads(keep.read_text())["briefs"]]
        read_batch(paths)
        return paths
    ranked = []
    for path in sorted(catalog.glob("*.json")):
        brief = json.loads(path.read_text())
        terms = [normalize(term) for term in brief.get("trend_aliases", []) if normalize(term)]
        matches = [row for row in trends if any(
            f" {term} " in f" {normalize(row['keyword'])} " for term in terms
        )]
        brief["trend_evidence"] = matches
        # Match the batch renderer's stable topic identifier.
        topic_id = sha256(normalized_topic(brief["topic"]).encode()).hexdigest()[:20]
        if topic_id not in previous_topics and script_digest(brief) not in previous_scripts:
            ranked.append((not bool(matches), path.name, brief))
    if len(ranked) < 5:
        raise ValueError(f"Only {len(ranked)} fresh verified briefs remain; 5 are required.")
    paths = []
    target = current / "briefs"
    target.mkdir(exist_ok=True)
    for _, filename, brief in sorted(ranked, key=lambda item: item[:2])[:5]:
        path = target / filename
        path.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n")
        paths.append(path)
    read_batch(paths)
    keep.write_text(json.dumps({
        "feed": TREND_FEED, "status": status, "topics_observed": len(trends),
        "trend_matches": sum(bool(json.loads(p.read_text())["trend_evidence"]) for p in paths),
        "briefs": [path.name for path in paths],
    }, indent=2) + "\n")
    return paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=Path(__file__).parent / "briefs")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--date", type=date.fromisoformat)
    parser.add_argument("--plan-only", action="store_true")
    args = parser.parse_args()
    now = datetime.now(IST)
    day = args.date or now.date()
    out = args.output.resolve()
    trends, status = research(now)
    paths = plan(args.catalog, out, day, trends, status)
    print(f"{day}: planned {len(paths)} reels, trend feed {status}.", flush=True)
    if not args.plan_only:
        render_batch(paths, out / str(day), day)
