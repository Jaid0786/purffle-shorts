"""Render package validation and one idempotent, channel-bound private review upload."""
import json
import os
from pathlib import Path

from youtube_check import verify
from youtube_package import metadata, pack, embed_cover
from youtube_private_test import upload_private
from youtube_upload import YouTube

directory = Path('out/private-upgrade')
video = directory / 'reel.mp4'
cover = directory / 'youtube-cover.jpg'
receipt = directory / 'youtube-review.json'
brief = json.loads(Path('review/upscayl-seo.json').read_text())
if os.environ.get('KV_PACKAGE_ONLY') == 'true':
    meta = metadata(brief)
    pack(video, cover, meta)
    meta['cover_frame_seconds'] = embed_cover(video, cover)
    (directory/'metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
else:
    meta = json.loads((directory/'metadata.json').read_text())
    token, channel = verify(os.environ)
    client = YouTube(token, channel)
    identifier = client.recent_title(meta['title'])
    if identifier:
        print('Existing exact-title upload found; upload skipped.')
    elif os.environ.get('KV_ALLOW_PRIVATE_INSERT') == 'true':
        identifier = upload_private(video, os.environ, title=meta['title'],
                                    description=meta['description'], tags=meta['tags'], options=meta)
    else:
        raise SystemExit('No matching private demo. Upload stopped to prevent duplicates.')
    checks = client.checked_video(identifier, meta, 'private')
    result = {'video_id':identifier,'visibility':'private','checks':checks,
              'thumbnail':client.thumbnail(identifier,cover),
              'cover_frame_seconds':meta['cover_frame_seconds']}
    receipt.write_text(json.dumps(result,indent=2)+'\n')
    print('YouTube private review:',json.dumps(result))
