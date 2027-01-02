<picture>
  <source media="(min-width: 641px) and (prefers-color-scheme: dark)" srcset="https://npuforge.org/readme/top/os-openwisp-dark.svg">
  <source media="(min-width: 641px) and (prefers-color-scheme: light)" srcset="https://npuforge.org/readme/top/os-openwisp-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://npuforge.org/readme/top/os-openwisp-narrow-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://npuforge.org/readme/top/os-openwisp-narrow-light.svg">
  <img src="https://npuforge.org/readme/top/os-openwisp-light.svg" alt="os-openwisp - OPNsense linked to the OpenWISP server you run. os-xgs-npu turns two, December 2024 to December 2026. Thank you to everyone who tested, reported and contributed. Happy New Year 2027." width="100%">
</picture>

<p align="center">⚠️ <a href="https://npuforge.org/before-you-install/"><b>Before you install</b></a>: no warranty &middot; official source and licence</p>

<p align="center">
  <a href="https://github.com/AbdelmonemAwad/os-openwisp/releases/latest"><img alt="the newest release" src="https://img.shields.io/github/v/release/AbdelmonemAwad/os-openwisp?sort=semver&amp;style=flat-square&amp;label=release&amp;color=8250df"></a>
  <a href="https://github.com/AbdelmonemAwad/os-openwisp/actions/workflows/checks.yml"><img alt="checks on main" src="https://img.shields.io/github/actions/workflow/status/AbdelmonemAwad/os-openwisp/checks.yml?branch=main&amp;style=flat-square&amp;label=checks"></a>
  <a href="https://www.bestpractices.dev/projects/17982"><img alt="OpenSSF Best Practices" src="https://www.bestpractices.dev/projects/17982/badge"></a>
  <a href="LICENSE"><img alt="licence: BSD-2-Clause" src="https://img.shields.io/badge/licence-BSD--2--Clause-blue.svg?style=flat-square"></a>
  <a href="#what-is-tested"><img alt="OPNsense 26.7" src="https://img.shields.io/badge/OPNsense-26.7-d94f00.svg?style=flat-square"></a>
  <a href="https://github.com/AbdelmonemAwad/opnsense-arabic"><img alt="the page in English and in Arabic" src="https://img.shields.io/badge/GUI-English%20%C2%B7%20Arabic-2da44e.svg?style=flat-square"></a>
  <a href="https://github.com/AbdelmonemAwad/os-xgs-npu"><img alt="part of os-xgs-npu" src="https://img.shields.io/badge/part%20of-os--xgs--npu-9a6700.svg?style=flat-square"></a>
</p>

# OpenWISP Connector for OPNsense

The access points of an OpenWISP server you run elsewhere - their health, their configuration's state and the Wi-Fi clients on them - read from its REST API once a minute and shown in OPNsense; and, where asked, the access points made clients of os-freeradius.

