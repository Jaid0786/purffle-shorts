"""Publish a generated KATARIA VERSE Short."""

import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from uuid import uuid4

from youtube_check import request_json, verify

API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"


def publish(video, metadata_file, resumable=False):
    video = Path(video)
    metadata_file = Path(metadata_file)

    if not video.is_file():
        raise SystemExit("Video not found.")

    meta = json.loads(
        metadata_file.read_text(encoding="utf-8")
    )["youtube"]

    token, channel_id = verify(os.environ)
    auth = {"Authorization": f"Bearer {token}"}

    marker = f"KV-ID: {video.stem}"

    query = urlencode({
        "part": "contentDetails",
        "mine": "true"
    })

    channels = request_json(
        Request(f"{API}/channels?{query}", headers=auth),
        "Check channel"
    )

    playlist = channels["items"][0]["contentDetails"][
        "relatedPlaylists"
    ]["uploads"]

    page = None

    while True:
        params = {
            "part": "snippet",
            "playlistId": playlist,
            "maxResults": 50
        }

        if page:
            params["pageToken"] = page

        result = request_json(
            Request(
                f"{API}/playlistItems?{urlencode(params)}",
                headers=auth
            ),
            "Duplicate check"
        )

        for item in result.get("items", []):
            snippet = item["snippet"]

            if marker in snippet.get("description", "").splitlines():
                existing_id = snippet["resourceId"]["videoId"]
                print("Existing video:", existing_id)
                confirm(existing_id, auth, channel_id)
                return existing_id

        page = result.get("nextPageToken")

        if not page:
            break

    payload = {
        "snippet": {
            "title": meta["title"][:100],
            "description": (
                meta["description"][:4800]
                + "\n\n" + marker
            ),
            "tags": meta.get("tags", []),
            "categoryId": "28"
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False
        }
    }

    if resumable:
        video_id = resumable_upload(video, payload, auth)
        confirm(video_id, auth, channel_id)
        return video_id

    boundary = uuid4().hex
    separator = f"--{boundary}\r\n".encode()

    body = (
        separator
        + b"Content-Type: application/json; charset=UTF-8\r\n\r\n"
        + json.dumps(payload).encode()
        + b"\r\n"
        + separator
        + b"Content-Type: video/mp4\r\n\r\n"
        + video.read_bytes()
        + f"\r\n--{boundary}--\r\n".encode()
    )

    query = urlencode({
        "part": "snippet,status",
        "uploadType": "multipart"
    })

    result = request_json(
        Request(
            f"{UPLOAD}?{query}",
            data=body,
            headers={
                **auth,
                "Content-Type": (
                    f"multipart/related; boundary={boundary}"
                )
            }
        ),
        "YouTube public upload"
    )

    video_id = result.get("id", "")

    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise SystemExit(
            "Invalid upload response. Check Studio before retry."
        )

    confirm(video_id, auth, channel_id)
    return video_id


def resumable_upload(video, payload, auth):
    """Single resumable session; ambiguous failures are left to durable reconciliation."""
    size = video.stat().st_size
    query = urlencode({"part": "snippet,status", "uploadType": "resumable"})
    req = Request(f"{UPLOAD}?{query}", data=json.dumps(payload).encode(),
                  headers={**auth, "Content-Type": "application/json",
                           "X-Upload-Content-Type": "video/mp4",
                           "X-Upload-Content-Length": str(size)}, method="POST")
    with urlopen(req, timeout=60) as response:
        session = response.headers["Location"]
    parsed = urlparse(session)
    if parsed.scheme != "https" or parsed.hostname != "www.googleapis.com":
        raise RuntimeError("Unexpected upload session host")
    req = Request(session, data=video.read_bytes(), method="PUT",
                  headers={**auth, "Content-Type": "video/mp4",
                           "Content-Length": str(size),
                           "Content-Range": f"bytes 0-{size-1}/{size}"})
    with urlopen(req, timeout=180) as response:
        result = json.load(response)
    video_id = result.get("id", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise RuntimeError("Ambiguous upload response")
    return video_id


def confirm(video_id, auth, channel_id):
    query = urlencode({
        "part": "snippet,status",
        "id": video_id
    })

    result = request_json(
        Request(f"{API}/videos?{query}", headers=auth),
        "Verify published video"
    )

    items = result.get("items", [])

    if len(items) != 1:
        raise SystemExit("Video verification failed.")

    item = items[0]

    if item["snippet"]["channelId"] != channel_id:
        raise SystemExit("Incorrect YouTube channel.")

    if item["status"]["privacyStatus"] != "public":
        raise SystemExit("Video is not public.")

    print("PUBLIC UPLOAD VERIFIED")
    print(f"https://www.youtube.com/shorts/{video_id}")


if __name__ == "__main__":
    publish(sys.argv[1], sys.argv[2])
