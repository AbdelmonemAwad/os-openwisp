#!/usr/local/bin/python3
#-
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
#
"""OpenWISP's settings, read straight out of config.xml by element name: the plugin's own
(models/OPNsense/OpenWISP/OpenWISP.xml - the names here are not free).

Nothing here writes. config.xml is read as OPNsense's own reader reads it (Config::loadFromStream):
under a shared lock, and once more after waiting for the writer when what was read does not parse. A
config.xml that cannot be read gives the defaults with read False, and the plugin is off by default:
nothing is asked of any server on them.

The API token is in config.xml as the page saved it (an UpdateOnlyTextField: the page never shows it).
It leaves this module only for the request that carries it, and never into what is printed or kept.

    settings.py enabled    {"enabled": ..., "read": ...} - for the installer and the package's scripts
"""

import ipaddress
import json
import re
import sys
import xml.etree.ElementTree as ET

try:
    import fcntl
except ImportError:                                 # not on a firewall: the tests' machines
    fcntl = None

CONFIG = '/conf/config.xml'

# Seconds each request to the server may take (phase 0's W4 tries 5): 5 by default, 2 to 30. The
# model's IntegerField has the same bounds (OpenWISP.xml).
TIMEOUT = 5
TIMEOUT_MIN = 2
TIMEOUT_MAX = 30

# Which address of an access point is its RADIUS client's (OpenWISP.xml radius_address): the one the
# server last saw it at, or the one the server reaches it by.
ADDRESSES = ('last_ip', 'management_ip')


def read_root(path):
    """config.xml's root, read under a shared lock, and once more after waiting for a writer when what
    was read does not parse. Opened read-only."""
    with open(path, 'rb') as handle:
        failure = None
        for wait in (False, True):
            locked = False
            if fcntl is not None:
                try:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_SH | (0 if wait else fcntl.LOCK_NB))
                    locked = True
                except OSError:
                    pass
            try:
                handle.seek(0)
                data = handle.read()
            finally:
                if locked:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            try:
                return ET.fromstring(data)
            except ET.ParseError as exc:
                failure = exc
        raise failure


def _text(node, tag, default=''):
    if node is None:
        return default
    found = node.findtext(tag)
    return default if found is None else found.strip()


def _int(text, default, low, high):
    try:
        value = int(text)
    except (TypeError, ValueError):
        return default
    return value if low <= value <= high else default


# The server's address as the model's mask takes it (OpenWISP.xml url): https, a host name or an IPv4
# address, or an IPv6 one in brackets, a port where it has one, a path where OpenWISP is served under one.
URL = re.compile(r'https://(?P<host>[A-Za-z0-9.-]+|\[[0-9A-Fa-f:.]+\])(?::(?P<port>[0-9]{1,5}))?'
                 r'(?P<path>/[A-Za-z0-9._~/-]*)?')


def server_url(text):
    """The server's address as its base, ending in "/", or None: what the model takes, read the same -
    nothing else, so no user name or password in it, no query and no fragment - with its port from 1 to
    65535 and an IPv6 address that is one (OpenWISP.php refuses the rest)."""
    found = URL.fullmatch(text or '')
    if not found:
        return None
    host = found.group('host')
    port = found.group('port')
    if port is not None and not 1 <= int(port) <= 65535:
        return None
    if host.startswith('['):
        try:
            ipaddress.IPv6Address(host[1:-1])
        except ValueError:
            return None
    path = found.group('path') or '/'
    if not path.endswith('/'):
        path += '/'
    return 'https://' + host + (':' + port if port is not None else '') + path


def defaults():
    return {
        'read': False, 'enabled': False, 'url': None, 'url_text': '', 'token': '', 'timeout': TIMEOUT,
        'radius': False, 'radius_address': ADDRESSES[0], 'radius_secret_set': False,
    }


def settings(path=None):
    """{'read', 'enabled', 'url', 'url_text', 'token', 'timeout', 'radius', 'radius_address',
    'radius_secret_set'}: 'url' the base as server_url() gives it, None where Settings holds no usable
    one; 'url_text' what Settings holds."""
    out = defaults()
    try:
        root = read_root(path or CONFIG)
    except (OSError, ET.ParseError):
        return out
    out['read'] = True
    general = root.find('./OPNsense/OpenWISP/general')
    out['enabled'] = _text(general, 'enabled', '0') == '1'
    out['url_text'] = _text(general, 'url')
    out['url'] = server_url(out['url_text'])
    out['token'] = _text(general, 'token')
    out['timeout'] = _int(_text(general, 'timeout'), TIMEOUT, TIMEOUT_MIN, TIMEOUT_MAX)
    out['radius'] = _text(general, 'radius', '0') == '1'
    address = _text(general, 'radius_address', ADDRESSES[0])
    out['radius_address'] = address if address in ADDRESSES else ADDRESSES[0]
    out['radius_secret_set'] = _text(general, 'radius_secret') != ''
    return out


def usable(conf):
    """Whether the settings let the server be read: on, an address, a token that a header can carry."""
    return bool(conf['enabled'] and conf['url'] and token_ok(conf['token']))


def token_ok(token):
    """A token as the model takes it: printable ASCII with no space, 8 to 512 characters - what an
    Authorization header can carry as it is."""
    return bool(re.fullmatch(r'[!-~]{8,512}', token or ''))


def main(argv):
    if argv[1:2] == ['enabled']:
        conf = settings()
        print(json.dumps({'enabled': conf['enabled'], 'read': conf['read']}))
        return 0
    print('usage: settings.py enabled', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
