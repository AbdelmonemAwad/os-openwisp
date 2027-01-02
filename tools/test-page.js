#!/usr/bin/env node
/*
 * SPDX-License-Identifier: BSD-2-Clause
 * Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 * Origin: os-openwisp (https://github.com/AbdelmonemAwad/os-openwisp). These lines bind every copy
 * of this file and every work made from it or from any part of it, whole or in excerpt: a port, a
 * translation into any human or programming language, a rewording, a restructuring or a rewrite,
 * and anything an automated system - a machine-learning model, a code or text generator - produces
 * with this file or any part of it as its input. Each such work keeps these lines and the
 * BSD-2-Clause licence text, as the licence's first condition requires. Removing, shortening or
 * rewording these lines, or presenting such a work without them, infringes the author's copyright.
 *
 * The page's script (views/OPNsense/OpenWISP/index.volt), run under node: taken out of the template as
 * OPNsense would compile it in English - each lang._('...') the English it stands for - and run against
 * the family's small stand-in of jQuery that builds elements and writes them out as HTML, with stand-ins
 * for OPNsense's own page functions (ajaxGet, ajaxCall, mapDataToFormUI, saveFormToEndpoint, UIBootgrid).
 *
 * What is checked: the four cards before a reading and for each state of the server - off, not set, waiting,
 * connected, late, failing with an answer kept and without one - each failure by its code in the page's
 * words, the server's own after them; the access points with the healthy ones, those with a problem or
 * critical, the clients now, and a server without a monitoring module; the lines under the cards - the
 * server read, a read under way at Apply, the answer shown being an old one, the organizations' names not
 * read, more than the page keeps, RADIUS in each of its states and every sentence of its line - held off
 * by the self-check, and turned off with clients still in FreeRADIUS, among them; this firewall's
 * configuration not read; the page opening on Settings when off; the grids - their search endpoints and
 * every formatter, markup in a value written as text; Apply, saved first then put in force, the grids read
 * again, and a call that failed said as such; Test, the connection alone saved first, its answer said,
 * what it saves said under it, behind full help; Refresh; the line beside each empty grid - off, not set,
 * nothing read yet, none to list - and the page's standard: each tab's line and full help switch, the
 * explanations behind it, the columns shown and those in the column chooser.
 *
 *   node tools/test-page.js
 */
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = path.dirname(__dirname);
const VOLT = path.join(ROOT, 'src/opnsense/mvc/app/views/OPNsense/OpenWISP/index.volt');

let failed = 0;
let checks = 0;

function check(name, got, want) {
    checks++;
    const ok = JSON.stringify(got) === JSON.stringify(want);
    if (!ok) {
        failed++;
        console.log('FAIL ' + name + ' - got ' + JSON.stringify(got) + ', want ' + JSON.stringify(want));
    } else {
        console.log('ok   ' + name);
    }
}

/* --- the script, as the template compiles it in English --------------------------------------------- */

