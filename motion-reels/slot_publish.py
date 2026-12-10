"""Publish one approved IST slot, with durable per-destination checkpoints."""

import argparse
from datetime import date, datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener
from uuid import uuid4

from meta_publish import Account, NoRedirect, publish_facebook, publish_instagram
from youtube_check import request_json, verify
from youtube_private_test import UPLOAD_URL
from youtube_package import probe, validate
from youtube_upload import YouTube, policy_fields


class Storage:
    """Private Supabase bucket with expiring fetch links for Instagram."""

    def __init__(self, env):
        self.base = env.get("KV_SUPABASE_URL", "").rstrip("/")
        self.bucket = env.get("KV_SUPABASE_BUCKET", "")
        self.key = env.get("KV_SUPABASE_SERVICE_ROLE_KEY", "")

        if (
            not re.fullmatch(
                r"https://[a-z0-9]+\.supabase\.co", self.base
            )
            or not re.fullmatch(r"[a-z0-9-]+", self.bucket)
            or not self.key
        ):
            raise ValueError(
                "Dedicated Supabase URL, bucket and service-role key are required."
            )

        self.base += "/storage/v1"

    def call(self, endpoint, method, payload, content_type, size=None):
        headers = {
            "Authorization": f"Bearer {self.key}",
            "apikey": self.key,
            "Content-Type": content_type,
        }

        if size is not None:
            headers["Content-Length"] = str(size)
            headers["x-upsert"] = "true"

        try:
            with build_opener(NoRedirect()).open(
                Request(
                    self.base + endpoint,
                    data=payload,
                    headers=headers,
                    method=method,
                ),
                timeout=60,
            ) as response:
                return json.loads(response.read(65536) or b"{}")

        except HTTPError as exc:
            operation = (
                "sign"
                if endpoint.startswith("/object/sign/")
                else method.lower()
            )

            try:
                error = json.loads(exc.read(4096))
                category = " ".join(
                    str(error.get(key, ""))
                    for key in ("error", "message")
                ).lower()

            except (OSError, ValueError, AttributeError):
                category = ""

            hint = next(
                (
                    label
                    for term, label in [
                        ("row-level security", "bucket access denied by RLS"),
                        ("invalid api key", "invalid API key"),
                        ("jwt", "invalid or expired JWT"),
                        ("mime", "MIME type rejected"),
                        ("bucket not found", "bucket not found"),
                        ("invalid request", "invalid request"),
                        ("duplicate", "duplicate object"),
                        ("content", "request content rejected"),
                    ]
                    if term in category
                ),
                "unclassified provider error",
            )

            raise RuntimeError(
                f"Supabase storage {operation} failed "
                f"(HTTP {exc.code}, {hint})."
            ) from None

        except (OSError, ValueError):
            raise RuntimeError(
                "Supabase storage network or response error."
            ) from None

    def share(self, key, path, mime):
        size = path.stat().st_size

        if not 0 < size <= 50_000_000:
            raise ValueError(
                "Instagram media exceeds the configured free storage object limit."
            )

        dest = f"/{self.bucket}/{key}"

        with path.open("rb") as media:
            self.call("/object" + dest, "POST", media, mime, size)

        signed = self.call(
            "/object/sign" + dest,
            "POST",
            b'{"expiresIn":3600}',
            "application/json",
        )

        relative = urlsplit(signed.get("signedURL", ""))

        if (
            relative.scheme
            or relative.netloc
            or relative.fragment
            or relative.path != "/object/sign" + dest
            or not relative.query
        ):
            raise RuntimeError(
                "Storage did not return the expected signed media URL."
            )

        return self.base + relative.geturl()

    def remove(self, keys):
        self.call(
            f"/object/{self.bucket}",
            "DELETE",
            json.dumps({"prefixes": keys}).encode(),
            "application/json",
        )


def publish_youtube(token, channel_id, video, metadata):
    if not 0 < video.stat().st_size <= 40_000_000:
        raise ValueError(
            "YouTube slot MP4 exceeds the configured upload size limit."
        )

    boundary = uuid4().hex
    fields = policy_fields(metadata, "public")

    body = (
        f"--{boundary}\r\n"
        "Content-Type: application/json; charset=UTF-8\r\n\r\n".encode()
        + json.dumps(fields).encode()
        + f"\r\n--{boundary}\r\n"
        "Content-Type: video/mp4\r\n\r\n".encode()
        + video.read_bytes()
        + f"\r\n--{boundary}--\r\n".encode()
    )

    query = urlencode({
        "part": ",".join(fields),
        "uploadType": "multipart",
    })

    result = request_json(
        Request(
            f"{UPLOAD_URL}?{query}",
            data=body,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": f"multipart/related; boundary={boundary}",
            },
        ),
        "YouTube slot upload",
    )

    identifier = result.get("id", "")

    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", identifier):
        raise RuntimeError(
            "YouTube did not return a valid video ID. "
            "Reconcile before retrying."
        )

    return identifier


def save_receipt(state, path, receipt):
    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(
        json.dumps(receipt, sort_keys=True) + "\n"
    )

    git = ["git", "-C", str(state)]

    subprocess.run(
        [*git, "add", "--", str(path.relative_to(state))],
        check=True,
    )

    subprocess.run(
        [
            *git,
            "-c",
            "user.name=KATARIA VERSE review",
            "-c",
            "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit",
            "-m",
            "Checkpoint KATARIA VERSE platform upload",
        ],
        check=True,
    )

    subprocess.run(
        [
            *git,
            "push",
            "origin",
            "HEAD:refs/heads/kv-render-state",
        ],
        check=True,
    )


