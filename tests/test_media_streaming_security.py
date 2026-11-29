import json

import pytest
from tornado.httpclient import AsyncHTTPClient
from tornado.httpserver import HTTPServer
from tornado.testing import bind_unused_port
from tornado.web import Application

import platypush.backend.http.app.streaming._base as streaming_base
import platypush.backend.http.app.streaming.plugins.media._register as register_module
import platypush.backend.http.app.streaming.plugins.media._stream as stream_module
import platypush.backend.http.app.streaming.plugins.media._subtitles as subtitles_module
import platypush.backend.http.app.streaming.plugins.media._unregister as unregister_module
from platypush.backend.http.app.streaming.plugins.media._stream import MediaStreamRoute
from platypush.backend.http.app.streaming.plugins.media._subtitles import (
    MediaSubtitlesRoute,
)
from platypush.backend.http.app.utils.auth import UserAuthStatus
from platypush.backend.http.media.handlers import MediaHandler
from platypush.backend.http.media.handlers.file import FileHandler
from platypush.message import Message

PNG_CONTENT = (
    b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
    b'\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89'
    b'\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01'
    b'\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'
)


def test_media_handler_token_survives_serialization(tmp_path):
    media_file = tmp_path / 'secret.png'
    media_file.write_bytes(PNG_CONTENT)
    handler = FileHandler(
        f'file://{media_file}',
        url='/media/test-media?token=test-token',
        access_token='test-token',
    )

    serialized = json.loads(json.dumps(handler, cls=Message.Encoder))
    reloaded = MediaHandler.build(**serialized)

    assert handler.url == '/media/test-media.png?token=test-token'
    assert reloaded.url == handler.url
    assert reloaded.access_token == 'test-token'


@pytest.mark.asyncio
async def test_media_streaming_auth_and_capability_tokens(tmp_path, monkeypatch):
    media_map = {}

    def load_media_map():
        return dict(media_map)

    def save_media_map(new_map):
        media_map.clear()
        media_map.update(new_map)

    def clear_media_map():
        media_map.clear()

    for module in (register_module, stream_module, subtitles_module, unregister_module):
        monkeypatch.setattr(module, 'load_media_map', load_media_map)

    for module in (register_module, unregister_module):
        monkeypatch.setattr(module, 'save_media_map', save_media_map)

    monkeypatch.setattr(register_module, 'clear_media_map', clear_media_map)

    def get_auth_status(request, **__):
        if request.headers.get('X-Test-Auth') == 'yes':
            return UserAuthStatus.OK

        return UserAuthStatus.INVALID_CREDENTIALS

    monkeypatch.setattr(streaming_base, 'get_auth_status', get_auth_status)

    media_file = tmp_path / 'secret.png'
    media_file.write_bytes(PNG_CONTENT)
    subtitles_file = tmp_path / 'subtitles.vtt'
    subtitles_file.write_text('WEBVTT\n\n00:00.000 --> 00:01.000\nhello\n')

    tornado_app = Application(
        [
            (MediaStreamRoute.path(), MediaStreamRoute),
            (MediaSubtitlesRoute.path(), MediaSubtitlesRoute),
        ]
    )
    socket, port = bind_unused_port()
    server = HTTPServer(tornado_app)
    server.add_sockets([socket])
    client = AsyncHTTPClient()
    base_url = f'http://127.0.0.1:{port}'

    async def fetch(path, method='GET', authenticated=False, body=None):
        kwargs = {
            'method': method,
            'headers': {'X-Test-Auth': 'yes'} if authenticated else {},
            'raise_error': False,
        }
        if body is not None:
            kwargs['body'] = body

        return await client.fetch(f'{base_url}{path}', **kwargs)

    try:
        payload = json.dumps({'source': f'file://{media_file}'}).encode()

        response = await fetch('/media', method='PUT', body=payload)
        assert response.code == 401

        response = await fetch('/media')
        assert response.code == 401

        response = await fetch('/media', method='PUT', authenticated=True, body=payload)
        assert response.code == 200, response.body.decode()

        media_info = json.loads(response.body)
        media_url = media_info['url']
        access_token = media_info['access_token']
        media_id = media_info['media_id']
        assert access_token
        assert f'token={access_token}' in media_url

        response = await fetch('/media', authenticated=True)
        assert response.code == 200
        assert json.loads(response.body)[0]['media_id'] == media_id

        response = await fetch(media_url)
        assert response.code == 200
        assert response.body == PNG_CONTENT

        media_path = media_url.split('?')[0]
        response = await fetch(media_path)
        assert response.code == 403

        response = await fetch(f'{media_path}?token=invalid')
        assert response.code == 403

        media_map[media_id].set_subtitles(str(subtitles_file))
        subtitles_path = f'/media/subtitles/{media_id}.vtt'
        response = await fetch(subtitles_path)
        assert response.code == 403

        response = await fetch(f'{subtitles_path}?token={access_token}')
        assert response.code == 200
        assert response.body.startswith(b'WEBVTT')

        response = await fetch(subtitles_path, method='POST', body=b'{}')
        assert response.code == 401

        response = await fetch(media_path, method='DELETE')
        assert response.code == 401

        response = await fetch(media_path, method='DELETE', authenticated=True)
        assert response.code == 200, response.body.decode()

        response = await fetch(media_url)
        assert response.code == 404
    finally:
        client.close()
        server.stop()
        await server.close_all_connections()
        socket.close()
