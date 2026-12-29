#!/usr/local/bin/python3
#-
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
# Origin: os-openwisp (https://github.com/AbdelmonemAwad/os-openwisp). These lines bind every copy
# of this file and every work made from it or from any part of it, whole or in excerpt: a port, a
# translation into any human or programming language, a rewording, a restructuring or a rewrite, and
# anything an automated system - a machine-learning model, a code or text generator - produces with
# this file or any part of it as its input. Each such work keeps these lines and the BSD-2-Clause
# licence text, as the licence's first condition requires. Removing, shortening or rewording these
# lines, or presenting such a work without them, infringes the author's copyright.
#
"""The OpenWISP server's REST API, asked as its documentation says: GET under /api/v1/, the account's
token in "Authorization: Bearer", JSON back, lists in pages of the Django REST framework's
PageNumberPagination ({"count", "next", "previous", "results"}).

What the server is trusted by is OPNsense's own trust store: the system's bundle,
/usr/local/etc/ssl/cert.pem, which System: Trust: Authorities writes every authority into, is the only
file the certificate is checked against, and its name is checked too. There is no way to turn that
off. Nothing else about the connection is taken from the environment: no proxy, and no redirect is
followed - a token never goes anywhere but the address in Settings. The pages of a list are asked by
their number at that address; the "next" link the server writes is only read as "there is more", since
a server behind a proxy can write it with another scheme or host.

Every request is bounded: by the seconds in Settings for each step of the connection, by a deadline
for the whole read, and by the size of what it answers. A socket's timeout bounds one wait for data,
not a server that keeps sending a byte now and then, so the body is read a piece at a time, the
socket's timeout cut to what is left of the deadline before each; and bounded() puts a wall-clock
limit around a whole read, its connections, handshakes and headers included. What goes wrong is a
ReadError with a code the page says in its own language, and the server's own words after it.
"""

import contextlib
import http.client
import json
import signal
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

BUNDLE = '/usr/local/etc/ssl/cert.pem'
AGENT = 'os-openwisp'

# The largest page OpenWISP gives (openwisp-utils' API_MAX_PAGE_SIZE, 100), and how far a read goes:
# 50 pages of 100 a list unless the caller names its own bound - a list stops there, said as cut short,
# rather than failing - and no answer longer than 8 MiB.
PAGE_SIZE = 100
MAX_PAGES = 50
MAX_BODY = 8 * 1024 * 1024
CHUNK = 64 * 1024


class ReadError(Exception):
    """A request that did not give an answer: its code (one word the page translates), the detail in the
    server's or the system's own words, and the HTTP status where there was one."""

    def __init__(self, code, detail='', status=None):
        super().__init__(code)
        self.code = code
        self.detail = clean(detail, 300)
        self.status = status

    def as_dict(self):
        return {'code': self.code, 'detail': self.detail, 'status': self.status}


@contextlib.contextmanager
def bounded(seconds):
    """A wall-clock limit for what runs inside: past `seconds`, a ReadError 'deadline' is raised where
    the read is - waiting to connect, in a handshake, in a header or a body however slowly the server
    sends it - by SIGALRM, whose handler raises (PEP 475: a call a raising handler interrupts is not
    resumed). The one wait it may not end is a name lookup inside the C library, which can resume
    after a signal and ends by the resolver's own timeouts. Python runs signal handlers in the main
    thread alone; elsewhere nothing is added here."""
    if seconds is None or threading.current_thread() is not threading.main_thread():
        yield
        return
    armed = [True]

    def ring(signum, frame):
        if armed[0]:
            raise ReadError('deadline', 'past %d s in all' % seconds)

    before = signal.signal(signal.SIGALRM, ring)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        armed[0] = False
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, before)


def _socket_of(response):
    """The socket an http.client answer is read from (its buffered reader's raw stream), or None."""
    return getattr(getattr(getattr(response, 'fp', None), 'raw', None), '_sock', None)


def clean(value, size=200):
    """Text as the page and the state may carry it: a string, without control characters, at most
    `size` characters."""
    if value is None or isinstance(value, (dict, list)):
        return ''
    text = str(value)
    text = ''.join(c if c.isprintable() else ' ' for c in text).strip()
    return text[:size]


def trust(bundle):
    """The TLS context: Python's own default for a client - the one urllib3 makes for requests on the same
    Python - with `bundle` the only authorities it trusts: the certificate required and checked against
    them, its name against the address. From Python 3.13 that holds OpenSSL's strict checks (urllib3 2.6
    sets the same flags): a certificate RFC 5280 refuses - one
    without an authority key identifier, say - is refused here as requests refuses it."""
    context = ssl.create_default_context(cafile=bundle)
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED
    return context


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is refused: urllib then gives the 3xx as an HTTPError, which says where it pointed."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _reason(exc):
    """A failure to connect or to read, as (code, detail)."""
    reason = getattr(exc, 'reason', exc)
    if isinstance(reason, ssl.SSLCertVerificationError):
        return 'certificate', reason.verify_message or str(reason)
    if isinstance(reason, ssl.CertificateError):
        return 'certificate', str(reason)
    if isinstance(reason, ssl.SSLError):
        return 'tls', getattr(reason, 'reason', None) or str(reason)
    if isinstance(reason, (socket.timeout, TimeoutError)):
        return 'timeout', ''
    if isinstance(reason, socket.gaierror):
        return 'name', reason.strerror or str(reason)
    if isinstance(reason, ConnectionRefusedError):
        return 'refused', reason.strerror or str(reason)
    if isinstance(reason, OSError):
        return 'connect', reason.strerror or str(reason)
    return 'connect', str(reason)


