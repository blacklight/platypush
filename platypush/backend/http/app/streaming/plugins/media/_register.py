import os
import secrets
from typing import Optional

from platypush.backend.http.app.utils import logger, send_request
from platypush.backend.http.media.handlers import MediaHandler

from ._registry import clear_media_map, load_media_map, save_media_map

_init = False


def get_media_url(media_id: str, access_token: Optional[str] = None) -> str:
    """
    :returns: The URL of a media file given its ID
    """
    url = f'/media/{media_id}'
    if access_token:
        url += f'?token={access_token}'

    return url


def get_media_subtitles_url(media_id: str, access_token: Optional[str] = None) -> str:
    """
    :returns: The URL of the subtitles track associated to a media ID.
    """
    url = f'/media/subtitles/{media_id}.vtt'
    if access_token:
        url += f'?token={access_token}'

    return url


def register_media(source: str, subtitles: Optional[str] = None) -> MediaHandler:
    """
    Registers a media file and returns its associated media handler.
    """
    global _init

    if not _init:
        clear_media_map()
        _init = True

    if os.path.exists(source):
        source = f'file://{source}'

    media_id = MediaHandler.get_media_id(source)
    access_token = secrets.token_urlsafe(32)
    media_url = get_media_url(media_id, access_token)
    media_map = load_media_map()
    subfile = None

    if subtitles:
        req = {
            'type': 'request',
            'action': 'media.subtitles.download',
            'args': {
                'link': subtitles,
                'convert_to_vtt': True,
            },
        }

        try:
            subfile = (send_request(req) or {}).get('filename')
        except Exception as e:
            logger().warning('Unable to load subtitle %s: %s', subtitles, e)

    media_hndl = MediaHandler.build(
        source, url=media_url, subtitles=subfile, access_token=access_token
    )
    media_map[media_id] = media_hndl
    save_media_map(media_map)
    logger().info('Streaming "%s" on %s', source, media_url.split('?')[0])
    return media_hndl
