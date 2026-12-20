import pytest
from flask import Flask

import platypush.backend.http.app.routes.resources as resources_module
from platypush.backend.http.app.routes.resources import resources


@pytest.fixture
def client(tmp_path, monkeypatch):
    photos = tmp_path / 'srv' / 'photos'
    photos.mkdir(parents=True)
    (photos / 'IMG_0001.txt').write_text('photo')
    (photos / 'sub').mkdir()
    (photos / 'sub' / 'nested.txt').write_text('nested')

    (tmp_path / 'secret.txt').write_text('secret')
    (tmp_path / 'srv' / 'other').mkdir()
    (tmp_path / 'srv' / 'other' / 'x.txt').write_text('other')

    # Symlink inside the exposed folder that points outside of it
    (photos / 'link').symlink_to(tmp_path / 'secret.txt')

    config = {'resource_dirs': {'photos': str(photos)}}
    monkeypatch.setattr(
        resources_module.Config,
        'get',
        classmethod(lambda cls, key: {'backend.http': config}.get(key)),
    )

    app = Flask(__name__)
    app.register_blueprint(resources)
    app.config['TESTING'] = True
    with app.test_client() as c:
        yield c


def test_legit_resource_is_served(client):
    assert client.get('/resources/photos/IMG_0001.txt').data == b'photo'
    assert client.get('/resources/photos/sub/nested.txt').data == b'nested'


def test_unknown_resource_name_returns_404(client):
    assert client.get('/resources/nosuchdir/IMG_0001.txt').status_code == 404


@pytest.mark.parametrize(
    'path',
    [
        'photos/../secret.txt',
        'photos/../../secret.txt',
        'photos/../../../../../../etc/passwd',
        'photos/../../srv/other/x.txt',
        'photos/sub/../../secret.txt',
        'photos/..%2fsecret.txt',
        'photos/..%2f..%2fsecret.txt',
        'photos/%2e%2e/%2e%2e/secret.txt',
        'photos/link',
    ],
)
def test_directory_traversal_is_blocked(client, path):
    response = client.get('/resources/' + path)
    assert response.status_code == 404
    assert b'secret' not in response.data
    assert b'other' not in response.data