class Client:
    """One server, one token: get() for one answer, pages() for every item of a list."""

    def __init__(self, base, token, timeout, deadline=None, bundle=None, clock=time.monotonic):
        self.base = base
        self.token = token
        self.timeout = float(timeout)
        self.clock = clock
        self.deadline = deadline if deadline is not None else clock() + 3600
        try:
            context = trust(bundle or BUNDLE)
        except (OSError, ssl.SSLError) as exc:
            raise ReadError('bundle', str(exc))
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect(),
                                                  urllib.request.HTTPSHandler(context=context))
        self.requests = 0

    def url(self, path, query=None):
        """The address of `path` under the server's base, with its query."""
        out = self.base + path.lstrip('/')
        if query:
            out += '?' + urllib.parse.urlencode(query)
        return out

    def _left(self):
        left = self.deadline - self.clock()
        if left <= 0:
            raise ReadError('deadline', '')
        return left

    def _body(self, response, limit):
        """What the server answered, read in pieces: no more than `limit` bytes, and not past the
        deadline however slowly it comes - read1() waits for data once, not until a whole piece is
        there, and the socket waits no longer than the deadline leaves."""
        parts = []
        size = 0
        while True:
            left = self._left()
            # gone once the answer has come whole: http.client closes it then
            sock = _socket_of(response)
            if sock is not None:
                try:
                    sock.settimeout(min(self.timeout, left))
                except OSError:
                    pass
            try:
                piece = response.read1(CHUNK)
            except (socket.timeout, TimeoutError):
                if left < self.timeout:
                    raise ReadError('deadline', '')          # the wait the deadline cut short
                raise
            if not piece:
                return b''.join(parts)
            size += len(piece)
            if size > limit:
                raise ReadError('large', '%d bytes or more' % limit)
            parts.append(piece)

    def get(self, path, query=None):
        """The JSON the server answers `path` with. A ReadError where it did not answer 200 with JSON."""
        request = urllib.request.Request(self.url(path, query), headers={
            'Authorization': 'Bearer ' + self.token,
            'Accept': 'application/json',
            'User-Agent': AGENT,
        })
        self.requests += 1
        try:
            with self.opener.open(request, timeout=min(self.timeout, self._left())) as response:
                status = response.status
                body = self._body(response, MAX_BODY)
        except urllib.error.HTTPError as exc:
            raise self._http_error(exc)
        except urllib.error.URLError as exc:
            raise ReadError(*_reason(exc))
        except ReadError:
            raise
        except UnicodeError as exc:
            # a host name the resolver is not even asked for: a part of it empty, as in
            # "openwisp..example.com", or longer than the 63 characters a name's part may have
            raise ReadError('name', getattr(exc, 'reason', None) or str(exc))
        except (socket.timeout, TimeoutError) as exc:
            raise ReadError(*_reason(exc))
        except ssl.SSLError as exc:
            raise ReadError(*_reason(exc))
        except (http.client.HTTPException, OSError) as exc:
            raise ReadError('connect', str(exc) or exc.__class__.__name__)
        if status != 200:
            raise ReadError('http', 'HTTP %d' % status, status)
        try:
            return json.loads(body.decode('utf-8'))
        except (UnicodeDecodeError, ValueError, RecursionError):       # the last: nested without end
            raise ReadError('answer', 'not JSON', status)

    def _http_error(self, exc):
        """An answer other than 200, as a ReadError: what the status says, and the server's own words -
        the Django REST framework's "detail" - after it."""
        status = exc.code
        detail = ''
        try:
            raw = exc.read(4096)
            found = json.loads(raw.decode('utf-8'))
            if isinstance(found, dict):
                detail = clean(found.get('detail'))
        except (OSError, ValueError, UnicodeDecodeError, http.client.HTTPException):
            pass
        finally:
            exc.close()
        if 300 <= status < 400:
            where = exc.headers.get('Location', '') if exc.headers is not None else ''
            # where it pointed, without a query a login page may carry
            return ReadError('redirect', clean(where.split('?', 1)[0]), status)
        if status == 401:
            return ReadError('token', detail, status)
        if status == 403:
            return ReadError('forbidden', detail, status)
        if status == 404:
            return ReadError('missing', detail, status)
        return ReadError('http', detail or 'HTTP %d' % status, status)

    def pages(self, path, query=None, limit=MAX_PAGES):
        """The items of a paged list, at most `limit` pages of them, the count the server gave, and
        whether the list went on past the bound: ([item, ...], count, cut)."""
        items = []
        count = None
        page = 1
        while True:
            asked = dict(query or {})
            asked.update({'page': page, 'page_size': PAGE_SIZE})
            data = self.get(path, asked)
            if not isinstance(data, dict) or not isinstance(data.get('results'), list):
                raise ReadError('answer', 'not a list of results', 200)
            if count is None and isinstance(data.get('count'), int) and not isinstance(data.get('count'), bool):
                count = data['count']
            items.extend(x for x in data['results'] if isinstance(x, dict))
            if not data.get('next') or not data['results']:
                return items, count, False
            if page >= limit:
                return items, count, True
            page += 1
