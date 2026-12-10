"""Sanitized YouTube request/verification helpers shared by live and review uploads."""
import json
import re
import time
from urllib.parse import urlencode
from urllib.request import Request

from youtube_check import request_json

ROOT = 'https://www.googleapis.com'
VIDEOS = '/youtube/v3/videos'


def policy_fields(metadata, privacy):
    request = {'snippet': {'title': metadata['title'], 'description': metadata['description'],
                           'tags': metadata['tags'], 'categoryId': '28',
                           'defaultLanguage': 'hi', 'defaultAudioLanguage': 'hi'},
               'status': {'privacyStatus': privacy, 'embeddable': True, 'license': 'youtube'}}
    for local, remote in [('made_for_kids','selfDeclaredMadeForKids'),
                          ('synthetic_disclosure','containsSyntheticMedia')]:
        if isinstance(metadata.get(local), bool):
            request['status'][remote] = metadata[local]
    if isinstance(metadata.get('paid_promotion'), bool):
        request['paidProductPlacementDetails'] = {'hasPaidProductPlacement': metadata['paid_promotion']}
    return request


class YouTube:
    def __init__(self, token, channel):
        self.channel = channel
        self.headers = {'Authorization': f'Bearer {token}'}

    def read(self, path, stage, **params):
        request = Request(f'{ROOT}{path}?{urlencode(params)}', headers=self.headers)
        for delay in (1, 2, None):
            try:
                return request_json(request, stage)
            except SystemExit as exc:
                if delay is None or not re.search(r'HTTP (?:429|500|502|503|504)|network or response error', str(exc)):
                    raise
                time.sleep(delay)

    def recent_title(self, title):
        channel, = self.read('/youtube/v3/channels', 'Channel uploads lookup',
                             id=self.channel, part='contentDetails')['items']
        playlist = channel['contentDetails']['relatedPlaylists']['uploads']
        result = self.read('/youtube/v3/playlistItems', 'Recent uploads lookup',
                           playlistId=playlist, part='snippet,contentDetails', maxResults=50)
        matching = [x['contentDetails']['videoId'] for x in result['items'] if x['snippet']['title'] == title]
        if len(matching) > 1:
            raise SystemExit('Multiple uploaded videos share this title.')
        return matching[0] if matching else None

    def checked_video(self, identifier, metadata, privacy):
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}', identifier):
            raise SystemExit('YouTube returned an invalid video ID.')
        query = {'id':identifier, 'part':'snippet,status,paidProductPlacementDetails,processingDetails'}
        for delay in (2, 4, 8, None):
            result = self.read(VIDEOS, 'Read back uploaded video', **query)
            items = result.get('items', [])
            self._check_video_items(items, metadata, privacy, delay)
            if items:
                row = items[0]
                snippet, status = row['snippet'], row['status']
                selectors = {'title':snippet.get('title') == metadata['title'],
                             'description':snippet.get('description','').strip() == metadata['description'].strip(),
                             'tags':{v.casefold() for v in metadata['tags']} <= {v.casefold() for v in snippet.get('tags',[])},
                             'category':snippet.get('categoryId')=='28',
                             'language':snippet.get('defaultLanguage')=='hi',
                             'audio_language':snippet.get('defaultAudioLanguage')=='hi',
                             'embeddable':status.get('embeddable') is True,
                             'license':status.get('license')=='youtube',
                             'made_for_kids':status.get('selfDeclaredMadeForKids'),
                             'synthetic_disclosure':status.get('containsSyntheticMedia'),
                             'paid_promotion':row.get('paidProductPlacementDetails',{}).get('hasPaidProductPlacement'),
                             'processing':row.get('processingDetails',{}).get('processingStatus','unreported')}
                if all(selectors[k] for k in ('title','description','tags','category')):
                    return selectors
            if delay is not None:
                time.sleep(delay)
        raise SystemExit('Private upload metadata was not fully verified. Reconcile in Studio before retrying.')

    def _check_video_items(self, items, metadata, privacy, delay):
        if items and (len(items)!=1 or items[0]['snippet']['channelId']!=self.channel
                      or items[0]['status']['privacyStatus']!=privacy):
            raise SystemExit('Unexpected YouTube channel or visibility.')
        if not items and delay is None:
            raise SystemExit('Uploaded video is absent from the authenticated channel.')

    def thumbnail(self, identifier, cover):
        query = urlencode({'videoId':identifier,'uploadType':'media'})
        request = Request(f'{ROOT}/upload/youtube/v3/thumbnails/set?{query}',data=cover.read_bytes(),
                          headers={**self.headers,'Content-Type':'image/jpeg'})
        try:
            response = request_json(request,'YouTube thumbnail upload')
        except SystemExit as exc:
            print(str(exc))
            return 'rejected_or_unconfirmed'
        # This verifies API acceptance only; YouTube may choose a different Shorts surface crop.
        return 'api_accepted' if response.get('items') else 'unconfirmed'
