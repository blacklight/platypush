from html import escape
from urllib.parse import unquote_plus, urlparse

from flask import abort, request, Blueprint, Response

from platypush.backend.http.app import template_folder
from platypush.context import get_bus
from platypush.message.event.custom import CustomEvent

tidal = Blueprint('tidal', __name__, template_folder=template_folder)


def _html_response(body: str) -> Response:
    response = Response(body, mimetype='text/html')
    response.headers['Content-Security-Policy'] = (
        "default-src 'none'; base-uri 'none'; form-action 'self'"
    )
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


# Declare routes list
__routes__ = [
    tidal,
]


@tidal.route('/tidal/login', methods=['GET', 'POST'])
def login_page():
    """
    This route can be used by the music.tidal plugin to perform the PKCE login
    flow.
    """

    if request.method == 'POST':
        url = request.form.get('url')
        if not url:
            abort(400, 'Expected "url" form parameter')

        url = unquote_plus(url)
        get_bus().post(CustomEvent('tidal/login_callback', url=url))

        return _html_response(
            """
            <html>
                <head>
                    <title>Tidal Login</title>
                </head>

                <body>
                    <h1>Tidal Login</h1>
                    <p>Login information received. You can now close this page.</p>
                </body>
            </html>
            """
        )

    url = request.args.get('url')
    if not url:
        abort(400, 'Expected "url" parameter')

    parsed_url = urlparse(url)
    if parsed_url.scheme not in {'http', 'https'} or not parsed_url.netloc:
        abort(400, 'Expected an HTTP(S) URL')

    escaped_url = escape(url, quote=True)
    return _html_response(
        f"""
        <html>
            <head>
                <title>Tidal Login</title>
            </head>

            <body>
                <h1>Tidal Login</h1>
                <p>Please click the link below to login to Tidal:</p>
                <p><a href="{escaped_url}" target="_blank">{escaped_url}</a></p>
                <p>After logging in, please copy the URL you were redirected to and
                paste it into the text box below:</p>
                <form action="/tidal/login" method="POST">
                    <input type="text" name="url" size="100"/>
                    <input type="submit" value="Submit"/>
                </form>
            </body>
        </html>
        """
    )