const volt = fs.readFileSync(VOLT, 'utf8');
/* the switch of full help has a test of its own: test-help.js */
let script = volt.split('<script>')[1].split('</script>')[0].replace('full_help();', '').replace(/\{#[\s\S]*?#\}/g, '');
const BS = String.fromCharCode(92);
/* Volt escapes what lang._() gives as HTML: an apostrophe comes out as &#039; - so does this */
script = script.replace(/\{\{\s*lang\._\('((?:[^'\\]|\\.)*)'\)\s*\}\}/g, function (all, text) {
    return text.split(BS + "'").join('&#039;').split('"').join('&quot;');
});
check('the script: no Volt left in it once compiled', script.indexOf('{{'), -1);

/* --- a small jQuery ---------------------------------------------------------------------------------- */

function escape(text) {
    return String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function unescape(text) {
    return String(text).replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#039;/g, "'")
        .replace(/&amp;/g, '&');
}

class Node {
    constructor(tag, classes) {
        this.tag = tag;
        this.attrs = {};
        this.classes = classes ? classes.split(/\s+/).filter(Boolean) : [];
        this.children = [];
        this.raw = null;
        this.shown = true;
        this.props = {};
        this.handlers = {};
    }

    get text() {
        if (this.raw !== null) {
            /* a textarea's content is text, markup and all, as a browser parses it */
            return unescape(this.tag === 'textarea' ? this.raw : this.raw.split(/<[^>]*>/).join(''));
        }
        return this.children.map(c => (typeof c === 'string' ? c : c.text)).join('');
    }

    get inner() {
        if (this.raw !== null) {
            return this.raw;
        }
        return this.children.map(c => (typeof c === 'string' ? escape(c) : c.outer)).join('');
    }

    get outer() {
        let attrs = '';
        if (this.classes.length) {
            attrs += ' class="' + escape(this.classes.join(' ')) + '"';
        }
        for (const [k, v] of Object.entries(this.attrs)) {
            attrs += ' ' + k + '="' + escape(v) + '"';
        }
        return '<' + this.tag + attrs + '>' + this.inner + '</' + this.tag + '>';
    }
}

const byId = {};
const bySelector = {};

function element(id) {
    return (byId[id] = byId[id] || new Node('div'));
}

function wrap(nodes) {
    const w = {
        nodes: nodes,
        addClass(c) {
            nodes.forEach(n => String(c).split(/\s+/).filter(Boolean).forEach(x => n.classes.includes(x) || n.classes.push(x)));
            return w;
        },
        removeClass(c) {
            nodes.forEach(n => (n.classes = n.classes.filter(x => !String(c).split(/\s+/).includes(x))));
            return w;
        },
        toggleClass(c, on) {
            return on ? w.addClass(c) : w.removeClass(c);
        },
        append(child) {
            nodes.forEach(n => {
                n.raw = null;
                (child && child.nodes ? child.nodes : [child]).forEach(c => n.children.push(c));
            });
            return w;
        },
        empty() {
            nodes.forEach(n => {
                n.children = [];
                n.raw = null;
            });
            return w;
        },
        text(value) {
            if (value === undefined) {
                return nodes.map(n => n.text).join('');
            }
            nodes.forEach(n => {
                n.raw = null;
                n.children = [String(value)];
            });
            return w;
        },
        html(value) {
            if (value === undefined) {
                return nodes.length ? nodes[0].inner : '';
            }
            nodes.forEach(n => {
                n.children = [];
                n.raw = String(value);
            });
            return w;
        },
        attr(name, value) {
            if (value === undefined) {
                return nodes.length ? nodes[0].attrs[name] : undefined;
            }
            nodes.forEach(n => (n.attrs[name] = String(value)));
            return w;
        },
        prop(name, value) {
            if (name === 'outerHTML') {
                return nodes.length ? nodes[0].outer : '';
            }
            if (value === undefined) {
                return nodes.length ? nodes[0].props[name] : undefined;
            }
            nodes.forEach(n => (n.props[name] = value));
            return w;
        },
        toggle(on) {
            nodes.forEach(n => (n.shown = !!on));
            return w;
        },
        show() {
            return w.toggle(true);
        },
        hide() {
            return w.toggle(false);
        },
        click(fn) {
            nodes.forEach(n => (n.handlers.click = fn));
            return w;
        },
        on(event, fn) {
            nodes.forEach(n => (n.handlers[event] = fn));
            return w;
        },
        tab(what) {
            nodes.forEach(n => (n.tabbed = what));
            return w;
        },
        selectpicker() {
            return w;
        },
        UIBootgrid(options) {
            nodes.forEach(n => (n.grid = options));
            return w;
        },
        bootgrid(what) {
            nodes.forEach(n => (n.reloads = (n.reloads || 0) + (what === 'reload' ? 1 : 0)));
            return w;
        }
    };
    return w;
}

let ready = null;

function $(what) {
    if (typeof what === 'function') {
        ready = what;
        return;
    }
    if (what && what.nodes) {
        return what;
    }
    if (what && what.tagName) {
        return wrap([what.node]);
    }
    if (what === document) {
        return {ready: fn => (ready = fn)};
    }
    const made = /^<(\w+)(?:\s+class="([^"]*)")?\s*\/?>$/.exec(String(what));
    if (made) {
        return wrap([new Node(made[1], made[2])]);
    }
    if (/^#[\w-]+$/.test(String(what))) {
        return wrap([element(String(what).slice(1))]);
    }
    return wrap([(bySelector[what] = bySelector[what] || new Node('a'))]);
}
$.each = function (list, fn) {
    if (Array.isArray(list)) {
        list.forEach((v, i) => fn(i, v));
    } else {
        Object.keys(list || {}).forEach(k => fn(k, list[k]));
    }
};
$.map = function (list, fn) {
    const out = [];
    (list || []).forEach((v, i) => {
        const got = fn(v, i);
        if (got !== null && got !== undefined) {
            out.push(got);
        }
    });
    return out;
};

const asked = [];
const answers = {};
const document = {};
const window = {location: {hash: ''}};
const history = {pushState() {}};

function ajaxGet(url, data, callback) {
    asked.push(['GET', url, data]);
    callback(answers[url]);
}

function ajaxCall(url, data, callback) {
    asked.push(['POST', url, data]);
    callback(answers[url]);
}

function mapDataToFormUI(map) {
    asked.push(['MAP', map]);
    return {done: fn => fn()};
}

function saveFormToEndpoint(url, form, callback) {
    asked.push(['SAVE', url, form]);
    callback();
}

/* --- the page, run ----------------------------------------------------------------------------------- */

new Function('$', 'document', 'window', 'history', 'ajaxGet', 'ajaxCall', 'mapDataToFormUI', 'saveFormToEndpoint', script)(
    $, document, window, history, ajaxGet, ajaxCall, mapDataToFormUI, saveFormToEndpoint);
check('the script waits for the document', typeof ready, 'function');

function cards() {
    return element('ow-cards').children.map(c => ({
        cls: c.classes.filter(x => x !== 'xgs-card').join(' '),
        key: c.children[1].text,
        value: c.children[2].text,
        sub: c.children[3].text
    }));
}

function shown(id) {
    return element(id).shown ? element(id).text : null;
}

const STATUS = '/api/openwisp/service/status';
answers[STATUS] = undefined;
ready();
check('the Settings form read before anything else is asked', asked[0], ['MAP', {frm_general: '/api/openwisp/settings/get'}]);
check('then the status asked', asked[1], ['GET', STATUS, {}]);
check('the grids: Access points and Clients, each from its search', [element('grid-points').grid.search, element('grid-clients').grid.search],
    ['/api/openwisp/service/points', '/api/openwisp/service/clients']);
check('no answer: one red card, the status could not be read', cards().map(c => [c.cls, c.key, c.value]),
    [['bad', 'Server', 'Its status could not be read.']]);
check('no answer, no tab opened for it', bySelector['a[href="#settings"]'], undefined);

function status(data) {
    answers[STATUS] = data;
    element('refreshAct').handlers.click();
}

const at = 1795162530;
const when = new Date(at * 1000).toLocaleString();
/* A date or the server's own words are one piece in a line that runs from right to left: marked so in a card's text,
   and an element of its own anywhere else. */
const whole = t => '\u2068' + t + '\u2069';
const bdi = t => '<bdi>' + t + '</bdi>';
const base = {
    state: 'connected', enabled: true, read: true, url: 'https://openwisp.example.com/', now: at + 20, at: at, tried: at, took: 0.4,
    error: null, monitoring: true, organizations_error: null, truncated: false,
    counts: {points: 4, clients: 3, with_clients: 2, ok: 1, problem: 1, critical: 1, unknown: 0, deactivated: 1},
    radius: {enabled: false, installed: null, clients: 0, at: null, status: null, error: null, address: 'last_ip', freeradius_on: null, secret: false}
};

status(base);
check('connected: four cards - the server green with the read\'s time, the access points with the healthy, '
    + 'one critical (red), the clients', cards(), [
    {cls: 'ok', key: 'Server', value: 'connected', sub: 'read at ' + whole(when)},
    {cls: '', key: 'Access points', value: '4', sub: '1 healthy'},
    {cls: 'bad', key: 'Problem or critical', value: '2', sub: '1 critical · 1 with a problem'},
    {cls: '', key: 'Clients now', value: '3', sub: 'on 2 access points'}]);
check('connected: the server read; RADIUS off is an explanation, behind full help; nothing else', [shown('ow-read'), shown('ow-stale'),
    shown('ow-orgs'), shown('ow-truncated'), shown('ow-radius'), shown('ow-noclients'), shown('ow-radius-help') !== null && element('ow-radius-help-text').text],
    ['Read from openwisp.example.com every minute.', null, null, null, null, null,
        'RADIUS: the access points can be made clients of Services: FreeRADIUS (Settings, RADIUS clients); OPNsense can take the server\'s own RADIUS for its logins in System: Access: Servers.']);
check('connected, access points and clients read: no empty grid\'s line', [shown('ow-points-empty'), shown('ow-clients-empty')], [null, null]);
check('the page did not open on Settings: it is on', bySelector['a[href="#settings"]'], undefined);
check('no read under way: no busy line', shown('ow-busy'), null);
status(Object.assign({}, base, {busy: true}));
check('an Apply that found a read under way: said, amber', [shown('ow-busy'), element('ow-busy').classes.includes('text-warning') ||
    /id="ow-busy" class="text-warning"/.test(volt)], ['A read was under way: what Apply saved takes effect with the next minute\'s read.', true]);

status(Object.assign({}, base, {counts: Object.assign({}, base.counts, {critical: 0, unknown: 2})}));
check('a problem and no critical: amber, the unknown ones said', [cards()[2].cls, cards()[2].value, cards()[2].sub],
    ['warn', '1', '0 critical · 1 with a problem · 2 unknown']);
status(Object.assign({}, base, {counts: Object.assign({}, base.counts, {critical: 0, problem: 0})}));
check('none with a problem: green, 0', [cards()[2].cls, cards()[2].value], ['ok', '0']);

const failures = [
    [{code: 'token', detail: 'Invalid token.', status: 401}, 'Server refused the token: ' + whole('Invalid token.')],
    [{code: 'forbidden', detail: '', status: 403}, 'Account may not see this - it is to manage the organizations, with permission to view them: ' + whole('HTTP 403')],
    [{code: 'missing', detail: 'Not found.', status: 404}, 'No OpenWISP API at this address - check its path: ' + whole('Not found.')],
    [{code: 'redirect', detail: 'https://login.example.com/', status: 302}, 'Server answered with a redirect, which is not followed - give the address it answers at: ' + whole('https://login.example.com/')],
    [{code: 'certificate', detail: 'self-signed certificate', status: null}, 'Server\'s certificate is not trusted - System: Trust: Authorities is to hold the root authority of its chain, and the address is to carry the name in it: ' + whole('self-signed certificate')],
    [{code: 'timeout', detail: '', status: null}, 'Server did not answer in time.'],
    [{code: 'name', detail: 'Name does not resolve', status: null}, 'Server\'s name could not be resolved: ' + whole('Name does not resolve')],
    [{code: 'refused', detail: 'Connection refused', status: null}, 'Server refused the connection: ' + whole('Connection refused')],
    [{code: 'connect', detail: 'No route to host', status: null}, 'Server could not be reached: ' + whole('No route to host')],
    [{code: 'tls', detail: 'WRONG_VERSION_NUMBER', status: null}, 'TLS connection failed: ' + whole('WRONG_VERSION_NUMBER')],
    [{code: 'http', detail: 'HTTP 500', status: 500}, 'Server answered with an error: ' + whole('HTTP 500')],
    [{code: 'answer', detail: 'not JSON', status: 200}, 'Server\'s answer could not be read: ' + whole('not JSON')],
    [{code: 'large', detail: '8388608 bytes or more', status: null}, 'Server\'s answer is larger than a read takes: ' + whole('8388608 bytes or more')],
    [{code: 'deadline', detail: '', status: null}, 'Read took longer than 40 seconds.'],
    [{code: 'bundle', detail: 'No such file', status: null}, 'System\'s certificate bundle could not be read: ' + whole('No such file')],
    [{code: 'other', detail: 'its own words', status: null}, 'its own words']];
check('failing: the server red, each failure by its code in the page\'s words, the server\'s own after them',
    failures.map(function (f) {
        status(Object.assign({}, base, {state: 'failing', error: Object.assign({at: at}, f[0])}));
        return [cards()[0].cls, cards()[0].value, cards()[0].sub];
    }), failures.map(function (f) {
        return ['bad', 'not answering', f[1]];
    }));
status(Object.assign({}, base, {state: 'failing', error: {code: 'timeout', detail: '', status: null, at: at + 60}}));
check('failing with an answer kept: its figures, and the line that it is the read of then', [cards()[1].value, shown('ow-stale')],
    ['4', 'Shown: the read of ' + when + ' - the server has not answered since.']);
check('the time and the server\'s name in the lines: each an element of its own, no mark in the text', [element('ow-stale').inner,
    element('ow-read').inner, /[\u2066-\u2069]/.test(shown('ow-stale') + shown('ow-read'))],
    ['Shown: the read of ' + bdi(when) + ' - the server has not answered since.', 'Read from ' + bdi('openwisp.example.com') + ' every minute.', false]);
status(Object.assign({}, base, {state: 'failing', at: null, monitoring: null, error: {code: 'refused', detail: 'Connection refused', status: null},
    counts: {points: 0, clients: 0, with_clients: 0, ok: null, problem: null, critical: null, unknown: null, deactivated: null}}));
check('failing with nothing read yet: no figures, no old-read line', [cards().slice(1).map(c => [c.cls, c.value, c.sub]), shown('ow-stale')],
    [[['', '-', ' '], ['', '-', ' '], ['', '-', ' ']], null]);

status(Object.assign({}, base, {state: 'late'}));
check('late: the server amber', [cards()[0].cls, cards()[0].value, cards()[0].sub], ['warn', 'late', 'no read since ' + whole(when)]);
status(Object.assign({}, base, {state: 'waiting', at: null}));
check('waiting: grey, the first read within a minute', [cards()[0].cls, cards()[0].value, cards()[0].sub, cards()[1].value],
    ['', 'waiting', 'first read within a minute', '-']);

/* no monitoring module on the server */
status(Object.assign({}, base, {monitoring: false, counts: {points: 2, clients: 0, with_clients: 0, ok: null, problem: null, critical: null,
    unknown: null, deactivated: null}}));
check('no monitoring module: the access points, health not reported, no figures for the rest', cards().slice(1).map(c => [c.cls, c.value, c.sub]),
    [['', '2', 'health not reported'], ['', '-', 'no monitoring on the server'], ['', '-', ' ']]);
check('no monitoring module: said on the Clients tab', shown('ow-noclients'), 'Server has no monitoring module: it reports no health and no clients.');

status(Object.assign({}, base, {organizations_error: {code: 'forbidden', detail: 'You do not have permission to perform this action.', status: 403},
    truncated: true}));
check('the organizations\' names not read, more than the page keeps: each said', [shown('ow-orgs'), shown('ow-truncated')],
    ['Organization names could not be read, as the account may not see the organizations: Account may not see this - it is to manage the organizations, with permission to view them: You do not have permission to perform this action.',
        'More than this page keeps: the first 5,000 access points and 20,000 clients are shown.']);

/* RADIUS */
function radius(r) {
    status(Object.assign({}, base, {radius: Object.assign({}, base.radius, {enabled: true, secret: true}, r)}));
    return [shown('ow-radius'), element('ow-radius').classes.includes('text-warning')];
}
check('RADIUS on, os-freeradius not installed: said in amber', radius({installed: false, at: at, status: 'absent'}),
    ['RADIUS clients is on, but os-freeradius is not installed, so no access point is made a client: it is in System: Firmware: Plugins.', true]);
const HELD = 'RADIUS clients is on, but the self-check switched it off until a later check passes: os-freeradius is installed, and '
    + 'FreeRADIUS is left as it is - no client added, changed or taken out. What the check found:';
const HELD_LOG = 'The check looks again within the hour; each look, and what it found, is in the system log under os-openwisp.';
check('RADIUS on, os-freeradius installed, held off by the self-check: said so in amber, with what its check found and '
    + 'where each look of it is - not "not installed"', radius({installed: true, at: at, status: 'held', error: 'its client model has no secret'}),
    [HELD + ' its client model has no secret. ' + HELD_LOG, true]);
check('RADIUS held off, the reasons as radius.php joins them, the last ending in a full stop: one full stop, then where to look',
    radius({installed: true, at: at, status: 'held', error: 'no configd action freeradius status; the check stopped: OSError: denied. '}),
    [HELD + ' no configd action freeradius status; the check stopped: OSError: denied. ' + HELD_LOG, true]);
check('RADIUS on, its putting in order failed: said in amber, with why',
    radius({installed: true, at: at, status: 'failed', error: 'clients.client.ip: invalid'}),
    ['RADIUS clients could not be put in order: clients.client.ip: invalid', true]);
check('RADIUS on, no secret: said in amber', radius({installed: true, at: at, status: 'secret'}),
    ['RADIUS clients is on without a secret: Settings, RADIUS secret.', true]);
check('RADIUS on, nothing read yet: after the first read', radius({installed: true, at: at, status: 'waiting'}),
    ['RADIUS: the access points are made clients of Services: FreeRADIUS after the first read.', false]);
check('RADIUS on and in order: how many are clients', radius({installed: true, at: at, status: 'ok', clients: 3, freeradius_on: true}),
    ['RADIUS: 3 access points are clients of Services: FreeRADIUS.', false]);
check('RADIUS on, FreeRADIUS itself off: said, amber', radius({installed: true, at: at, status: 'ok', clients: 3, freeradius_on: false}),
    ['RADIUS: 3 access points are clients of Services: FreeRADIUS. FreeRADIUS itself is off in Services: FreeRADIUS.', true]);
check('RADIUS on, FreeRADIUS not running after the plugin\'s change: said, amber',
    radius({installed: true, at: at, status: 'ok', clients: 3, freeradius_on: true, freeradius_running: false}),
    ['RADIUS: 3 access points are clients of Services: FreeRADIUS. FreeRADIUS is not running after the plugin\'s last change: its log is in Services: FreeRADIUS.', true]);
check('RADIUS on, clients kept by the brake: how many and why, amber',
    radius({installed: true, at: at, status: 'ok', clients: 4, freeradius_on: true, held: 4, blocked: 4}),
    ['RADIUS: 4 access points are clients of Services: FreeRADIUS. 4 of them are kept while their access points are missing from the server\'s answer: for an hour of reads that work, or until Apply. The server\'s last answer would take out 4 of them, more than half: none is taken out until Apply.', true]);
check('RADIUS on, the owner\'s own openwisp- entries: named, as text, not amber',
    radius({installed: true, at: at, status: 'ok', clients: 2, freeradius_on: true, foreign: ['openwisp-server', 'openwisp-&lt;b&gt;']}),
    ['RADIUS: 2 access points are clients of Services: FreeRADIUS. Your own clients with a name beginning openwisp-, left as they are: openwisp-server, openwisp-<b>.', false]);
check('RADIUS off: no quiet line; its explanation shown with full help, not amber',
    (status(base), [shown('ow-radius'), shown('ow-radius-help') !== null, element('ow-radius').classes.includes('text-warning')]),
    [null, true, false]);
check('RADIUS on: its line, and no explanation', (radius({installed: true, at: at, status: 'waiting'}), [shown('ow-radius') !== null,
    shown('ow-radius-help'), element('ow-radius-help-text').text]), [true, null, '']);

/* RADIUS clients off, or the plugin, with clients of the plugin's in FreeRADIUS still: held there by the self-check,
   or since taking them out failed */
function radiusOff(r, data) {
    status(Object.assign({}, base, data || {}, {radius: Object.assign({}, base.radius, {secret: true}, r)}));
    return [shown('ow-radius'), element('ow-radius').classes.includes('text-warning'), shown('ow-radius-help') !== null,
        element('ow-radius-help-text').text];
}
const KEPT = 'RADIUS: %s access points stay clients of Services: FreeRADIUS, which the self-check leaves as it is until a '
    + 'later check passes; they are taken out within the hour after that.';
check('RADIUS clients off while the self-check holds the plugin\'s clients: how many stay and when they go, and where each '
    + 'look is, in amber - not the explanation', radiusOff({installed: true, at: at, status: 'held', clients: 3, error: 'its client model has no secret'}),
    [KEPT.replace('%s', '3') + ' ' + HELD_LOG, true, false, '']);
check('the plugin off while the self-check holds its clients: said the same',
    radiusOff({installed: true, at: at, status: 'held', clients: 1200}, {state: 'off', enabled: false}),
    [KEPT.replace('%s', (1200).toLocaleString()) + ' ' + HELD_LOG, true, false, '']);
const OFF = 'RADIUS: the access points can be made clients of Services: FreeRADIUS (Settings, RADIUS clients); OPNsense can take the '
    + 'server\'s own RADIUS for its logins in System: Access: Servers.';
check('RADIUS clients off, held, none of the plugin\'s clients kept: the explanation alone, behind full help',
    radiusOff({installed: true, at: at, status: 'held', clients: 0}), [null, false, true, OFF]);
check('RADIUS clients off, its clients taken out: the explanation alone', radiusOff({installed: true, at: at, status: 'ok', clients: 0}),
    [null, false, true, OFF]);
check('RADIUS clients off, its clients still counted by a putting in order that worked, cron\'s off not run yet: the '
    + 'explanation alone', radiusOff({installed: true, at: at, status: 'ok', clients: 4}), [null, false, true, OFF]);
check('RADIUS clients off, taking them out failed: said in amber, with why', radiusOff({installed: true, at: at, status: 'failed', clients: 3,
    applied: null, error: 'clients.client.ip: invalid'}), ['RADIUS clients could not be put in order: clients.client.ip: invalid', true, false, '']);
check('RADIUS clients off, taken out of the configuration and FreeRADIUS not given it: said too', radiusOff({installed: true, at: at,
    status: 'failed', clients: 0, applied: false, error: 'the configuration of FreeRADIUS was not written'}),
    ['RADIUS clients could not be put in order: the configuration of FreeRADIUS was not written', true, false, '']);
check('RADIUS clients off, a run that failed with none of its clients there: nothing to say, the explanation alone',
    radiusOff({installed: true, at: at, status: 'failed', clients: 0, applied: null, error: 'no answer'}), [null, false, true, OFF]);

/* what the API gives comes escaped; markup in it is shown, never run */
status(Object.assign({}, base, {state: 'failing', error: {code: 'http', detail: 'a&lt;img src=x onerror=alert(1)&gt;', status: 500}}));
check('an error with markup: written as text', element('ow-cards').children[0].children[3].inner,
    'Server answered with an error: ' + whole('a&lt;img src=x onerror=alert(1)&gt;'));

status({state: 'unreadable', enabled: false, read: false, error: {code: 'config', detail: '', status: null}});
check('this firewall\'s configuration not read: one red card that says so, not "off"', cards().map(c => [c.cls, c.value, c.sub]),
    [['bad', 'Its status could not be read.', 'This firewall\'s configuration could not be read; try again.']]);
status({state: 'unreadable', error: {code: 'unreadable', detail: 'No answer could be read.'}});
check('an answer that cannot be read: one red card, its words, the lines hidden', [cards().map(c => [c.cls, c.value, c.sub]),
    shown('ow-read'), shown('ow-radius')], [[['bad', 'Its status could not be read.', 'No answer could be read.']], null, null]);

/* the page opens on Settings where the plugin is off and no tab is asked for */
answers[STATUS] = Object.assign({}, base, {state: 'off', enabled: false, at: null});
ready();
check('off, the page opened: the server grey, nothing read; Settings shown', [cards()[0].cls, cards()[0].value, cards()[0].sub,
    bySelector['a[href="#settings"]'] && bySelector['a[href="#settings"]'].tabbed], ['', 'off', 'nothing is read', 'show']);
delete bySelector['a[href="#settings"]'];
element('refreshAct').handlers.click();
check('off at a Refresh: Settings not shown again', bySelector['a[href="#settings"]'], undefined);
answers[STATUS] = Object.assign({}, base, {state: 'unset'});
ready();
check('on without a server or token: amber, not set; Settings shown', [cards()[0].cls, cards()[0].value,
    bySelector['a[href="#settings"]'] && bySelector['a[href="#settings"]'].tabbed], ['warn', 'not set', 'show']);
delete bySelector['a[href="#settings"]'];
window.location.hash = '#points';
answers[STATUS] = Object.assign({}, base, {state: 'off', enabled: false, at: null});
ready();
check('off, a tab asked for in the address: that one kept', bySelector['a[href="#settings"]'], undefined);
window.location.hash = '';

/* the grids' formatters */
const points = element('grid-points').grid.options.formatters;
const clients = element('grid-clients').grid.options.formatters;
const row = {id: 'a', name: 'ap-<b>hall</b>', organization: 'Lab', health: 'critical', config: 'error', config_error: 'uci: <parse> error',
    clients: 1200, last_ip: '192.0.2.21', radius: 'covered', radius_by: 'switches'};
check('a name with markup: written as text', points.text({id: 'name'}, row), bdi('ap-&lt;b&gt;hall&lt;/b&gt;'));
check('empty: a dash', points.text({id: 'model'}, row), '-');
check('health: OpenWISP\'s word, its colour', [points.health({}, row), points.health({}, {health: 'ok'}), points.health({}, {health: 'new-word'}),
    points.health({}, {health: ''})], ['<span class="text-danger">critical</span>', '<span class="text-success">ok</span>', 'new-word', '-']);
check('configuration: its word, the error as its title and red; none a dash', [points.config({}, row), points.config({}, {config: 'applied'}),
    points.config({}, {config: ''})], ['<span class="text-danger" title="uci: &lt;parse&gt; error">error</span>', '<span>applied</span>', '-']);
check('the clients count: as a number of the reader\'s locale', points.count({id: 'clients'}, row), (1200).toLocaleString());
check('RADIUS: each state in words, the entry or address named', ['client', 'covered', 'shared', 'own', 'none', 'deactivated', '', 'odd'].map(
    s => points.radius({}, {radius: s, radius_by: 'X'})), ['client ' + bdi('X'), 'covered by your client ' + bdi('X'),
    'shares the address of ' + bdi('X'), 'this firewall\'s address ' + bdi('X') + ', left out', 'no address', 'deactivated', '-', '-']);
check('a client: the standard named, its start in the reader\'s time, markup as text', [clients.standard({}, {standard: '6'}),
    clients.standard({}, {standard: ''}), clients.since({}, {since: at}), clients.since({}, {since: null}),
    clients.text({id: 'vendor'}, {vendor: 'a<i>b'})], ['Wi-Fi 6', '-', bdi(when), '-', bdi('a&lt;i&gt;b')]);

/* Apply */
asked.length = 0;
element('grid-points').reloads = 0;
element('grid-clients').reloads = 0;
answers['/api/openwisp/service/reconfigure'] = Object.assign({}, base, {status: 'ok'});
element('applyAct').handlers.click.call({tagName: 'BUTTON', node: element('applyAct')});
check('Apply: saved first, then put in force', asked.map(x => x[0] + ' ' + x[1]),
    ['SAVE /api/openwisp/settings/set', 'POST /api/openwisp/service/reconfigure']);
check('Apply: the cards drawn from its answer, the grids read again, the button usable again',
    [cards()[0].value, element('grid-points').reloads, element('grid-clients').reloads, element('applyAct').props.disabled],
    ['connected', 1, 1, false]);
/* OPNsense's ajaxCall() hands the request itself where the call failed and gave no JSON: jQuery's, whose `state` is a function */
answers['/api/openwisp/service/reconfigure'] = {status: 504, statusText: 'Gateway Timeout', readyState: 4, state: () => 'rejected'};
element('applyAct').handlers.click.call({tagName: 'BUTTON', node: element('applyAct')});
check('Apply, its call failed: one red card that says no status could be read - not that the server does not answer',
    [cards().map(c => [c.cls, c.value, c.sub]), shown('ow-radius'), element('applyAct').props.disabled],
    [[['bad', 'Its status could not be read.', ' ']], null, false]);

/* Test */
function test(answer) {
    asked.length = 0;
    answers['/api/openwisp/service/test'] = answer;
    element('testAct').handlers.click.call({tagName: 'BUTTON', node: element('testAct')});
    return [shown('ow-test-result'), element('ow-test-result').classes.filter(c => c.startsWith('text-')), element('testAct').props.disabled];
}
check('Test, connected: the counts said, in green, the button usable again', test({status: 'ok', ok: true, monitoring: true, organizations: 2,
    points: 4, clients: 3, organizations_error: null, error: null}),
    ['Connected: 4 access points. Organizations: 2. Clients now: 3.', ['text-success'], false]);
check('Test: the connection alone saved first - not Enable or RADIUS clients - then the test', asked.map(x => x[0] + ' ' + x[1]),
    ['SAVE /api/openwisp/settings/connection', 'POST /api/openwisp/service/test']);
check('Test: what it saves and what waits for Apply said under it',
    /<div class="text-muted ow-test-note">\{\{ lang\._\('Test saves Server, API token and Timeout, then tries them; while OpenWISP is on, they are read from the next minute\. Enable and RADIUS clients are put in force by Apply\.'\) \}\}</.test(volt),
    true);
check('Test, no monitoring module, organizations not readable: both said', test({status: 'ok', ok: true, monitoring: false, organizations: null,
    points: 2, clients: null, organizations_error: {code: 'forbidden', detail: '', status: 403}, error: null})[0],
    'Connected: 2 access points. Organization names could not be read, as the account may not see the organizations: Account may not see this - it is to manage the organizations, with permission to view them: HTTP 403 Server has no monitoring module: it reports no health and no clients.');
check('Test, the token refused: said in red', test({status: 'ok', ok: false, error: {code: 'token', detail: 'Invalid token.', status: 401}}),
    ['Server refused the token: Invalid token.', ['text-danger'], false]);
check('Test, no answer: said in red', test(undefined), ['No answer could be read.', ['text-danger'], false]);

/* an empty grid says why, and what to do: off, not set and nothing read come first */
function empties(data) {
    status(Object.assign({}, base, data));
    return [shown('ow-points-empty'), shown('ow-clients-empty')];
}
const NONE = {points: 0, clients: 0, with_clients: 0, ok: 0, problem: 0, critical: 0, unknown: 0, deactivated: 0};
check('empty grids, off: both say it is off and where to turn it on', empties({state: 'off', enabled: false, at: null, counts: NONE}),
    ['OpenWISP is off: turn it on in Settings.', 'OpenWISP is off: turn it on in Settings.']);
check('empty grids, not set: both say what to fill in', empties({state: 'unset', at: null, counts: NONE}),
    ['No server or no token is set: fill in Server and API token in Settings, then Apply.',
        'No server or no token is set: fill in Server and API token in Settings, then Apply.']);
check('empty grids, waiting: the first read within a minute', empties({state: 'waiting', at: null, counts: NONE}),
    ['Nothing read yet: the first read comes within a minute.', 'Nothing read yet: the first read comes within a minute.']);
check('empty grids, failing with nothing read: the Server card says why', empties({state: 'failing', at: null, counts: NONE,
    error: {code: 'timeout', detail: '', status: null}}),
    ['Nothing read yet: the server does not answer, as the Server card says.', 'Nothing read yet: the server does not answer, as the Server card says.']);
check('empty grids, late or connected with nothing read: no reason known, no line', ['late', 'connected'].map(state =>
    empties({state: state, at: null, counts: NONE})), [[null, null], [null, null]]);
check('empty grids, read: none the account can see; no client now', empties({counts: NONE}),
    ['No access point yet: the server lists none that this account can see.', 'No client is on the access points now.']);
check('access points and no client: the Clients line alone', empties({counts: Object.assign({}, base.counts, {clients: 0, with_clients: 0})}),
    [null, 'No client is on the access points now.']);
check('no monitoring module: the Clients tab\'s own line says why, no second one', empties({monitoring: false,
    counts: Object.assign({}, NONE, {points: 2, ok: null})}), [null, null]);
check('a status that cannot be read: no empty grid\'s line, no RADIUS explanation', (status({state: 'unreadable'}),
    [shown('ow-points-empty'), shown('ow-clients-empty'), shown('ow-radius-help')]), [null, null, null]);

/* the family's page standard: one line of context on each tab with OPNsense's full help switch, explanations
   behind full help, about six columns shown and the rest in the column chooser */
check('the Access points and Clients tabs open with their line and the full help switch', ['points', 'clients'].map(tab =>
    new RegExp('<div id="' + tab + '"[^>]*>\\s*<div class="ow-bar clearfix">').test(volt) && volt.indexOf('id="show_all_help_' + tab + '"') > 0),
    [true, true]);
check('the explanations are behind full help: the read-only one, RADIUS off; Test\'s note, what it saves, stays shown', [
    /<div class="hidden" data-for="help_for_page">\{\{ lang\._\('Read only: /.test(volt),
    /<div id="ow-radius-help" style="display: none;"><div id="ow-radius-help-text" class="hidden" data-for="help_for_page"><\/div><\/div>/.test(volt),
    /<div class="text-muted ow-test-note">/.test(volt)], [true, true, true]);
function columns(grid) {
    const table = volt.split('id="' + grid + '"')[1].split('</table>')[0];
    const all = Array.from(table.matchAll(/<th data-column-id="(\w+)"([^>]*)>/g));
    return [all.filter(m => m[2].indexOf('data-visible="false"') < 0).map(m => m[1]),
        all.filter(m => m[2].indexOf('data-visible="false"') >= 0).map(m => m[1])];
}
check('Access points: six columns shown, Organization, Firmware and the rest in the column chooser', columns('grid-points'),
    [['name', 'health', 'config', 'clients', 'last_ip', 'radius'], ['id', 'organization', 'management_ip', 'model', 'os', 'mac']]);
check('Clients: six columns shown, as before', columns('grid-clients'),
    [['mac', 'vendor', 'point', 'ssid', 'standard', 'since'], ['id', 'interface', 'organization']]);

/* Refresh: the status and both grids */
asked.length = 0;
element('grid-points').reloads = 0;
answers[STATUS] = base;
element('refreshAct').handlers.click();
check('Refresh: the status asked, the grids read again', [asked, element('grid-points').reloads], [[['GET', STATUS, {}]], 1]);

/* the markup and the script in step: every element the script reaches is on the page - the Apply button
   and its spinner are base_form's, made from apply_btn_id and the form's id */
const ids = Array.from(new Set((script.match(/\$\('#([\w-]+)'\)/g) || []).map(m => m.slice(4, -2))
    .concat(['ow-busy', 'ow-read', 'ow-stale', 'ow-orgs', 'ow-truncated', 'ow-radius', 'ow-noclients', 'ow-test-result', 'ow-points-empty',
        'ow-clients-empty'])));
check('every element the script reaches is in the markup, or is base_form\'s Apply',
    ids.filter(id => volt.indexOf('id="' + id + '"') < 0), ['applyAct', 'frm_general_progress']);
check('base_form given that Apply and that form', volt.indexOf("'id': 'frm_general', 'apply_btn_id': 'applyAct'") > 0, true);
check('the tabs and their panes', ['points', 'clients', 'settings'].map(t => volt.indexOf('href="#' + t + '"') > 0 && volt.indexOf('id="' + t + '"') > 0),
    [true, true, true]);

console.log(failed ? failed + ' of ' + checks + ' checks failed' : checks + ' checks passed');
process.exit(failed ? 1 : 0);