> **1.0.2, the latest (2027-01-02):** *full help* opens the help of the tab again ([its
> notes](https://github.com/AbdelmonemAwad/os-openwisp/releases/tag/v1.0.2)). 1.0.1 (2027-01-01): an
> Arabic page keeps its dates and names whole. 1.0.0, the first release
> (2026-12-29): the reading of an OpenWISP server and its page, and the access points as clients of
> os-freeradius. Off by default. Tried on
> two appliances with a stand-in server on 2026-11-22, against a running OpenWISP server
> (docker-openwisp 26.09.5) from the second XGS 3300 on 2026-11-29, and with os-freeradius on the
> XGS 136 on 2026-12-29, still without an OpenWrt access point: what was run is under
> [What is tested](#what-is-tested).

<p align="center"><b>Contents:</b> <a href="#what-it-does">What it does</a> &middot; <a href="#the-server-and-its-account">The server and its account</a> &middot; <a href="#radius-clients">RADIUS clients</a> &middot; <a href="#what-it-does-not-do">What it does not do</a> &middot; <a href="#not-yet-and-why">Not yet, and why</a> &middot; <a href="#what-is-tested">What is tested</a> &middot; <a href="#installation">Installation</a> &middot; <a href="#updates">Updates</a> &middot; <a href="#where-it-fits">Where it fits</a> &middot; <a href="#licence">Licence</a></p>

<p>
<a href="https://npuforge.org/docs/manual/openwisp/"><picture>
  <source media="(min-width: 641px) and (prefers-color-scheme: dark)" srcset="https://npuforge.org/readme/tour/os-openwisp-dark.svg">
  <source media="(min-width: 641px) and (prefers-color-scheme: light)" srcset="https://npuforge.org/readme/tour/os-openwisp-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="https://npuforge.org/readme/tour/os-openwisp-narrow-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://npuforge.org/readme/tour/os-openwisp-narrow-light.svg">
  <img src="https://npuforge.org/readme/tour/os-openwisp-light.svg" alt="XGS: OpenWISP in OPNsense on an XGS 3300, one tab after the other, and under each page what was measured: 0.08 s for the list of access points from a running OpenWISP server; 1 minute at most until a client the OpenWISP server knows of has its row here; 2.75 s until the page said that the server’s API had stopped; the last list stays, with its time. The access points shown are made up." width="100%">
</picture></a>
</p>

**Its page** on the second XGS 3300, one tab after the other, and under each what was measured. The access points and
their clients here are made up; the times were measured with a running OpenWISP server. What each part of it does,
step by step: [the user guide](https://npuforge.org/docs/manual/openwisp/).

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
  last try where it failed, in `/var/db/os-openwisp/state.json`, root's alone (0600). The page reads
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
  after an hour, and when the server answers again. Each wait of a request is given the seconds in
  Settings (5 by default, 2 to 30), and a read 40 seconds in all however slowly the server sends - the
  body is read a wait at a time, and a wall clock of 42 seconds cuts the whole read, its connections,
  handshakes and headers included; a name lookup is bounded by the system resolver's own timeouts.
  A read keeps 5,000 access points and 20,000 clients at most - a longer list is kept cut there and
  said, not failed; whether the 250 pages that takes fit in 40 seconds is not measured yet (300
  access points, 5 requests, were read in 0.73 s on an appliance) - and no
  answer over 8 MiB. A session that opens between two pages of the list is kept once;
- **one read at a time** - cron's read does not wait for one under way. Apply waits 30 seconds for it;
  should it still be under way, the next minute's read does what Apply would have done, and the page
  says so. The removal waits 90 seconds;
- **Test connection** - saves the server, the token and the timeout alone, then asks each list for one
  item with them, and says what came back: the counts, or the error. Nothing is kept. Enable and RADIUS
  clients are put in force by Apply; while OpenWISP is on, a server saved by Test is read from the next
  minute.

## The server and its account

- **OpenWISP 24.11 or later** - the device list with health and the Wi-Fi sessions' list came with
  openwisp-monitoring 1.1.0; they and openwisp-controller's device list have not moved since, up to
  OpenWISP 26.09 (read in their source). The organizations' list was not compared between
  versions. Read in the lab from docker-openwisp 26.09.5 (openwisp-controller 1.3.3,
  openwisp-monitoring 1.3.0) on 2026-11-29; no older server was tried.
- **https only, trusted as OPNsense trusts** - the certificate is checked against
  `/usr/local/etc/ssl/cert.pem`, the bundle OPNsense writes every authority of **System: Trust:
  Authorities** into, and its name against the address in Settings. No switch turns that off: the root
  authority of the server's chain goes into System: Trust: Authorities - its bundle holds intermediate
  ones only where System: Trust is set to store them, so the server sends its intermediate with its
  certificate - and the address carries the name in the certificate. The check is Python's own default
  for a client, the one requests makes on the same Python: from Python 3.13 it holds OpenSSL's strict
  checks, so a certificate an authority signed without an authority key identifier is refused
  ("Missing Authority Key Identifier"), as requests refuses it. A self-signed certificate imported into
  System: Trust: Authorities is taken as it is, CA:TRUE or CA:FALSE alike. Both measured on an
  appliance (OPNsense 26.7, Python 3.13, OpenSSL 3.5).
- **the name in subjectAltName** - Python reads the name or address from the certificate's
  subjectAltName alone, never from its subject's CN: a certificate without subjectAltName is refused
  whatever it names ("Hostname mismatch" or "IP address mismatch" on the page). docker-openwisp's own
  self-signed certificates, made where no other is given, have `/CN=OpenWISP` and no subjectAltName
  (its `images/common/utils.sh`): the plugin cannot read a server that uses them. Give the server a
  certificate whose subjectAltName holds the name or address in Settings - one of an authority, or a
  self-signed one made with it - and import its root, or the self-signed certificate itself, into
  System: Trust: Authorities.
- **nothing taken from the environment** - no proxy, and no redirect followed: the token goes to the
  address in Settings and nowhere else. A firewall that reaches the server only through a proxy cannot
  use it.
- **the account** - its API token, sent as `Authorization: Bearer`: an account that manages the
  organizations to show, in a group with permission to view and nothing more, since the plugin only
  reads. On docker-openwisp 26.09.5, a manager of the organization in a group with the 40 view
  permissions of its 8 applications, and no other, read the device lists of both modules, the Wi-Fi
  sessions and the organizations. The server gives an account its token at `/api/v1/users/token/`. The token is kept in
  config.xml as an UpdateOnlyTextField: never shown, and a save with the field empty keeps it; like
  every secret OPNsense keeps, it travels in configuration backups. The field cannot be emptied from
  the page, as no UpdateOnlyTextField of OPNsense can: a token no longer wanted is revoked on the
  server. Without permission to view the organizations, the access points come without their
  organization's name, and the page says so.

## RADIUS clients

Optional, off by default (Settings, **RADIUS clients**): each access point of the server made a client
(NAS) of **Services: FreeRADIUS** - os-freeradius - with the secret in Settings, so the access points
the server sets up for WPA-Enterprise can authenticate against this firewall. Written through
os-freeradius's own Client model.

- **which clients are the plugin's** - those it made: their uuids are kept in its own settings, in
  config.xml and its backups, and their names are `openwisp-` and the access point's name, letters,
  digits, dots, dashes and underscores. The plugin adds, changes and removes those alone. A client of
  yours is never touched, whatever its name: one named `openwisp-...` is left as it is, named on the
  page, and the plugin gives its own another name. A client of the plugin's switched off, or its
  Message-Authenticator changed, by hand stays so.
- **Message-Authenticator** - new clients ask for it: every EAP request carries one (RFC 3579), so
  WPA-Enterprise is not affected, and asking for it closes the attack named BlastRADIUS
  (CVE-2024-3596). Not measured yet with an access point; an access point that sends RADIUS without
  EAP needs it switched off on its client in Services: FreeRADIUS.
- **which address** - the access point's last address, where the server last saw it, or its management
  address, the one the server reaches it by (Settings, **Client address**). FreeRADIUS knows a client by
  the address its requests come from: the right one is the address the access points send from to this
  firewall.
- **left out, each said in the grid's RADIUS column** - an address an entry of the owner's already
  covers, the same address or a network holding it (FreeRADIUS refuses two clients with one address,
  and the owner's secret stands); an address of this firewall - what the server sees where the access
  points reach it through this firewall's NAT; a second access point with an address another's client
  has; an access point deactivated in OpenWISP, or without an address.
- **when** - from the last answer that worked: when the server's answer changes them, ten minutes after
  the last putting in order at the soonest, so an address that keeps changing costs a save and a restart
  in ten minutes at most; within a minute when this side changes - an entry of yours in Services:
  FreeRADIUS, FreeRADIUS switched on or off, os-freeradius installed - even while the server does not
  answer; at each Apply; and once an hour. Each change is one configuration save - a backup, which at the
  limit of backups takes the oldest - after which FreeRADIUS is stopped, its configuration written again
  and started where it is on, as os-freeradius's own Apply does it; the page says when FreeRADIUS is not
  running after it. Where its configuration could not be written, FreeRADIUS goes on with the clients it
  has; the page and the system log say so, and it is tried again every hour and at each Apply. The
  configuration is locked while the plugin changes it, as OPNsense's own pages lock it.
- **not followed blindly** - a client whose access point the server's answer no longer has (an account
  taken out of an organization's managers, an organization deactivated) is kept until it has been
  missing for an hour of reads that work, and while the answer's list of access points is cut short;
  when more than half of the plugin's clients would go, none does. The page says how many are kept and
  why; **Apply** follows the answer as it is. An access point still in the answer but deactivated in
  OpenWISP, or one whose address an entry of yours now covers, loses its client at once, whatever the
  count.
- **an entry of your own for an access point** - FreeRADIUS refuses two clients with one address, and
  does not start with them. Add yours switched off and save it; within a minute the plugin takes its
  own out (the RADIUS column says "covered by your client"); then switch yours on and press Apply in
  Services: FreeRADIUS.
- **the secret** - 8 to 128 characters, without a space, a double quote, a dollar sign or a backslash:
  os-freeradius writes it into clients.conf between double quotes as it is, and FreeRADIUS reads `${`
  there as a reference.
- **left as they are** - while the [self-check](#self-check) has the RADIUS clients switched off: no
  client is added, changed or taken out, not by Apply either, nor when RADIUS clients is turned off. The
  page says so and what the check found; what waited is done by the first read after a check that passes.
- **taken out** - with RADIUS clients off, with the plugin off, and by the removal, which says so when
  some may be left: it could not have the lock, os-freeradius refused the change, the self-check had them
  switched off, or os-freeradius is not installed and config.xml still holds them. Clients of the
  plugin's that come back while RADIUS clients is off, with a configuration restored or os-freeradius
  installed again, are taken out within the hour.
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

- **an access point** - no OpenWrt access point with a radio is registered with the lab's OpenWISP
  server yet. The devices read on 2026-11-29 were made on the server with nothing behind them: their
  health stayed unknown and they had no clients, so health, configuration state and the clients grid
  have been read from the repository's fixtures only. The fixtures are shaped after the serializers of
  openwisp-users 1.3.3, openwisp-controller 1.3.3 and openwisp-monitoring 1.3.0 as their source has
  them.
- **how soon a change shows** - the server checks each access point every 5 minutes in docker-openwisp's
  defaults, and the monitoring agent on an access point reports every 300 s in its own (their source);
  how long an access point that goes away takes to show here is not measured yet: it needs the access
  point.
- **docker-openwisp with a certificate of its own** - not tried against a running server: its own
  self-signed certificates carry no subjectAltName and are refused (above). The lab server was given a
  certificate of a lab authority instead.
- **an access point that asks FreeRADIUS** - the clients were written into a real os-freeradius on
  2026-12-29 (below), and nobody asked it anything: how soon FreeRADIUS answers after its restart, and
  whether an access point's requests carry Message-Authenticator, are not measured yet.
- **thousands of access points** - 300 were read (below); whether a read of 5,000, the list's bound,
  fits in its 40 seconds is not measured yet.
- **high availability** - not tried: the plugin offers System: High Availability no section to
  synchronise, so a second firewall keeps its own settings, and both would write their own clients.
- **the firewall's networks and VLANs offered to the access points** - it would write to the server, with
  an account allowed to change it.
- **a plain OPNsense** - not installed on one yet; only on the two appliances below.

## What is tested

**Away from an appliance** - the checks, run on 2026-12-28 under Python 3.14, PHP 8.5 and node 24 (first
written on 2026-11-20):

- **the reader** - `tools/test-openwisp.py`, 178 checks, against an HTTPS server on the loopback whose
  certificate comes from an authority made by openssl for the run, answering with `tools/fixtures` (every
  address a documentation one): the settings and the address as the model takes it, and os-freeradius's
  sections as config.xml holds them; each request - the token in its header alone, no proxy, a redirect
  not followed, the certificate checked against the bundle alone and its name against the address; every
  failure by its code, one there is no code for in its own words; a server that sends its answer a byte at
  a time, its body and its headers, cut at the deadline and by the wall clock; the pages of a list asked
  by their number whatever "next" names, a list longer than its bound kept cut and said, an empty page; a
  read - names of the organizations, health, clients counted on each access point and each kept once
  however the list moved between its pages, the controller's list without monitoring, the organizations
  not readable - kept 0600 with no device's key in it; a failure keeping the last answer beside the error;
  another server's answer dropped; the system log told once, again after an hour, at the end; the page's
  states, config.xml not read among them; when the RADIUS clients are put in order - this side's changes
  at once, the server's ten minutes after the last at the soonest, a held client's hour, the hour from the
  last answer whatever the read gave, the self-check's hold at once, its beginning and its end - and when
  they are taken out, by config.xml too, once an hour at the most; radius.php late holding the lock,
  radius.php failing, and what it could not do in the system log; one read at a time, an Apply that found
  one under way done by the next read; the removal's mark and answer; Test; the command line;
- **the RADIUS clients** - `tools/test-radius.php`, 88 checks: the plugin's clients by the uuids it kept
  and their name, the owner's `openwisp-` entries left and their names never taken, names made from an
  access point's, the addresses a NAS sends from, an entry of the owner's covering an address (IPv4 and
  IPv6), this firewall's addresses, each access point's state in name order, the model put in order with
  the owner's entries untouched and new clients asking for Message-Authenticator; the brake - a missing
  access point's client kept an hour, longer while the list is cut short, none going when more than half
  would, a successor not counted, the owner's acts not counted, Apply forcing; and radius.php with a
  stand-in of OPNsense: os-freeradius absent, the configuration locked before it is read, a first putting
  in order and its list, nothing saved when nothing changes, FreeRADIUS put in step as its own Apply does
  and asked whether it runs, again until it does, its configuration not written and given to it by a later
  run, held by the self-check - nothing locked, read, saved or asked - an empty answer, one access point
  missing then gone, one deactivated, the owner's entry added at an access point's address, off, no
  secret, no read yet, a refusal of the model or of the plugin's own settings, the secret in no answer;
- **the model** - `tools/test-model.php`, 20 checks: a server and a token while on, a secret while
  RADIUS clients is on, the masks against the reader's own table - the secret without a dollar sign -
  the list of the plugin's clients never on the form, the XML in step with the reader;
- **the page's API** - `tools/test-mvc.php`, 20 checks, Test's save of the connection alone among
  them; **the page's script** - `tools/test-page.js`, 84 checks under node with a stand-in jQuery: the
  cards in each state, every failure in words, the lines - a read under way at Apply, the RADIUS
  line's every sentence - the grids' formatters and their empty lines, the tabs and their panes,
  markup in a value written as text, Apply, Test, Refresh;
- **the installation** - `tools/test-install.py`, 35 checks in a temporary root: every file laid down
  with its mode and taken away, the menu at XGS 68 or under Services, nothing copied with a syntax
  error, the self-check started after it, the removal ending one still waiting, taking the read out of
  cron and the RADIUS clients out before its scripts go and saying when some may be left, a stale
  removal's mark taken away, nothing done by the old package in an upgrade;
- **how a release is laid down** - `tools/test-copy-files.py`, 41 checks: each file whole, by a rename, and
  none of them where the disk has no room for all or something else is in a file's place; the release keys
  it holds and no other; and what the package's removal takes of a release installed over it;
- **the self-check** - `tools/test-selfcheck.py`, 25 checks: the RADIUS clients' part passing on
  os-freeradius's models and actions as its 1.10.3 has them, failing with a field, an action or the
  template gone, and passing where os-freeradius is not installed; when the part is in use; radius.php and
  the page by its record; and `tools/test-selfcheck-core.py`, 347 checks of the self-check's common part,
  written here by os-xgs-npu's kit;
- **the self-update** - `tools/test-self-update.py`, 71 checks, as os-blocklists has it, and a
  repository with no release said as none, not as a failure;
- **the strings** - `tools/check-strings.py`: each of the 139 strings the GUI shows (page 113, form
  14, model 6, menu 2, ACL 2, PHP 9) is in `source.json`, and each has its Arabic in opnsense-arabic;
- **the rest** - every installed file removed by the uninstaller (`tools/check-uninstall.sh`), `php -l`,
  `py_compile` and pyflakes, `sh -n`, XML and JSON, nothing private, no Arabic in the code, the copyright
  line; and, by hand, the page kit (kit).

**On two appliances, with a stand-in server** - 2026-11-22, the XGS 136 (from 01:16 UTC) and the second
XGS 3300 (08:46 to 09:13 UTC), both OPNsense 26.7.9_1 with Python 3.13 and OpenSSL 3.5, the plugin
installed from `git archive` of this branch by `install/install.sh`. The server was a stand-in on the
appliance's loopback that served `tools/fixtures` over HTTPS: 15 points passed on the XGS 136 and 17 on
the XGS 3300, one of them after a fix of this README; each box was put back as it was found.

- the installation in 3 s, 23 files, no package added; the menu at XGS 68; both Volt templates
  compiled by the appliance's Phalcon and passing `php -l`; the 4 classes loaded;
- 27 and 28 cases of the settings refused or taken as the model says, nothing saved;
- Test connection: a name not found (6 to 7 s at a timeout of 5, the resolver's own bound), a
  connection refused (0 s), no answer (2 to 3 s at a timeout of 2), a certificate whose name does not match,
  a chain not trusted ("unable to get local issuer certificate") and, once the lab authority was in
  System: Trust (`cert.pem` 118 to 119 certificates), ok; 401, 403, 404, a redirect not followed, an
  answer that is no JSON, one of 9 MiB, no monitoring module, the organizations refused, a slow server -
  each said by its code; a Bearer header on each request, and the token in no answer;
- certificates under OpenSSL's strict checks: a self-signed one imported into System: Trust taken,
  CA:TRUE or CA:FALSE; one an authority signed without an authority key identifier refused ("Missing
  Authority Key Identifier"); one with a CN and no subjectAltName refused ("IP address mismatch");
- Enable and Apply: connected, 4 access points, 3 clients; `state.json` 0600 with no device key and no
  token; cron's read each minute; the server stopped - the last read kept, the error in words, one line
  in the system log over three failing reads, "answers again: 4 access points, 3 clients" when it came
  back, the page's summary answering in 0 to 1 s meanwhile;
- Apply while cron's read was under way: it waited 30 s and said the next read does it;
- RADIUS clients on without os-freeradius: the page says it is absent, Apply saves nothing, the secret
  in no answer;
- off: no request to the server in the minute after, `state.json` removed; the removal during a read
  waited for it (9 s), left no file, no cron line and no menu entry, the settings kept; installed again
  over the kept settings, it read again.

**Against a running OpenWISP server** - 2026-11-29, 20:00 to 20:20 UTC, from the second XGS 3300
(OPNsense 26.7.9_1): a lab server running docker-openwisp 26.09.5 (Django 5.2.19, openwisp-controller
1.3.3, openwisp-monitoring 1.3.0, openwisp-network-topology 1.3.1) with a certificate from a lab
authority; the plugin installed from `git archive` by `install/install.sh` (3 s, 23 files); an account
made for the run as a manager of the organization, in a group with the 40 view permissions of 8
applications and no other; access points made on the server as devices, with no access point behind
them. Each step passed, and the appliance and the server were put back as they were found.

- **the API itself** (asked with curl from the appliance) - without a token, 401 in 0.015 s; with the
  view-only token, 200 from the device lists of openwisp-controller (813 bytes, 0.083 s) and
  openwisp-monitoring (881 bytes, 0.119 s), the Wi-Fi sessions (52 bytes, 0.079 s) and the topology
  list (483 bytes, 0.087 s), and one device's detail (459 bytes, 0.144 s); each device's own `key` is in
  both device lists, as the plugin expects, and is kept by none of its files;
- **the chain** - without the lab authority in System: Trust, curl and Test connection both refused it,
  "unable to get local issuer certificate", the token in no answer; with it (`cert.pem` 118 to 119),
  Test said ok: 2 access points, 0 clients, 1 organization, monitoring present;
- **the read** - Enable and Apply: connected, 2 access points, health unknown, the organization's name
  read, in 0.29 s; cron's read in 0.24 s; neither the token nor a device's key in any answer of the
  page, any file of `/var/db/os-openwisp` or the system log;
- **the server down** - its API container stopped: the plugin's reads failed with "HTTP 502" in 2.75 s,
  the 2 access points kept with their time, one line in the system log over two reads, the page's
  summary answering in 0 s; curl's own calls ended by 5.06 s at a 5 s limit. Started again: the next read
  connected and the system log said "the OpenWISP server answers again: 2 access points, 0 clients";
- **300 access points** - Apply read them in 0.73 s (0.94 s in all), 5 requests, the list not cut; the
  next cron read in 0.50 s; 300 rows with 300 distinct ids, as the server counts them in both device
  lists; `state.json` 89,650 bytes; the page's two calls answered in 0.16 s (620 and 107,747 bytes);
  none of the 300 device keys nor the token in any answer, file or log. With the devices removed, the
  next read showed none;
- **RADIUS clients on** without os-freeradius, against 2 real rows: the page says it is absent, Apply
  saves nothing in config.xml, the RADIUS column empty, the secret in no answer, file or log;
- **off** - no read in the 150 s after, `state.json` removed, and the server's own access log shows no
  request from the firewall after it; the removal took 2 s and left no file of the plugin;
- **the self-update** - on 2026-11-30, with this branch's tip installed the same way, a check said
  "no release is published yet" (status `none`, exit 0) in 0.22 to 0.81 s.

**With os-freeradius** - 2026-12-29, 07:47 to 08:02 UTC, on the XGS 136 (OPNsense 26.7.11, os-freeradius
1.10.3, FreeRADIUS 3.2.10), the server a stand-in on the loopback that served `tools/fixtures`: four access
points, three with an address. FreeRADIUS had one client of the owner's own. The plugin was installed by
`install/install.sh`, first as it was before this change and then with it, and the appliance was put back
as it was found.

- **RADIUS clients on, Apply** - the three access points in FreeRADIUS's `clients.conf` beside the owner's
  client, and FreeRADIUS running with them;
- **a configuration that cannot be written** (os-freeradius's template taken away) while an access point's
  address changes - said as failed with configd's answer, once in the system log; FreeRADIUS running with
  the clients it had; the template back, the next Apply gave it the address. Before this change it was said
  as done, both times, and FreeRADIUS never got the address;
- **the self-check** - five checks, none failed, with os-freeradius and without it. With the template gone
  it switched RADIUS clients off; within the minute the page said so and why, and no Apply changed a client.
  With the template back what had waited was done within the minute;
- **clients that came back** with a restored configuration while RADIUS clients was off - taken out by the
  next look an hour after the last (that hour brought forward by hand), the owner's client left. Before this
  change they stayed;
- **a server's name with an empty part** - Test connection answers with it, and the page says that the name
  could not be resolved. Before this change the first answered nothing and the page went on waiting;
- **the removal** during such a hold, and with os-freeradius not installed - it says that clients may be left
  and where to delete them; no process, cron line, hook or folder of the plugin stayed;
- **the page** - each tab opened in English and in Arabic, nothing in the browser's console.

**How the page looks**, on the second XGS 3300 on 2027-01-01: each tab looked at with six made-up access points, on a
wide screen and at a phone's width, in the light and the dark theme, in English and in Arabic. The pictures of it here
and in the user guide are from there.

Not tested: an OpenWrt access point (health, configuration state, clients, how soon a change shows,
Message-Authenticator); the XGS 136 against the running server; and a plain OPNsense.

## Installation

It is not in the OPNsense plugin repository, so there is no `pkg install os-openwisp`. Its releases,
each with its package, are under [Releases](https://github.com/AbdelmonemAwad/os-openwisp/releases).

**From a checkout** of this repository, on the firewall, as root:

```sh
sh install/install.sh
```

It checks the PHP with `php -l` and the Python with `py_compile` before anything is copied, copies
`src/` onto `/usr/local`, puts the page in the menu (`place-menu.sh`: XGS with os-xgs-npu, Services
without), and tells cron of the read each minute, which asks nothing of any server until OpenWISP is
turned on in Settings with a server and a token. Safe to run again: the settings in config.xml are
kept, and where the disk has no room for the new files, the ones before stay as they were.

`sh install/uninstall.sh` takes the read out of cron, waits for a read under way, takes the plugin's
clients out of Services: FreeRADIUS, and removes its files, its menu entry, its self-check's record and
what was read. The settings stay in config.xml.

**From a package**, attached to each release: `tools/make-package.sh` builds it on a firewall, and
`release.yml` in a FreeBSD virtual machine for each release, as os-blocklists does.

## Updates

As os-blocklists: taken by hand, to this repository's **releases** - from **XGS: Updates**, its
*Plugins* tab, where an os-xgs-npu that lists this plugin is installed (0.2.0-alpha.2 or later), or by running
`/usr/local/opnsense/scripts/openwisp/self-update.py` (`check` to ask). A release is installed only as
signed with the project's release key (`release.json` and its Ed25519 signature, the public key in
`release-keys/`), only forward, by the `install/install.sh` it carries. No cron entry runs it. Where no
release is published, a check says "no release is published yet" (status `none`), not a failure.

## Where it fits

It is one part of the [os-xgs-npu](https://github.com/AbdelmonemAwad/os-xgs-npu) project, which puts OPNsense on Sophos XGS hardware, and works the way its other plugins do: changes by pull request, a release installed from **XGS: Updates**, its Arabic in [opnsense-arabic](https://github.com/AbdelmonemAwad/opnsense-arabic)'s catalogue. The OpenWISP server runs elsewhere, on a machine of its own; OpenWISP has no FreeBSD port, and nothing of it is needed on the firewall.

<!-- selfcheck: begin - written by os-xgs-npu's tools/selfcheck/generate.py from selfcheck.json -->

## Self-check

At boot, after every update of OPNsense and after every install or update of the plugin, OpenWISP looks at
what it relies on in OPNsense as it is on this firewall now: the files, classes, methods, configd actions and
templates its `contract.json` names, and what its own checks read (`configctl openwisp selfcheck` runs it by
hand). Where something of a part no longer holds, that part alone is switched off - the rest of the plugin
and the traffic go on - and OPNsense's status, the bell in its header, names it, where it is in use, until a
later check passes again: within the hour, at the next boot or after the next update. Each part in use that is
switched off is an error line in the system log under `os-openwisp`, which os-xgs-npu's problem reporter sends,
keeps or leaves as its owner chose.

| Part | Switched off | What it looks at |
|---|---|---|
| RADIUS clients | FreeRADIUS is left as it is: no client is added, changed or taken out by the plugin. The access points are still read and shown. | Where os-freeradius is installed: its client model still holding the fields the plugin sets (enabled, name, secret, ip), its general settings the switch that says whether FreeRADIUS is on, and its template and configd actions the plugin goes through. Without os-freeradius there is nothing to look at, and that is no fault. |

Also looked at, each a warning in the system log that switches nothing off: what else the plugin uses of
OPNsense's, and its own files, the minute's cron entry and the scripts it runs among them (`own-files`).

What cannot be looked at for a while - a library of PHP's or Python's left out in the middle of an
update, the firewall short of memory or room - is no failure: every part stays as it is, on or off,
a line in the system log says so, and the next hour looks again. What still fails after three hours of that,
with the library still left out, has failed.

The self-checks of all the plugins installed look one after another, so that they do not load the firewall
together; one that has waited half an hour for its turn looks all the same. The record of the
last one is `/var/db/os-openwisp/selfcheck.json`. It cannot see what no file and no command shows: how OPNsense
behaves with real traffic.

<!-- selfcheck: end -->

## Licence

BSD 2-Clause - see [LICENSE](LICENSE).
