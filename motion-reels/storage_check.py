"""Verify private storage with a disposable fixture and no publishing calls."""

import os
from pathlib import Path
import tempfile
from urllib.error import HTTPError
from urllib.request import Request, build_opener
from uuid import uuid4

from meta_publish import NoRedirect
from slot_publish import Storage

# A tiny fixture exercises transport without using an unpublished reel.
FIXTURE = b"KATARIA VERSE private storage verification\n"


def verify(env):
    storage = Storage(env)
    key = f"verification/{uuid4().hex}.txt"
    client = build_opener(NoRedirect())
    cleanup_needed = False
    verified = False
    try:
        with tempfile.TemporaryDirectory() as temp:
            fixture = Path(temp) / "fixture.txt"
            fixture.write_bytes(FIXTURE)
            cleanup_needed = True
            signed = storage.share(key, fixture, "text/plain")
        with client.open(Request(signed), timeout=20) as response:
            if response.read(len(FIXTURE) + 1) != FIXTURE:
                raise RuntimeError("Signed download bytes did not match the test fixture.")
        public = f"{storage.base}/object/public/{storage.bucket}/{key}"
        try:
            with client.open(Request(public), timeout=20):
                raise RuntimeError("The test object is publicly readable without a signature.")
        except HTTPError as exc:
            if exc.code not in {400, 401, 403, 404}:
                raise RuntimeError("Could not verify public access is blocked.") from None
        verified = True
    except (OSError, ValueError):
        raise RuntimeError("Storage live verification failed.") from None
    finally:
        if cleanup_needed:
            try:
                storage.remove([key])
            except RuntimeError:
                if verified:
                    raise
                print("Fixture cleanup could not be confirmed.")


if __name__ == "__main__":
    try:
        verify(os.environ)
    except (RuntimeError, ValueError) as exc:
        raise SystemExit(str(exc)) from None
    print("Private storage upload, signed download, access gate and cleanup verified.")
