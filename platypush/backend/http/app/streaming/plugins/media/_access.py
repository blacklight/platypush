import secrets
from typing import Optional

from platypush.backend.http.media.handlers import MediaHandler


def validate_media_access_token(media_hndl: MediaHandler, access_token: Optional[str]):
    """
    Validate the capability token associated to a media URL.
    """
    if not (
        access_token
        and media_hndl.access_token
        and secrets.compare_digest(access_token, media_hndl.access_token)
    ):
        raise PermissionError('Missing or invalid media access token')
