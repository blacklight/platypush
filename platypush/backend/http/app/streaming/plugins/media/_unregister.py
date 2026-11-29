from typing import Optional

from platypush.backend.http.app.utils import logger
from platypush.backend.http.media.handlers import MediaHandler

from ._registry import load_media_map, save_media_map, media_map_lock


def unregister_media(source: Optional[str] = None):
    """
    Unregisters a media streaming URL file given its source.
    """
    if not (source is not None):
        raise AssertionError('No media_id specified')

    media_info = {}
    with media_map_lock:
        media_map = load_media_map()
        media_id = source if source in media_map else MediaHandler.get_media_id(source)
        if media_id not in media_map:
            raise FileNotFoundError(f'{source} is not a registered media_id')

        media_info = media_map.pop(media_id)
        save_media_map(media_map)

    url = (media_info.url or '').split('?')[0]
    logger().info('Unregistered %s from %s', source, url)
    return media_info
