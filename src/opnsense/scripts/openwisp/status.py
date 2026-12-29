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
"""The access points of the OpenWISP server in Settings, their state and their Wi-Fi clients, read
from its REST API and kept for the page.

    status.py read       cron's, each minute: the server read where the plugin is on, its answer kept
                         in /var/db/os-openwisp/state.json; off, what was kept is taken away
    status.py refresh    the page's Apply: the same at once, then what the page shows but the lists
    status.py status     what the page shows: the kept answer, its age and its error; nothing is asked
                         of the server - the two grids' rows with it
    status.py summary    the same without the lists, for the cards and their lines: up to 25,000
                         rows never cross configd for a page that drops them
    status.py test       the page's Test: one short question of each list, nothing kept
    status.py remove     the removal's: the plugin's RADIUS clients taken out and what was kept
                         taken away, once no read is under way

One read at a time, and the RADIUS step after it, under /var/db/os-openwisp/read.lock: cron's read does
not wait for it, Apply and the removal do. An Apply that waited in vain leaves `apply` beside it, and
the next minute's read does what it would have done; its answer says so (busy). The removal leaves
`removing`, and no read starts after it: the package's files - cron's line among them - go only after
its pre-deinstall has run.

A read is three questions, each a list in pages of 100 (OpenWISP 24.11
or later): the organizations the account manages, for their names; the access points with their health
from openwisp-monitoring (its list carries the controller's fields too, so the controller's own list is
asked only where the server has no monitoring module); the Wi-Fi sessions still open, for the clients.
Each device's own key - the secret it fetches its configuration with - is in both device lists: no
record here copies it, nor anything not named below.

A server that does not answer leaves the last answer as it was, with the error and its time beside it;
the page shows both. Each command exits 0, and each but cron's read prints one
JSON answer.

With "RADIUS clients" on in Settings, the access points are made clients of os-freeradius (radius.php)
from the last answer that worked: when the server's answer changes what they would be - at most once
in ten minutes - at once when this side changes (the owner's entries in Services: FreeRADIUS,
FreeRADIUS on or off, os-freeradius installed), at each Apply, and once an hour; with it off, or the
plugin off, the plugin's clients are taken out. radius.php's brake keeps a client whose access point
the answer no longer has for an hour, and takes none out when more than half would go, until Apply.
While the self-check (selfcheck.py) holds the RADIUS clients off, radius.php changes nothing in
FreeRADIUS and says so; what waited for it is done by the first read after.
"""

import datetime
import errno
import fcntl
import hashlib
import ipaddress
import json
import os
import re
import subprocess
import sys
import syslog
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import client                                       # noqa: E402
import safemode                                     # noqa: E402
import settings                                     # noqa: E402

STATE_DIR = '/var/db/os-openwisp'
STATE = STATE_DIR + '/state.json'
LOCK = STATE_DIR + '/read.lock'
APPLY = STATE_DIR + '/apply'
REMOVING = STATE_DIR + '/removing'
RADIUS_STATE = STATE_DIR + '/radius.json'
RADIUS = '/usr/local/opnsense/scripts/openwisp/radius.php'

# A read is given 40 s in all, inside cron's minute, and radius.php 40 s to answer. Apply waits at most
# 30 s for a read under way, so a wait, its own read and its RADIUS step stay inside the 120 s configd
# gives an action; the removal, which configd does not run, waits 90 s - a read and its RADIUS step.
# The 40 s are the requests' deadline; BOUND is the wall clock's, a read and Test cut there wherever
# they are (client.bounded()), so a server that sends its answer a byte at a time holds nothing longer.
DEADLINE = 40
BOUND = DEADLINE + 2
RADIUS_WAIT = 40
WAIT_APPLY = 30
WAIT_REMOVE = 90
# A read older than this is late: cron reads every minute.
FRESH = 180
# What a failure that lasts is said again after in the system log; and how often the RADIUS clients
# are put in order all the same.
RESAY = 3600
# How long after a putting in order cron follows a change of the server's answer: an address that keeps
# changing costs a configuration save - a backup, which at the limit of backups takes the oldest - and
# a FreeRADIUS restart at most once in ten minutes. A change on this side, and Apply, do not wait.
SETTLE = 600
# At most this many access points and clients are kept: each list is asked for as many pages of 100 as
# that takes - 50 and 200 - and a longer one is kept cut there, said as truncated, not failed. Whether
# 250 pages fit in the 40 s on a firewall is not measured yet.
MAX_POINTS = 5000
MAX_CLIENTS = 20000

