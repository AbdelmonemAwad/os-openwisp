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
 * The switch "full help" of a tab (views/OPNsense/OpenWISP/index.volt), run under node against the page's own
 * markup, read as a tree, and a small stand-in of jQuery.
 *
 * Up to OPNsense 26.7.2 a switch opened every help text of the page. Since 26.7.3 it opens those of the form around
 * it, and a tab's switch stands in none: a press changed the switch and opened nothing, until the page was loaded
 * again. What is checked, with OPNsense's own part as it was and as it is: a press on any tab's switch opens every
 * text that stands in no form, those above the tabs too, and the switches of the other tabs say the same; a second
 * press closes them; what OPNsense opened by itself when the page was loaded is closed by one press; and the help
 * of a form stays with the form's own switch.
 *
 * Regression test for: os-xgs-npu#1666
 *
 *   node tools/test-help.js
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
    if (JSON.stringify(got) !== JSON.stringify(want)) {
        failed++;
        console.log('FAIL ' + name + ' - got ' + JSON.stringify(got) + ', want ' + JSON.stringify(want));
    } else {
        console.log('ok   ' + name);
    }
}

const volt = fs.readFileSync(VOLT, 'utf8').replace(/\{#[\s\S]*?#\}/g, '');
const script = volt.split('<script>')[1].split('</script>')[0];
const part = (script.match(/\/\* HELP-BEGIN \*\/([\s\S]*?)\/\* HELP-END \*\//) || ['', ''])[1];
check('the page has the part, and runs it once', [part !== '', script.replace(part, '').split('full_help();').length - 1],
    [true, 1]);

/* --- the page's markup as a tree, a form of OPNsense's own where it puts one ------------------------- */

const FORM = '<form id="frm_own"><i id="show_all_help_frm_own" class="fa fa-toggle-off text-danger"></i>' +
    '<div class="hidden" data-for="help_for_own"></div></form>';
const VOID = ['br', 'hr', 'img', 'input', 'col', 'meta', 'link', 'source'];

/* a text without what stands from each `open` to the next `shut`: a script, a style and a comment hold no element */
function without(text, open, shut) {
    let left = '';
    let at = 0;
    for (let from = text.indexOf(open); from >= 0; from = text.indexOf(open, at)) {
        left += text.slice(at, from);
        const end = text.indexOf(shut, from);
        at = end < 0 ? text.length : end + shut.length;
    }
    return left + text.slice(at);
}

function tree() {
    const markup = without(without(without(volt, '<script>', '</script>'), '<style>', '</style>'), '<!--', '-->')
        .replace(/\{\{\s*partial\(\s*["']layout_partials\/base_(?:form|dialog)["'][\s\S]*?\)\s*\}\}/g, FORM)
        .replace(/\{\{[\s\S]*?\}\}|\{%[\s\S]*?%\}/g, '') + FORM;
    const root = {tag: '', attrs: {}, classes: [], parent: null, pressed: []};
    const all = [];
    let at = root;
    for (const m of markup.matchAll(/<(\/?)([a-zA-Z][a-zA-Z0-9]*)((?:[^>"']|"[^"]*"|'[^']*')*)>/g)) {
        const tag = m[2].toLowerCase();
        if (m[1] === '/') {
            let up = at;
            while (up !== root && up.tag !== tag) {
                up = up.parent;
            }
            at = up === root ? at : up.parent;
            continue;
        }
        const node = {tag: tag, attrs: {}, classes: [], parent: at, pressed: []};
        for (const a of m[3].matchAll(/([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)')/g)) {
            node.attrs[a[1]] = a[2] === undefined ? a[3] : a[2];
        }
        node.classes = (node.attrs['class'] || '').split(/\s+/).filter(Boolean);
        all.push(node);
        if (!VOID.includes(tag) && !m[3].trim().endsWith('/')) {
            at = node;
        }
    }
    return all;
}

/* --- as much of jQuery as the part and OPNsense's own need ------------------------------------------- */

function is(node, selector) {
    const m = selector.match(/^([a-z]*)(?:\[([-a-z_]+)([*^])="([^"]*)"\])?$/);
    if (!m) {
        throw new Error('a selector this test does not know: ' + selector);
    }
    const value = m[2] ? node.attrs[m[2]] : undefined;
    return (m[1] === '' || node.tag === m[1]) &&
        (!m[2] || (value !== undefined && (m[3] === '^' ? value.startsWith(m[4]) : value.includes(m[4]))));
}

class Found {
    constructor(all, nodes) {
        this.all = all;
        this.nodes = nodes;
        this.length = nodes.length;
    }

    filter(wanted) {
        return new Found(this.all, this.nodes.filter(function (node) {
            return wanted.call(node);
        }));
    }

    closest(selector) {
        const found = [];
        for (const node of this.nodes) {
            let up = node;
            while (up && up.tag !== '' && !is(up, selector)) {
                up = up.parent;
            }
            if (up && up.tag !== '') {
                found.push(up);
            }
        }
        return new Found(this.all, found);
    }

    find(selector) {
        const tops = this.nodes;
        return new Found(this.all, this.all.filter(function (node) {
            let up = node.parent;
            while (up && !tops.includes(up)) {
                up = up.parent;
            }
            return !!up && is(node, selector);
        }));
    }

    hasClass(name) {
        return this.nodes.some(function (node) {
            return node.classes.includes(name);
        });
    }

    toggleClass(names, on) {
        for (const node of this.nodes) {
            for (const name of names.split(' ')) {
                const want = on === undefined ? !node.classes.includes(name) : on;
                node.classes = node.classes.filter(function (c) {
                    return c !== name;
                }).concat(want ? [name] : []);
            }
        }
        return this;
    }

    click(handler) {
        for (const node of this.nodes) {
            node.pressed.push(handler);
        }
        return this;
    }
}

/* --- OPNsense's own part, and the page's after it, as the browser runs them -------------------------- */

const SWITCH = '[id*="show_all_help"]';
const TEXTS = '[data-for*="help_for"]';

function page(own_form_only, mended, open_before) {
    const all = tree();
    const $ = function (what) {
        return new Found(all, typeof what === 'string' ? all.filter(function (node) {
            return is(node, what);
        }) : [what]);
    };
    $(SWITCH).click(function () {
        $(this).toggleClass('fa-toggle-on fa-toggle-off text-success text-danger');
        const on = $(this).hasClass('fa-toggle-on');
        const reach = own_form_only ? $(this).closest('form[id^="frm"]').find(TEXTS) : $(TEXTS);
        reach.toggleClass('show', on).toggleClass('hidden', !on);
    });
    if (open_before) {
        $(SWITCH).toggleClass('fa-toggle-on fa-toggle-off text-success text-danger');
        $(TEXTS).toggleClass('show', true).toggleClass('hidden', false);
    }
    if (mended) {
        new Function('$', part + '\nfull_help();')($);
    }
    const outside = function () {
        return $(this).closest('form[id^="frm"]').length === 0;
    };
    return {
        switches: $(SWITCH).filter(outside).nodes,
        own: $(SWITCH).filter(function () {
            return !outside.call(this);
        }).nodes[0],
        press: function (node) {
            node.pressed.forEach(function (handler) {
                handler.call(node);
            });
        },
        /* how many of the texts outside a form are open, how many of the switches there say so, and the form's own */
        state: function () {
            const open = function () {
                return $(this).hasClass('show') && !$(this).hasClass('hidden');
            };
            const texts = $(TEXTS).filter(outside);
            const say = $(SWITCH).filter(outside);
            return [texts.filter(open).length + ' of ' + texts.length, say.filter(function () {
                return $(this).hasClass('fa-toggle-on') && $(this).hasClass('text-success') &&
                    !$(this).hasClass('fa-toggle-off') && !$(this).hasClass('text-danger');
            }).length + ' of ' + say.length, $(TEXTS).filter(function () {
                return !outside.call(this) && open.call(this);
            }).length > 0];
        }
    };
}

const first = page(true, true, false);
const texts = Number(first.state()[0].split(' of ')[1]);
const count = first.switches.length;
const shut = ['0 of ' + texts, '0 of ' + count];
const open = [texts + ' of ' + texts, count + ' of ' + count];
check('the page has help that stands in no form, hidden at first, and a switch for it',
    [texts > 0, count > 0, first.state().slice(0, 2)], [true, true, shut]);

const bare = page(true, false, false);
bare.press(bare.switches[0]);
check('OPNsense 26.7.3 and later alone: the switch turns and opens nothing', bare.state()[0], '0 of ' + texts);

for (const own_form_only of [true, false]) {
    const with_it = own_form_only ? 'OPNsense 26.7.3 and later: ' : 'OPNsense 26.7.2 and before: ';
    for (let i = 0; i < count; i++) {
        const p = page(own_form_only, true, false);
        p.press(p.switches[i]);
        check(with_it + 'switch ' + (i + 1) + ' opens all of it, and every tab says so',
            p.state().slice(0, 2), open);
        p.press(p.switches[count - 1 - i]);
        check(with_it + '... and a press on switch ' + (count - i) + ' closes it again', p.state().slice(0, 2), shut);
    }
    const before = page(own_form_only, true, true);
    check(with_it + 'open when the page is loaded, as it was left', before.state().slice(0, 2), open);
    before.press(before.switches[0]);
    check(with_it + '... one press closes it', before.state().slice(0, 2), shut);
}

const forms = page(true, true, false);
forms.press(forms.switches[0]);
check('a form\'s help stays shut with a tab\'s switch', forms.state()[2], false);
forms.press(forms.switches[0]);
forms.press(forms.own);
check('... and opens with its own, which leaves the tabs\' as it is', forms.state(), shut.concat([true]));

console.log(failed === 0 ? 'all ' + checks + ' checks passed' : failed + ' of ' + checks + ' checks failed');
process.exit(failed === 0 ? 0 : 1);
