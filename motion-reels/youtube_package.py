"""Build and validate the YouTube review package before any network write."""
import hashlib
import io
import json
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

CTA = "Subscribe to KATARIA VERSE for daily AI tools, technology tutorials, productivity hacks, and practical AI knowledge.\nExplore AI. Unlock the Future."


def unique(values):
    seen = set()
    for value in values:
        value = " ".join(str(value).split())
        if value and value.casefold() not in seen:
            seen.add(value.casefold())
            yield value


def tag_cost(tags):
    return sum(len(v) + (2 if " " in v else 0) for v in tags) + max(len(tags) - 1, 0)


def metadata(brief):
    authored = brief.get("youtube_seo", {})
    title = authored.get("title", brief["title"]).strip()
    topic = brief["topic"]
    tool = authored.get("keyword", next(iter(brief.get("trend_aliases", [])), topic))
    sources = list(unique(brief.get("sources", [])))
    claims = [c["statement"] for c in brief.get("editorial", {}).get("claims", [])]
    example = brief.get("editorial", {}).get("example")
    free = brief.get("editorial", {}).get("free_terms")
    steps = [phrase["caption"] if isinstance(phrase, dict) else phrase[1]
             for scene in brief["scenes"] if scene.get("beat") in {"tool","method","result"}
             for phrase in scene["speech"]]
    paragraphs = authored.get("paragraphs") or [
        brief["description"], f"Reel example: {example}" if example else "",
        "In this Short\n" + "\n".join(f"• {x}" for x in steps) if steps else "",
        "\n".join(claims), f"Access and limits: {free}" if free else "",
    ]
    raw_hashtags = [*brief.get("hashtags", []), *authored.get("hashtags", []), "#KatariaVerse"]
    hashtags = list(unique("#" + re.sub(r"[^\w]", "", h.lstrip("#")) for h in raw_hashtags))
    hashtags = [h for h in hashtags if len(h) > 1][:15]
    variants = [tool, topic, f"{tool} tutorial", f"{tool} Hindi", f"{tool} tutorial Hindi",
                f"{tool} kaise use kare", f"{tool} step by step", f"{tool} beginners",
                f"{tool} walkthrough", f"{tool} practical demo", f"{tool} India",
                f"{tool} वीडियो", "Hindi tech shorts", "Hinglish tech tutorial", "KATARIA VERSE"]
    tags = []
    for term in unique([*authored.get("tags", []), *variants]):
        if len(tags) == 30:
            break
        if tag_cost([*tags, term]) <= 500:
            tags.append(term)
    description = "\n\n".join(filter(None, [
        *paragraphs, "Official sources\n" + "\n".join(sources) if sources else "",
        CTA, " ".join(hashtags),
    ]))
    script = " ".join(p["text"] if isinstance(p, dict) else p[0]
                      for scene in brief["scenes"] for p in scene["speech"])
    cover_text = authored.get("cover", brief.get("cover_title", title))
    headline = [w for w in cover_text.split() if re.fullmatch(r"[A-Za-z0-9×][A-Za-z0-9×+.-]*", w)][:6]
    for fallback in ("Quick", "Tutorial", "Guide"):
        if len(headline) >= 3:
            break
        headline.append(fallback)
    result = {"title":title, "description":description, "tags":tags, "hashtags":hashtags,
              "thumbnail_headline":" ".join(headline[:6]),
              "script_sha256":hashlib.sha256(" ".join(script.casefold().split()).encode()).hexdigest(),
              "made_for_kids":authored.get("made_for_kids"),
              "paid_promotion":authored.get("paid_promotion"),
              "synthetic_disclosure":authored.get("synthetic_disclosure")}
    validate(result)
    return result


def validate(meta):
    if not 1 <= len(meta["title"]) <= 100 or any(c in meta["title"] for c in "<>"):
        raise ValueError("YouTube title violates the upload limits.")
    if not 1 <= len(meta["description"].encode()) <= 5000 or any(c in meta["description"] for c in "<>"):
        raise ValueError("YouTube description violates the upload limits.")
    if not meta["tags"] or tag_cost(meta["tags"]) > 500 or len(meta["tags"]) > 30:
        raise ValueError("Invalid YouTube tags.")
    if not 3 <= len(meta["thumbnail_headline"].split()) <= 6:
        raise ValueError("Invalid YouTube cover headline.")
    if meta["hashtags"] and not meta["description"].endswith(" ".join(meta["hashtags"])):
        raise ValueError("YouTube caption hashtag mismatch.")


