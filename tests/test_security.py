import pytest
from flask import Flask

from platypush.backend.http.app.routes.logo import logo
from platypush.backend.http.app.routes.plugins.tidal import tidal


@pytest.fixture
def client():
    app = Flask(__name__)
    app.register_blueprint(logo)
    app.register_blueprint(tidal)
    return app.test_client()


def test_tidal_login_escapes_url(client):
    payload = 'https://example.com/login?q=\"><script>alert(1)</script>'
    response = client.get('/tidal/login', query_string={'url': payload})

    assert response.status_code == 200
    assert b'<script>' not in response.data
    assert b'&lt;script&gt;' in response.data
    assert "default-src 'none'" in response.headers['Content-Security-Policy']
    assert response.headers['X-Content-Type-Options'] == 'nosniff'


def test_tidal_login_rejects_non_http_urls(client):
    response = client.get('/tidal/login', query_string={'url': 'javascript:alert(1)'})
    assert response.status_code == 400


def test_logo_rejects_invalid_svg_parameters(client):
    payload = '\"><script>alert(1)</script>'
    for param in ('bg', 'fg', 'size'):
        response = client.get('/logo.svg', query_string={param: payload})
        assert response.status_code == 400


def test_logo_generates_svg_with_safe_parameters(client):
    response = client.get(
        '/logo.svg',
        query_string={'bg': '#fff', 'fg': 'red', 'size': '128'},
    )

    assert response.status_code == 200
    assert response.headers['Content-Type'] == 'image/svg+xml'
    assert "default-src 'none'" in response.headers['Content-Security-Policy']
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert b'width="128" height="128"' in response.data
    assert b'fill="#fff"' in response.data
    assert b'stroke="red"' in response.data
