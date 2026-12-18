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
# Run by pkg(8) before the files of os-openwisp are removed. The scripts that take the plugin's clients
# out of Services: FreeRADIUS are packaged files: by post-deinstall they are gone. So they are run here,
# once a read under way has ended (status.py remove waits for it), and said when some may be left. The
# removal leaves /var/db/os-openwisp/removing, so a read cron starts before pkg takes its line away
# does nothing; post-deinstall deletes the directory with it.
#
# pkg runs the old package's pre-deinstall in an upgrade too, where nothing is to go: the clients stay,
# and the new package's reads put them in order. PKG_UPGRADE is set in that case and no other.
if [ -n "${PKG_UPGRADE}" ]; then
	exit 0
fi

if [ -x /usr/local/opnsense/scripts/openwisp/status.py ]; then
	if /usr/local/opnsense/scripts/openwisp/status.py remove 2> /dev/null | grep -q '"left": true'; then
		echo "OpenWISP: its RADIUS clients may not all be taken out - in Services: FreeRADIUS: Clients, delete those named openwisp-"
	fi
fi
