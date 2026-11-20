<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/readme/banner-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/images/readme/banner-light.svg">
  <img src="docs/images/readme/banner-light.svg" alt="os-openwisp - OPNsense linked to the OpenWISP server you run" width="100%">
</picture>

<p align="center">
  <img alt="status: written, not released" src="https://img.shields.io/badge/status-written%2C%20not%20released-lightgrey.svg?style=flat-square">
  <a href="https://github.com/AbdelmonemAwad/os-openwisp/actions/workflows/checks.yml"><img alt="checks on main" src="https://img.shields.io/github/actions/workflow/status/AbdelmonemAwad/os-openwisp/checks.yml?branch=main&amp;style=flat-square&amp;label=checks"></a>
  <a href="LICENSE"><img alt="licence: BSD-2-Clause" src="https://img.shields.io/badge/licence-BSD--2--Clause-blue.svg?style=flat-square"></a>
  <a href="#what-is-tested"><img alt="OPNsense 26.7" src="https://img.shields.io/badge/OPNsense-26.7-d94f00.svg?style=flat-square"></a>
  <a href="https://github.com/AbdelmonemAwad/opnsense-arabic"><img alt="the page in English and in Arabic" src="https://img.shields.io/badge/GUI-English%20%C2%B7%20Arabic-2da44e.svg?style=flat-square"></a>
  <a href="https://github.com/AbdelmonemAwad/os-xgs-npu"><img alt="part of os-xgs-npu" src="https://img.shields.io/badge/part%20of-os--xgs--npu-9a6700.svg?style=flat-square"></a>
</p>

# OpenWISP Connector for OPNsense

The access points of an OpenWISP server you run elsewhere - their health, their configuration's state and the Wi-Fi clients on them - read from its REST API once a minute and shown in OPNsense; and, where asked, the access points made clients of os-freeradius.