def probe(video):
    data = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
        "-show_format", "-of", "json", str(video)], text=True))
    streams = {s["codec_type"]: s for s in data["streams"]}
    v, a = streams["video"], streams["audio"]
    duration = float(data["format"]["duration"])
    if (v["width"],v["height"],v["codec_name"],a["codec_name"]) != (1080,1920,"h264","aac") or not 30 <= duration <= 60.1:
        raise ValueError("YouTube package failed video QC.")
    return duration


def publish_thumbnail(video, cover, headline):
    raw = subprocess.check_output(["ffmpeg","-v","error","-ss","4","-i",str(video),
        "-frames:v","1","-f","image2pipe","-vcodec","png","-"])
    media = ImageOps.fit(Image.open(io.BytesIO(raw)).convert("RGB"), (800, 850), centering=(.5,.40))
    base = Image.new("RGB",(1080,1920),"#0b1020")
    draw = ImageDraw.Draw(base)
    for y in range(1920):
        a=y/1920
        draw.line((0,y,1080,y),fill=(int(6+9*a),int(14+16*a),int(29+33*a)))
    for j in range(10):
        draw.line((95+j*75,285,500+j*75,1615),fill="#1a3155",width=2)
    draw.rounded_rectangle((108,628,972,1510),radius=38,fill="#0d192e",outline="#538dff",width=4)
    base.paste(media,(140,643))
    draw.rounded_rectangle((108,212,247,296),radius=20,fill="#72aaff")
    face="DejaVuSans-Bold.ttf"
    draw.text((177,253),"KV",font=ImageFont.truetype(face,39),fill="#071327",anchor="mm")
    draw.text((273,254),"KATARIA VERSE",font=ImageFont.truetype(face,40),fill="#dce8fb",anchor="lm")
    words=headline.split()
    options=["\n".join((" ".join(words[:i])," ".join(words[i:]))) for i in range(1,len(words))]
    for size in range(116,38,-3):
        font=ImageFont.truetype(face,size)
        chosen=min(options,key=lambda x:max(draw.textlength(row,font=font) for row in x.splitlines()))
        if max(draw.textlength(row,font=font) for row in chosen.splitlines())<=870:
            break
    else:
        raise ValueError("Cover headline cannot fit.")
    for i,row in enumerate(chosen.splitlines()):
        draw.text((540,373+i*124),row,font=font,fill="#eaf2ff" if not i else "#78adff",anchor="mt")
    base.save(cover,quality=92,optimize=True)
    with Image.open(cover) as verified:
        if verified.size != (1080,1920) or cover.stat().st_size > 2_000_000:
            raise ValueError("Cover failed size validation.")


def pack(video: Path, cover: Path, meta: dict) -> float:
    validate(meta)
    duration = probe(video)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(video),
                    "-f","null","-"], check=True, timeout=90)
    publish_thumbnail(video,cover,meta["thumbnail_headline"])
    if cover.stat().st_size == 0:
        raise ValueError("Empty YouTube cover.")
    return duration


def embed_cover(video: Path, cover: Path) -> float:
    # Put the selectable frame on the tail; preserve the narration and opening.
    duration = probe(video)
    at = max(0,duration-.40)
    temporary = video.with_suffix(".cover.mp4")
    try:
        subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-filter_complex_threads","2",
            "-i",str(video),"-i",str(cover),"-filter_complex",
            f"[1:v]format=yuv420p[cover];[0:v][cover]overlay=enable='gte(t,{at:.3f})'[out]",
            "-map","[out]","-map","0:a:0","-c:v","libx264","-crf","17","-preset","veryfast",
            "-threads","4","-c:a","copy","-movflags","+faststart",str(temporary)],check=True,timeout=180)
        probe(temporary)
        temporary.replace(video)
    finally:
        temporary.unlink(missing_ok=True)
    return at
