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
"""The installer, the removal, the package's three scripts and place-menu.sh, run in a temporary root.

As os-configaudit's test: the scripts are run with sh from a copy of the repository in which their
absolute paths are moved into the temporary root - /usr/local, /var/db/os-openwisp, PHP's
/var/lib/php/tmp and /var/lib/php/cache, the caches in /tmp, /usr/sbin/daemon, /bin/pkill - and stand-ins
answer for what only a firewall has: service, configctl, daemon and pkill, each writing down how it was
called, and the installed status.py where the removal runs it. What FreeBSD does otherwise is bridged in
the copy: BSD's `mktemp -t prefix` takes a prefix, which a stand-in gives GNU's mktemp; and install's -o
root -g wheel, which a test run by anyone cannot take, is left out by a stand-in.

What is checked is what the scripts do: which files are laid down with which modes, where the menu goes
(XGS 68 or Services), that nothing is copied when a file has a syntax error, configd and cron told, the
self-check started after an install and one still waiting stopped before its files go, the page as PHP
compiled it thrown away and no other page's, the read each minute's line, the removal taking the read out
of cron first and then the plugin's RADIUS clients out (status.py remove) before its scripts go, and
saying where to delete them when status.py answers that some may be left, a removal's mark that did not
end taken away by an install, nothing of the plugin left by the removal and by the package's, and nothing
done by the package's removal in an upgrade.

    python3 tools/test-install.py"""
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = ['install/install.sh', 'install/uninstall.sh', 'pkg/post-install.sh', 'pkg/pre-deinstall.sh', 'pkg/post-deinstall.sh',
           'src/opnsense/scripts/openwisp/place-menu.sh']
LOCAL = '/usr/local'
MENU = '/usr/local/opnsense/mvc/app/models/OPNsense/OpenWISP/Menu/Menu.xml'
XGS = '/usr/local/opnsense/mvc/app/models/OPNsense/XGS/Menu/Menu.xml'
STATE = '/var/db/os-openwisp'
SHARE = '/usr/local/share/os-openwisp'
STATUS = '/usr/local/opnsense/scripts/openwisp/status.py'
CACHES = ['/var/lib/php/tmp/opnsense_menu_cache.xml', '/var/lib/php/tmp/opnsense_acl_cache.json',
          '/tmp/opnsense_menu_cache.xml', '/tmp/opnsense_acl_cache.json']
COMPILED = ['/var/lib/php/cache/_usr_local_opnsense_mvc_app_views_OPNsense_OpenWISP_index.volt.php',
            '/var/lib/php/cache/_usr_local_opnsense_mvc_app_views_opnsense_openwisp_credit.volt.php']
OTHER = '/var/lib/php/cache/_usr_local_opnsense_mvc_app_views_OPNsense_XGS_status.volt.php'
COMMIT = '0123456789abcdef0123456789abcdef01234567'

failures = 0
checks = 0


def check(name, got, want):
    global failures, checks
    checks += 1
    ok = got == want
    failures += 0 if ok else 1
    print('%s %s%s' % ('ok  ' if ok else 'FAIL', name, '' if ok else ' - got %r, want %r' % (got, want)))