> ~~**Planned - nothing here runs yet.** This repository was opened on 2026-11-16 to hold
> OpenWISP Connector as a plugin of its own. No code has been written or moved into it, and there is no
> release.~~
>
> **Written, not released (2026-11-20).** The first part is here: the reading and its page. Off by
> default. It has not been tried against a running OpenWISP server yet, nor on an appliance: what was
> run is under [What is tested](#what-is-tested).

<p align="center"><b>Contents:</b> <a href="#what-it-does">What it does</a> &middot; <a href="#the-server-and-its-account">The server and its account</a> &middot; <a href="#radius-clients">RADIUS clients</a> &middot; <a href="#what-it-does-not-do">What it does not do</a> &middot; <a href="#not-yet-and-why">Not yet, and why</a> &middot; <a href="#what-is-tested">What is tested</a> &middot; <a href="#installation">Installation</a> &middot; <a href="#updates">Updates</a> &middot; <a href="#where-it-fits">Where it fits</a> &middot; <a href="#licence">Licence</a></p>

## What it does

**Services: OpenWISP** (XGS: OpenWISP, order 68, when os-xgs-npu is installed), one page, off by default:

- **the read** - once a minute, from cron, three questions of the server's REST API, each a list in
  pages of 100, its largest page: the organizations the account manages, for their names; the access
  points with their health, from openwisp-monitoring's device list, which carries openwisp-controller's
  fields too; and the Wi-Fi sessions still open, for the clients. Where the server has no monitoring
  module - its list answers 404 - openwisp-controller's own device list instead: the access points
  without health or clients. Each page is asked by its number at the address in Settings; the "next"
  link the server writes is only read as "there is more";
- **what is kept** - the access points and clients of the last read, its time, and the error of the
  last try where it failed, in `/var/db/os-openwisp/state.json`, root's alone (0640). The page reads
  that and never waits on the server. Both device lists carry each device's own key, the secret it
  fetches its configuration with: no record copies it, nor any field not named on the page;
- **the page** - four cards: Server (connected, with the time of the read, or why not), Access points
  (with the healthy ones), Problem or critical, Clients now; quiet lines under them; the Access points
  grid - name, organization, health, configuration and its error, clients, last address and firmware,
  and the management address, model and MAC address to show - the Clients grid - MAC address, vendor,
  access point, SSID, Wi-Fi standard and since, with interface and organization to show - and
  Settings, with **Test connection**;
- **a server that does not answer** - the last read stays on the page with its time, and the Server card
  says why in words: a name not found, a connection refused or not made, no answer in time, a
  certificate not trusted, the token refused (401), no permission (403), no API at the address (404), a
  redirect, another status, an answer that is no JSON or too large. The system log is told once, again
  after an hour, and when the server answers again. Each step of a request is given the seconds in
  Settings (5 by default, 2 to 30), and a read 40 seconds in all; a read keeps 5,000 access points and
  20,000 clients at most, 50 pages a list, and no answer over 8 MiB;
- **one read at a time** - cron's read does not wait for one under way; Apply and the removal do;
- **Test connection** - saves Settings, then asks each list for one item with them, and says what came
  back: the counts, or the error. Nothing is kept.

## The server and its account

- **OpenWISP 24.11 or later** - the device list with health and the Wi-Fi sessions' list came with
  openwisp-monitoring 1.1.0; they and openwisp-controller's device list have not moved since, up to
  OpenWISP 26.09 (phase 0, from their source). The organizations' list was not compared between
  versions.
- **https only, trusted as OPNsense trusts** - the certificate is checked against
  `/usr/local/etc/ssl/cert.pem`, the bundle OPNsense writes every authority of **System: Trust:
  Authorities** into, and its name against the address in Settings. No switch turns that off: the
  authority that signed the server's certificate goes into System: Trust: Authorities, and the address
  carries the name in the certificate. The check is Python's own default for a client, the one requests
  makes on the same Python: from Python 3.13 it holds OpenSSL's strict checks, so a certificate without
  an authority key identifier is refused, as requests refuses it. docker-openwisp makes a self-signed
  certificate unless told otherwise.
- **nothing taken from the environment** - no proxy, and no redirect followed: the token goes to the
  address in Settings and nowhere else.
- **the account** - its API token, sent as `Authorization: Bearer`: an account that manages the
  organizations to show, in a group with permission to view and nothing more, since the plugin only
  reads. The server gives an account its token at `/api/v1/users/token/`. The token is kept in
  config.xml as an UpdateOnlyTextField: never shown, and a save with the field empty keeps it; like
  every secret OPNsense keeps, it travels in configuration backups. Without permission to view the
  organizations, the access points come without their organization's name, and the page says so.

## RADIUS clients

Optional, off by default (Settings, **RADIUS clients**): each access point of the server made a client
(NAS) of **Services: FreeRADIUS** - os-freeradius - with the secret in Settings, so the access points
the server sets up for WPA-Enterprise can authenticate against this firewall. Written through
os-freeradius's own Client model.

- **which clients are the plugin's** - those named `openwisp-` and the access point's name, letters,
  digits, dots, dashes and underscores. The plugin adds, changes and removes those alone; a client of
  the plugin's switched off or given Message-Authenticator by hand stays so.
- **which address** - the access point's last address, where the server last saw it, or its management
  address, the one the server reaches it by (Settings, **Client address**). FreeRADIUS knows a client by
  the address its requests come from: the right one is the address the access points send from to this
  firewall.
- **left out, each said in the grid's RADIUS column** - an address an entry of the owner's already
  covers, the same address or a network holding it (FreeRADIUS refuses two clients with one address,
  and the owner's secret stands); an address of this firewall - what the server sees where the access
  points reach it through this firewall's NAT; a second access point with an address another's client
  has; an access point deactivated in OpenWISP, or without an address.
- **when** - after a read whose answer changes them, at each Apply, and once an hour; a failed read
  changes none. Each change is one configuration save, after which FreeRADIUS is stopped, its
  configuration written again and started where it is on, as os-freeradius's own Apply does it.
- **taken out** - with RADIUS clients off, with the plugin off, and by the removal.
- Without os-freeradius the page says so. The other way round - OPNsense's own logins checked against
  the server's RADIUS - is System: Access: Servers, which needs nothing of this plugin.

## What it does not do

- **nothing on the server is changed** - it asks with GET alone, with an account that may only view;
- **no alert of its own** when an access point goes down: OpenWISP sends its own;
- **no mesh topology** (openwisp-network-topology): the access points, their link and their clients;
- **nothing on the coprocessor** - its requests start on the firewall and stay with the host, and the
  access points' own traffic crosses the firewall like any other. It installs the same on a plain
  OPNsense.

## Not yet, and why

- **a running server** - not tried against one yet: the lab needs an OpenWISP server (docker-openwisp
  26.09.3, its version pinned) and an OpenWrt access point with a radio, which it does not have yet.
  The answers the tests use are shaped after the serializers of openwisp-users 1.3.3,
  openwisp-controller 1.3.3 and openwisp-monitoring 1.3.0 as their source has them, not recorded from a
  server.
- **how soon a change shows** - the server checks each access point every 5 minutes in docker-openwisp's
  defaults, and the monitoring agent on an access point reports every 300 s in its own (their source);
  how long an access point that goes away takes to show here is not measured yet.
- **view permissions alone** - whether they let an account read all three lists is not measured yet.
- **a self-signed certificate imported** into System: Trust: Authorities, docker-openwisp's default -
  not measured yet.
- **RADIUS clients on a firewall** - not tried with os-freeradius yet: the tests run radius.php with
  stand-ins of its model and of OPNsense.
- **hundreds of access points** - not tried.
- **the firewall's networks and VLANs offered to the access points** - said here when the repository
  opened; not in the plan, and it would write to the server with an account allowed to change it.
- **the page in a browser** - not opened yet, in either theme or language.

## What is tested

On 2026-11-20, from this branch, away from an appliance and from any OpenWISP server - the checks, run
under Python 3.14, PHP 8.5 and node 24:

- **the reader** - `tools/test-openwisp.py`, 114 checks, against an HTTPS server on the loopback whose
  certificate comes from an authority made by openssl for the run, answering with `tools/fixtures`
  (every address a documentation one): the settings and the address as the model takes it; each
  request - the token in its header alone, no proxy, a redirect not followed, the certificate checked
  against the bundle alone and its name against the address; every failure by its code; the pages of
  a list asked by their number whatever "next" names, too many pages, an empty page; a read - names of
  the organizations, health, clients counted on each access point, the controller's list without
  monitoring, the organizations not readable - kept 0640 with no device's key in it; a failure keeping
  the last answer beside the error; another server's answer dropped; the system log told once, again
  after an hour, at the end; the page's states; the RADIUS step's timing, and radius.php failing; one
  read at a time; Test; the command line;
- **the RADIUS clients** - `tools/test-radius.php`, 35 checks: the plugin's clients by name, names made
  from an access point's, the addresses a NAS sends from, an entry of the owner's covering an address
  (IPv4 and IPv6), this firewall's addresses, each access point's state in name order, the model put in
  order with the owner's entries untouched; and radius.php with a stand-in of OPNsense: os-freeradius
  absent, a first putting in order, nothing saved when nothing changes, FreeRADIUS put in step as its
  own Apply does, off, no secret, no read yet, a refusal of the model, the secret in no answer;
- **the model** - `tools/test-model.php`, 18 checks: a server and a token while on, a secret while
  RADIUS clients is on, the masks against the reader's own table, the XML in step with the reader;
- **the page's API** - `tools/test-mvc.php`, 15 checks; **the page's script** - `tools/test-page.js`,
  51 checks under node with a stand-in jQuery: the cards in each state, every failure in words, the
  lines, the grids' formatters, markup in a value written as text, Apply, Test, Refresh;
- **the installation** - `tools/test-install.py`, 30 checks in a temporary root: every file laid down
  with its mode and taken away, the menu at XGS 68 or under Services, nothing copied with a syntax
  error, the removal taking the read out of cron and the RADIUS clients out before its scripts go,
  nothing done by the old package in an upgrade;
- **the self-update** - `tools/test-self-update.py`, 45 checks, as os-blocklists has it;
- **the strings** - `tools/check-strings.py`: each of the 118 strings the GUI shows is in
  `source.json`; 36 have their Arabic in opnsense-arabic already, the other 82 wait for it there;
- **the rest** - every installed file removed by the uninstaller (`tools/check-uninstall.sh`), `php -l`,
  `py_compile` and pyflakes, `sh -n`, XML and JSON, nothing private, no Arabic in the code, the copyright
  line; and, by hand, the page kit (kit).

Not tested: anything on an appliance or against a running OpenWISP server (above); the page compiled by
Phalcon's Volt.

## Installation

It is not in the OPNsense plugin repository, so there is no `pkg install os-openwisp`, and there is no
release yet.

**From a checkout** of this repository, on the firewall, as root:

```sh
sh install/install.sh
```

It checks the PHP with `php -l` and the Python with `py_compile` before anything is copied, copies
`src/` onto `/usr/local`, puts the page in the menu (`place-menu.sh`: XGS with os-xgs-npu, Services
without), and tells cron of the read each minute, which asks nothing of any server until OpenWISP is
turned on in Settings with a server and a token. Safe to run again: the settings in config.xml are
kept.

`sh install/uninstall.sh` takes the read out of cron, waits for a read under way, takes the plugin's
clients out of Services: FreeRADIUS, and removes its files, its menu entry and what was read. The
settings stay in config.xml.

**From a package**, once there is a release: `tools/make-package.sh` builds it on a firewall, and
`release.yml` in a FreeBSD virtual machine for each release, as os-blocklists does.

## Updates

As os-blocklists: taken by hand, to this repository's **releases** - from **XGS: Updates**, its
*Plugins* tab, where an os-xgs-npu that lists this plugin is installed, or by running
`/usr/local/opnsense/scripts/openwisp/self-update.py` (`check` to ask). A release is installed only as
its owner signed it (`release.json` and its Ed25519 signature, the public key in `release-keys/`), only
forward, by the `install/install.sh` it carries. No cron entry runs it.

## Where it fits

It is one part of the [os-xgs-npu](https://github.com/AbdelmonemAwad/os-xgs-npu) project, which puts OPNsense on Sophos XGS hardware, and works the way its other plugins do: changes by pull request, a release installed from **XGS: Updates**, its Arabic in [opnsense-arabic](https://github.com/AbdelmonemAwad/opnsense-arabic)'s catalogue. The OpenWISP server runs elsewhere, on a machine of its own; OpenWISP has no FreeBSD port, and nothing of it is needed on the firewall.

## Licence

BSD 2-Clause - see [LICENSE](LICENSE).
