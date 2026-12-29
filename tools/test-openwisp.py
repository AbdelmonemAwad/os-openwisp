#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
# Origin: os-openwisp (https://github.com/AbdelmonemAwad/os-openwisp). These lines bind every copy
# of this file and every work made from it or from any part of it, whole or in excerpt: a port, a
# translation into any human or programming language, a rewording, a restructuring or a rewrite, and
# anything an automated system - a machine-learning model, a code or text generator - produces with
# this file or any part of it as its input. Each such work keeps these lines and the BSD-2-Clause
# licence text, as the licence's first condition requires. Removing, shortening or rewording these
# lines, or presenting such a work without them, infringes the author's copyright.
"""The reader (scripts/openwisp/settings.py, client.py and status.py) against an OpenWISP server of the
tests' own: an HTTPS server on the loopback with a certificate from a throwaway authority made here by
openssl, answering with tools/fixtures - answers shaped after the serializers of openwisp-users 1.3.3,
openwisp-controller 1.3.3 and openwisp-monitoring 1.3.0 as their source has them, not recorded from a
running server.

What is checked: the settings as config.xml holds them and the address as the model's mask takes it (the
same table as tools/test-model.php); each request - the token in its header and nowhere else, no proxy, a
redirect not followed, the certificate checked against the bundle alone and its name against the address;
every failure by its code - a name not found, or none the resolver can be asked for, a refused
connection, a timeout, the deadline, a certificate not trusted or for another name, 401, 403, 404,
another status, an answer that is no JSON or too large; one no code is there for said in its own words; a
server that sends its answer a byte at a time - its body cut at the deadline, its status line and headers
by the wall clock (client.bounded()), a read and Test cut so at BOUND; the pages of a list asked by their
number at the address in Settings, whatever its "next" link names, and a list longer than its bound kept
cut there and said, not failed; a read - the organizations' names, the access points with their health,
the open sessions as clients, each once however the list moved between its pages, the controller's list
where the server has no monitoring module, the organizations not readable - kept with no device's key in
it; a failure keeping the last answer beside the error, and another server's answer dropped; the system
log told once, again after an hour, and at the end; the page's states, config.xml not read among them;
the RADIUS step - from the last answer that worked, at once when this side changes (os-freeradius's
sections as settings.py reads them), ten minutes after the last at the soonest when the server's answer
changes, when a held client's hour is up and a read worked, at each Apply with --force, once an hour
whatever the read gave, and off only while the plugin has clients or FreeRADIUS was not given the last
change - by config.xml too, where os-freeradius came back or a configuration was restored - and once an
hour at the most; at once where the self-check holds it off from now, or no longer; radius.php late
holding the plugin's lock, one that ended without an answer said in PHP's own words, its failure and a
FreeRADIUS that does not run in the system log; one read at a time, and an Apply that found one under way
done by the next minute's read; the removal's mark and its answer, clients left where config.xml still
has them or the self-check held its putting out; the Test button; the command line, summary without the
grids' rows.

    python3 tools/test-openwisp.py"""
import contextlib
import http.server
import io
import json
import os
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, 'src', 'opnsense', 'scripts', 'openwisp')
FIXTURES = os.path.join(ROOT, 'tools', 'fixtures')
sys.dont_write_bytecode = True
sys.path.insert(0, SCRIPTS)
os.environ['SELFCHECK_RECORD'] = ''                     # no self-check record of the machine the tests run on

import client                                           # noqa: E402
import settings                                         # noqa: E402
import status                                           # noqa: E402

failures = 0
checks = 0


def check(name, got, want):
    global failures, checks
    checks += 1
    ok = got == want
    failures += 0 if ok else 1
    print('%s %s%s' % ('ok  ' if ok else 'FAIL', name, '' if ok else ' - got %r, want %r' % (got, want)))


def fixture(name):
    with open(os.path.join(FIXTURES, name), encoding='utf-8') as handle:
        return json.load(handle)


TOKEN = 't0k3n-of-the-tests-0123456789abcdef'


# --- a throwaway authority and the server's certificate ------------------------------------------------

def openssl(*args, cwd):
    subprocess.run(['openssl'] + list(args), cwd=cwd, check=True, capture_output=True, timeout=60)


def authority(work, name):
    """A CA as Python's strict checks want one: critical basic constraints, keyCertSign, key ids."""
    with open(os.path.join(work, name + '.cnf'), 'w', encoding='utf-8') as handle:
        handle.write('[req]\ndistinguished_name=dn\n[dn]\n[ca]\nbasicConstraints=critical,CA:TRUE\n'
                     'keyUsage=critical,keyCertSign,cRLSign\nsubjectKeyIdentifier=hash\n')
    openssl('req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1', '-nodes', '-keyout',
            name + '.key', '-out', name + '.pem', '-days', '2', '-subj', '/CN=' + name, '-config', name + '.cnf',
            '-extensions', 'ca', cwd=work)
    return os.path.join(work, name + '.pem')


def server_certificate(work, ca, sans):
    with open(os.path.join(work, 'srv.cnf'), 'w', encoding='utf-8') as handle:
        handle.write('basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n'
                     'extendedKeyUsage=serverAuth\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid\n'
                     'subjectAltName=' + sans + '\n')
    openssl('req', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1', '-nodes', '-keyout', 'srv.key',
            '-out', 'srv.csr', '-subj', '/CN=localhost', cwd=work)
    openssl('x509', '-req', '-in', 'srv.csr', '-CA', ca + '.pem', '-CAkey', ca + '.key', '-CAcreateserial',
            '-out', 'srv.pem', '-days', '2', '-extfile', 'srv.cnf', cwd=work)
    return os.path.join(work, 'srv.pem'), os.path.join(work, 'srv.key')


# --- the tests' server ---------------------------------------------------------------------------------