ORGANIZATIONS = 'api/v1/users/organization/'
MONITORING = 'api/v1/monitoring/device/'
CONTROLLER = 'api/v1/controller/device/'
SESSIONS = 'api/v1/monitoring/wifi-session/'
OPEN = {'stop_time__isnull': 'true'}

MAC = re.compile(r'^[0-9a-f]{2}([:-]?)[0-9a-f]{2}(\1[0-9a-f]{2}){4}$')
WORD = re.compile(r'^[a-z_]{1,24}$')


def now():
    return int(time.time())


def say(text, level=syslog.LOG_NOTICE):
    try:
        syslog.openlog('os-openwisp', 0, syslog.LOG_USER)
        syslog.syslog(level, text)
    except OSError:
        pass


# --- the records ------------------------------------------------------------------------------------


def text(value, size=200):
    return client.clean(value, size)


def mac(value):
    """A MAC in one form - six pairs of lower-case digits joined by colons - or ''."""
    found = (value if isinstance(value, str) else '').strip().lower()
    if not MAC.match(found):
        return ''
    digits = re.sub(r'[:-]', '', found)
    return ':'.join(digits[i:i + 2] for i in range(0, 12, 2))


def address(value):
    """An IPv4 or IPv6 address as text in its compressed form, or ''."""
    if not isinstance(value, str) or not value.strip():
        return ''
    try:
        return ipaddress.ip_address(value.strip()).compressed
    except ValueError:
        return ''


def word(value):
    """A state the server names in one lower-case word (applied, critical, ...), or ''."""
    found = value.strip().lower() if isinstance(value, str) else ''
    return found if WORD.match(found) else ''


def when(value):
    """An ISO 8601 time with its zone, as epoch seconds, or None."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        found = datetime.datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
    except ValueError:
        return None
    if found.tzinfo is None:
        found = found.replace(tzinfo=datetime.timezone.utc)
    return int(found.timestamp())


def truth(value):
    return value is True or (isinstance(value, str) and value.strip().lower() == 'true')


def point(raw, organizations, monitoring):
    """One access point as the page shows it, from a device of either list. Named fields only: the
    device's key is never one of them."""
    config = raw.get('config') if isinstance(raw.get('config'), dict) else {}
    health = raw.get('monitoring') if isinstance(raw.get('monitoring'), dict) else {}
    organization = text(raw.get('organization'), 64)
    return {
        'id': text(raw.get('id'), 64),
        'name': text(raw.get('name')),
        'organization_id': organization,
        'organization': organizations.get(organization, ''),
        'mac': mac(raw.get('mac_address')),
        'last_ip': address(raw.get('last_ip')),
        'management_ip': address(raw.get('management_ip')),
        'model': text(raw.get('model')),
        'os': text(raw.get('os')),
        'system': text(raw.get('system')),
        'config': word(config.get('status')),
        'config_error': text(config.get('error_reason'), 500),
        'health': word(health.get('status')) if monitoring else '',
        'clients': 0,
    }


def session(raw):
    """One Wi-Fi client of an open session, as the page shows it."""
    who = raw.get('client') if isinstance(raw.get('client'), dict) else {}
    standard = ''
    for generation, field in (('6', 'wifi6'), ('5', 'wifi5'), ('4', 'wifi4')):
        if truth(who.get(field)):
            standard = generation
            break
    return {
        'id': text(raw.get('id'), 64),
        'mac': mac(who.get('mac_address')),
        'vendor': text(who.get('vendor')),
        'point': text(raw.get('device')),
        'organization': text(raw.get('organization')),
        'ssid': text(raw.get('ssid')),
        'interface': text(raw.get('interface_name'), 64),
        'standard': standard,
        'since': when(raw.get('start_time')),
    }


