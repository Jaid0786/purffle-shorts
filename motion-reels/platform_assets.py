"""Generate platform-specific metadata and optional cover images."""

import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageFont

PLATFORMS = ("youtube", "instagram", "facebook")

STYLES = {
    "youtube": (
        (1280, 720),
        "#101c2b",
        "#b4f8dc",
        "AI TUTORIAL",
    ),
    "instagram": (
        (1080, 1920),
        "#17283e",
        "#d9c6ff",
        "SAVE THIS WORKFLOW",
    ),
    "facebook": (
        (1080, 1920),
        "#1b3644",
        "#ffdc8c",
        "STEP-BY-STEP GUIDE",
    ),
}


def verified_trends(brief: dict) -> list[str]:
    trends = []

    for item in brief.get("trend_evidence", []):
        term = item["keyword"].strip()
        url = urlsplit(item["source"])

        if (
            term
            and url.scheme == "https"
            and url.hostname
            and item.get("observed_at")
        ):
            trends.append(term)

    return list(dict.fromkeys(trends))


def youtube_tags(keywords: list[str]) -> list[str]:
    tags = []
    size = 0

    for keyword in dict.fromkeys(keywords):
        if not keyword.strip():
            continue

        cost = (
            len(keyword)
            + (2 if " " in keyword else 0)
            + bool(tags)
        )

        if size + cost <= 500:
            tags.append(keyword)
            size += cost

    return tags


def metadata(brief: dict) -> dict:
    title = brief["title"].strip()
    summary = brief["description"].strip()
    topic = brief["topic"].strip()

    example = brief.get(
        "editorial", {}
    ).get("example", topic)

    trends = verified_trends(brief)

    tags = youtube_tags([
        topic,
        *trends,
        "Hindi AI tutorial",
        "Hinglish tech",
    ])

    hashtags = list(dict.fromkeys(
        "#" + re.sub(r"[^\w]", "", tag.lstrip("#"))
        for tag in brief.get("hashtags", [])
    ))

    hashtags = [
        tag for tag in hashtags
        if len(tag) > 1
    ]

    sources = "\n".join(
        brief.get("sources", [])
    )

    return {
        "trend_evidence": [
            row
            for row in brief.get("trend_evidence", [])
            if row["keyword"].strip() in trends
        ],

        "youtube": {
            "title": title[:100],
            "description": (
                f"{summary}\n\n"
                f"Demo: {example}\n\n"
                "Aise step-by-step tutorials ke liye subscribe karo."
                f"\n\nSources\n{sources}\n\n"
                f"{' '.join(hashtags[:3])}"
            ),
            "tags": tags,
            "hashtags": hashtags[:3],
        },

        "instagram": {
            "caption": (
                "Save kar lo jab ye workflow chahiye ho."
                f"\n\n{summary}\n\n"
                f"{' '.join(hashtags[:5])}"
            ),
            "hashtags": hashtags[:5],
        },

        "facebook": {
            "title": (
                f"Step-by-step demo | {topic}"
            )[:100],

            "description": (
                f"Example: {example}\n\n"
                f"{summary}\n\n"
                "Aap ise kis kaam ke liye use karoge? "
                "Comment mein batao."
                f"\n\n{' '.join(hashtags[:2])}"
            ),
            "hashtags": hashtags[:2],
        },
    }


def wrap(draw, text, font, width):
    lines = [""]

    for word in text.split():
        line = f"{lines[-1]} {word}".strip()

        if (
            lines[-1]
            and draw.textlength(line, font=font) > width
        ):
            lines.append(word)
        else:
            lines[-1] = line

    return "\n".join(lines)


def cover(path: Path, platform: str, headline: str) -> None:
    (width, height), dark, accent, eyebrow = STYLES[platform]

    image = Image.new(
        "RGB", (width, height), dark
    )

    draw = ImageDraw.Draw(image)

    margin = width // 10
    mid = height // 2

    face = "DejaVuSans-Bold.ttf"
    small = ImageFont.truetype(face, 29)

    radius = width // 5

    for inset in range(0, radius, 24):
        x = width - margin
        y = mid + height // 8

        draw.ellipse(
            (
                x - radius + inset,
                y - radius + inset,
                x + radius - inset,
                y + radius - inset,
            ),
            outline=accent,
            width=2,
        )

    panel = (
        margin,
        mid - height // 4,
        width - margin,
        mid + height // 4,
    )

    draw.rounded_rectangle(
        panel,
        radius=32,
        fill=dark,
        outline=accent,
        width=3,
    )

    draw.text(
        (margin + 38, panel[1] + 35),
        eyebrow,
        font=small,
        fill=accent,
    )

    size = 72 if platform == "youtube" else 68

    while size > 28:
        font = ImageFont.truetype(face, size)

        lines = wrap(
            draw,
            headline,
            font,
            width - 2 * margin - 88,
        )

        bounds = draw.multiline_textbbox(
            (0, 0),
            lines,
            font=font,
            spacing=10,
        )

        if (
            bounds[3] - bounds[1] < height // 2 - 130
            and bounds[2] < width - 2 * margin - 70
        ):
            break

        size -= 4

    draw.multiline_text(
        (margin + 38, mid + 8),
        lines,
        font=font,
        fill="#f7fffc",
        spacing=10,
        anchor="lm",
    )

    image.save(
        path,
        quality=92,
        optimize=True,
    )


def write_assets(
    brief: dict,
    destination: Path,
    video: Path | None = None,
) -> None:

    destination.mkdir(
        parents=True,
        exist_ok=True,
    )

    payload = metadata(brief)

    if video is not None:
        from youtube_package import (
            metadata as youtube_metadata,
            probe,
        )

        youtube = youtube_metadata(brief)

        # Preserve video quality validation.
        probe(video)

        # Custom YouTube thumbnail generation disabled.
        # No thumbnail embedding or video modification.
        youtube["thumbnail_status"] = "skipped"

        payload["youtube"] = youtube

    headlines = {
        "youtube": brief.get(
            "cover_title",
            brief["title"],
        ),

        "instagram": brief.get(
            "cover_hook",
            brief["scenes"][0]["headline"].replace(
                "\n", " "
            ),
        ),

        "facebook": brief.get(
            "cover_result",
            brief["topic"],
        ),
    }

    for platform in PLATFORMS:

        # Skip custom YouTube thumbnail generation.
        if platform == "youtube":
            payload[platform].pop(
                "cover_file", None
            )
            continue

        filename = f"{platform}-cover.jpg"

        cover(
            destination / filename,
            platform,
            headlines[platform],
        )

        payload[platform]["cover_file"] = filename

    (destination / "metadata.json").write_text(
        json.dumps(
            payload,
            ensure_ascii=False,
            indent=2,
        ) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "brief",
        type=Path,
    )

    parser.add_argument(
        "destination",
        type=Path,
    )

    args = parser.parse_args()

    write_assets(
        json.loads(args.brief.read_text()),
        args.destination,
    )
