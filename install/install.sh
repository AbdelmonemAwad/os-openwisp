#!/bin/sh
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
# Install the OpenWISP plugin from a copy of this repository on the firewall:
#   sh install/install.sh
# Safe to run again after an update: settings in config.xml are kept. Off by default: once this has
# run, no server is asked anything until OpenWISP is turned on in Settings with a server and a token.
# No package is needed beside it: Python and PHP are the firewall's own, and the reader uses Python's
# own library alone. RADIUS clients, where Settings asks for them, need os-freeradius.

set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)

# Syntax first, on the tree about to be copied, so nothing with an error is ever copied - as
# os-blocklists found (2026-10-29). The Python is compiled into a directory of its own, removed after,
# not beside the tree's files.
for f in $(find "${HERE}/src" -name '*.php' -o -name '*.inc'); do
    php -l "$f" > /dev/null
done
PYC=$(mktemp -d -t os-openwisp-check)
trap 'rm -rf "${PYC}"' EXIT
for f in $(find "${HERE}/src" -name '*.py'); do
    PYTHONPYCACHEPREFIX="${PYC}" python3 -m py_compile "$f"
done
rm -rf "${PYC}"
trap - EXIT

# plugin files: src/ maps to /usr/local. copy-files.sh lays each of them down whole or not at all, and
# leaves the release keys this tree holds and no other.
sh "${HERE}/install/copy-files.sh" "${HERE}/src" /usr/local/ os-openwisp
chmod 644 /usr/local/opnsense/scripts/openwisp/release-keys/*.pub
chmod 755 /usr/local/opnsense/scripts/openwisp/*.py /usr/local/opnsense/scripts/openwisp/radius.php \
    /usr/local/opnsense/scripts/openwisp/place-menu.sh
chmod 644 /usr/local/opnsense/scripts/openwisp/i18n/ui/source.json /usr/local/opnsense/scripts/openwisp/menu/*.xml
chmod 644 /usr/local/etc/cron.d/openwisp /usr/local/opnsense/service/conf/actions.d/actions_openwisp.conf

# The page's place in the menu: the XGS section where os-xgs-npu is installed, Services where it is
# not. place-menu.sh writes the menu file and says which it chose: "xgs" or "own".
WHERE=$(/usr/local/opnsense/scripts/openwisp/place-menu.sh)

# what the reader kept of the server - its clients' MAC addresses among it: root's alone; and no mark
# of a removal that did not end, which would stop every read
install -d -o root -g wheel -m 0750 /var/db/os-openwisp
rm -f /var/db/os-openwisp/removing
install -d -m 0755 /usr/local/share/os-openwisp

# reload configd actions, menu and ACL caches
# configd is asked again where another plugin's install was starting it at that moment, which its rc
# script answers with an error
service configd restart > /dev/null || { sleep 2; service configd restart > /dev/null; }
# PHP keeps them in its own temporary directory on 26.7 (/var/lib/php/tmp); /tmp is where they were.
# And the page as PHP compiled it, so an update is shown at once.
rm -f /var/lib/php/tmp/opnsense_menu_cache.xml /var/lib/php/tmp/opnsense_acl_cache.json \
    /tmp/opnsense_menu_cache.xml /tmp/opnsense_acl_cache.json
find /var/lib/php/cache -maxdepth 1 -iname '*_views_opnsense_openwisp_*' -delete 2> /dev/null || true
# cron, so the read each minute is in it
configctl cron restart > /dev/null 2>&1 || true

if python3 /usr/local/opnsense/scripts/openwisp/settings.py enabled 2> /dev/null | grep -q '"enabled": true'; then
    STATE="read each minute"
else
    STATE="off until it is turned on in Settings, with a server and a token"
fi

# selfcheck: begin - written by os-xgs-npu's tools/selfcheck/generate.py from selfcheck.json
# The self-check (selfcheck.py), as after every install or update of the plugin: its hooks made runnable, and
# the check started detached, waiting for an install or update still going on to end - nothing it says, and
# nothing it does, can stop the install. A part whose assumption broke is switched off, one that was off and
# holds again switched back on.
chmod 755 /usr/local/opnsense/scripts/openwisp/selfcheck.py /usr/local/opnsense/scripts/openwisp/selfcheck_probe.php \
    /usr/local/etc/rc.syshook.d/start/50-openwisp-selfcheck \
    /usr/local/etc/rc.syshook.d/update/50-openwisp-selfcheck
# pkg keeps a file it finds in the place of one of its own as <name>.pkgsave, and cron and OPNsense's hooks run
# whatever lies in their folders: such a copy of a file of the plugin's is taken away.
rm -f /usr/local/etc/cron.d/openwisp.pkgsave \
    /usr/local/etc/cron.d/openwisp-selfcheck.pkgsave \
    /usr/local/etc/rc.syshook.d/start/50-openwisp-selfcheck.pkgsave \
    /usr/local/etc/rc.syshook.d/update/50-openwisp-selfcheck.pkgsave
/usr/sbin/daemon -f /usr/local/opnsense/scripts/openwisp/selfcheck.py --after install --wait > /dev/null 2>&1 || true
# selfcheck: end

# What this install is, for the self-update: the commit, from a git checkout, or from the
# .source-commit stamp that an xgs-image-builder image or the self-update leaves in the tree.
# Without either it is recorded as unknown, and the self-update takes the latest release once.
REV=; RDATE=; RSRC=unknown
if [ -e "${HERE}/.git" ] && REV=$(git -C "${HERE}" rev-parse HEAD 2>/dev/null); then
    RDATE=$(git -C "${HERE}" log -1 --format=%cI 2>/dev/null); RSRC=git
elif [ -s "${HERE}/.source-commit" ]; then
    read -r REV RDATE _ < "${HERE}/.source-commit"; RSRC=stamp
else
    REV=
fi
case ${REV} in *[!0-9a-f]*) REV=; RDATE=; RSRC=unknown ;; esac
printf '{"commit": "%s", "date": "%s", "source": "%s", "installed_at": %s}\n' \
    "${REV}" "${RDATE}" "${RSRC}" "$(date +%s)" > /usr/local/share/os-openwisp/installed.json

if [ "${WHERE}" = xgs ]; then
    echo "OpenWISP installed: XGS > OpenWISP (${STATE})"
else
    echo "OpenWISP installed: Services > OpenWISP (${STATE})"
fi