def attach(points, clients):
    """Each access point's count of the open sessions: a session names its access point and its
    organization by name; where no access point has its organization's name - the organizations were not
    read - by the access point's name alone, when only one has it."""
    by_both = {}
    by_name = {}
    for p in points:
        by_both.setdefault((p['organization'], p['name']), []).append(p)
        by_name.setdefault(p['name'], []).append(p)
    for c in clients:
        found = by_both.get((c['organization'], c['point'])) or []
        if len(found) != 1:
            found = by_name.get(c['point']) or []
        if len(found) == 1:
            found[0]['clients'] += 1


def counts(points, clients, monitoring):
    out = {'points': len(points), 'clients': len(clients),
           'with_clients': sum(1 for p in points if p['clients'])}
    for health in ('ok', 'problem', 'critical', 'unknown', 'deactivated'):
        out[health] = sum(1 for p in points if p['health'] == health) if monitoring else None
    return out


# --- a read -----------------------------------------------------------------------------------------


def unique(records, most):
    """Each record once, by its id, at most `most` of them; one without an id is left out. A list read
    page by page while it changes - a session opened between two pages pushes the last of one onto the
    next - can give a record twice."""
    seen = set()
    out = []
    for record in records:
        if record['id'] and record['id'] not in seen:
            seen.add(record['id'])
            out.append(record)
    return out[:most], len(out) > most


def pages_for(most):
    """How many pages of the server's largest size hold `most` records."""
    return -(-most // client.PAGE_SIZE)


def read_server(conf, clock=time.monotonic, bundle=None):
    """The server's answer: {'monitoring', 'organizations', 'organizations_error', 'points', 'clients',
    'requests', 'truncated', 'points_truncated'}. A ReadError where a list the page needs could not be
    read; the organizations' names are not one of them - an account without the right to see the
    organizations (403), or a server without that list (404), gets the access points without their
    organization's name, and the error is kept for the page. A list longer than is kept is cut at
    MAX_POINTS or MAX_CLIENTS and said: truncated, and points_truncated where it is the access points',
    which then take no RADIUS client away."""
    api = client.Client(conf['url'], conf['token'], conf['timeout'], deadline=clock() + DEADLINE, bundle=bundle,
                        clock=clock)
    organizations = {}
    organizations_error = None
    try:
        found, _, _ = api.pages(ORGANIZATIONS)
        for org in found:
            key = text(org.get('id'), 64)
            if key:
                organizations[key] = text(org.get('name'))
    except client.ReadError as exc:
        if exc.code not in ('forbidden', 'missing'):
            raise
        organizations_error = exc.as_dict()
    monitoring = True
    try:
        devices, _, devices_cut = api.pages(MONITORING, limit=pages_for(MAX_POINTS))
    except client.ReadError as exc:
        if exc.code != 'missing':
            raise
        # no monitoring module on the server: the controller's own list, without health or clients
        monitoring = False
        devices, _, devices_cut = api.pages(CONTROLLER, limit=pages_for(MAX_POINTS))
    sessions, sessions_cut = [], False
    if monitoring:
        sessions, _, sessions_cut = api.pages(SESSIONS, OPEN, limit=pages_for(MAX_CLIENTS))
    points, points_over = unique([point(d, organizations, monitoring) for d in devices], MAX_POINTS)
    clients, clients_over = unique([session(s) for s in sessions], MAX_CLIENTS)
    attach(points, clients)
    points.sort(key=lambda p: (p['name'].lower(), p['id']))
    clients.sort(key=lambda c: (c['point'].lower(), c['mac']))
    points_truncated = devices_cut or points_over
    return {'monitoring': monitoring, 'organizations': organizations, 'organizations_error': organizations_error,
            'points': points, 'clients': clients, 'requests': api.requests,
            'truncated': points_truncated or sessions_cut or clients_over, 'points_truncated': points_truncated}


def load(path):
    try:
        with open(path, encoding='utf-8') as handle:
            found = json.load(handle)
        return found if isinstance(found, dict) else None
    except (OSError, ValueError):
        return None


def keep(path, data):
    """Written whole beside itself, then renamed into place: a reader never sees half of it. 0600,
    root's alone - the clients' MAC addresses are in it - its directory 0750, as the standard has it."""
    os.makedirs(os.path.dirname(path), mode=0o750, exist_ok=True)
    temporary = path + '.new'
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as handle:
        json.dump(data, handle, separators=(',', ':'))
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def forget(path):
    try:
        os.remove(path)
        return True
    except FileNotFoundError:
        return False


def mark(path):
    """An empty file whose being there says something (APPLY, REMOVING)."""
    os.makedirs(os.path.dirname(path), mode=0o750, exist_ok=True)
    os.close(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600))


