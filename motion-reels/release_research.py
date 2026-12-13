"""Build review candidates from releases published by known upstream projects."""
import json
import os
import re
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

UPSTREAMS = {
    "ffmpeg": "FFmpeg/FFmpeg",
    "handbrake": "HandBrake/HandBrake",
    "markitdown": "microsoft/markitdown",
    "ollama": "ollama/ollama",
    "whisper": "openai/whisper",
}
SAFE_TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,34}\Z")
SPOKEN_NAMES = {
    "ffmpeg": "एफ एफ एम पेग", "handbrake": "हैंड ब्रेक",
    "markitdown": "मार्क इट डाउन", "ollama": "ओलामा", "whisper": "व्हिस्पर",
}
DIGITS = dict(zip("0123456789", "०१२३४५६७८९", strict=True))


def find_releases(repo: str) -> list[dict]:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "KatariaVerseReview/1.0"}
    token = os.environ.get("KV_RESEARCH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    url = f"https://api.github.com/repos/{repo}/releases?per_page=50"
    with urlopen(Request(url, headers=headers), timeout=12) as response:
        value = json.loads(response.read(1_000_000))
    if not isinstance(value, list):
        raise ValueError("Unexpected GitHub releases response")
    return value


def discussion_evidence(repo: str, now: datetime) -> dict[str, dict]:
    """Find recent engagement on URLs that can be matched to official releases."""
    cutoff = int((now - timedelta(days=14)).timestamp())
    query = urlencode({
        "query": f"https://github.com/{repo}/releases/tag/",
        "restrictSearchableAttributes": "url",
        "tags": "story",
        "numericFilters": f"created_at_i>{cutoff},points>=10",
        "hitsPerPage": 30,
    })
    request = Request(f"https://hn.algolia.com/api/v1/search?{query}",
                      headers={"User-Agent": "KatariaVerseReview/1.0"})
    with urlopen(request, timeout=6) as response:
        payload = json.loads(response.read(512_000))
    evidence = {}
    if not isinstance(payload, dict):
        raise ValueError("Unexpected discussion search response")
    for row in payload.get("hits", []):
        if not isinstance(row, dict):
            continue
        url, story_id, points = row.get("url"), row.get("objectID"), row.get("points")
        created = row.get("created_at_i")
        if (not isinstance(url, str) or not isinstance(story_id, str)
                or not story_id.isascii() or not story_id.isdigit()
                or not isinstance(points, int) or points < 10
                or not isinstance(created, int) or not cutoff < created <= int(now.timestamp())):
            continue
        previous = evidence.get(url.casefold())
        if previous is None or points > previous["points"]:
            evidence[url.casefold()] = {
                "source": f"https://news.ycombinator.com/item?id={story_id}",
                "points": points,
                "observed_at": now.isoformat(),
            }
    return evidence


def release_brief(brief: dict, tool: str, tag: str, link: str, published: datetime) -> dict:
    result = deepcopy(brief)
    date = published.date().isoformat()
    result["topic"] = f"{UPSTREAMS[tool]} release {tag}"
    result["title"] = f"{tool.title()} {tag} | Practical Hinglish demo"
    result["description"] = f"Official release {tag}, published {date}. {brief['description']}"
    result["sources"] = list(dict.fromkeys([link, *brief["sources"]]))
    result["editorial"]["claims"].append({
        "beat": "tool", "source": link,
        "statement": f"{UPSTREAMS[tool]} published release {tag} on {date}."
    })
    # Release names/notes are intentionally excluded; only validated identifiers are used.
    parts = re.findall(r"[0-9]+|[A-Za-z]+", tag)[:8]
    spoken_version = " ".join(
        " ".join(DIGITS[n] for n in part) if part.isdigit() else part
        for part in parts
    )
    result["scenes"][0]["speech"][0] = {
        "text": f"{SPOKEN_NAMES[tool]} का वर्ज़न {spoken_version} देखिए। चलो एक काम की ट्रिक देखते हैं।",
        "caption": f"{tool.title()} {tag}: ek practical workflow."
    }
    result["release_evidence"] = {"repo": UPSTREAMS[tool], "tag": tag, "published_at": date, "source": link}
    return result


def collect(catalog: Path, output: Path, now: datetime) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    report = {}
    for tool, repo in UPSTREAMS.items():
        path = catalog / f"{tool}.json"
        if not path.is_file():
            continue
        original = json.loads(path.read_text())
        (output / path.name).write_text(json.dumps(original, ensure_ascii=False) + "\n")
        try:
            releases = find_releases(repo)
        except (OSError, ValueError) as error:
            report[repo] = type(error).__name__
            continue
        try:
            discussions = discussion_evidence(repo, now) if releases else {}
            report[f"{repo}#discussion"] = "checked" if releases else "no_releases"
        except (OSError, ValueError) as error:
            discussions = {}
            report[f"{repo}#discussion"] = type(error).__name__
        count = 0
        for release in releases:
            if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
                continue
            tag = release.get("tag_name")
            link = release.get("html_url")
            if not isinstance(tag, str) or not SAFE_TAG.fullmatch(tag) or not isinstance(link, str):
                continue
            if link.casefold() != f"https://github.com/{repo}/releases/tag/{tag}".casefold():
                continue
            try:
                published = datetime.fromisoformat(release["published_at"].replace("Z", "+00:00"))
                if not now - timedelta(days=180) <= published <= now:
                    continue
                rid = int(release["id"])
            except (AttributeError, KeyError, TypeError, ValueError):
                continue
            candidate = release_brief(original, tool, tag, link, published)
            if (discussion := discussions.get(link.casefold())) is not None:
                candidate["discussion_evidence"] = discussion
            (output / f"{tool}-release-{rid}.json").write_text(json.dumps(candidate, ensure_ascii=False) + "\n")
            count += 1
        report[repo] = count
    return report
