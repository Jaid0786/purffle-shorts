import json
import re
import sys
import hashlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BRAND = "KATARIA VERSE"

CATEGORY_TAGS = {
    "Amazing Science Facts": ["ScienceFacts", "AmazingScience"],
    "Human Psychology & Body": ["Psychology", "HumanBody"],
    "Space & Universe": ["SpaceFacts", "Universe", "Astronomy"],
    "How Things Work": ["HowThingsWork", "Science"],
    "What If Scenarios": ["WhatIf", "Curiosity"],
    "Hidden History & Mysteries": ["HistoryFacts", "Mysteries"],
    "Amazing World Facts": ["WorldFacts", "AmazingFacts"]
}


def generate_metadata(brief):
    topic = brief["topic"]
    category = brief["category"]
    title = brief["title"].strip()

    if not title.endswith("#Shorts"):
        title += " #Shorts"

    if len(title) > 100:
        raise ValueError("YouTube title exceeds 100 characters")

    sources = list(dict.fromkeys(
        c["source"] for c in brief["claims"]
    ))

    narration = " ".join(
        p["text"]
        for scene in brief["scenes"]
        for p in scene["speech"]
    )

    keywords = CATEGORY_TAGS.get(category, ["Curiosity"])

    hashtags = list(dict.fromkeys([
        "#Shorts",
        "#KatariaVerse",
        "#AmazingFacts",
        "#HindiFacts",
        *["#" + k for k in keywords]
    ]))

    tags = list(dict.fromkeys([
        topic,
        category,
        topic + " in Hindi",
        "Hindi facts",
        "Amazing facts",
        "Educational shorts",
        "Kataria Verse",
        *keywords
    ]))

    description = (
        narration + "\n\n"
        "Explore fascinating facts with KATARIA VERSE.\n"
        "Subscribe for more educational Shorts.\n\n"
        "Sources:\n" + "\n".join(sources)
        + "\n\n" + " ".join(hashtags)
    )

    return {
        "youtube": {
            "title": title,
            "description": description,
            "tags": tags,
            "hashtags": hashtags,
            "cover_file": "youtube-cover.jpg"
        },
        "instagram": {
            "caption": narration + "\n\nSave and share!\n"
            + " ".join(hashtags),
            "cover_file": "instagram-cover.jpg"
        },
        "facebook": {
            "title": title,
            "description": description,
            "cover_file": "facebook-cover.jpg"
        }
    }


def create_cover(topic, platform, path):
    width, height = 1080, 1920

    seed = int(hashlib.sha256(
        (topic + platform).encode()
    ).hexdigest()[:8], 16)

    accent = {
        "youtube": "#00D9FF",
        "instagram": "#A78BFA",
        "facebook": "#60A5FA"
    }[platform]

    image = Image.new("RGB", (width, height), "#070A12")
    draw = ImageDraw.Draw(image)

    bold = "DejaVuSans-Bold.ttf"

    brand_font = ImageFont.truetype(bold, 46)
    title_font = ImageFont.truetype(bold, 100)
    small_font = ImageFont.truetype(bold, 38)

    for i in range(90):
        x = (seed + i * 137) % width
        y = (seed + i * 251) % height
        draw.ellipse(
            (x, y, x + 4, y + 4),
            fill="#64748B"
        )

    for radius in range(100, 430, 24):
        draw.ellipse(
            (540-radius, 800-radius,
             540+radius, 800+radius),
            outline=accent,
            width=3
        )

    draw.ellipse(
        (370, 630, 710, 970),
        fill="#020305",
        outline=accent,
        width=8
    )

    draw.text(
        (540, 150), BRAND,
        font=brand_font,
        fill=accent,
        anchor="mm"
    )

    words = topic.upper().split()
    lines = []
    line = ""

    for word in words:
        candidate = (line + " " + word).strip()

        if line and draw.textlength(
            candidate, font=title_font
        ) > 900:
            lines.append(line)
            line = word
        else:
            line = candidate

    if line:
        lines.append(line)

    draw.multiline_text(
        (540, 1300),
        "\n".join(lines),
        font=title_font,
        fill="white",
        anchor="mm",
        align="center",
        spacing=15
    )

    draw.text(
        (540, 1700),
        "EXPLORE THE UNKNOWN",
        font=small_font,
        fill=accent,
        anchor="mm"
    )

    image.save(path, quality=95)


def write_assets(brief, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)

    metadata = generate_metadata(brief)

    for platform in ["youtube", "instagram", "facebook"]:
        create_cover(
            brief["topic"],
            platform,
            destination / f"{platform}-cover.jpg"
        )

    (destination / "metadata.json").write_text(
        json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("Thumbnail and SEO assets generated successfully")


if __name__ == "__main__":
    brief = json.loads(
        Path(sys.argv[1]).read_text(encoding="utf-8")
    )
    write_assets(brief, sys.argv[2])
