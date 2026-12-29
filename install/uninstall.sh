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
# Remove the OpenWISP plugin: its read each minute, its clients in Services: FreeRADIUS where Settings had
# RADIUS clients on, its files, its place in the menu, the page as PHP compiled it, and its state in
# /var/db/os-openwisp - what was read of the server. Nothing of it runs between its reads, and a read under
# way is waited for. Kept: the settings in config.xml, as every OPNsense plugin keeps them.

# selfcheck: begin - written by os-xgs-npu's tools/selfcheck/generate.py from selfcheck.json
# The self-check (selfcheck.py): a run still going stopped, and its hooks, its hourly look and its line in
# OPNsense's status removed by their own names. The bracket keeps the pattern from matching a shell that
# carries this text.
/bin/pkill -f '/usr/local/opnsense/scripts/[o]penwisp/selfcheck' 2> /dev/null || true
rm -f /usr/local/etc/rc.syshook.d/start/50-openwisp-selfcheck \
    /usr/local/etc/rc.syshook.d/update/50-openwisp-selfcheck \
    /usr/local/etc/cron.d/openwisp-selfcheck \
    /usr/local/opnsense/mvc/app/library/OPNsense/System/Status/OpenWispSelfCheckStatus.php
# pkg keeps a file it finds in the place of one of its own as <name>.pkgsave, and cron and OPNsense's hooks run
# whatever lies in their folders: such a copy of a file of the plugin's is taken away.
rm -f /usr/local/etc/cron.d/openwisp.pkgsave \
    /usr/local/etc/cron.d/openwisp-selfcheck.pkgsave \
    /usr/local/etc/rc.syshook.d/start/50-openwisp-selfcheck.pkgsave \
    /usr/local/etc/rc.syshook.d/update/50-openwisp-selfcheck.pkgsave
# selfcheck: end

# the read each minute first, so none starts; then, once a read under way has ended, the plugin's
# RADIUS clients taken out and what was read taken away, while the scripts that do it are there - and
# said when some may be left: status.py remove answers "left": true then
rm -f /usr/local/etc/cron.d/openwisp
configctl cron restart > /dev/null 2>&1 || true
if [ -x /usr/local/opnsense/scripts/openwisp/status.py ]; then
    if /usr/local/opnsense/scripts/openwisp/status.py remove 2> /dev/null | grep -q '"left": true'; then
        echo "OpenWISP: its RADIUS clients may not all be taken out - in Services: FreeRADIUS: Clients, delete those named openwisp-"
    fi
fi

# the actions, then everything else src/ lays down
rm -f /usr/local/opnsense/service/conf/actions.d/actions_openwisp.conf
rm -rf /usr/local/opnsense/scripts/openwisp
# the menu file place-menu.sh wrote, which is not one of src/'s files
rm -f /usr/local/opnsense/mvc/app/models/OPNsense/OpenWISP/Menu/Menu.xml
rmdir /usr/local/opnsense/mvc/app/models/OPNsense/OpenWISP/Menu 2>/dev/null || true
rm -rf /usr/local/opnsense/mvc/app/models/OPNsense/OpenWISP
rm -rf /usr/local/opnsense/mvc/app/controllers/OPNsense/OpenWISP
rm -rf /usr/local/opnsense/mvc/app/views/OPNsense/OpenWISP
rm -rf /usr/local/opnsense/mvc/app/library/OPNsense/OpenWISP
rm -rf /usr/local/share/os-openwisp
rm -rf /var/db/os-openwisp
service configd restart > /dev/null
# PHP keeps them in its own temporary directory on 26.7 (/var/lib/php/tmp); /tmp is where they were.
# And the page as PHP compiled it.
rm -f /var/lib/php/tmp/opnsense_menu_cache.xml /var/lib/php/tmp/opnsense_acl_cache.json \
    /tmp/opnsense_menu_cache.xml /tmp/opnsense_acl_cache.json
find /var/lib/php/cache -maxdepth 1 -iname '*_views_opnsense_openwisp_*' -delete 2> /dev/null || true

echo "OpenWISP removed; its settings stay in config.xml"