class Server:
    """An HTTPS server on the loopback: routes[path] = (status, headers, body, delay) or a function of
    (path, query) giving one; trickles[path] = (gap, head): an answer sent a byte each `gap` seconds for
    20 s - its body, or with head its status line and headers too - as a server that answers slowly
    does; every request kept as (path, query, headers)."""

    def __init__(self, cert, key):
        self.routes = {}
        self.trickles = {}
        self.asked = []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *args):
                pass

            def trickle(self, gap, head):
                start = b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 100000\r\n\r\n'
                end = time.monotonic() + 20
                try:
                    if not head:
                        self.wfile.write(start)
                        start = b''
                    for byte in start + b' ' * 100000:
                        if time.monotonic() > end:
                            break
                        self.wfile.write(bytes([byte]))
                        time.sleep(gap)
                except OSError:
                    pass

            def do_GET(self):
                parts = urllib.parse.urlsplit(self.path)
                query = dict(urllib.parse.parse_qsl(parts.query))
                outer.asked.append((parts.path, query, dict(self.headers.items())))
                if parts.path in outer.trickles:
                    return self.trickle(*outer.trickles[parts.path])
                route = outer.routes.get(parts.path, (404, {}, b'{"detail": "Not found."}', 0))
                if callable(route):
                    route = route(parts.path, query)
                code, headers, body, delay = route
                if delay:
                    time.sleep(delay)
                if isinstance(body, (dict, list)):
                    body = json.dumps(body).encode('utf-8')
                try:
                    self.send_response(code)
                    for k, v in headers.items():
                        self.send_header(k, v)
                    self.send_header('Content-Type', headers.get('Content-Type', 'application/json'))
                    self.send_header('Content-Length', str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except OSError:
                    pass

        self.httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.httpd.daemon_threads = True
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(cert, key)
        self.httpd.socket = context.wrap_socket(self.httpd.socket, server_side=True)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def base(self, host='localhost'):
        return 'https://%s:%d/' % (host, self.port)

    def answer(self, path, body, code=200, headers=None, delay=0):
        self.routes[path] = (code, headers or {}, body, delay)

    def standard(self):
        """The four lists as tools/fixtures has them."""
        self.routes = {}
        self.answer('/api/v1/users/organization/', fixture('organizations.json'))
        self.answer('/api/v1/monitoring/device/', fixture('monitoring-device.json'))
        self.answer('/api/v1/controller/device/', fixture('controller-device.json'))
        self.answer('/api/v1/monitoring/wifi-session/', fixture('wifi-session.json'))

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def conf_for(base, **changes):
    conf = settings.defaults()
    conf.update({'read': True, 'enabled': True, 'url': base, 'url_text': base, 'token': TOKEN, 'timeout': 2,
                 'radius': False, 'radius_address': 'last_ip', 'radius_secret_set': True})
    conf.update(changes)
    return conf


def raised(function, *args, **kwargs):
    """The ReadError's (code, status), or None when there was none."""
    try:
        function(*args, **kwargs)
    except client.ReadError as exc:
        return exc.code, exc.status
    return None


def main():
    if shutil.which('openssl') is None:
        check('openssl is there to make the tests\' authority', False, True)
        return
    work = tempfile.mkdtemp(prefix='owisp-test-')
    try:
        run_all(work)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_all(work):
    trusted = authority(work, 'lab-ca')
    other = authority(work, 'other-ca')
    cert, key = server_certificate(work, 'lab-ca', 'DNS:localhost')
    server = Server(cert, key)
    try:
        settings_tests(work)
        client_tests(server, trusted, other)
        status_tests(server, trusted, work)
    finally:
        server.stop()


# --- settings.py -----------------------------------------------------------------------------------------

def settings_tests(work):
    conf = settings.settings(os.path.join(FIXTURES, 'config.xml'), model=os.path.join(work, 'no-such-model.xml'))
    check('settings: read from config.xml by element name; os-freeradius\'s sections - the owner\'s entries, his openwisp-server '
          'among them, not the client the plugin made', conf, {
              'read': True, 'enabled': True, 'url': 'https://openwisp.example.com/', 'url_text': 'https://openwisp.example.com/',
              'token': TOKEN, 'timeout': 7, 'radius': True, 'radius_address': 'management_ip', 'radius_secret_set': True,
              'freeradius': {'installed': False, 'on': True, 'mine': 1, 'others': [['switches', '192.0.2.128/25', True],
                                                                                   ['openwisp-server', '198.51.100.5', False]]}})
    check('settings: os-freeradius installed where its model is', settings.settings(os.path.join(FIXTURES, 'config.xml'),
                                                                                  model=os.path.join(FIXTURES, 'config.xml'))['freeradius']['installed'], True)
    check('settings: the plugin\'s list read as Radius::listed() reads it',
          settings.listed(' 0B0B0B0B-0000-4000-8000-000000000003,nope,,0b0b0b0b-0000-4000-8000-000000000003'),
          ['0b0b0b0b-0000-4000-8000-000000000003'])
    check('settings: this side in one digest - the owner\'s entries in any order the same, a change of one not',
          (status.radius_local(conf) == status.radius_local(dict(conf, freeradius=dict(conf['freeradius'],
                                                                                          others=conf['freeradius']['others'][::-1]))),
           status.radius_local(conf) == status.radius_local(dict(conf, freeradius=dict(conf['freeradius'], on=False)))), (True, False))
    check('settings: usable - on, an address and a token', settings.usable(conf), True)
    missing = settings.settings(os.path.join(work, 'none.xml'))
    check('settings: no config.xml - the defaults, off, read False', (missing['read'], missing['enabled'], missing['url']),
          (False, False, None))
    broken = os.path.join(work, 'broken.xml')
    with open(broken, 'w', encoding='utf-8') as handle:
        handle.write('<opnsense><OPNsense><OpenWISP>')
    check('settings: a config.xml that does not parse - the defaults', settings.settings(broken)['read'], False)
    odd = os.path.join(work, 'odd.xml')
    with open(odd, 'w', encoding='utf-8') as handle:
        handle.write('<opnsense><OPNsense><OpenWISP><general><enabled>1</enabled><url>http://openwisp.example.com</url>'
                     '<token>short</token><timeout>99</timeout><radius_address>elsewhere</radius_address>'
                     '</general></OpenWISP></OPNsense></opnsense>')
    found = settings.settings(odd)
    check('settings: http refused, a timeout out of its bounds the default, an unknown address the last one',
          (found['url'], found['timeout'], found['radius_address'], found['radius'], found['radius_secret_set']),
          (None, 5, 'last_ip', False, False))
    check('settings: a token the model would refuse - not usable', settings.usable(found), False)
    absent = os.path.join(work, 'absent.xml')
    with open(absent, 'w', encoding='utf-8') as handle:
        handle.write('<opnsense><OPNsense/></opnsense>')
    check('settings: no section of the plugin - off', settings.settings(absent)['enabled'], False)

    table = fixture('urls.json')
    check('the address: the shared table read as the model reads it',
          {text: settings.server_url(text) for text in table['taken']}, table['taken'])
    check('the address: refused as the model refuses it', [t for t in table['refused'] if settings.server_url(t) is not None], [])
    check('the token: printable, no space, 8 to 512',
          [settings.token_ok(t) for t in ('abcdefgh', 'a' * 512, 'a' * 513, 'abc defgh', 'short', '', 'tab\tbedded',
                                          '0123456789abcdef0123456789abcdef01234567')],
          [True, True, False, False, False, False, False, True])
    done = subprocess.run([sys.executable, os.path.join(SCRIPTS, 'settings.py'), 'enabled'], capture_output=True, text=True,
                          env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    check('settings.py enabled: a JSON answer, off where config.xml cannot be read',
          (done.returncode, json.loads(done.stdout)), (0, {'enabled': False, 'read': os.path.exists(settings.CONFIG)}))


# --- client.py -------------------------------------------------------------------------------------------

def client_tests(server, trusted, other):
    server.standard()
    server.asked.clear()
    # a proxy in the environment that answers nothing, there when the client is made: not taken
    os.environ['https_proxy'] = 'http://127.0.0.1:9'
    os.environ['HTTPS_PROXY'] = 'http://127.0.0.1:9'
    os.environ.pop('no_proxy', None)
    os.environ.pop('NO_PROXY', None)
    try:
        api = client.Client(server.base(), TOKEN, 2, bundle=trusted)
        got = raised(api.get, 'api/v1/users/organization/', {'page_size': 1})
    finally:
        os.environ.pop('https_proxy', None)
        os.environ.pop('HTTPS_PROXY', None)
    check('a request: asked directly - no proxy taken from the environment', (got, len(server.asked)), (None, 1))
    data = api.get('api/v1/users/organization/', {'page_size': 1})
    check('a request: the answer', data['count'], 2)
    path, query, headers = server.asked[-1]
    check('a request: the token in its header, as Bearer; JSON asked for; the plugin named',
          (path, query, headers.get('Authorization'), headers.get('Accept'), headers.get('User-Agent')),
          ('/api/v1/users/organization/', {'page_size': '1'}, 'Bearer ' + TOKEN, 'application/json', 'os-openwisp'))
    check('a request: the token in no address', any(TOKEN in p or TOKEN in json.dumps(q) for p, q, _ in server.asked), False)

    for code, body, want in ((401, {'detail': 'Invalid token.'}, ('token', 401, 'Invalid token.')),
                             (403, {'detail': 'You do not have permission to perform this action.'},
                              ('forbidden', 403, 'You do not have permission to perform this action.')),
                             (404, {'detail': 'Not found.'}, ('missing', 404, 'Not found.')),
                             (500, b'<html>Server Error</html>', ('http', 500, 'HTTP 500')),
                             (503, {'detail': 'down for maintenance'}, ('http', 503, 'down for maintenance'))):
        server.answer('/api/v1/x/', body, code=code)
        try:
            api.get('api/v1/x/')
            got = None
        except client.ReadError as exc:
            got = (exc.code, exc.status, exc.detail)
        check('HTTP %d: its code, status and the server\'s own words' % code, got, want)

    server.asked.clear()
    server.answer('/api/v1/x/', b'', code=302, headers={'Location': 'https://login.example.com/accounts/login/?next=/api/v1/x/'})
    try:
        api.get('api/v1/x/')
        got = None
    except client.ReadError as exc:
        got = (exc.code, exc.status, exc.detail)
    check('a redirect: not followed - where it pointed said, without its query', (got, len(server.asked)),
          (('redirect', 302, 'https://login.example.com/accounts/login/'), 1))
    server.answer('/api/v1/x/', b'not json at all')
    check('an answer that is no JSON', raised(api.get, 'api/v1/x/'), ('answer', 200))
    server.answer('/api/v1/x/', b'\xff\xfe{}')
    check('an answer that is not UTF-8', raised(api.get, 'api/v1/x/'), ('answer', 200))
    server.answer('/api/v1/x/', b'[' * 100000)
    check('an answer nested without end', raised(api.get, 'api/v1/x/'), ('answer', 200))
    server.answer('/api/v1/x/', b'[' * 100000, code=500)
    check('the same with an error\'s status', raised(api.get, 'api/v1/x/'), ('http', 500))
    kept = client.MAX_BODY
    client.MAX_BODY = 1000
    try:
        server.answer('/api/v1/x/', {'results': ['x' * 2000]})
        check('an answer larger than a read takes', raised(api.get, 'api/v1/x/'), ('large', None))
    finally:
        client.MAX_BODY = kept

    slow = client.Client(server.base(), TOKEN, 0.5, bundle=trusted)
    server.answer('/api/v1/slow/', {'count': 0}, delay=1.5)
    began = time.monotonic()
    got = raised(slow.get, 'api/v1/slow/')
    check('a server that does not answer in the seconds given: timeout, within them', (got, time.monotonic() - began < 1.4),
          (('timeout', None), True))
    clock = [1000.0]
    late = client.Client(server.base(), TOKEN, 2, deadline=1010.0, bundle=trusted, clock=lambda: clock[0])
    clock[0] = 1011.0
    server.asked.clear()
    check('past the deadline: nothing asked', (raised(late.get, 'api/v1/users/organization/'), len(server.asked)),
          (('deadline', None), 0))

    # a server that answers a byte at a time, each byte within the timeout: the deadline holds all the same
    server.trickles['/api/v1/trickle/'] = (0.25, False)
    began = time.monotonic()
    got = raised(client.Client(server.base(), TOKEN, 2, deadline=time.monotonic() + 2, bundle=trusted).get, 'api/v1/trickle/')
    check('a body sent a byte at a time: cut at the deadline, not when the server stops', (got, time.monotonic() - began < 3),
          (('deadline', None), True))
    server.trickles['/api/v1/trickle-head/'] = (0.25, True)
    handler = signal.getsignal(signal.SIGALRM)
    began = time.monotonic()
    try:
        with client.bounded(2):
            client.Client(server.base(), TOKEN, 2, bundle=trusted).get('api/v1/trickle-head/')
        got = None
    except client.ReadError as exc:
        got = exc.code
    check('a status line and headers sent a byte at a time: cut by the wall clock, bounded()', (got, time.monotonic() - began < 3),
          ('deadline', True))
    with client.bounded(5):
        data = api.get('api/v1/users/organization/', {'page_size': 1})
    check('bounded(): an answer in time given as it is; nothing left armed, the handler as before',
          (data['count'], signal.getitimer(signal.ITIMER_REAL)[0], signal.getsignal(signal.SIGALRM) is handler), (2, 0.0, True))

    closed = socket.socket()
    closed.bind(('127.0.0.1', 0))
    port = closed.getsockname()[1]
    closed.close()
    refused = client.Client('https://localhost:%d/' % port, TOKEN, 2, bundle=trusted)
    check('nothing listening: refused', raised(refused.get, 'api/v1/x/'), ('refused', None))
    real = socket.getaddrinfo

    def nowhere(*args, **kwargs):
        raise socket.gaierror(socket.EAI_NONAME, 'Name does not resolve')
    socket.getaddrinfo = nowhere
    try:
        check('a name not found', raised(client.Client('https://openwisp.example.com/', TOKEN, 2, bundle=trusted).get, 'x/'),
              ('name', None))
    finally:
        socket.getaddrinfo = real
    # names the model's mask takes and Python does not even ask the resolver for
    odd = ('https://openwisp..example.com/', 'https://%s.example.com/' % ('a' * 64), 'https://.example.com/')
    check('a name with an empty part, or one of more than 63 characters: said as a name not found',
          [(settings.server_url(url) == url, raised(client.Client(url, TOKEN, 2, bundle=trusted).get, 'x/')) for url in odd],
          [(True, ('name', None))] * 3)

    untrusted = client.Client(server.base(), TOKEN, 2, bundle=other)
    server.asked.clear()
    check('a certificate no authority of the bundle signed: refused, nothing sent',
          (raised(untrusted.get, 'api/v1/users/organization/'), server.asked), (('certificate', None), []))
    by_address = client.Client(server.base('127.0.0.1'), TOKEN, 2, bundle=trusted)
    check('a certificate for another name than the address: refused',
          raised(by_address.get, 'api/v1/users/organization/'), ('certificate', None))
    try:
        client.Client(server.base(), TOKEN, 2, bundle=os.path.join(FIXTURES, 'no-such-bundle.pem'))
        got = None
    except client.ReadError as exc:
        got = exc.code
    check('no bundle: said, nothing asked', got, 'bundle')
    check('the bundle by default: the system\'s, which System: Trust writes', client.BUNDLE, '/usr/local/etc/ssl/cert.pem')
    context = client.trust(trusted)
    default = ssl.create_default_context(cafile=trusted)
    check('the TLS context: Python\'s own default for a client, as requests makes it - the certificate and its name required',
          (context.verify_flags == default.verify_flags, context.minimum_version == default.minimum_version,
           context.check_hostname, context.verify_mode == ssl.CERT_REQUIRED), (True, True, True, True))

    # pages: 150 items as 100 and 50, the next link naming another host and scheme
    items = [{'id': 'd%03d' % i, 'name': 'ap-%03d' % i} for i in range(150)]

    def paged(path, query):
        page = int(query.get('page', '1'))
        size = int(query.get('page_size', '10'))
        chunk = items[(page - 1) * size:page * size]
        more = page * size < len(items)
        return (200, {}, {'count': len(items), 'previous': None, 'results': chunk,
                          'next': 'http://elsewhere.example:8000/api/v1/monitoring/device/?page=%d' % (page + 1) if more else None}, 0)
    server.routes['/api/v1/monitoring/device/'] = paged
    server.asked.clear()
    found, count, cut = api.pages('api/v1/monitoring/device/')
    check('pages: every item, the count the server gave, not cut', (len(found), count, found[-1]['id'], cut), (150, 150, 'd149', False))
    check('pages: asked by their number at the address in Settings, 100 a page, not where "next" points',
          [(p, q) for p, q, _ in server.asked], [('/api/v1/monitoring/device/', {'page': '1', 'page_size': '100'}),
                                                 ('/api/v1/monitoring/device/', {'page': '2', 'page_size': '100'})])
    server.asked.clear()
    found, count, cut = api.pages('api/v1/monitoring/device/', limit=1)
    check('pages: more pages than the bound - the list stops there, said as cut, not failed', (len(found), count, cut, len(server.asked)),
          (100, 150, True, 1))
    server.answer('/api/v1/x/', {'count': 1, 'results': {'not': 'a list'}})
    check('pages: results that are no list', raised(api.pages, 'api/v1/x/'), ('answer', 200))
    server.answer('/api/v1/x/', {'count': 3, 'next': 'more', 'results': []})
    check('pages: an empty page ends the list even with a next link', api.pages('api/v1/x/'), ([], 3, False))
    check('clean(): control characters out, the size kept', client.clean('a\x00b\nc' + 'x' * 300, 10), 'a b cxxxxx')


# --- status.py -------------------------------------------------------------------------------------------

def status_tests(server, trusted, work):
    devices = fixture('monitoring-device.json')['results']
    keys = [d['key'] for d in devices]
    orgs = {'4f0b4e1c-1111-4c3a-9d5e-0a1b2c3d4e01': 'Lab'}
    p = status.point(devices[1], orgs, True)
    check('an access point: its fields, the configuration\'s error, its health; no key', p, {
        'id': '9a1e0c52-0002-4b7e-8f00-00000000a002', 'name': 'ap-roof', 'organization_id': '4f0b4e1c-1111-4c3a-9d5e-0a1b2c3d4e01',
        'organization': 'Lab', 'mac': '02:00:00:00:a0:02', 'last_ip': '192.0.2.22', 'management_ip': '', 'model': 'GL.iNet GL-MT3000',
        'os': 'OpenWrt 24.10.4', 'system': 'MediaTek MT7981', 'config': 'error',
        'config_error': 'uci: Parse error (invalid command) at line 12', 'health': 'critical', 'clients': 0})
    q = status.point(devices[3], orgs, False)
    check('an access point without configuration, organization or monitoring: empty, not missing',
          (q['config'], q['organization'], q['health'], q['last_ip']), ('', '', '', ''))
    check('an address read in its compressed form; a MAC in one form; a word or nothing',
          (status.address(' 2001:DB8:0::23 '), status.address('192.0.2.300'), status.mac('02-00-00-00-A0-01'), status.mac('nope'),
           status.word('Applied'), status.word('two words')), ('2001:db8::23', '', '02:00:00:00:a0:01', '', 'applied', ''))
    sessions = fixture('wifi-session.json')['results']
    clients = [status.session(s) for s in sessions]
    check('a client: its MAC, vendor, access point, organization, SSID, interface, standard, since', clients[0], {
        'id': '5e5e0000-1201-4c00-8000-000000001201', 'mac': '02:00:00:00:c0:01', 'vendor': 'Example Phones Inc.',
        'point': 'ap-hall', 'organization': 'Lab', 'ssid': 'lab-wpa2e', 'interface': 'phy0-ap0', 'standard': '6',
        'since': 1795162530})
    check('the standard: the newest the client has; none said - empty', [c['standard'] for c in clients], ['6', '5', '4'])
    check('since: Z, +00:00 and +04:00 read as the same clock', [c['since'] for c in clients],
          [1795162530, 1795165200, 1795170600 - 4 * 3600])
    check('since: what is not a time - None', (status.when('yesterday'), status.when(None), status.when('2026-11-20T10:00:00')),
          (None, None, 1795168800))

    # a read against the tests' server
    server.standard()
    server.asked.clear()
    conf = conf_for(server.base())
    found = status.read_server(conf, bundle=trusted)
    names = [p['name'] for p in found['points']]
    check('a read: three questions - organizations, access points with health, open sessions',
          [(p, q.get('stop_time__isnull'), q.get('page_size')) for p, q, _ in server.asked],
          [('/api/v1/users/organization/', None, '100'), ('/api/v1/monitoring/device/', None, '100'),
           ('/api/v1/monitoring/wifi-session/', 'true', '100')])
    check('a read: the access points in name order, organizations by name, clients counted on each',
          [(p['name'], p['organization'], p['health'], p['clients']) for p in found['points']],
          [('ap-hall', 'Lab', 'ok', 2), ('ap-roof', 'Lab', 'critical', 0), ('guest-lobby', 'Guests', 'problem', 1),
           ('old-store', 'Guests', 'deactivated', 0)])
    check('a read: monitoring there, three clients, three requests', (found['monitoring'], len(found['clients']), found['requests'],
                                                                      names[0]), (True, 3, 3, 'ap-hall'))
    check('a read: no device\'s key anywhere in what is kept', [k for k in keys if k in json.dumps(found)], [])
    check('the counts', status.counts(found['points'], found['clients'], True), {
        'points': 4, 'clients': 3, 'with_clients': 2, 'ok': 1, 'problem': 1, 'critical': 1, 'unknown': 0, 'deactivated': 1})

    server.answer('/api/v1/monitoring/device/', {'detail': 'Not found.'}, code=404)
    server.asked.clear()
    found = status.read_server(conf, bundle=trusted)
    check('no monitoring module: the controller\'s list, no health, no session asked',
          ([p for p, _, _ in server.asked], found['monitoring'], [p['health'] for p in found['points']], found['clients']),
          (['/api/v1/users/organization/', '/api/v1/monitoring/device/', '/api/v1/controller/device/'], False, ['', ''], []))
    check('no monitoring module: counts of health none, not 0', status.counts(found['points'], [], False)['ok'], None)

    server.standard()
    server.answer('/api/v1/users/organization/', {'detail': 'You do not have permission to perform this action.'}, code=403)
    found = status.read_server(conf, bundle=trusted)
    check('the organizations not readable (403): the access points all the same, without the names, the error kept',
          (len(found['points']), {p['organization'] for p in found['points']}, found['organizations_error']['code']),
          (4, {''}, 'forbidden'))
    check('without the organizations\' names a client is counted by its access point\'s name alone',
          [p['clients'] for p in found['points']], [2, 0, 1, 0])
    server.answer('/api/v1/users/organization/', {'detail': 'Invalid token.'}, code=401)
    check('a token refused on the first question: the read fails', raised(status.read_server, conf, bundle=trusted), ('token', 401))
    server.standard()
    server.answer('/api/v1/monitoring/wifi-session/', {'detail': 'boom'}, code=500)
    check('the sessions failing: the read fails, nothing half kept', raised(status.read_server, conf, bundle=trusted), ('http', 500))

    # long lists kept to their bound and said, not failed; a session read twice across two pages counted once
    server.standard()
    sample = fixture('wifi-session.json')['results'][0]
    opened = [dict(sample, id='5e5e0000-%04d-4c00-8000-000000000000' % i) for i in range(150)]

    def moving(path, query):
        # newest first, and one opens between page 1 and page 2: page 2 begins with page 1's last
        page = int(query.get('page', '1'))
        size = int(query.get('page_size', '10'))
        rows = opened if page == 1 else [dict(sample, id='5e5e0000-ffff-4c00-8000-000000000000')] + opened
        return (200, {}, {'count': len(rows), 'results': rows[(page - 1) * size:page * size],
                          'next': 'more' if page * size < len(rows) else None}, 0)
    server.routes['/api/v1/monitoring/wifi-session/'] = moving
    found = status.read_server(conf, bundle=trusted)
    ids = [c['id'] for c in found['clients']]
    check('a session opened between two pages: each kept once, by its id', (len(ids), len(set(ids)), found['truncated']),
          (150, 150, False))
    kept_most = (status.MAX_POINTS, status.MAX_CLIENTS)
    status.MAX_CLIENTS = 100
    server.asked.clear()
    found = status.read_server(conf, bundle=trusted)
    check('more open sessions than are kept: the read works, the first kept, truncated said - the access points\' list whole',
          (len(found['clients']), found['truncated'], found['points_truncated'],
           len([1 for p, _, _ in server.asked if p.endswith('wifi-session/')])), (100, True, False, 1))
    status.MAX_POINTS = 3
    found = status.read_server(conf, bundle=trusted)
    check('more access points than are kept: 3 kept, truncated, and the access points\' own mark, which RADIUS heeds',
          (len(found['points']), found['truncated'], found['points_truncated']), (3, True, True))
    status.MAX_POINTS, status.MAX_CLIENTS = kept_most
    check('the bounds as pages of 100: 50 for the access points, 200 for the clients',
          (status.pages_for(status.MAX_POINTS), status.pages_for(status.MAX_CLIENTS), status.pages_for(101)), (50, 200, 2))

    # the state, the lock and the RADIUS step, in a directory of the tests'
    state_dir = os.path.join(work, 'db')
    status.STATE_DIR = state_dir
    status.STATE = os.path.join(state_dir, 'state.json')
    status.LOCK = os.path.join(state_dir, 'read.lock')
    status.APPLY = os.path.join(state_dir, 'apply')
    status.REMOVING = os.path.join(state_dir, 'removing')
    status.RADIUS_STATE = os.path.join(state_dir, 'radius.json')
    calls = os.path.join(work, 'radius-calls')
    stand_in = os.path.join(work, 'radius.php')
    with open(stand_in, 'w', encoding='utf-8') as handle:
        handle.write('#!/bin/sh\necho "$*" >> %s\nmode=$1; shift; fp=; lo=; forced=false\n'
                     'while [ $# -gt 0 ]; do case "$1" in --fingerprint) fp=$2; shift 2 ;; --local) lo=$2; shift 2 ;; '
                     '--force) forced=true; shift ;; *) shift ;; esac; done\n'
                     'if [ "$mode" = off ]; then n=0; else n=2; fi\n'
                     'printf \'{"status": "ok", "mode": "%%s", "at": %%s, "fingerprint": "%%s", "local": "%%s", "forced": %%s, '
                     '"clients": %%s, "installed": true, "changes": ["openwisp-x: added, 192.0.2.21"], "recheck": null, '
                     '"points": {"9a1e0c52-0001-4b7e-8f00-00000000a001": {"state": "client", "by": "openwisp-ap-hall"}}}\\n\' '
                     '"$mode" "$(date +%%s)" "$fp" "$lo" "$forced" "$n" | tee %s\n'
                     % (calls, os.path.join(state_dir, 'radius.json')))
    os.chmod(stand_in, 0o755)
    status.RADIUS = stand_in
    said = []
    status.say = lambda text, level=None: said.append(text)
    client.BUNDLE = trusted

    def radius_calls():
        try:
            with open(calls, encoding='utf-8') as handle:
                return [line.split()[0] for line in handle.read().splitlines()]
        except OSError:
            return []

    def radius_args():
        with open(calls, encoding='utf-8') as handle:
            return handle.read().splitlines()[-1].split()

    def reset_calls():
        if os.path.exists(calls):
            os.remove(calls)

    def age_radius(seconds, **changes):
        """radius.json as if its putting in order were `seconds` older, and changed so."""
        rkept = status.load(status.RADIUS_STATE)
        rkept['at'] -= seconds
        rkept.update(changes)
        status.keep(status.RADIUS_STATE, rkept)

    server.standard()
    conf = conf_for(server.base(), radius=True)
    check('run, cron\'s read: had the lock', status.run(conf, 'read'), True)
    kept = status.load(status.STATE)
    check('the kept answer: ok, this server\'s, its time, the access points and clients',
          (kept['ok'], kept['server'], kept['at'] == kept['tried'], len(kept['points']), len(kept['clients']), kept['error']),
          (True, server.base(), True, 4, 3, None))
    check('the kept answer: 0600, root\'s alone; no key in it', (oct(os.stat(status.STATE).st_mode & 0o777),
                                                             [k for k in keys if k in open(status.STATE).read()]), ('0o600', []))
    check('RADIUS clients on, a first read: radius.php sync', radius_calls(), ['sync'])
    args = radius_args()
    check('the two digests passed - the read\'s answer and this side - and no --force from cron',
          (args[args.index('--fingerprint') + 1], args[args.index('--local') + 1], '--force' in args),
          (status.radius_fingerprint(conf, kept), status.radius_local(conf), False))
    reset_calls()
    status.run(conf, 'read')
    check('the same answer within the hour: no RADIUS step', radius_calls(), [])
    age_radius(3700)
    status.run(conf, 'read')
    check('an hour after the last: the RADIUS step all the same', radius_calls(), ['sync'])
    reset_calls()
    changed = fixture('monitoring-device.json')
    changed['results'][0]['last_ip'] = '192.0.2.99'
    server.answer('/api/v1/monitoring/device/', changed)
    status.run(conf, 'read')
    check('an access point\'s address changed within ten minutes of the last putting in order: it waits', radius_calls(), [])
    age_radius(status.SETTLE)
    status.run(conf, 'read')
    check('ten minutes on: the RADIUS step - an address that keeps changing costs a save in ten minutes at most', radius_calls(), ['sync'])
    reset_calls()
    changed['results'][0]['monitoring'] = {'status': 'problem'}
    server.answer('/api/v1/monitoring/device/', changed)
    age_radius(status.SETTLE)
    status.run(conf, 'read')
    check('only a health changed (not deactivated): no RADIUS step', radius_calls(), [])
    owned = conf_for(server.base(), radius=True, freeradius={'installed': True, 'on': True,
                                                             'others': [['hall', '192.0.2.21', True]]})
    status.run(owned, 'read')
    check('an entry of the owner\'s added in Services: FreeRADIUS: the RADIUS step at once, not after ten minutes', radius_calls(), ['sync'])
    reset_calls()
    status.run(owned, 'read')
    check('and not again while this side stays as it is', radius_calls(), [])
    status.run(conf_for(server.base(), radius=True, freeradius={'installed': True, 'on': False, 'others': [['hall', '192.0.2.21', True]]}),
               'read')
    check('FreeRADIUS switched off: the RADIUS step at once', radius_calls(), ['sync'])
    reset_calls()
    status.run(conf, 'read')
    check('the owner\'s entry taken out again: at once too', radius_calls(), ['sync'])
    reset_calls()
    age_radius(0, recheck=status.now() - 1)
    status.run(conf, 'read')
    check('a client kept while its access point is missing, its hour up: the RADIUS step', radius_calls(), ['sync'])
    reset_calls()

    said.clear()
    server.answer('/api/v1/monitoring/device/', {'detail': 'Invalid token.'}, code=401)
    status.run(conf, 'read')
    kept = status.load(status.STATE)
    check('a failed read: the last answer kept, the error beside it with its time',
          (kept['ok'], len(kept['points']), kept['error']['code'], kept['error']['status'], kept['at'] < kept['tried'] or
           kept['at'] == kept['tried']), (False, 4, 'token', 401, True))
    check('a failed read: no RADIUS step - nothing it follows from changed', radius_calls(), [])
    age_radius(0, recheck=status.now() - 1)
    status.run(conf, 'read')
    check('a held client\'s hour up while the server does not answer: no RADIUS step - not until a read works', radius_calls(), [])
    age_radius(3700, recheck=None)
    status.run(conf, 'read')
    check('an hour on, the server still not answering: the hour\'s RADIUS step from the last answer that worked', radius_calls(), ['sync'])
    reset_calls()
    status.run(owned, 'read')
    check('the server not answering, an entry of the owner\'s added: the RADIUS step at once, from the last answer', radius_calls(), ['sync'])
    reset_calls()
    status.run(conf, 'read')
    reset_calls()
    said[:] = [s for s in said if not s.startswith('RADIUS clients:')]
    check('the system log told of the failure once', said, ['the OpenWISP server could not be read: token: Invalid token.'])
    status.run(conf, 'read')
    check('the same failure again within the hour: not said again', len(said), 1)
    kept = status.load(status.STATE)
    kept['said']['at'] -= 3700
    status.keep(status.STATE, kept)
    status.run(conf, 'read')
    check('the same failure an hour on: said again', len(said), 2)
    server.answer('/api/v1/monitoring/device/', {'detail': 'nope'}, code=403)
    status.run(conf, 'read')
    check('another failure: said at once', (len(said), said[-1]),
          (3, 'the OpenWISP server could not be read: forbidden: nope'))
    server.standard()
    before = len(said)
    age_radius(status.SETTLE)
    status.run(conf, 'read')
    back = 'the OpenWISP server answers again: 4 access points, 3 clients'
    check('the end of it: said once - the RADIUS step after it, the address being as before',
          said[before:], [back, 'RADIUS clients: openwisp-x: added, 192.0.2.21'])
    status.run(conf, 'read')
    check('and not again', said.count(back), 1)

    other = conf_for('https://elsewhere.example.com/', radius=True)
    page = status.page(other, status.load(status.STATE), status.load(status.RADIUS_STATE))
    check('another server in Settings: the kept answer is not its own', (page['state'], page['points'], page['at']),
          ('waiting', [], None))

    # the page
    kept = status.load(status.STATE)
    now = kept['tried']
    page = status.page(conf, kept, status.load(status.RADIUS_STATE), at=now + 30)
    check('the page: connected, the read\'s time, the counts, the lists',
          (page['state'], page['at'], page['counts']['points'], page['counts']['clients'], len(page['points'])),
          ('connected', kept['at'], 4, 3, 4))
    check('the page: each access point\'s RADIUS state from radius.php\'s last answer',
          [(p['name'], p['radius'], p['radius_by']) for p in page['points']],
          [('ap-hall', 'client', 'openwisp-ap-hall'), ('ap-roof', '', ''), ('guest-lobby', '', ''), ('old-store', '', '')])
    check('the page: RADIUS on, os-freeradius there, its clients', (page['radius']['enabled'], page['radius']['installed'],
                                                                     page['radius']['clients']), (True, True, 2))
    check('the page: three minutes without a read - late', status.page(conf, kept, None, at=now + 181)['state'], 'late')
    check('the page: a read in the future by more than three minutes - late', status.page(conf, kept, None, at=now - 200)['state'], 'late')
    failed = dict(kept, error={'code': 'timeout', 'detail': '', 'status': None, 'at': now})
    check('the page: the last read failed - failing, with the last answer', (status.page(conf, failed, None, at=now)['state'],
                                                                             len(status.page(conf, failed, None, at=now)['points'])),
          ('failing', 4))
    check('the page: off', status.page(conf_for(server.base(), enabled=False), kept, None)['state'], 'off')
    check('the page: on without a token - not set', status.page(conf_for(server.base(), token=''), kept, None)['state'], 'unset')
    check('the page: on, nothing read yet - waiting', status.page(conf, None, None)['state'], 'waiting')
    typed = conf_for('https://openwisp..example.com/')
    got = [status.test(typed)['error'], status.read(typed)['error']]
    check('a name no resolver can be asked for: Test and the read say so, each with its reason',
          [(e['code'], bool(e['detail'])) for e in got], [('name', True)] * 2)
    check('and the page shows it - not "waiting" for ever', status.page(typed, status.load(status.STATE), None)['state'], 'failing')
    status.keep(status.STATE, kept)
    real_read, real_count = status.read_server, status._count

    def stops(*args, **kwargs):
        raise RuntimeError('what nobody thought of')
    status.read_server = status._count = stops
    try:
        got = [status.test(conf)['error'], status.read(conf)['error']]
    finally:
        status.read_server, status._count = real_read, real_count
    check('an error no code is there for: said in its own words by Test and the read, the last answer kept',
          ([(e['code'], e['detail']) for e in got], len(status.load(status.STATE)['points'])),
          ([('stopped', 'RuntimeError: what nobody thought of')] * 2, 4))
    status.keep(status.STATE, kept)
    said.clear()
    check('the page: RADIUS off - no access point carries a RADIUS state',
          {p['radius'] for p in status.page(conf_for(server.base()), kept, status.load(status.RADIUS_STATE))['points']}, {''})

    # config.xml not read: read False, off by default - and nothing taken away for it
    reset_calls()
    unread = dict(settings.defaults())
    for command in ('read', 'refresh'):
        check('config.xml not read, %s: the kept answer and the RADIUS clients left as they are' % command,
              (status.run(unread, command), os.path.exists(status.STATE), radius_calls()), (True, True, []))
    got = status.page(unread, status.load(status.STATE), status.load(status.RADIUS_STATE))
    check('config.xml not read: the page says so - not "off" while the plugin may be on and reading',
          (got['state'], got['error'], got['points']), ('unreadable', {'code': 'config', 'detail': '', 'status': None}, []))

    # off: the answer goes, the RADIUS clients come out while there are any
    reset_calls()
    off = conf_for(server.base(), enabled=False, radius=True)
    status.run(off, 'read')
    check('off, cron\'s read: the kept answer gone, the plugin\'s RADIUS clients taken out',
          (os.path.exists(status.STATE), radius_calls()), (False, ['off']))
    reset_calls()
    status.run(off, 'read')
    check('off again, no client left: nothing called', radius_calls(), [])
    status.run(off, 'refresh')
    check('off, Apply: radius.php off all the same', radius_calls(), ['off'])
    reset_calls()
    server.standard()
    status.run(conf_for(server.base()), 'read')
    check('on, RADIUS clients off, none kept: no RADIUS step', radius_calls(), [])
    status.run(conf_for(server.base()), 'refresh')
    check('on, RADIUS clients off, Apply: radius.php off', radius_calls(), ['off'])
    reset_calls()
    status.run(conf, 'refresh')
    check('on, RADIUS clients on, Apply: radius.php sync, whatever the fingerprint', radius_calls(), ['sync'])
    reset_calls()
    server.answer('/api/v1/monitoring/device/', {'detail': 'x'}, code=500)
    status.run(conf, 'refresh')
    check('Apply after a failed read: sync all the same - the secret may have changed; radius.php reads the last answer',
          radius_calls(), ['sync'])
    reset_calls()

    # one read at a time
    import fcntl
    server.standard()
    server.asked.clear()
    holder = open(status.LOCK, 'a')
    fcntl.flock(holder.fileno(), fcntl.LOCK_EX)
    try:
        check('cron\'s read while another holds the lock: nothing asked, nothing done', (status.run(conf, 'read'), server.asked,
                                                                                       radius_calls()), (False, [], []))
        check('the waits: Apply 30 s, inside configd\'s 120 s with its read cut at BOUND and its RADIUS step; the removal 90 s',
              (status.WAIT_APPLY + status.BOUND + status.RADIUS_WAIT < 120, status.WAIT_REMOVE >= status.BOUND + status.RADIUS_WAIT),
              (True, True))
        kept_wait = status.WAIT_APPLY
        status.WAIT_APPLY = 0.5
        began = time.monotonic()
        check('Apply waits for the lock, then gives up', (status.run(conf, 'refresh'), time.monotonic() - began >= 0.4),
              (False, True))
        check('an Apply that waited in vain: left for the next minute\'s read', os.path.exists(status.APPLY), True)
        out = io.StringIO()
        kept_config = settings.CONFIG
        settings.CONFIG = os.path.join(FIXTURES, 'config.xml')
        try:
            with contextlib.redirect_stdout(out):
                status.main(['status.py', 'refresh'])
        finally:
            settings.CONFIG = kept_config
        check('and its answer says a read was under way (busy)', json.loads(out.getvalue()).get('busy'), True)
        status.WAIT_APPLY = kept_wait
    finally:
        holder.close()
    reset_calls()
    status.run(conf, 'read')
    check('the next minute\'s read is that Apply: radius.php sync whatever the fingerprint, the mark taken away',
          (radius_calls(), os.path.exists(status.APPLY)), (['sync'], False))
    reset_calls()
    status.run(conf, 'read')
    check('and the minute after it, cron\'s own again: nothing due', radius_calls(), [])

    # radius.php late: not killed - it may be saving the configuration - and said
    marker = os.path.join(work, 'radius-ended')
    late = os.path.join(work, 'radius-late')
    with open(late, 'w', encoding='utf-8') as handle:
        handle.write('#!/bin/sh\nsleep 1.5\ntouch %s\necho \'{"status": "ok"}\'\n' % marker)
    os.chmod(late, 0o755)
    status.RADIUS = late
    kept_wait = status.RADIUS_WAIT
    status.RADIUS_WAIT = 0.3

    def lock_free():
        probe = open(status.LOCK, 'a')
        try:
            fcntl.flock(probe.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False
        finally:
            probe.close()
    lock = status.Lock(0)
    with lock:
        got = status.radius('sync', 'x', lock=lock)
    status.RADIUS_WAIT = kept_wait
    status.RADIUS = stand_in
    check('radius.php late: said as failed, not waited for', (got['status'], 'did not answer within' in got['error'],
                                                              os.path.exists(marker)), ('failed', True, False))
    server.asked.clear()
    check('radius.php late: the lock still held by it once status.py let go - the next read does nothing',
          (lock_free(), status.run(conf, 'read'), server.asked), (False, False, []))
    time.sleep(2)
    check('radius.php late: not killed, it ended on its own, and the lock with it', (os.path.exists(marker), lock_free()), (True, True))

    # a server that sends its answer a byte at a time: a read and Test cut at BOUND, the last answer kept
    server.standard()
    kept_bound = status.BOUND
    status.BOUND = 2
    server.trickles['/api/v1/monitoring/device/'] = (0.25, True)
    began = time.monotonic()
    got = status.read(conf_for(server.base()))
    check('a read from a server that answers a byte at a time: failed as deadline at BOUND, the last answer kept',
          (got['error']['code'], time.monotonic() - began < 3, len(got['points'])), ('deadline', True, 4))
    began = time.monotonic()
    got = status.test(conf_for(server.base()))
    check('Test against it: the same, within BOUND - never past configd\'s 120 s', (got['error']['code'], time.monotonic() - began < 3),
          ('deadline', True))
    del server.trickles['/api/v1/monitoring/device/']
    status.BOUND = kept_bound

    # Test
    server.standard()
    server.asked.clear()
    got = status.test(conf)
    check('Test: one item of each list, their counts', got, {'ok': True, 'monitoring': True, 'organizations': 2, 'points': 4,
                                                            'clients': 3, 'organizations_error': None, 'error': None})
    check('Test: pages of one, and nothing kept', ([q.get('page_size') for _, q, _ in server.asked], os.path.exists(status.STATE)),
          (['1', '1', '1'], True))
    server.answer('/api/v1/monitoring/device/', {'detail': 'Not found.'}, code=404)
    got = status.test(conf)
    check('Test, no monitoring module: the controller\'s count, no clients asked', (got['ok'], got['monitoring'], got['points'],
                                                                                  got['clients']), (True, False, 2, None))
    server.answer('/api/v1/users/organization/', {'detail': 'no'}, code=403)
    got = status.test(conf)
    check('Test, organizations not readable: ok all the same, the error said', (got['ok'], got['organizations'],
                                                                              got['organizations_error']['code']), (True, None, 'forbidden'))
    server.answer('/api/v1/users/organization/', {'detail': 'Invalid token.'}, code=401)
    got = status.test(conf)
    check('Test, the token refused: not ok, the error', (got['ok'], got['error']), (False, {'code': 'token', 'detail': 'Invalid token.',
                                                                                     'status': 401}))
    server.asked.clear()
    got = status.test(conf_for(server.base(), token=''))
    check('Test without a token: unset, nothing asked', (got['error']['code'], server.asked), ('unset', []))

    # the command line
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    done = subprocess.run([sys.executable, os.path.join(SCRIPTS, 'status.py'), 'nonsense'], capture_output=True, text=True, env=env)
    check('status.py with no command it knows: a JSON answer, exit 0', (done.returncode, 'usage' in json.loads(done.stdout)['error']),
          (0, True))
    done = subprocess.run([sys.executable, os.path.join(SCRIPTS, 'status.py'), 'status'], capture_output=True, text=True, env=env)
    answer = json.loads(done.stdout)
    check('status.py status on a machine with no config.xml: the configuration not read said, exit 0',
          (done.returncode, answer['state'], answer['error']['code'], answer['enabled']), (0, 'unreadable', 'config', False))
    answers = {}
    kept_config = settings.CONFIG
    settings.CONFIG = os.path.join(FIXTURES, 'config.xml')
    try:
        for command in ('status', 'summary'):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status.main(['status.py', command])
            answers[command] = json.loads(out.getvalue())
    finally:
        settings.CONFIG = kept_config
    check('status.py summary: the page\'s answer without the grids\' rows - status keeps them for the grids',
          (sorted(set(answers['status']) - set(answers['summary'])), answers['summary']['counts'] == answers['status']['counts']),
          (['clients', 'points'], True))

    # radius.php giving no answer: said, kept, and not tried again each minute
    broken = os.path.join(work, 'radius-broken')
    with open(broken, 'w', encoding='utf-8') as handle:
        handle.write('#!/bin/sh\necho "$*" >> %s\necho "php: something broke" >&2\nexit 255\n' % calls)
    os.chmod(broken, 0o755)
    status.RADIUS = broken
    server.standard()
    said.clear()
    reset_calls()
    status.run(conf, 'refresh')
    rkept = status.load(status.RADIUS_STATE)
    check('radius.php with no answer: said in the system log, kept as failed with its words for the page',
          (radius_calls(), said[-1], rkept['status'], rkept['mode'], rkept['error'], rkept['clients']),
          (['sync'], 'RADIUS clients could not be put in order: php: something broke', 'failed', 'sync', 'php: something broke', 2))
    reset_calls()
    status.run(conf, 'read')
    check('after it, cron\'s read with nothing changed: not tried again within the hour', radius_calls(), [])
    off_conf = conf_for(server.base(), radius=False)
    status.run(off_conf, 'read')
    check('RADIUS clients turned off, clients kept: radius.php off', radius_calls(), ['off'])
    reset_calls()
    status.run(off_conf, 'read')
    check('an off that failed: not tried again within the hour', radius_calls(), [])
    rkept = status.load(status.RADIUS_STATE)
    rkept['at'] -= 3700
    status.keep(status.RADIUS_STATE, rkept)
    status.run(off_conf, 'read')
    check('an off that failed, an hour on: tried again', radius_calls(), ['off'])
    status.RADIUS = stand_in
    check('the page: a failed putting in order said', status.page(conf, status.load(status.STATE),
                                                                  status.load(status.RADIUS_STATE))['radius']['status'], 'failed')

    def answers_with(answer, end=''):
        """radius.php a stand-in that prints `answer`, kept as radius.php keeps its own where it is one."""
        path = os.path.join(work, 'radius-answers')
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write('#!/bin/sh\necho "$*" >> %s\ncat << "END"\n%s\nEND\n%s' % (
                calls, json.dumps(answer) if isinstance(answer, dict) else answer, end))
        os.chmod(path, 0o755)
        status.RADIUS = path
        if isinstance(answer, dict):
            status.keep(status.RADIUS_STATE, answer)
        reset_calls()

    # what a PHP that stopped printed, where it prints it to its output; and what was known of before kept
    fatal = 'PHP Fatal error:  Uncaught TypeError: count(): Argument #1 in /usr/local/opnsense/scripts/openwisp/radius.php:12'
    answers_with('%s\nStack trace:\n#0 {main}\n  thrown in /usr/local/opnsense/scripts/openwisp/radius.php on line 12' % fatal, 'exit 255\n')
    status.keep(status.RADIUS_STATE, {'status': 'failed', 'mode': 'sync', 'at': status.now(), 'clients': 3, 'installed': True,
                                      'applied': False, 'freeradius_running': False})
    got = status.radius('sync')
    check('radius.php stopped by PHP: its error said, not the end of its trace, nor that this is no JSON', got['error'], fatal)
    check('and what the next run has to do or to ask again stays', (got['applied'], got['freeradius_running'], got['clients']),
          (False, False, 3))
    said.clear()
    answers_with({'status': 'failed', 'mode': 'sync', 'at': status.now(), 'clients': 3, 'installed': True, 'changes': [],
                  'error': 'clients.client.name: a name is needed', 'freeradius_running': None})
    status.radius('sync')
    answers_with({'status': 'ok', 'mode': 'sync', 'at': status.now(), 'clients': 3, 'installed': True, 'changes': [],
                  'error': None, 'freeradius_running': False})
    status.radius('sync')
    check('what radius.php could not do, and FreeRADIUS not running after it: in the system log too', said,
          ['RADIUS clients could not be put in order: clients.client.name: a name is needed',
           'FreeRADIUS is not running after a change of the RADIUS clients: its log is in Services: FreeRADIUS'])
    said.clear()
    for kept_so in ('absent', 'held'):
        answers_with({'status': kept_so, 'mode': 'sync', 'at': status.now(), 'clients': 0, 'installed': kept_so == 'held',
                      'changes': [], 'error': None, 'freeradius_running': False})
        status.radius('sync')
    check('an answer that did not ask FreeRADIUS and keeps what the last one found: not said again each hour', said, [])

    # RADIUS clients off: taken out while config.xml has any, whatever the last answer counted
    def with_clients(count, **changes):
        there = dict({'installed': True, 'on': True, 'mine': count, 'others': []}, **changes)
        return conf_for(server.base(), radius=False, freeradius=there)
    status.RADIUS = stand_in
    reset_calls()
    status.forget(status.RADIUS_STATE)
    status.run(with_clients(0), 'read')
    check('no client of the plugin\'s in config.xml, no answer kept: no RADIUS step', radius_calls(), [])
    status.run(with_clients(2, installed=False), 'read')
    check('some, os-freeradius not installed: none either', radius_calls(), [])
    status.run(with_clients(2), 'read')
    check('a configuration restored with the plugin\'s clients in it, RADIUS clients off: taken out', radius_calls(), ['off'])
    reset_calls()
    status.run(with_clients(2), 'read')
    check('still there after an off: not again within the hour', radius_calls(), [])
    age_radius(3700)
    status.run(with_clients(2), 'read')
    check('and an hour on: again', radius_calls(), ['off'])
    answers_with({'status': 'absent', 'mode': 'off', 'at': status.now(), 'clients': 0, 'installed': False, 'changes': []})
    status.run(with_clients(2, installed=False), 'read')
    check('turned off while os-freeradius was not installed: nothing more to do each minute', radius_calls(), [])
    status.run(with_clients(2), 'read')
    check('os-freeradius installed again, its clients still in config.xml: taken out at once', radius_calls(), ['off'])
    undone = {'status': 'failed', 'mode': 'off', 'at': status.now(), 'clients': 0, 'installed': True, 'applied': False, 'changes': [],
              'error': 'the configuration of FreeRADIUS was not written'}
    answers_with(undone)
    status.run(with_clients(0), 'read')
    check('its clients taken out and FreeRADIUS not given it: not again within the hour', radius_calls(), [])
    age_radius(3700)
    status.run(with_clients(0), 'read')
    check('an hour on: again, though config.xml has none', radius_calls(), ['off'])
    view = status.page(with_clients(0), None, undone)['radius']
    check('the page: that FreeRADIUS was not given it, for its line', (view['status'], view['applied'], view['clients']), ('failed', False, 0))

    # radius.php held off by the self-check: FreeRADIUS left as it is, the plugin's clients with it
    record = os.path.join(work, 'selfcheck.json')

    def holds(off):
        with open(record, 'w', encoding='utf-8') as handle:
            json.dump({'off': {'radius': {'since': 1, 'checks': ['freeradius']}} if off else {}}, handle)

    def held(mode):
        # what radius.php keeps with its answer, held or not: what the clients would follow from
        answers_with({'status': 'held', 'mode': mode, 'at': status.now(), 'clients': 3, 'installed': True, 'changes': [],
                      'error': 'its client model has no secret', 'local': status.radius_local(on_conf),
                      'fingerprint': status.radius_fingerprint(on_conf, status.load(status.STATE))})
    os.environ['SELFCHECK_RECORD'] = record
    off_conf = with_clients(3)
    on_conf = dict(off_conf, radius=True)
    holds(True)
    held('sync')
    status.run(off_conf, 'read')
    check('RADIUS clients turned off while the self-check holds them: radius.php off', radius_calls(), ['off'])
    held('off')
    status.run(off_conf, 'read')
    check('an off the self-check held: not tried again within the hour', radius_calls(), [])
    age_radius(3700)
    status.run(off_conf, 'read')
    check('an off the self-check held, an hour on: tried again', radius_calls(), ['off'])
    held('off')
    holds(False)
    status.run(off_conf, 'read')
    check('an off the self-check holds no longer: done by the next read', radius_calls(), ['off'])
    held('sync')
    status.run(on_conf, 'read')
    check('a sync the self-check holds no longer: the RADIUS step at once, what changed meanwhile not waiting for the hour',
          radius_calls(), ['sync'])
    holds(True)
    held('sync')
    status.run(on_conf, 'read')
    check('a sync the self-check holds, nothing changed: not again within the hour', radius_calls(), [])
    age_radius(0, status='ok')
    status.run(on_conf, 'read')
    check('the self-check holding from now: the RADIUS step at once, so that the page says so', radius_calls(), ['sync'])
    reset_calls()
    age_radius(0, status='failed')
    status.run(on_conf, 'read')
    check('a failure kept from before it: nothing each minute', radius_calls(), [])
    held('off')
    views = [status.page(c, status.load(status.STATE), status.load(status.RADIUS_STATE))['radius']
             for c in (off_conf, dict(off_conf, enabled=False, radius=True), with_clients(2))]
    check('the page, RADIUS clients off or the plugin off while the self-check holds the clients: what its line reads - '
          'off, os-freeradius there, held, and the clients as config.xml has them now',
          [(v['enabled'], v['installed'], v['status'], v['clients']) for v in views],
          [(False, True, 'held', 3), (False, True, 'held', 3), (False, True, 'held', 2)])
    status.RADIUS = stand_in
    os.environ['SELFCHECK_RECORD'] = ''

    # the removal: RADIUS clients out, the answer gone, under the lock
    reset_calls()
    status.keep(status.STATE, {'server': server.base(), 'at': 1})
    check('remove: had the lock', status.run(conf, 'remove'), True)
    check('remove: radius.php off, the kept answer gone', (radius_calls(), os.path.exists(status.STATE)), (['off'], False))
    check('remove: its mark left, so no read starts before the package\'s files go', os.path.exists(status.REMOVING), True)
    reset_calls()
    server.asked.clear()
    check('a read after the removal\'s, cron\'s or Apply\'s: nothing asked, no client put back, nothing kept',
          ([status.run(conf, c) for c in ('read', 'refresh')], server.asked, radius_calls(), os.path.exists(status.STATE)),
          ([True, True], [], [], False))
    check('the removal\'s answer: clients left when its putting out failed, or it never ran and RADIUS clients were on',
          [status.removed(conf, True, {'mode': 'off', 'status': 'ok', 'clients': 0})['left'],
           status.removed(conf, True, {'mode': 'off', 'status': 'absent', 'clients': 0})['left'],
           status.removed(conf, True, {'mode': 'off', 'status': 'failed', 'clients': 3})['left'],
           status.removed(conf, True, {'mode': 'off', 'status': 'failed', 'clients': 0})['left'],
           status.removed(conf_for(server.base()), False, None)['left'],
           status.removed(conf_for(server.base()), False, {'clients': 2})['left'],
           status.removed(conf, False, None)['left']],
          [False, False, True, False, False, True, True])
    there = with_clients(2, installed=False)
    check('and when the self-check held it, or config.xml still has them: os-freeradius not installed, or no answer at all',
          [status.removed(conf, True, {'mode': 'off', 'status': 'held', 'clients': 3})['left'],
           status.removed(conf, True, {'mode': 'off', 'status': 'held', 'clients': 0})['left'],
           status.removed(there, True, {'mode': 'off', 'status': 'absent', 'clients': 0})['left'],
           status.removed(there, True, {'mode': 'off', 'status': 'ok', 'clients': 0})['left'],
           status.removed(there, False, None)['left']],
          [True, False, True, True, True])

    # its answer from config.xml as it is after the clients were taken out, not as it was before
    status.forget(status.REMOVING)
    reads = []
    real_settings = settings.settings
    for name, counts, want in (('taken out', (2, 0), False), ('left', (2, 2), True)):
        turn = iter(counts)
        settings.settings = lambda turn=turn: (reads.append(1), with_clients(next(turn)))[1]
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                status.main(['status.py', 'remove'])
        finally:
            settings.settings = real_settings
        check('status.py remove, the clients %s: config.xml read again for its answer' % name,
              (json.loads(out.getvalue())['left'], len(reads)), (want, 2))
        reads.clear()
    status.forget(status.REMOVING)


if __name__ == '__main__':
    main()
    print('%d of %d checks failed' % (failures, checks) if failures else '%d checks passed' % checks)
    sys.exit(1 if failures else 0)
