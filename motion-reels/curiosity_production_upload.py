"""Guarded upload path; never retry an ambiguous upload automatically."""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request
import youtube_publish as pub

def run(video, metadata, state, expected_hash, persist, enabled=False):
    if not enabled:
        raise RuntimeError("Production activation disabled")
    video, metadata, state = map(Path, (video, metadata, state))
    if not re.fullmatch(r"curiosity-\d{4}-\d{2}-\d{2}-(09|12|15|18|21)", video.stem):
        raise ValueError("Invalid slot identifier")
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    if digest != expected_hash:
        raise ValueError("Artifact integrity mismatch")
    token, channel = pub.verify(os.environ)
    auth = {"Authorization": "Bearer "+token}
    marker = "KV-ID: "+video.stem
    record = json.loads(state.read_text()) if state.exists() else None
    if record and (record["sha256"] != digest or record["slot"] != video.stem):
        raise RuntimeError("Ledger conflict")
    def save(status, video_id=None):
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps(dict(slot=video.stem,sha256=digest,status=status,
            run_id=os.environ.get("GITHUB_RUN_ID","local"),video_id=video_id)))
        persist(state)
    channels = pub.request_json(Request(pub.API+"/channels?"+urlencode(
        {"part":"contentDetails","mine":"true"}),headers=auth),"Check channel")
    playlist = channels["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    params = {"part":"snippet","playlistId":playlist,"maxResults":50}
    while True:
        result = pub.request_json(Request(pub.API+"/playlistItems?"+urlencode(params),
            headers=auth),"Duplicate check")
        for item in result.get("items",[]):
            snippet=item["snippet"]
            if marker in snippet.get("description","").splitlines():
                vid=snippet["resourceId"]["videoId"]
                pub.confirm(vid,auth,channel)
                if record and record["status"] == "completed":
                    if record["video_id"] != vid:
                        raise RuntimeError("Completed ledger conflict")
                    return vid
                save("completed",vid)
                return vid
        if not result.get("nextPageToken"):
            break
        params["pageToken"]=result["nextPageToken"]
    if record:
        raise RuntimeError("Existing intent unresolved; manual reconciliation required")
    save("attempt_pending")
    vid=pub.publish(video,metadata,resumable=True)
    pub.confirm(vid,auth,channel)
    save("completed",vid)
    return vid

def git_persist(path, branch="curiosity-live-upload-state"):
    root=path.parent
    subprocess.run(["git","-C",str(root),"add",path.name],check=True)
    subprocess.run(["git","-C",str(root),"-c","user.name=review","-c",
        "user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "commit","-m","Persist upload ledger"],check=True)
    subprocess.run(["git","-C",str(root),"push","origin",
        "HEAD:refs/heads/"+branch],check=True)