def tell(old, new):
    """What the system log is told of this read: a failure once, again after an hour or when the clock
    went back, its end once. Returns the record of what was said, kept in the state."""
    said = (old or {}).get('said') or {}
    error = new.get('error')
    stamp = new['tried']
    if error:
        same = said.get('code') == error['code']
        if not same or stamp - said.get('at', 0) >= RESAY or stamp < said.get('at', 0):
            say('the OpenWISP server could not be read: %s%s' % (error['code'], (': ' + error['detail']) if error['detail'] else ''),
                syslog.LOG_WARNING)
            return {'code': error['code'], 'at': stamp}
        return said
    if said.get('code'):
        say('the OpenWISP server answers again: %d access points, %d clients' % (len(new['points']), len(new['clients'])))
    return {}


def unforeseen(exc):
    """An error no code is there for, in its own words, which the page shows as they are: cron's output
    goes nowhere, and a page that says "waiting" for ever tells nobody why."""
    return {'code': 'stopped', 'detail': text('%s: %s' % (type(exc).__name__, exc), 300), 'status': None}


def read(conf, clock=time.monotonic, bundle=None):
    """One read, kept: the new answer, or the last one with the error beside it. The caller holds the
    lock."""
    old = load(STATE)
    if old is not None and old.get('server') != conf['url']:
        old = None                                  # another server's answer is not this one's
    started = now()
    begun = clock()
    new = {
        'version': 1, 'server': conf['url'], 'tried': started, 'took': None, 'error': None,
        'at': (old or {}).get('at'), 'monitoring': (old or {}).get('monitoring'),
        'organizations_error': (old or {}).get('organizations_error'),
        'points': (old or {}).get('points') or [], 'clients': (old or {}).get('clients') or [],
        'truncated': (old or {}).get('truncated', False),
        'points_truncated': (old or {}).get('points_truncated', False), 'ok': False,
    }
    try:
        with client.bounded(BOUND):
            found = read_server(conf, clock=clock, bundle=bundle)
    except client.ReadError as exc:
        new['error'] = dict(exc.as_dict(), at=started)
    except Exception as exc:
        new['error'] = dict(unforeseen(exc), at=started)
    else:
        new.update({'at': started, 'ok': True, 'monitoring': found['monitoring'],
                    'organizations_error': found['organizations_error'], 'points': found['points'],
                    'clients': found['clients'], 'truncated': found['truncated'],
                    'points_truncated': found['points_truncated'], 'requests': found['requests']})
    new['took'] = round(clock() - begun, 3)
    new['said'] = tell(old, new)
    keep(STATE, new)
    return new


class Lock:
    """The plugin's one lock, held by a read and the RADIUS step after it, and by the removal: taken at
    once, or within `seconds`, a look each fifth of a second."""

    def __init__(self, seconds):
        self.seconds = seconds
        self.handle = None

    def __enter__(self):
        os.makedirs(STATE_DIR, mode=0o750, exist_ok=True)
        self.handle = open(LOCK, 'a')
        give_up = time.monotonic() + self.seconds
        while True:
            try:
                fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return True
            except OSError as exc:
                if exc.errno not in (errno.EAGAIN, errno.EWOULDBLOCK, errno.EACCES):
                    raise
            if time.monotonic() >= give_up:
                return False
            time.sleep(0.2)

    def __exit__(self, *_):
        self.handle.close()
        return False

    def fileno(self):
        """The lock's descriptor, for radius.php to hold too: a flock belongs to the open file, so it is
        held until the last of the two that have it closes it."""
        return self.handle.fileno()


# --- RADIUS: radius.php, when its answer would change --------------------------------------------------