def run_platform(platform, output, state, topic, env, day=None):
    receipt_path = (
        state / "publishing" / platform / f"{topic}.json"
    )

    if receipt_path.exists():
        previous = json.loads(receipt_path.read_text())

        if previous.get("status") == "accepted":
            print(f"{platform}: existing upload receipt.")
            return False

        raise RuntimeError(
            "Prior send needs reconciliation before another upload."
        )

    video = output / f"{topic}.mp4"

    metadata = json.loads(
        (output / topic / "metadata.json").read_text()
    )[platform]

    if not video.is_file() or not video.stat().st_size:
        raise ValueError("Rendered slot MP4 is missing.")

    with video.open("rb") as content:
        digest = hashlib.file_digest(
            content, "sha256"
        ).hexdigest()

    fingerprints = {
        "video_sha256": digest
    }

    daily_count = 0

    if platform == "youtube":
        validate(metadata)
        probe(video)

        if not all(
            isinstance(metadata.get(flag), bool)
            for flag in (
                "made_for_kids",
                "paid_promotion",
                "synthetic_disclosure",
            )
        ):
            raise RuntimeError(
                "Publishing requires explicit audience, sponsorship "
                "and synthetic-content decisions."
            )

        # Automatic YouTube thumbnail requirement removed.
        fingerprints.update(
            script_sha256=metadata["script_sha256"],
            title=metadata["title"],
        )

    for path in receipt_path.parent.glob("*.json"):
        prior = json.loads(path.read_text())

        daily_count += int(
            bool(
                day
                and prior.get("upload_day_ist") == str(day)
            )
        )

        matches = any(
            value
            and str(prior.get(key, "")).casefold()
            == str(value).casefold()
            for key, value in fingerprints.items()
        )

        if matches:
            if prior.get("status") == "accepted":
                print(
                    f"{platform}: duplicate asset or metadata."
                )
                return False

            raise RuntimeError(
                "Matching prior pending upload requires reconciliation."
            )

    media = None

    if platform == "youtube":
        if daily_count >= 5:
            raise RuntimeError(
                "KATARIA VERSE's daily YouTube upload budget is exhausted."
            )

        token, account_id = verify(env)
        client = YouTube(token, account_id)

        if client.recent_title(metadata["title"]):
            raise RuntimeError(
                "The channel already has this title. "
                "Reconcile before publishing."
            )

        send = lambda _: publish_youtube(
            token,
            account_id,
            video,
            metadata,
        )

    else:
        account = Account.load(platform, env)
        account_id = account.verify()

        if platform == "instagram":
            media = Storage(env)

            cover = output / topic / "instagram-cover.jpg"

            keys = [
                f"{topic}/reel.mp4",
                f"{topic}/cover.jpg",
            ]

            video_url = media.share(
                keys[0],
                video,
                "video/mp4",
            )

            cover_url = media.share(
                keys[1],
                cover,
                "image/jpeg",
            )

            send = lambda checkpoint: publish_instagram(
                account,
                video_url,
                metadata,
                checkpoint,
                cover_url=cover_url,
            )

        else:
            send = lambda checkpoint: publish_facebook(
                account,
                video,
                metadata,
                checkpoint,
            )

    receipt = {
        "status": "pending",
        "account": account_id,
        "topic": topic,
        **fingerprints,
    }

    if day is not None:
        receipt["upload_day_ist"] = str(day)

    def checkpoint(remote_id):
        receipt["remote_id"] = remote_id
        save_receipt(state, receipt_path, receipt)

    save_receipt(state, receipt_path, receipt)

    identifier = send(checkpoint)

    if platform == "youtube":
        checkpoint(identifier)

        receipt["verified"] = client.checked_video(
            identifier,
            metadata,
            "public",
        )

        # Use YouTube's default thumbnail handling.
        receipt["thumbnail_status"] = "skipped"

    receipt.update(
        status="accepted",
        remote_id=identifier,
    )

    save_receipt(state, receipt_path, receipt)

    if media is not None:
        try:
            media.remove(keys)

        except RuntimeError:
            print(
                "instagram: clear the expired media objects "
                "from the private bucket."
            )

    print(f"{platform}: upload accepted.")

    return True


def run(output, state, day, hour, env):
    if env.get("KV_PUBLIC_PUBLISH_ENABLED") != "true":
        raise SystemExit("Public publishing disabled.")

    from publishing_state import IST, SLOT_HOURS

    local_hour = int(hour)

    if local_hour not in SLOT_HOURS:
        raise SystemExit("Invalid IST slot.")

    now = datetime.now(IST)

    if now.date() != day or now.hour != local_hour:
        raise SystemExit(
            "The IST slot closed before publishing."
        )

    expected = (
        f"{day}T{local_hour:02}:00:00+05:30"
    )

    schedule = json.loads(
        (output / f"review-{day}.json").read_text()
    )

    topics = {
        item["topic_id"]
        for item in schedule
        if item["scheduled_ist"] == expected
    }

    if (
        len(topics) != 1
        or not re.fullmatch(
            r"[0-9a-f]{20}",
            topic := next(iter(topics)),
        )
    ):
        raise SystemExit(
            "The review plan did not identify a single slot video."
        )

    try:
        run_platform(
            "youtube",
            output,
            state,
            topic,
            env,
            day,
        )

    except (
        SystemExit,
        OSError,
        ValueError,
        RuntimeError,
        subprocess.CalledProcessError,
    ) as exc:
        print(
            f"youtube: did not complete ({type(exc).__name__}). "
            "Review account and receipt."
        )

        raise SystemExit(
            "Incomplete YouTube slot."
        ) from None


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)

    cli.add_argument("output", type=Path)
    cli.add_argument("state", type=Path)
    cli.add_argument("day", type=date.fromisoformat)
    cli.add_argument("hour")

    args = cli.parse_args()

    run(
        args.output,
        args.state,
        args.day,
        args.hour,
        os.environ,
    )