class Box:
    """A temporary root, a copy of the repository whose scripts work in it, and the stand-ins."""

    def __init__(self, tmp):
        self.fake = os.path.join(tmp, 'root')
        self.repo = os.path.join(tmp, 'repo')
        self.bin = os.path.join(tmp, 'bin')
        self.calls = os.path.join(tmp, 'calls')
        os.makedirs(self.fake)
        os.makedirs(self.bin)
        shutil.copytree(ROOT, self.repo, ignore=shutil.ignore_patterns('.git', '__pycache__', '*.pyc'))
        # every file as a checkout has it, not runnable: the scripts set what must be
        for base, _, files in os.walk(self.repo):
            for name in files:
                os.chmod(os.path.join(base, name), 0o644)
        for script in SCRIPTS:
            path = os.path.join(self.repo, script)
            text = open(path, encoding='utf-8').read()
            # a path where one starts, not one inside another (/var/lib/php/tmp/ holds /tmp/ too)
            text = re.sub(r'(?<![\w/.-])(/usr/local/|/var/lib/php/tmp/|/var/lib/php/cache|/tmp/opnsense_|'
                          r'/var/db/os-openwisp|/usr/sbin/daemon\b|/bin/pkill\b)', lambda m: self.fake + m.group(1), text)
            with open(path, 'w', encoding='utf-8', newline='\n') as handle:
                handle.write(text)
        self.stub('configctl', 'echo "configctl $*" >> %s\necho OK' % self.calls)
        self.stub('service', 'echo "service $*" >> %s' % self.calls)
        for tool in ('/usr/sbin/daemon', '/bin/pkill'):
            self.write(self.fake + tool, '#!/bin/sh\necho "%s $*" >> %s\n' % (os.path.basename(tool), self.calls), 0o755)
        self.stub('mktemp', 'if [ "$1" = -d ] && [ "$2" = -t ]; then exec /usr/bin/env mktemp -d '
                            '"${TMPDIR:-/tmp}/$3.XXXXXX"; fi\nexec /usr/bin/env mktemp "$@"', real='mktemp')
        self.stub('install', 'a=""\nwhile [ $# -gt 0 ]; do case "$1" in -o|-g) shift 2 ;; *) a="$a \'$1\'"; shift ;; '
                             'esac; done\neval exec /usr/bin/env install $a', real='install')

    def stub(self, name, body, real=None):
        path = os.path.join(self.bin, name)
        if real:
            # the stand-in must not find itself: the real one is looked for past this directory
            body = body.replace('/usr/bin/env %s' % real, shutil.which(real, path=os.defpath) or '/usr/bin/' + real)
        self.write(path, '#!/bin/sh\n' + body + '\n', 0o755)

    @staticmethod
    def write(path, text, mode=0o644):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(text)
        os.chmod(path, mode)

    def run(self, script, *args, env=None):
        environ = dict(os.environ, PATH=self.bin + os.pathsep + os.environ.get('PATH', ''),
                       TMPDIR=os.path.dirname(self.fake), PYTHONDONTWRITEBYTECODE='1')
        environ.update(env or {})
        done = subprocess.run(['sh', os.path.join(self.repo, script)] + list(args), env=environ,
                              capture_output=True, text=True, timeout=300)
        return done.returncode, done.stdout + done.stderr

    def called(self):
        try:
            return open(self.calls, encoding='utf-8').read().splitlines()
        except OSError:
            return []

    def forget(self):
        if os.path.exists(self.calls):
            os.remove(self.calls)

    def status_stand_in(self, left=False):
        """The installed status.py made one that writes down how it was called, as the removal runs it,
        and answers as status.py remove does: whether clients of the plugin's may be left."""
        self.write(self.fake + STATUS, '#!/bin/sh\necho "status.py $*" >> %s\necho \'{"removed": true, "left": %s, "radius": null}\'\n'
                   % (self.calls, 'true' if left else 'false'), 0o755)

    def plugin_files(self):
        """Every file and directory under the root that the plugin has a hand in."""
        out = []
        for base, dirs, files in os.walk(self.fake):
            for name in files + dirs:
                path = os.path.join(base, name)[len(self.fake):]
                if 'openwisp' in path.lower():
                    out.append(path)
        return sorted(out)

    def mode(self, path):
        return stat.S_IMODE(os.stat(self.fake + path).st_mode)

    def read(self, path):
        try:
            return open(self.fake + path, encoding='utf-8').read()
        except OSError:
            return None

    def there(self, paths):
        return [p for p in paths if os.path.exists(self.fake + p)]


def source_files():
    out = []
    for base, _, files in os.walk(os.path.join(ROOT, 'src')):
        for name in files:
            if name.endswith('.pyc') or '__pycache__' in base:
                continue
            out.append(LOCAL + os.path.join(base, name)[len(os.path.join(ROOT, 'src')):].replace(os.sep, '/'))
    return sorted(out)


