"""Independent official Meta credentials and Reel publishing transports."""

import argparse
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url, token, *, form=None, upload=None):
    headers = {"Authorization": f"Bearer {token}"}
    data = urlencode(form).encode() if form is not None else None
    if upload is not None:
        data = upload
        headers = {"Authorization": f"OAuth {token}", "offset": "0",
                   "file_size": str(os.fstat(upload.fileno()).st_size),
                   "Content-Type": "application/octet-stream"}
        headers["Content-Length"] = headers["file_size"]
    try:
        with build_opener(NoRedirect()).open(Request(url, data=data, headers=headers), timeout=60) as response:
            result = json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Meta request failed (HTTP {exc.code}).") from None
    except (URLError, OSError, ValueError):
        raise RuntimeError("Meta network or response error.") from None
    if not isinstance(result, dict) or result.get("error"):
        raise RuntimeError("Meta returned an unsuccessful response.")
    return result


def numeric_id(value):
    value = str(value or "")
    if not re.fullmatch(r"[0-9]{1,32}", value):
        raise RuntimeError("Meta returned a missing or invalid numeric ID.")
    return value


@dataclass(frozen=True)
class Account:
    platform: str
    account_id: str
    version: str
    token: str = field(repr=False)

    @property
    def api(self):
        host = "graph.instagram.com" if self.platform == "instagram" else "graph.facebook.com"
        return f"https://{host}/{self.version}"

    @classmethod
    def load(cls, platform, env):
        if platform not in {"instagram", "facebook"}:
            raise ValueError("Unsupported Meta destination.")
        prefix = f"KV_{platform.upper()}"
        token_name = prefix + ("_ACCESS_TOKEN" if platform == "instagram" else "_PAGE_ACCESS_TOKEN")
        id_name = prefix + ("_USER_ID" if platform == "instagram" else "_PAGE_ID")
        names = (token_name, id_name, "KV_META_API_VERSION")
        missing = [name for name in names if not env.get(name)]
        if missing:
            raise RuntimeError("Missing settings: " + ", ".join(missing))
        version = env["KV_META_API_VERSION"]
        if not re.fullmatch(r"v[0-9]{1,2}\.[0-9]", version):
            raise RuntimeError("Invalid KV_META_API_VERSION.")
        return cls(platform, numeric_id(env[id_name]), version, env[token_name])

    def verify(self):
        fields = "user_id,username" if self.platform == "instagram" else "id,name"
        result = request(f"{self.api}/me?{urlencode({'fields': fields})}", self.token)
        field_name = "user_id" if self.platform == "instagram" else "id"
        if numeric_id(result.get(field_name)) != self.account_id:
            raise RuntimeError(f"{self.platform} token belongs to a different account.")
        return self.account_id


def public_media_url(value):
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
        raise ValueError("Instagram requires a fetchable HTTPS media URL.")
    return value


def publish_instagram(account, video_url, metadata, checkpoint, *, cover_url=None, checks=30):
    """The checkpoint persists the container ID before final publication."""
    if account.platform != "instagram":
        raise ValueError("Instagram requires an Instagram Login token.")
    account.verify()
    path = f"{account.api}/{account.account_id}"
    form = {"media_type": "REELS", "video_url": public_media_url(video_url),
            "caption": metadata["caption"]}
    if cover_url:
        form["cover_url"] = public_media_url(cover_url)
    container = numeric_id(request(f"{path}/media", account.token, form=form).get("id"))
    checkpoint(container)
    for attempt in range(checks):
        status = request(f"{account.api}/{container}?fields=status_code", account.token).get("status_code")
        if status == "FINISHED":
            return numeric_id(request(f"{path}/media_publish", account.token,
                                      form={"creation_id": container}).get("id"))
        if status != "IN_PROGRESS":
            raise RuntimeError("Instagram container is not eligible for publication.")
        if attempt + 1 < checks:
            sleep(10)
    raise RuntimeError("Instagram container is still processing. Reconcile before retrying.")


def publish_facebook(account, video: Path, metadata, checkpoint):
    """Upload the local MP4 directly to the Page using the Page token."""
    if account.platform != "facebook":
        raise ValueError("Facebook requires a Page token.")
    if not video.is_file() or video.suffix.lower() != ".mp4" or not video.stat().st_size:
        raise ValueError("A nonempty local MP4 is required.")
    account.verify()
    path = f"{account.api}/{account.account_id}/video_reels"
    started = request(path, account.token, form={"upload_phase": "start"})
    video_id = numeric_id(started.get("video_id"))
    uri = urlsplit(started.get("upload_url") or "")
    if (uri.scheme != "https" or uri.netloc != "rupload.facebook.com" or uri.query or uri.fragment
            or not re.fullmatch(rf"/video-upload/{re.escape(account.version)}/{video_id}/?", uri.path)):
        raise RuntimeError("Facebook returned an unexpected upload endpoint.")
    checkpoint(video_id)
    with video.open("rb") as media:
        if request(uri.geturl(), account.token, upload=media).get("success") is not True:
            raise RuntimeError("Facebook did not confirm receipt of the Reel.")
    result = request(path, account.token, form={
        "upload_phase": "finish", "video_id": video_id, "video_state": "PUBLISHED",
        "title": metadata["title"], "description": metadata["description"],
    })
    if result.get("success") is not True:
        raise RuntimeError("Facebook did not accept the Reel for publication.")
    return video_id


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify Meta account identity without uploading.")
    parser.add_argument("platform", choices=["instagram", "facebook"])
    args = parser.parse_args()
    try:
        Account.load(args.platform, os.environ).verify()
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from None
    print(f"KATARIA VERSE {args.platform} account verified. No video was uploaded.")
