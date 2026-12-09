"""Verify the dedicated YouTube OAuth grant without uploading a video."""

import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

TOKEN_URL = "https://oauth2.googleapis.com/token"
CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
REQUIRED_SCOPES = {
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.upload",
}


def request_json(request, stage):
    try:
        with urlopen(request, timeout=20) as response:
            result = json.load(response)
    except HTTPError as exc:
        reason = ""
        if request.full_url == TOKEN_URL:
            try:
                payload = json.loads(exc.read(4096))
            except (OSError, ValueError):
                payload = None
            if isinstance(payload, dict):
                code = payload.get("error")
                if code in ("invalid_grant", "invalid_client", "invalid_request",
                            "unauthorized_client", "invalid_scope", "unsupported_grant_type"):
                    reason = f" {code}."
        raise SystemExit(f"{stage} failed (HTTP {exc.code}).{reason}") from None
    except (URLError, TimeoutError, ValueError):
        raise SystemExit(f"{stage} failed: network or response error.") from None
    if not isinstance(result, dict):
        raise SystemExit(f"{stage} failed: invalid response.")
    return result


def verify(env):
    names = ("KV_YOUTUBE_CLIENT_ID", "KV_YOUTUBE_CLIENT_SECRET",
             "KV_YOUTUBE_REFRESH_TOKEN", "KV_YOUTUBE_CHANNEL_ID")
    missing = [name for name in names if not env.get(name)]
    if missing:
        raise SystemExit("Missing KATARIA VERSE settings: " + ", ".join(missing))
    client_id, client_secret, refresh_token, channel_id = (env[name] for name in names)
    if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", channel_id):
        raise SystemExit("KV_YOUTUBE_CHANNEL_ID must be a YouTube channel ID.")
    body = urlencode({
        "client_id": client_id, "client_secret": client_secret,
        "refresh_token": refresh_token, "grant_type": "refresh_token",
    }).encode()
    token = request_json(Request(TOKEN_URL, data=body), "YouTube OAuth refresh")
    granted = set(str(token.get("scope", "")).split())
    if not REQUIRED_SCOPES <= granted:
        raise SystemExit("YouTube OAuth grant must include read-only and upload scopes.")
    access_token = token.get("access_token")
    if not isinstance(access_token, str) or not access_token:
        raise SystemExit("YouTube OAuth response did not include an access token.")
    query = urlencode({"mine": "true", "part": "id", "maxResults": 2})
    channels = request_json(Request(
        f"{CHANNELS_URL}?{query}",
        headers={"Authorization": f"Bearer {access_token}"},
    ), "YouTube channel verification")
    items = channels.get("items")
    if (not isinstance(items, list) or len(items) != 1
            or not isinstance(items[0], dict) or items[0].get("id") != channel_id
            or channels.get("nextPageToken")):
        raise SystemExit("OAuth is not bound exclusively to the configured KATARIA VERSE channel.")

    return access_token, channel_id


if __name__ == "__main__":
    verify(os.environ)
    print("KATARIA VERSE YouTube OAuth and channel verified. No video was uploaded.")
