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


def draw_motif(draw, topic, category, accent, seed):
    import math
    x, y = 540, 800
    def ring(rx, ry, color=accent, width=6):
        draw.ellipse((x-rx,y-ry,x+rx,y+ry), outline=color, width=width)
    def dot(px, py, r):
        draw.ellipse((px-r,py-r,px+r,py+r), fill=accent)
    if "black hole" in topic.lower():
        for r in range(180, 360, 18):
            ring(r, r//3, "#F5A65B", 5)
        draw.ellipse((380,640,700,960),fill="#020305",outline=accent,width=8)
    elif category == "Amazing Science Facts":
        for angle in (0,60,120):
            points=[]
            for i in range(121):
                t=i*math.tau/120
                a=math.radians(angle)
                u,v=320*math.cos(t),105*math.sin(t)
                points.append((x+u*math.cos(a)-v*math.sin(a),y+u*math.sin(a)+v*math.cos(a)))
            draw.line(points,fill=accent,width=8)
        dot(x,y,55)
    elif category == "Human Psychology & Body":
        for i in range(12):
            a=i*math.tau/12
            px,py=x+300*math.cos(a),y+300*math.sin(a)
            draw.line((x,y,px,py),fill=accent,width=6)
            dot(px,py,22)
        dot(x,y,85)
    elif category == "Space & Universe":
        for r in (130,230,330):
            ring(r,r//2)
            a=(seed%360)*math.pi/180+r
            dot(x+r*math.cos(a),y+r/2*math.sin(a),25)
        dot(x,y,65)
    elif category == "How Things Work":
        points=[]
        for i in range(64):
            a=i*math.tau/64
            r=320 if i%4 in (1,2) else 265
            points.append((x+r*math.cos(a),y+r*math.sin(a)))
        draw.polygon(points,fill=accent)
        draw.ellipse((x-190,y-190,x+190,y+190),fill="#101B30")
        ring(100,100)
    elif category == "What If Scenarios":
        for r in (160,240,320):
            ring(r,r)
        draw.text((x,y),"?",font=ImageFont.truetype("DejaVuSans-Bold.ttf",300),fill=accent,anchor="mm")
    elif category == "Hidden History & Mysteries":
        draw.polygon([(210,620),(540,420),(870,620)],outline=accent,width=9)
        for px in (280,450,620,790):
            draw.rectangle((px-35,650,px+35,1060),fill=accent)
        draw.rectangle((200,1060,880,1100),fill=accent)
    else:
        ring(310,310)
        for r in (90,180,260):
            ring(r,310)
        for r in (100,200,300):
            ring(310,r//3)
    # A topic-derived constellation distinguishes covers within a category.
    for i in range(7):
        a=(seed%360+i*51)*math.pi/180
        dot(x+390*math.cos(a),y+390*math.sin(a),5+(seed+i)%8)


def create_cover(topic, platform, path, category='Amazing World Facts'):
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

    draw_motif(draw, topic, category, accent, seed)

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
            destination / f"{platform}-cover.jpg",
            brief["category"]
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
