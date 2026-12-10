"""Reconcile the private FFmpeg demo before making any further upload."""
import json
import os
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request

from youtube_check import request_json, verify
from youtube_private_test import upload_private

ROOT = "https://www.googleapis.com/youtube/v3"
brief = json.loads(Path("review/ffmpeg-roman-short.json").read_text())
token, channel_id = verify(os.environ)
auth = {"Authorization": f"Bearer {token}"}


def read(resource, **params):
    return request_json(Request(f"{ROOT}/{resource}?{urlencode(params)}", headers=auth),
                        f"YouTube {resource} lookup")


channel, = read("channels", id=channel_id, part="contentDetails")["items"]
playlist = channel["contentDetails"]["relatedPlaylists"]["uploads"]
recent = read("playlistItems", playlistId=playlist, part="snippet,contentDetails", maxResults=50)
ids = [item["contentDetails"]["videoId"] for item in recent["items"]
       if item["snippet"]["title"] == brief["title"]]
if len(ids) > 1:
    raise SystemExit("Multiple videos match the demo title. Upload stopped.")
cover = Path("out/cover.jpg")
if ids:
    video_id, = ids
    print("Found the previously uploaded demo. No second upload.")
else:
    if recent.get("nextPageToken"):
        raise SystemExit("Latest upload page has no match. Confirm in Studio before retrying.")
    print("Authenticated uploads contained no matching demo. Uploading once as private.")
    video_id = upload_private(Path("out/motion-reel.mp4"), os.environ,
                              title=brief["title"], description=brief["description"],
                              tags=brief["youtube_tags"])

if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
    raise SystemExit("Invalid video ID.")
video, = read("videos", id=video_id, part="snippet,status")["items"]
snippet = video["snippet"]
if snippet["channelId"] != channel_id or video["status"]["privacyStatus"] != "private":
    raise SystemExit("Channel or private visibility verification failed.")
print("Dedicated channel and private visibility verified.")
title_ok = snippet["title"] == brief["title"]
description_ok = snippet["description"].strip() == brief["description"].strip()
actual_tags = {tag.casefold().strip() for tag in snippet.get("tags", [])}
expected_tags = {tag.casefold().strip() for tag in brief["youtube_tags"]}
tags_ok = expected_tags <= actual_tags
hashtags_ok = all(tag in snippet["description"] for tag in brief["description"].splitlines()[-1].split())
print(f"YouTube metadata verified: title={title_ok}, description={description_ok}, tags={tags_ok}, hashtags={hashtags_ok}.")
if cover.is_file():
    query = urlencode({"videoId": video_id, "uploadType": "media"})
    try:
        result = request_json(Request(
            f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?{query}",
            data=cover.read_bytes(), headers={**auth, "Content-Type": "image/jpeg"},
        ), "Set YouTube Short cover")
    except SystemExit:
        print("YouTube did not accept the custom cover. A cover frame is in the video at 1.5 seconds.")
    else:
        if result.get("items"):
            print("YouTube accepted the custom cover.")
        else:
            print("Custom cover status unconfirmed. A cover frame is in the video at 1.5 seconds.")

if not (title_ok and description_ok and tags_ok and hashtags_ok):
    raise SystemExit("One or more metadata fields require review.")