def radius_fingerprint(conf, state):
    """What the plugin's RADIUS clients follow from on the server's side, in one value: a digest of the
    server, the address chosen and each access point's id, name, that address and whether it is
    deactivated, and whether the list was cut short."""
    field = conf['radius_address']
    points = sorted((p.get('id', ''), p.get('name', ''), p.get(field, ''),
                     p.get('health') == 'deactivated' or p.get('config') in ('deactivating', 'deactivated'))
                    for p in (state or {}).get('points') or [])
    data = [conf['url'], field, points, bool((state or {}).get('points_truncated'))]
    return hashlib.sha256(json.dumps(data).encode('utf-8')).hexdigest()[:32]


def radius_local(conf):
    """What they follow from on this side, in one value: os-freeradius installed, FreeRADIUS on, and
    the owner's entries - name, address, on - as config.xml has them (settings.freeradius())."""
    found = conf.get('freeradius') or {}
    data = [bool(found.get('installed')), bool(found.get('on')), sorted(list(x) for x in found.get('others') or [])]
    return hashlib.sha256(json.dumps(data).encode('utf-8')).hexdigest()[:32]


def radius_due(conf, state, kept, at):
    """Whether radius.php is to run after cron's read, RADIUS clients on. It works from the last answer
    that worked, whatever this read gave, so a failed read changes nothing on its own; but:
    - the self-check switched the RADIUS clients off since the last one that worked, so that the page
      says so and why; or it held the last one and holds them no longer: at once;
    - this side changed - an entry of the owner's added at an access point's address, which stops
      FreeRADIUS until the plugin's own is out; FreeRADIUS switched on; os-freeradius installed: at once;
    - a client kept while its access point is missing has had its hour, and the read worked;
    - the server's answer changed what the clients would be: yes, ten minutes (SETTLE) after the last
      putting in order at the soonest;
    - an hour after the last, all the same: a change by hand in Services: FreeRADIUS.
    Nothing read yet: no (radius.php would wait)."""
    if not (state or {}).get('at'):
        return False
    if kept is None or kept.get('mode') != 'sync':
        return True
    if kept.get('status') == ('held' if safemode.off('radius') is None else 'ok'):
        return True
    last = kept.get('at') or 0
    if at < last or at - last >= RESAY:
        return True
    if kept.get('local') != radius_local(conf):
        return True
    recheck = kept.get('recheck')
    if isinstance(recheck, (int, float)) and not isinstance(recheck, bool) and at >= recheck and state.get('ok'):
        return True
    return kept.get('fingerprint') != radius_fingerprint(conf, state) and at - last >= SETTLE


def off_due(conf, kept, at):
    """Whether cron is to run radius.php off: while the plugin has clients in FreeRADIUS - radius.php's
    last answer counted them, or config.xml holds them, as after os-freeradius was taken out and
    installed again, or a configuration restored - or FreeRADIUS was not given the last change. Not
    again within the hour of an off, whatever it answered, but where it found no os-freeradius and
    that is installed now, or the self-check held it and holds it no longer."""
    kept = kept or {}
    there = conf.get('freeradius') or {}
    if not (kept.get('clients') or (there.get('installed') and there.get('mine')) or kept.get('applied') is False):
        return False
    if kept.get('mode') != 'off' or not 0 <= at - (kept.get('at') or 0) < RESAY:
        return True
    return (kept.get('status') == 'absent' and bool(there.get('installed'))) or \
        (kept.get('status') == 'held' and safemode.off('radius') is None)


def last_words(printed):
    """What a PHP that gave no answer said, in one line: the one that names its error - PHP writes a
    trace after it, to its output or its errors as it is set - or else its last."""
    lines = [line.strip() for line in (printed or '').splitlines() if line.strip()]
    named = [line for line in lines if 'Fatal error' in line or 'Parse error' in line]
    return (named or lines[-1:] or [''])[0][:300]