with tempfile.TemporaryDirectory() as tmp:
    box = Box(tmp)
    menu_own = open(os.path.join(ROOT, 'src/opnsense/scripts/openwisp/menu/own.xml'), encoding='utf-8').read()
    menu_xgs = open(os.path.join(ROOT, 'src/opnsense/scripts/openwisp/menu/xgs.xml'), encoding='utf-8').read()
    place = 'src/opnsense/scripts/openwisp/place-menu.sh'

    # place-menu.sh: XGS where os-xgs-npu's menu is, Services where it is not
    for cache in CACHES:
        box.write(box.fake + cache, 'cached')
    rc, out = box.run(place)
    check('place-menu.sh without os-xgs-npu: own, the Services menu file', (rc, out.strip(), box.read(MENU), '<Services>' in menu_own),
          (0, 'own', menu_own, True))
    check('place-menu.sh: the menu caches cleared', box.there(CACHES[::2]), [])
    box.write(box.fake + XGS, '<menu/>')
    rc, out = box.run(place)
    check('place-menu.sh with os-xgs-npu: xgs, the XGS menu file, order 68', (rc, out.strip(), box.read(MENU),
          'order="68"' in menu_xgs), (0, 'xgs', menu_xgs, True))
    rc, out = box.run(place, 'own')
    check('place-menu.sh own: there whatever is installed', (rc, out.strip(), box.read(MENU)), (0, 'own', menu_own))
    os.remove(box.fake + XGS)
    shutil.rmtree(box.fake + LOCAL)

    # install.sh: nothing copied when a file of the tree has a syntax error
    for broken, bad in (('src/opnsense/mvc/app/library/OPNsense/OpenWISP/Radius.php',
                         lambda t: t.replace('class Radius', 'class Radius {', 1)),
                        ('src/opnsense/scripts/openwisp/status.py', lambda t: t + '\ndef broken(:\n')):
        path = os.path.join(box.repo, broken)
        kept = open(path, encoding='utf-8').read()
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(bad(kept))
        rc, out = box.run('install/install.sh')
        check('install.sh, %s with a syntax error: stopped, nothing copied, nothing asked' % os.path.basename(broken),
              (rc != 0, box.plugin_files(), box.called()), (True, [], []))
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(kept)

    # install.sh, a fresh install
    for path in CACHES + COMPILED + [OTHER]:
        box.write(box.fake + path, 'cached')
    box.write(os.path.join(box.repo, '.source-commit'), COMMIT + ' 2026-11-20T00:00:00+00:00\n')
    box.write(box.fake + STATE + '/removing', '')
    box.forget()
    rc, out = box.run('install/install.sh')
    check('install.sh: the mark of a removal that did not end taken away, so cron reads again',
          box.there([STATE + '/removing']), [])
    check('install.sh: done, where the page is, off', (rc, out.strip().splitlines()[-1:]),
          (0, ['OpenWISP installed: Services > OpenWISP (off until it is turned on in Settings, with a server and a token)']))
    laid = [f for f in box.plugin_files() if f.startswith(LOCAL) and not f.startswith(SHARE) and f != MENU
            and os.path.isfile(box.fake + f)]
    check('install.sh: every file of src/ laid down, and nothing else', laid, source_files())
    check('install.sh: no Python compiled beside the tree\'s files', [f for f in box.plugin_files() if '__pycache__' in f], [])
    check('install.sh: the menu file placed, the caches cleared', (box.read(MENU), box.there(CACHES)), (menu_own, []))
    check('install.sh: the page as PHP compiled it thrown away, no other page\'s', box.there(COMPILED + [OTHER]), [OTHER])
    started = 'daemon -f %s/usr/local/opnsense/scripts/openwisp/selfcheck.py --after install --wait' % box.fake
    check('install.sh: configd restarted, cron told, the self-check started; no server asked', box.called(),
          ['service configd restart', 'configctl cron restart', started])
    scripts = '/usr/local/opnsense/scripts/openwisp/'
    check('install.sh: the modes', [box.mode(p) for p in (
        scripts + 'status.py', scripts + 'settings.py', scripts + 'client.py', scripts + 'self-update.py', scripts + 'radius.php',
        scripts + 'selfcheck.py', '/usr/local/etc/rc.syshook.d/start/50-openwisp-selfcheck',
        '/usr/local/etc/rc.syshook.d/update/50-openwisp-selfcheck', '/usr/local/etc/cron.d/openwisp-selfcheck',
        scripts + 'place-menu.sh', scripts + 'i18n/ui/source.json', scripts + 'menu/own.xml', '/usr/local/etc/cron.d/openwisp',
        '/usr/local/opnsense/service/conf/actions.d/actions_openwisp.conf',
        '/usr/local/opnsense/mvc/app/library/OPNsense/OpenWISP/Radius.php', scripts + 'release-keys/xgs-release-key-13ed7f86.pub')],
        [0o755] * 5 + [0o755, 0o755, 0o755, 0o644] + [0o755, 0o644, 0o644, 0o644, 0o644, 0o644, 0o644])
    check('install.sh: the state directory, 0750', box.mode(STATE), 0o750)
    check('install.sh: the commit recorded for the self-update',
          '"commit": "%s"' % COMMIT in (box.read(SHARE + '/installed.json') or ''), True)
    cron = [line.split() for line in box.read('/usr/local/etc/cron.d/openwisp').splitlines()
            if line.strip() and not line.startswith('#')]
    check('the read each minute: as root, status.py read', [(c[:6], c[6:8]) for c in cron],
          [(['*', '*', '*', '*', '*', 'root'], ['/usr/local/opnsense/scripts/openwisp/status.py', 'read'])])
    actions = box.read('/usr/local/opnsense/service/conf/actions.d/actions_openwisp.conf')
    check('configd\'s actions: status, summary, refresh, test, each status.py\'s own command',
          re.findall(r'^\[(\w+)\]\ncommand:(\S+ \w+)$', actions, re.M),
          [('status', '/usr/local/opnsense/scripts/openwisp/status.py status'),
           ('summary', '/usr/local/opnsense/scripts/openwisp/status.py summary'),
           ('refresh', '/usr/local/opnsense/scripts/openwisp/status.py refresh'),
           ('test', '/usr/local/opnsense/scripts/openwisp/status.py test')])

    # install.sh again, os-xgs-npu there
    box.write(box.fake + XGS, '<menu/>')
    box.forget()
    rc, out = box.run('install/install.sh')
    check('install.sh with os-xgs-npu: XGS > OpenWISP', (rc, out.strip().splitlines()[-1:], box.read(MENU)),
          (0, ['OpenWISP installed: XGS > OpenWISP (off until it is turned on in Settings, with a server and a token)'], menu_xgs))

    # uninstall.sh: the read out of cron, then the RADIUS clients and the state, then nothing of the plugin left
    os.remove(box.fake + XGS)
    for path in COMPILED + [OTHER]:
        box.write(box.fake + path, 'cached')
    box.write(box.fake + STATE + '/state.json', '{}')
    box.write(box.fake + STATE + '/radius.json', '{}')
    box.write(box.fake + STATE + '/read.lock', '')
    os.makedirs(box.fake + '/usr/local/opnsense/scripts/openwisp/__pycache__', exist_ok=True)
    box.status_stand_in()
    box.forget()
    rc, out = box.run('install/uninstall.sh')
    ended = 'pkill -f %s/usr/local/opnsense/scripts/[o]penwisp/selfcheck' % box.fake
    check('uninstall.sh: a self-check ended, the read out of cron, then status.py remove - the RADIUS clients out - '
          'then configd', box.called(), [ended, 'configctl cron restart', 'status.py remove', 'service configd restart'])
    check('uninstall.sh: nothing of the plugin left - files, menu, state, compiled page', box.plugin_files(), [])
    check('uninstall.sh: another page as PHP compiled it left', box.there([OTHER]), [OTHER])
    check('uninstall.sh: said', (rc, out.strip().splitlines()[-1]), (0, 'OpenWISP removed; its settings stay in config.xml'))
    check('uninstall.sh: nothing said of RADIUS clients when none is left', 'RADIUS clients' in out, False)
    box.write(box.fake + STATUS, '')
    box.status_stand_in(left=True)
    rc, out = box.run('install/uninstall.sh')
    check('uninstall.sh, status.py remove answering that clients may be left: said, where to delete them', (rc, [
        line for line in out.splitlines() if 'RADIUS clients' in line]), (0, [
            'OpenWISP: its RADIUS clients may not all be taken out - in Services: FreeRADIUS: Clients, delete those named openwisp-']))
    box.forget()
    rc, out = box.run('install/uninstall.sh')
    check('uninstall.sh again, nothing there: ends 0, no status.py to run', (rc, 'status.py remove' in box.called()), (0, False))

    # the package: pkg lays down the files of src/; post-install places the menu; pre-deinstall takes the
    # RADIUS clients out; post-deinstall leaves nothing; and nothing of it in an upgrade
    shutil.copytree(os.path.join(box.repo, 'src'), box.fake + LOCAL, dirs_exist_ok=True)
    for path in source_files():
        os.chmod(box.fake + path, 0o755 if open(box.fake + path, 'rb').read(2) == b'#!' else 0o644)
    box.write(box.fake + '/usr/local/sbin/configctl', '#!/bin/sh\nexec configctl "$@"\n', 0o755)
    box.write(box.fake + '/usr/local/etc/rc.d/configd', '#!/bin/sh\nservice configd "$@"\n', 0o755)
    for path in COMPILED:
        box.write(box.fake + path, 'cached')
    box.write(box.fake + STATE + '/removing', '')
    box.forget()
    rc, out = box.run('pkg/post-install.sh')
    check('post-install.sh: the mark of a removal that did not end taken away', box.there([STATE + '/removing']), [])
    check('post-install.sh: the menu placed, said', (rc, box.read(MENU) == menu_own, out.strip().splitlines()[-1]),
          (0, True, 'OpenWISP installed: the page is at Services > OpenWISP'))
    check('post-install.sh: configd, cron, the self-check; the compiled page thrown away; the state directory',
          (box.called(), box.there(COMPILED), box.mode(STATE)),
          (['service configd restart', 'configctl cron restart', started], [], 0o750))
    box.status_stand_in()
    box.forget()
    rc, out = box.run('pkg/pre-deinstall.sh', env={'PKG_UPGRADE': 'true'})
    check('pre-deinstall.sh in an upgrade: nothing done', (rc, box.called()), (0, []))
    rc, out = box.run('pkg/pre-deinstall.sh', env={'PKG_UPGRADE': ''})
    check('pre-deinstall.sh: status.py remove, while it is there; nothing more said', (rc, box.called(), out.strip()),
          (0, ['status.py remove'], ''))
    box.status_stand_in(left=True)
    rc, out = box.run('pkg/pre-deinstall.sh', env={'PKG_UPGRADE': ''})
    check('pre-deinstall.sh, clients that may be left: said', (rc, out.strip()), (0,
          'OpenWISP: its RADIUS clients may not all be taken out - in Services: FreeRADIUS: Clients, delete those named openwisp-'))
    box.write(box.fake + STATE + '/state.json', '{}')
    box.forget()
    rc, out = box.run('pkg/post-deinstall.sh', env={'PKG_UPGRADE': 'true'})
    check('post-deinstall.sh in an upgrade: nothing done', (rc, box.called(), box.there([MENU, STATE + '/state.json'])),
          (0, [], [MENU, STATE + '/state.json']))
    os.makedirs(box.fake + '/usr/local/opnsense/scripts/openwisp/__pycache__', exist_ok=True)
    box.write(box.fake + '/usr/local/opnsense/scripts/openwisp/__pycache__/status.cpython-313.pyc', 'x')
    box.write(box.fake + SHARE + '/update.json', '{}')
    for path in COMPILED:
        box.write(box.fake + path, 'cached')
    for path in source_files():
        os.remove(box.fake + path)
    box.forget()
    rc, out = box.run('pkg/post-deinstall.sh', env={'PKG_UPGRADE': ''})
    check('post-deinstall.sh: nothing of the plugin left - the menu file, Python\'s caches, the state, the '
          'self-update\'s files, the compiled page', box.plugin_files(), [])
    check('post-deinstall.sh: a self-check still waiting ended, configd and cron told, said',
          (box.called(), out.strip().splitlines()[-1]),
          ([ended, 'service configd restart', 'configctl cron restart'], 'OpenWISP removed; its settings stay in config.xml'))

print('%d of %d checks failed' % (failures, checks) if failures else '%d checks passed' % checks)
sys.exit(1 if failures else 0)
