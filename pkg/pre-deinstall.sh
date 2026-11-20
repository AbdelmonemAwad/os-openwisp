#!/bin/sh
# Copyright (C) 2026 Abdelmonem Awad <eg2@live.com>. BSD 2-Clause License.
#
# Run by pkg(8) before the files of os-openwisp are removed. The scripts that take the plugin's clients
# out of Services: FreeRADIUS are packaged files: by post-deinstall they are gone. So they are run here,
# once a read under way has ended (status.py remove waits for it).
#
# pkg runs the old package's pre-deinstall in an upgrade too, where nothing is to go: the clients stay,
# and the new package's reads put them in order. PKG_UPGRADE is set in that case and no other.
if [ -n "${PKG_UPGRADE}" ]; then
	exit 0
fi

if [ -x /usr/local/opnsense/scripts/openwisp/status.py ]; then
	/usr/local/opnsense/scripts/openwisp/status.py remove > /dev/null 2>&1 || true
fi
