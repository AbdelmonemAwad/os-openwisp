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
"""OpenWISP's own self-check (src/opnsense/scripts/openwisp/selfcheck.py) and what its safe mode switches off,
with stand-ins and no OPNsense; the common part is tools/test-selfcheck-core.py's.

  - freeradius on os-freeradius's models as its 1.10.3 has them (clients/client: enabled, name, secret, ip; the
    general settings' enabled) and its actions and template passes; a field gone, an action gone, the template gone
    or a model that cannot be read fails; os-freeradius not installed: nothing to look at, no failure;
  - in use while os-freeradius is installed and the access points are its clients: RADIUS clients on, or turned off
    with clients of the plugin's still in config.xml; a configuration that cannot be read: not told;
  - the common check ('opnsense') names nothing of os-freeradius - neither its classes nor their methods, which
    contract.json names - and passes where the probe finds none of them, as on a firewall without it;
  - with PHP, radius.php and status.py by one record: while it names the part, FreeRADIUS is left as it is, the
    clients still counted and why said, for the page too; the next minute's read does what was left once it does
    not; without os-freeradius it is not installed, whatever the record says.

    python3 tools/test-selfcheck.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, 'src', 'opnsense', 'scripts', 'openwisp')
sys.path.insert(0, SCRIPTS)
import selfcheck                                                         # noqa: E402
import selfcheck_core as core                                            # noqa: E402
import settings                                                          # noqa: E402
import status                                                            # noqa: E402

FAILED = []
WORK = tempfile.mkdtemp(prefix='openwisp-selfcheck-')


def ok(cond, what):
    print('%s %s' % ('ok  ' if cond else 'FAIL', what))
    if not cond:
        FAILED.append(what)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)


# --------------------------------------------------------------------------------------- freeradius
selfcheck.MODELS = os.path.join(WORK, 'Freeradius')
core.ACTIONS = os.path.join(WORK, 'actions.d')
core.TEMPLATES = os.path.join(WORK, 'templates')
CLIENT = os.path.join(selfcheck.MODELS, 'Client.xml')
GENERAL = os.path.join(selfcheck.MODELS, 'General.xml')
TARGETS = os.path.join(core.TEMPLATES, 'OPNsense', 'Freeradius', '+TARGETS')
ACTIONS = os.path.join(core.ACTIONS, 'actions_freeradius.conf')
CLIENT_XML = ('<model><mount>//OPNsense/freeradius/client</mount><items><clients><client type="ArrayField">'
              '<enabled type="BooleanField"/><name type="TextField"/><secret type="TextField"/><ip type="NetworkField"/>'
              '<require_ma type="BooleanField"/></client></clients></items></model>')
GENERAL_XML = '<model><mount>//OPNsense/freeradius/general</mount><items><enabled type="BooleanField"/></items></model>'
ACTIONS_CONF = '[start]\ncommand:x\n[stop]\ncommand:x\n[status]\ncommand:x\n'
os.makedirs(core.ACTIONS)
ok(selfcheck.freeradius() == '', 'os-freeradius not installed: nothing to look at, no failure')


def installed():
    write(CLIENT, CLIENT_XML)
    write(GENERAL, GENERAL_XML)
    write(TARGETS, '')
    write(ACTIONS, ACTIONS_CONF)
    write(os.path.join(core.ACTIONS, 'actions_template.conf'), '[reload]\ncommand:x\nparameters:%s\n')


installed()
ok(selfcheck.freeradius() == '', 'its models, actions and template as os-freeradius 1.10.3 has them: passes')
for path, text, want, what in (
        (CLIENT, CLIENT_XML.replace('<secret type="TextField"/>', '<sharedsecret type="TextField"/>'),
         'its client model has no secret', 'a field the plugin sets gone'),
        (CLIENT, CLIENT_XML.replace('clients>', 'nas>'), 'its client model has no clients/client', 'the list of clients gone'),
        (CLIENT, '<model><items>', 'its client model could not be read', 'its client model not whole'),
        (GENERAL, GENERAL_XML.replace('enabled', 'active'), 'its general model has no enabled',
         'its switch gone, by which FreeRADIUS is started again'),
        (ACTIONS, ACTIONS_CONF.replace('[status]', '[state]'), 'no configd action freeradius status', 'an action gone')):
    installed()
    write(path, text)
    ok(selfcheck.freeradius().startswith(want), '%s fails (%s)' % (what, selfcheck.freeradius()[:90]))
installed()
os.remove(GENERAL)
ok('its general model could not be read' in selfcheck.freeradius(), 'its general settings gone fails')
installed()
os.remove(TARGETS)
ok(selfcheck.freeradius() == 'no template OPNsense/Freeradius', 'its template gone fails')

# ------------------------------------------------------------------------------------------- in use
conf = dict(settings.defaults(), read=True, enabled=True, url='https://openwisp.example.com/', token='stand-in-token',
            radius=True, freeradius={'installed': True, 'on': True, 'mine': 0, 'others': []})
settings.settings = lambda path=None, model=None: dict(conf)


def in_use(mine, freeradius=True, **changes):
    conf.update(changes, freeradius={'installed': freeradius, 'on': True, 'mine': mine, 'others': []})
    return selfcheck.in_use()['radius']


ok(in_use(0) is True, 'in use while RADIUS clients are on and os-freeradius is installed')
ok(in_use(2, False) is False, 'not without os-freeradius, whatever config.xml still has')
ok(in_use(0, radius=False) is False, 'RADIUS clients off, none of the plugin\'s clients left: not in use')
# RADIUS clients turned off while the self-check holds them: the hold keeps the plugin's clients in FreeRADIUS, so
# the part stays in use - and OPNsense's status names it - for as long as they are there
ok(in_use(3) is True, 'RADIUS clients off with 3 of its clients kept by a hold: in use')
ok(in_use(3, enabled=False, radius=True) is True, 'the plugin off with its clients kept: in use')
ok(in_use(0, enabled=False) is False, 'and not once they are out')
conf.update(read=False)
try:
    told = selfcheck.in_use()
except core.Unlooked as e:
    told = str(e)
ok(told == 'OPNsense\'s configuration could not be read', 'a configuration that cannot be read: not told (%s)' % told)

# os-freeradius is another plugin, looked at by freeradius() above where it is installed: nothing of it is in the
# common check ('opnsense'), a check of no part, which would fail on every firewall without it. The 2026-12-02 lab
# found two of its methods left there: 4 of 5 at install, "OPNsense\\Freeradius\\Client::performValidation (no such
# class)". Held to contract.json, which names them, and to what the probe answers where it is not installed.
with open(os.path.join(ROOT, 'contract.json'), encoding='utf-8') as handle:
    contract = json.load(handle)
theirs = [c for c in contract.get('classes') or {} if '\\Freeradius\\' in c]
common = core.data().get('opnsense') or []
left = [e.get('entry') for e in common if 'freeradius' in (e.get('entry') or '').lower()]
ok(len(theirs) == 2 and len(common) > 20 and left == [],
   'the common check names nothing of os-freeradius, whose classes and methods contract.json names: %s' % left)
asked = [e for e in common if e.get('section') == 'classes']
core.probe = lambda: {'classes': [{'entry': e['entry'], 'ok': '\\Freeradius\\' not in e['entry'],
                                   'reason': 'no such class' if '\\Freeradius\\' in e['entry'] else ''} for e in asked]}
saved = core._data
core._data = dict(saved, opnsense=asked)
answer = core.opnsense_checks()
ok(answer == [{'id': 'opnsense', 'part': None, 'ok': True, 'reason': ''}],
   'without os-freeradius, as the probe answers there: the common check of the classes passes: %s' % answer)
core._data = saved

# ------------------------------------------------------- PHP: radius.php, and status.py by the same record
PHP = shutil.which('php')
if PHP is None:
    ok(True, 'no php here: radius.php is not run')
else:
    write(os.path.join(WORK, 'inc', 'script', 'load_phalcon.php'), '<?php\n')
    RECORD = os.path.join(WORK, 'selfcheck.json')
    PREPEND = os.path.join(WORK, 'prepend.php')
    # os-freeradius stood in for by its client model's class alone, where FREERADIUS is 1: radius.php asks
    # whether the class is there before anything else of it
    write(PREPEND, "<?php\nnamespace {\n    define('OPENWISP_SELFCHECK_RECORD', getenv('RECORD'));\n}\n"
                   "namespace OPNsense\\Freeradius {\n    if (getenv('FREERADIUS') === '1') {\n"
                   "        class Client\n        {\n        }\n    }\n}\n")
    KEPT = os.path.join(WORK, 'radius.json')

    def record(**changes):
        """The record as selfcheck_core.py writes it: each check's result, and the part off by the checks that
        failed."""
        write(RECORD, json.dumps(dict({
            'checks': [{'id': 'opnsense', 'part': None, 'ok': True, 'reason': ''},
                       {'id': 'freeradius', 'part': 'radius', 'ok': False, 'reason': 'its client model has no secret'}],
            'off': {'radius': {'since': 1, 'checks': ['freeradius'], 'opnsense': '26.7.11'}}}, **changes)))

    def radius_php(mode, before, freeradius=True):
        """radius.php's answer, and what it kept for the page; `before` the answer it finds kept."""
        write(KEPT, json.dumps(before))
        out = subprocess.run([PHP, '-d', 'include_path=' + os.path.join(WORK, 'inc'), '-d', 'auto_prepend_file=' + PREPEND,
                              os.path.join(SCRIPTS, 'radius.php'), mode], capture_output=True, text=True,
                             env=dict(os.environ, RECORD=RECORD, OPENWISP_STATE_DIR=WORK, FREERADIUS='1' if freeradius else '0'))
        try:
            answer = json.loads(out.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            answer = {'raw': out.stdout + out.stderr}
        return answer, status.load(KEPT)

    conf.update(read=True, enabled=True, radius=True, freeradius={'installed': True, 'on': True, 'mine': 3, 'others': []})
    BEFORE = {'status': 'ok', 'mode': 'sync', 'at': 1, 'clients': 3}
    record()
    os.environ['SELFCHECK_RECORD'] = RECORD
    answer, kept = radius_php('sync', BEFORE)
    ok([answer.get(k) for k in ('status', 'installed', 'error', 'changes', 'clients')] ==
       ['held', True, 'its client model has no secret', [], 3] and kept == answer,
       'radius.php, os-freeradius installed, the RADIUS clients off by the self-check: FreeRADIUS left as it is, its '
       'clients still counted, and what the check found: %s' % answer)
    page = status.radius_view(conf, kept, [])
    ok([page.get(k) for k in ('enabled', 'installed', 'status', 'error', 'clients')] ==
       [True, True, 'held', 'its client model has no secret', 3],
       'what the page is given: on, os-freeradius installed, held off and why - not "not installed": %s' % page)
    state = {'at': kept['at'], 'ok': True, 'points': []}
    kept.update(fingerprint=status.radius_fingerprint(conf, state), local=status.radius_local(conf))
    ok([status.radius_due(conf, state, kept, kept['at'] + 60), status.radius_due(conf, state, dict(kept, status='ok'), kept['at'] + 60)] ==
       [False, True], 'status.py: not asked each minute while it is held; at once where the last answer was not')
    answer, kept = radius_php('off', BEFORE)
    conf.update(radius=False)
    ok([answer.get(k) for k in ('status', 'mode', 'clients')] == ['held', 'off', 3] and
       [status.off_due(conf, answer, answer['at'] + 60), status.off_due(conf, answer, answer['at'] + 3700)] == [False, True] and
       status.removed(conf, True, answer)['left'] is True,
       'radius.php off, held off with 3 clients of the plugin\'s in FreeRADIUS: 3 still there, the off tried again an '
       'hour on, the removal saying some may be left: %s' % answer)
    record(off={})
    ok(status.off_due(conf, answer, answer['at'] + 60) and status.radius_due(conf, state, kept, kept['at'] + 60),
       'held no longer: what was left is done by the next minute\'s read')
    record()
    answer, _ = radius_php('sync', BEFORE, freeradius=False)
    ok([answer.get(k) for k in ('status', 'installed')] == ['absent', False],
       'radius.php, os-freeradius not installed, the record still naming the part off: not installed, as it is: %s' % answer)
    record(checks=[])
    answer, _ = radius_php('sync', BEFORE)
    ok([answer.get(k) for k in ('status', 'error')] == ['held', 'failed: freeradius'],
       'radius.php, a record that kept no reason: the checks that failed named: %s' % answer)

shutil.rmtree(WORK, ignore_errors=True)
print('%d failed' % len(FAILED) if FAILED else 'all passed')
sys.exit(1 if FAILED else 0)