def radius(mode, mark='', lock=None, local='', force=False):
    """radius.php's answer - mode 'sync': the access points of the kept answer made the plugin's
    clients; 'off': the plugin's clients taken out - or the error that kept it from giving one. Nothing
    secret is passed: it reads the secret from the plugin's settings, the access points from the state.
    `mark` and `local` are the two digests it keeps for radius_due(); `force` (Apply) has it follow the
    answer without its brake. It is given the plugin's lock (`lock`, the Lock held), so a radius.php that
    is late still holds it when this ends: no read, Apply or removal starts a second writer of
    config.xml beside it."""
    command = [RADIUS, mode] + (['--fingerprint', mark] if mark else []) + (['--local', local] if local else []) + \
        (['--force'] if force else [])
    found = None
    try:
        child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                 pass_fds=(lock.fileno(),) if lock is not None else ())
        try:
            out, err = child.communicate(timeout=RADIUS_WAIT)
        except subprocess.TimeoutExpired:
            # Not killed: it may be saving the configuration, which is not to be cut in the middle. It
            # ends on its own, keeps its answer and holds the lock until then; this one says it was late.
            detail = 'radius.php did not answer within %d s; it is left to end on its own' % RADIUS_WAIT
        else:
            detail = last_words(out) or last_words(err)
            lines = (out or '').strip().splitlines()
            try:
                found = json.loads(lines[-1]) if lines else None
            except ValueError:
                found = None
    except OSError as exc:
        detail = str(exc)
    if not isinstance(found, dict):
        say('RADIUS clients could not be put in order: %s' % (text(detail) or 'no answer'), syslog.LOG_WARNING)
        # kept as radius.php would have kept its answer, so the page says it and cron's next try waits
        # for a change or the hour, as after an answer; the clients being as they were, what was known of
        # them - each access point's, those held and since when - stays, and so does what the next one
        # has to do or to ask again
        before = load(RADIUS_STATE) or {}
        found = {'status': 'failed', 'mode': mode, 'at': now(), 'fingerprint': mark, 'local': local,
                 'error': text(detail) or 'no answer', 'installed': before.get('installed'),
                 'freeradius_on': before.get('freeradius_on'), 'freeradius_running': before.get('freeradius_running'),
                 'applied': before.get('applied'), 'clients': before.get('clients', 0),
                 'points': before.get('points') if isinstance(before.get('points'), dict) else {},
                 'held': before.get('held') if isinstance(before.get('held'), dict) else {}, 'changes': []}
        try:
            keep(RADIUS_STATE, found)
        except OSError:
            pass
        return found
    for change in found.get('changes') or []:
        say('RADIUS clients: %s' % text(change))
    if found.get('status') == 'failed':
        say('RADIUS clients could not be put in order: %s' % (text(found.get('error')) or 'no reason given'), syslog.LOG_WARNING)
    # the other answers did not ask it: they keep what the last one that did found
    if found.get('freeradius_running') is False and found.get('status') in ('ok', 'failed'):
        say('FreeRADIUS is not running after a change of the RADIUS clients: its log is in Services: FreeRADIUS', syslog.LOG_WARNING)
    return found


# --- what the page shows ------------------------------------------------------------------------------


def page(conf, state, kept, at=None):
    """The page's answer: the server's state, the kept answer where it is this server's, and the RADIUS
    clients as radius.php last left them. config.xml not read (settings.py read it twice) is said as
    such: its defaults would read as "off" while the plugin may be on and reading."""
    at = now() if at is None else at
    if state is not None and state.get('server') != conf['url']:
        state = None
    out = {
        'enabled': conf['enabled'], 'read': conf['read'], 'url': conf['url'] or '', 'now': at,
        'state': 'off', 'at': None, 'tried': None, 'took': None, 'error': None, 'monitoring': None,
        'organizations_error': None, 'truncated': False, 'points': [], 'clients': [],
        'counts': counts([], [], False),
    }
    if not conf['read']:
        out['state'] = 'unreadable'
        out['error'] = {'code': 'config', 'detail': '', 'status': None}
    elif conf['enabled']:
        if not settings.usable(conf):
            out['state'] = 'unset'
        elif state is None:
            out['state'] = 'waiting'
        else:
            for key in ('at', 'tried', 'took', 'error', 'monitoring', 'organizations_error', 'truncated'):
                out[key] = state.get(key)
            out['points'] = state.get('points') or []
            out['clients'] = state.get('clients') or []
            out['counts'] = counts(out['points'], out['clients'], bool(state.get('monitoring')))
            tried = state.get('tried') or 0
            if state.get('error'):
                out['state'] = 'failing'
            elif at - tried > FRESH or tried > at + FRESH:
                out['state'] = 'late'
            else:
                out['state'] = 'connected'
    out['radius'] = radius_view(conf, kept, out['points'])
    return out


