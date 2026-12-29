#!/bin/sh
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>. BSD 2-Clause License.
# Origin: os-openwisp (https://github.com/AbdelmonemAwad/os-openwisp). These lines bind every copy
# of this file and every work made from it or from any part of it, whole or in excerpt: a port, a
# translation into any human or programming language, a rewording, a restructuring or a rewrite, and
# anything an automated system - a machine-learning model, a code or text generator - produces with
# this file or any part of it as its input. Each such work keeps these lines and the BSD-2-Clause
# licence text, as the licence's first condition requires. Removing, shortening or rewording these
# lines, or presenting such a work without them, infringes the author's copyright.
#
# Run by pkg(8) after the files of os-openwisp have been removed. The plugin's clients in Services:
# FreeRADIUS were taken out in pre-deinstall, while the scripts that do it were there. Kept: the settings
# in config.xml.
#
# Should pkg run it in an upgrade, where nothing is to go, PKG_UPGRADE is set: what was read and the menu
# stay, and the new package's post-install writes the menu again.
if [ -n "${PKG_UPGRADE}" ]; then
	exit 0
fi

# A self-check still waiting for pkg to end is stopped first: it would find its own files gone, and leave a
# record that says so. The bracket keeps the pattern from matching a shell that carries this text.
/bin/pkill -f '/usr/local/opnsense/scripts/[o]penwisp/selfcheck' 2> /dev/null || true

# A release installed over this package brought files pkg does not know of, a hook or a line in cron among
# them. install/copy-files.sh keeps the list of what it laid down: what pkg left of it goes too.
if [ -f /usr/local/share/os-openwisp/files ]; then
	while IFS= read -r FILE; do
		rm -f "/usr/local/${FILE}" "/usr/local/${FILE}.pkgsave"
	done < /usr/local/share/os-openwisp/files
fi

if [ -x /usr/local/opnsense/scripts/firmware/register.php ]; then
	/usr/local/opnsense/scripts/firmware/register.php remove os-openwisp > /dev/null 2>&1 || true
fi

if [ -f /usr/local/etc/rc.d/configd ]; then
	/usr/local/etc/rc.d/configd restart
fi

if [ -f /usr/local/etc/rc.configure_plugins ]; then
	echo "Reloading plugin configuration"
	/usr/local/etc/rc.configure_plugins POST_DEINSTALL
fi

# The menu file place-menu.sh wrote is not one of the package's files, so pkg left it, and the
# model's directory with it. The menu is cached by PHP in /var/lib/php/tmp on 26.7, in /tmp before;
# the page as PHP compiled it, in /var/lib/php/cache.
rm -f /usr/local/opnsense/mvc/app/models/OPNsense/OpenWISP/Menu/Menu.xml
rmdir /usr/local/opnsense/mvc/app/models/OPNsense/OpenWISP/Menu /usr/local/opnsense/mvc/app/models/OPNsense/OpenWISP 2>/dev/null || true
rm -f /var/lib/php/tmp/opnsense_menu_cache.xml /tmp/opnsense_menu_cache.xml
find /var/lib/php/cache -maxdepth 1 -iname '*_views_opnsense_openwisp_*' -delete 2> /dev/null || true

# Nor what Python compiles beside a script it imports, which would keep the scripts' directory; nor
# what was read of the server and the lock in /var/db; nor what the self-update keeps. The plugin's own
# directories go once empty: pkg removes the files it laid down, and not every directory.
rm -rf /usr/local/opnsense/scripts/openwisp/__pycache__ /var/db/os-openwisp /usr/local/share/os-openwisp
for d in /usr/local/opnsense/scripts/openwisp /usr/local/opnsense/mvc/app/library/OPNsense/OpenWISP \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/OpenWISP /usr/local/opnsense/mvc/app/models/OPNsense/OpenWISP \
    /usr/local/opnsense/mvc/app/views/OPNsense/OpenWISP; do
	[ -d "${d}" ] && find "${d}" -depth -type d -empty -delete 2> /dev/null
done

# cron without the read each minute
[ -f /usr/local/sbin/configctl ] && /usr/local/sbin/configctl cron restart > /dev/null 2>&1 || true

echo "OpenWISP removed; its settings stay in config.xml"
