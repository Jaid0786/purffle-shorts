"""Upload a single explicitly requested KATARIA VERSE test video as private."""

import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlencode
from urllib.request import Request
from uuid import uuid4

from youtube_check import request_json, verify

UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"


def upload_private(video: Path, env, *,
                   title="KATARIA VERSE private upload test",
                   description="Private API verification of the MarkItDown tutorial."):
    if not video.is_file() or video.suffix.lower() != ".mp4":
        raise SystemExit("A local MP4 is required.")
    if not 0 < video.stat().st_size <= 40_000_000:
        raise SystemExit("Private test MP4 must be smaller than 40 MB.")
    token, channel_id = verify(env)
    metadata = {
        "snippet": {"title": title, "description": description,
                    "categoryId": "28"},
        "status": {"privacyStatus": "private"},
    }
    boundary = uuid4().hex
    separator = f"--{boundary}\r\n".encode()
    body = (separator + b"Content-Type: application/json; charset=UTF-8\r\n\r\n"
            + json.dumps(metadata).encode() + b"\r\n"
            + separator + b"Content-Type: video/mp4\r\n\r\n" + video.read_bytes()
            + f"\r\n--{boundary}--\r\n".encode())
    auth = {"Authorization": f"Bearer {token}"}
    query = urlencode({"part": "snippet,status", "uploadType": "multipart"})
    try:
        uploaded = request_json(Request(
            f"{UPLOAD_URL}?{query}", data=body,
            headers={**auth, "Content-Type": f"multipart/related; boundary={boundary}"},
        ), "Private YouTube upload")
    except SystemExit as exc:
        raise SystemExit(f"{exc} Check YouTube Studio before trying another upload.") from None
    video_id = uploaded.get("id")
    if not isinstance(video_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise SystemExit("Upload response had no valid ID. Check YouTube Studio before retrying.")
    query = urlencode({"id": video_id, "part": "snippet,status"})
    result = request_json(Request(f"{VIDEOS_URL}?{query}", headers=auth),
                          f"Confirm test video {video_id} in YouTube Studio")
    items = result.get("items") or []
    if (len(items) != 1 or items[0].get("snippet", {}).get("channelId") != channel_id
            or items[0].get("status", {}).get("privacyStatus") != "private"):
        raise SystemExit(f"Could not confirm channel and private status for test video {video_id}.")
    return video_id


if __name__ == "__main__":
    print("Confirmed private KATARIA VERSE video:", upload_private(Path(sys.argv[1]), os.environ))
