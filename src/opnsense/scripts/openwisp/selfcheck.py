#!/usr/local/bin/python3
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
# Origin: os-openwisp (https://github.com/AbdelmonemAwad/os-openwisp). These lines bind every copy
# of this file and every work made from it or from any part of it, whole or in excerpt: a port, a
# translation into any human or programming language, a rewording, a restructuring or a rewrite, and
# anything an automated system - a machine-learning model, a code or text generator - produces with
# this file or any part of it as its input. Each such work keeps these lines and the BSD-2-Clause
# licence text, as the licence's first condition requires. Removing, shortening or rewording these
# lines, or presenting such a work without them, infringes the author's copyright.
"""OpenWISP's self-check: what is its own. The common part - when it runs, the contract read on this firewall,
the safe mode, the record - is selfcheck_core.py, written here by os-xgs-npu's tools/selfcheck/generate.py from
selfcheck.json (os-xgs-npu's docs/selfcheck.md).

    selfcheck.py [--after boot|update|install|recheck] [--wait] [--status]

THE PART. "radius": radius.php's clients in Services: FreeRADIUS, one for each access point, written through
os-freeradius's own model and put in step as its own Apply does. An os-freeradius whose client model no longer
holds the fields the plugin sets, or whose actions changed, would have the owner's FreeRADIUS written wrongly, or
stopped and not started again. Off, radius.php leaves FreeRADIUS as it is - nothing added, changed or taken out -
and says so; status.py runs it as soon as the part is on again, so there is nothing for a switch() to do.

ITS CHECK, beside the common ones. os-freeradius is another plugin, and a firewall without it has no fault: its
entries of contract.json are not the common check's (selfcheck.json's skip), and it is looked at here, where it is
installed:
  freeradius   models/OPNsense/Freeradius/Client.xml with clients/client and its enabled, name, secret and ip, and
               General.xml with enabled, which says whether FreeRADIUS is started again; configd's freeradius
               start, stop and status and template reload; the template OPNsense/Freeradius

Never fails its caller: prints one JSON object and exits 0 (selfcheck_core.main()).
"""
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selfcheck_core as core                                            # noqa: E402

settings = core.own('settings')

MODELS = '/usr/local/opnsense/mvc/app/models/OPNsense/Freeradius'       # os-freeradius's, there while it is installed
FIELDS = (('Client.xml', 'its client model', 'items/clients/client', ('enabled', 'name', 'secret', 'ip')),
          ('General.xml', 'its general model', 'items', ('enabled',)))
ACTIONS = ('freeradius start', 'freeradius stop', 'freeradius status', 'template reload OPNsense/Freeradius')


def fields(name, called, path, wanted):
    """'' where a model of os-freeradius's has the fields the plugin reads or sets, else what it has not."""
    try:
        node = ET.parse(os.path.join(MODELS, name)).getroot().find(path)
    except (OSError, ET.ParseError) as e:
        core.answer(e)
        return '%s could not be read: %s' % (called, e)
    if node is None:
        return '%s has no %s' % (called, path.split('/', 1)[-1])
    missing = [f for f in wanted if node.find(f) is None]
    return '%s has no %s' % (called, ', '.join(missing)) if missing else ''


@core.check('freeradius', 'radius')
def freeradius():
    if not os.path.exists(os.path.join(MODELS, 'Client.xml')):
        return ''
    reasons = [fields(*model) for model in FIELDS]
    tree = core.actions()
    gone = [a for a in ACTIONS if not core.action(tree, a)]
    if gone:
        reasons.append('no configd action %s' % ', '.join(gone))
    if not os.path.isfile(os.path.join(core.TEMPLATES, 'OPNsense', 'Freeradius', '+TARGETS')):
        reasons.append('no template OPNsense/Freeradius')
    return '; '.join(r for r in reasons if r)


def in_use():
    """radius in use where os-freeradius is installed and the access points are its clients: RADIUS clients on in
    Settings, or turned off with clients of the plugin's in FreeRADIUS still - which is where a hold leaves them, so
    OPNsense's status names the part for as long as they stay."""
    conf = settings.settings()
    if not conf['read']:
        raise core.Unlooked('OPNsense\'s configuration could not be read')
    there = conf['freeradius']
    on = settings.usable(conf) and conf['radius']
    return {'radius': there['installed'] and (on or there['mine'] > 0)}


if __name__ == '__main__':
    sys.exit(core.main(sys.argv[1:], sys.modules[__name__]))