def radius_view(conf, kept, points):
    """The RADIUS line and column: on or off, os-freeradius there or not, how many access points are its
    clients, and for each one that is not, why (radius.php's answer, kept in radius.json); and what its
    last putting in order left to say - FreeRADIUS not given the change (applied false) or not running
    after it, clients kept while their access points are missing (held) or because more than half would
    have gone (blocked), entries of the owner's named as the plugin's own (foreign)."""
    view = {'enabled': bool(settings.usable(conf) and conf['radius']), 'installed': None, 'clients': 0,
            'at': None, 'status': None, 'error': None, 'address': conf['radius_address'], 'freeradius_on': None,
            'freeradius_running': None, 'applied': None, 'held': 0, 'blocked': 0, 'foreign': [],
            'secret': conf['radius_secret_set']}
    states = {}
    if kept:
        for key in ('installed', 'clients', 'at', 'status', 'error', 'freeradius_on', 'freeradius_running', 'applied', 'blocked'):
            view[key] = kept.get(key, view[key])
        if view['status'] == 'held':
            # left as they are by the self-check: how many, as config.xml has them now
            view['clients'] = (conf.get('freeradius') or {}).get('mine', 0)
        view['held'] = len(kept.get('held')) if isinstance(kept.get('held'), dict) else 0
        view['blocked'] = view['blocked'] if isinstance(view['blocked'], int) and not isinstance(view['blocked'], bool) else 0
        view['foreign'] = [text(n, 64) for n in kept.get('foreign') or [] if isinstance(n, str)][:20]
        states = kept.get('points') if isinstance(kept.get('points'), dict) else {}
    for p in points:
        found = states.get(p['id']) if view['enabled'] and kept and kept.get('mode') == 'sync' else None
        p['radius'] = word(found.get('state')) if isinstance(found, dict) else ''
        p['radius_by'] = text(found.get('by')) if isinstance(found, dict) else ''
    return view


# --- the Test button ----------------------------------------------------------------------------------


def _count(api, path, query):
    """The count a list gives on its first page of one item."""
    data = api.get(path, dict(query, page_size=1))
    if not isinstance(data, dict) or not isinstance(data.get('results'), list):
        raise client.ReadError('answer', 'not a list of results', 200)
    found = data.get('count')
    return found if isinstance(found, int) and not isinstance(found, bool) else None


def test(conf, clock=time.monotonic, bundle=None):
    """One short question of each list - a page of one - and what each answered: the server reached,
    the token taken, what the account may see. Nothing is kept: the settings saved are the ones tried."""
    out = {'ok': False, 'monitoring': None, 'organizations': None, 'points': None, 'clients': None,
           'organizations_error': None, 'error': None}
    if not conf['url'] or not settings.token_ok(conf['token']):
        out['error'] = {'code': 'unset', 'detail': '', 'status': None}
        return out
    try:
        with client.bounded(BOUND):
            api = client.Client(conf['url'], conf['token'], conf['timeout'], deadline=clock() + DEADLINE, bundle=bundle,
                                clock=clock)
            try:
                out['organizations'] = _count(api, ORGANIZATIONS, {})
            except client.ReadError as exc:
                if exc.code not in ('forbidden', 'missing'):
                    raise
                out['organizations_error'] = exc.as_dict()
            try:
                out['points'] = _count(api, MONITORING, {})
                out['monitoring'] = True
            except client.ReadError as exc:
                if exc.code != 'missing':
                    raise
                out['monitoring'] = False
                out['points'] = _count(api, CONTROLLER, {})
            if out['monitoring']:
                out['clients'] = _count(api, SESSIONS, OPEN)
            out['ok'] = True
    except client.ReadError as exc:
        out['error'] = exc.as_dict()
    except Exception as exc:
        out['error'] = unforeseen(exc)
    return out


# --- the commands ------------------------------------------------------------------------------------


def run(conf, command):
    """read (cron's), refresh (Apply's) or remove (the removal's), under the lock - cron's not waiting
    for it: the next minute reads. Off - or on without an address and a token, which the page does not
    let be saved - the kept answer goes, its clients' addresses with it, and the plugin's RADIUS clients
    are taken out where it has any; so at the removal, whatever Settings says. On, a read; then
    radius.php where it is due - at every Apply, which may have changed the secret. An Apply that waited
    for the lock in vain leaves APPLY, and the next read is that Apply; after the removal's, REMOVING
    stops every read. radius.php holds the lock with it. Returns whether it had the lock."""
    apply = command == 'refresh'
    lock = Lock({'read': 0, 'refresh': WAIT_APPLY}.get(command, WAIT_REMOVE))
    with lock as mine:
        if not mine:
            if apply:
                mark(APPLY)
            return False
        if command == 'remove':
            mark(REMOVING)
        elif os.path.exists(REMOVING):
            return True                             # being removed: nothing read, no client put back
        kept = load(RADIUS_STATE)
        if command != 'remove' and not conf['read']:
            # config.xml not read this time (settings.py read it twice): nothing taken for off - not the
            # kept answer, not a RADIUS client; the next minute reads it again
            return True
        if forget(APPLY):
            apply = True                            # an Apply that found a read under way, done now
        local = radius_local(conf)
        if command == 'remove' or not settings.usable(conf):
            forget(STATE)
            if command != 'read' or off_due(conf, kept, now()):
                radius('off', lock=lock, local=local)
            return True
        state = read(conf)
        if conf['radius']:
            if apply or radius_due(conf, state, kept, now()):
                radius('sync', radius_fingerprint(conf, state), lock=lock, local=local, force=apply)
        elif apply or off_due(conf, kept, now()):
            radius('off', lock=lock, local=local)
        return True


def main(argv):
    command = argv[1] if len(argv) > 1 else ''
    if command not in ('read', 'refresh', 'status', 'summary', 'test', 'remove'):
        print(json.dumps({'error': 'usage: status.py read|refresh|status|summary|test|remove'}))
        return 0
    conf = settings.settings()
    if command == 'test':
        print(json.dumps(test(conf)))
        return 0
    if command in ('read', 'refresh', 'remove'):
        try:
            mine = run(conf, command)
        except OSError as exc:
            say('a read could not be kept: %s' % exc, syslog.LOG_ERR)
            print(json.dumps({'enabled': conf['enabled'], 'state': 'unreadable',
                              'error': {'code': 'state', 'detail': text(str(exc)), 'status': None}}))
            return 0
        if command == 'read':
            return 0
        if command == 'remove':
            print(json.dumps(removed(settings.settings(), mine, load(RADIUS_STATE))))
            return 0
    answer = page(conf, load(STATE), load(RADIUS_STATE))
    if command == 'refresh' and not mine:
        answer['busy'] = True                       # a read under way: this Apply is the next minute's
    if command != 'status':
        answer.pop('points')                        # the grids ask for their rows with status
        answer.pop('clients')
    print(json.dumps(answer))
    return 0


def removed(conf, mine, kept):
    """The removal's answer: whether it had the lock, and whether clients of the plugin's may be left
    in Services: FreeRADIUS - config.xml, read again after it (`conf`), still holds some, as where
    os-freeradius is not installed; or its putting out failed, or the self-check held it; or it never
    ran because a read held the lock and there were clients, or RADIUS clients were on. The removal's
    scripts say so where they are."""
    kept = kept or {}
    there = (conf.get('freeradius') or {}).get('mine', 0) > 0
    if mine:
        left = there or (kept.get('mode') == 'off' and kept.get('status') in ('failed', 'held') and kept.get('clients', 1) != 0)
    else:
        left = bool(there or conf['radius'] or kept.get('clients'))
    return {'removed': mine, 'left': left, 'radius': kept or None}


if __name__ == '__main__':
    sys.exit(main(sys.argv))
