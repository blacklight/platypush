import os

from flask import Blueprint, abort, send_from_directory

from platypush.config import Config
from platypush.backend.http.app import template_folder


img_folder = os.path.join(template_folder, 'img')
fonts_folder = os.path.join(template_folder, 'fonts')
icons_folder = os.path.join(template_folder, 'icons')
resources = Blueprint('resources', __name__, template_folder=template_folder)
favicon = Blueprint('favicon', __name__, template_folder=template_folder)
img = Blueprint('img', __name__, template_folder=template_folder)
icons = Blueprint('icons', __name__, template_folder=template_folder)
fonts = Blueprint('fonts', __name__, template_folder=template_folder)

# Declare routes list
__routes__ = [
    resources,
    favicon,
    img,
    icons,
    fonts,
]


@resources.route('/resources/<path:path>', methods=['GET'])
def resources_path(path):
    """Custom static resources"""
    path_tokens = path.split('/')
    http_conf = Config.get('backend.http') or {}
    resource_dirs = http_conf.get('resource_dirs', {})

    while path_tokens:
        if '/'.join(path_tokens) in resource_dirs:
            break
        path_tokens.pop()

    if not path_tokens:
        # Requested resource not found in the allowed resource_dirs
        abort(404)

    base_name = '/'.join(path_tokens)
    base_dir = os.path.realpath(os.path.expanduser(resource_dirs[base_name]))
    rel_path = path[len(base_name) :].lstrip('/')
    # Resolve the full requested path (including any '..' components and symlinks)
    # before checking that it's still within the exposed directory
    real_path = os.path.realpath(os.path.join(base_dir, rel_path))

    if os.path.commonpath([base_dir, real_path]) != base_dir:
        # Directory climbing attempt
        abort(404)

    return send_from_directory(base_dir, os.path.relpath(real_path, base_dir))


@favicon.route('/favicon.ico', methods=['GET'])
def serve_favicon():
    """favicon.ico icon"""
    return send_from_directory(template_folder, 'favicon.ico')


@img.route('/img/<path:path>', methods=['GET'])
def imgpath(path):
    """Default static images"""
    return send_from_directory(img_folder, path)


@icons.route('/icons/<path:path>', methods=['GET'])
def iconpath(path):
    """Default static icons"""
    return send_from_directory(icons_folder, path)


@fonts.route('/fonts/<path:path>', methods=['GET'])
def fontpath(path):
    """Default fonts"""
    return send_from_directory(fonts_folder, path)


# vim:sw=4:ts=4:et:
