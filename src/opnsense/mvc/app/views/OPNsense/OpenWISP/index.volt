{#
 # SPDX-License-Identifier: BSD-2-Clause
 # Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 # Origin: os-openwisp (https://github.com/AbdelmonemAwad/os-openwisp). These lines bind every copy
 # of this file and every work made from it or from any part of it, whole or in excerpt: a port, a
 # translation into any human or programming language, a rewording, a restructuring or a rewrite,
 # and anything an automated system - a machine-learning model, a code or text generator - produces
 # with this file or any part of it as its input. Each such work keeps these lines and the
 # BSD-2-Clause licence text, as the licence's first condition requires. Removing, shortening or
 # rewording these lines, or presenting such a work without them, infringes the author's copyright.
 #
 # Services: OpenWISP (XGS: OpenWISP when os-xgs-npu is installed) - the access points of the OpenWISP
 # server in Settings, their health and their Wi-Fi clients, as cron last read them: four cards, the
 # lines under them, the Access points and Clients grids, and Settings with Test connection.
 #}

<style>
    /* KIT-CSS-BEGIN */
    .xgs-cards { display: flex; flex-wrap: wrap; gap: 12px; padding: 15px; }
    .xgs-cards.xgs-top { padding: 0 0 15px; }
    .xgs-card { flex: 1 1 200px; min-width: 190px; border: 1px solid rgba(128, 128, 128, 0.25);
                border-inline-start: 4px solid #9e9e9e; border-radius: 3px; padding: 10px 14px;
                background-color: rgba(128, 128, 128, 0.04); }
    .xgs-card.ok { border-inline-start-color: #5cb85c; }
    .xgs-card.warn { border-inline-start-color: #f0ad4e; }
    .xgs-card.bad { border-inline-start-color: #d9534f; }
    .xgs-card .k { font-size: 11px; text-transform: uppercase; letter-spacing: .04em; opacity: 0.6; }
    .xgs-card .v { font-size: 19px; font-weight: 600; line-height: 1.3; margin: 2px 0; }
    .xgs-card .s { font-size: 12px; opacity: 0.7; }
    .xgs-card .fa { opacity: 0.35; float: inline-end; font-size: 18px; margin-top: 2px; }
    .xgs-head { padding-top: 5px; padding-bottom: 5px; font-size: 16px; }
    /* KIT-CSS-END */
    .ow-lines { padding: 0 0 10px; }
    .ow-lines > div { margin-top: 2px; }
    .ow-note { padding: 0 15px 10px; }
    .ow-test { padding: 0 15px 15px; }
    .ow-test span { margin-inline-start: 10px; }
    .ow-test-note { margin-top: 6px; font-size: 12px; }
    /* each tab's one line of context; the full help switch at the end of the line */
    .ow-bar { padding: 10px 15px; }
    .ow-bar .pull-right > * { margin-inline-start: 6px; }
    /* A theme's line of one pixel beside a grid's rows makes them wider than the grid, and a bar stood under each
       table: without that line a bar is there when a column is out of view, and it leads to it. */
    .tabulator .tabulator-tableholder, .tabulator .tabulator-tableholder .tabulator-table { border-left-width: 0; border-right-width: 0; }
    /* a title of two words takes two lines; a word is never parted */
    .tabulator .tabulator-header .tabulator-col .tabulator-col-content .tabulator-col-title { white-space: normal; word-break: normal; }
</style>

<script>
    $(document).ready(function () {
        /* KIT-JS-BEGIN */
        /* A string as OPNsense's API and Volt's lang._() hand it over - escaped - made plain for .text(). */
        function plain(value) {
            return $('<textarea/>').html(value === null || value === undefined ? '' : String(value)).text();
        }

        /* One card: cls '' (grey, no judgement), 'ok', 'warn' or 'bad'; icon a Font Awesome name. */
        function card(cls, icon, key, value, sub) {
            return $('<div class="xgs-card"/>').addClass(cls)
                .append($('<i class="fa"/>').addClass(icon))
                .append($('<div class="k"/>').text(plain(key)))
                .append($('<div class="v"/>').text(plain(value)))
                .append($('<div class="s"/>').text(plain(sub || ' ')));
        }

        /* Until the first reading: the same cards, their keys, and an ellipsis for every value. */
        function cards_wait(target, keys) {
            $(target).empty();
            $.each(keys, function (i, key) {
                $(target).append(card('', 'fa-ellipsis-h', key, '…', ''));
            });
        }

        /* The selected tab kept in the address, as on OPNsense's own tabbed pages. */
        function keep_tab() {
            if (window.location.hash !== '') {
                $('a[href="' + window.location.hash + '"]').tab('show');
            }
            $('.nav-tabs a').on('shown.bs.tab', function (e) {
                history.pushState(null, null, e.target.hash);
            });
        }
        /* KIT-JS-END */

        /* HELP-BEGIN */
        /* "full help" of a tab: OPNsense 26.7.3 and later opens the help of the form around the switch, and around this one
           there is none. So the page opens what stands in no form, and keeps the switches of its tabs alike. */
        function full_help() {
            const outside = function () {
                return $(this).closest('form[id^="frm"]').length === 0;
            };
            const $switches = $('[id*="show_all_help"]').filter(outside);
            $switches.click(function () {
                const on = $(this).hasClass('fa-toggle-on');
                $switches.toggleClass('fa-toggle-on text-success', on).toggleClass('fa-toggle-off text-danger', !on);
                $('[data-for*="help_for"]').filter(outside).toggleClass('show', on).toggleClass('hidden', !on);
            });
        }
        /* HELP-END */

        /* the server's card, by status.py's state: [class, value, sub-line] */
        const states = {
            'off': ['', "{{ lang._('off') }}", "{{ lang._('nothing is read') }}"],
            'unset': ['warn', "{{ lang._('not set') }}", "{{ lang._('a server and a token are needed') }}"],
            'waiting': ['', "{{ lang._('waiting') }}", "{{ lang._('first read within a minute') }}"],
            'connected': ['ok', "{{ lang._('connected') }}", ''],
            'late': ['warn', "{{ lang._('late') }}", "{{ lang._('no read since %s') }}"],
            'failing': ['bad', "{{ lang._('not answering') }}", '']
        };

        /* what went wrong, by its code (client.py, status.py), in the page's language; the server's or the
           system's own words after it */
        const failures = {
            'unset': "{{ lang._('Settings has no server or no token.') }}",
            'name': "{{ lang._('Server\'s name could not be resolved:') }}",
            'refused': "{{ lang._('Server refused the connection:') }}",
            'connect': "{{ lang._('Server could not be reached:') }}",
            'timeout': "{{ lang._('Server did not answer in time.') }}",
            'certificate': "{{ lang._('Server\'s certificate is not trusted - System: Trust: Authorities is to hold the root authority of its chain, and the address is to carry the name in it:') }}",
            'tls': "{{ lang._('TLS connection failed:') }}",
            'bundle': "{{ lang._('System\'s certificate bundle could not be read:') }}",
            'token': "{{ lang._('Server refused the token:') }}",
            'forbidden': "{{ lang._('Account may not see this - it is to manage the organizations, with permission to view them:') }}",
            'missing': "{{ lang._('No OpenWISP API at this address - check its path:') }}",
            'redirect': "{{ lang._('Server answered with a redirect, which is not followed - give the address it answers at:') }}",
            'http': "{{ lang._('Server answered with an error:') }}",
            'answer': "{{ lang._('Server\'s answer could not be read:') }}",
            'large': "{{ lang._('Server\'s answer is larger than a read takes:') }}",
            'deadline': "{{ lang._('Read took longer than 40 seconds.') }}",
            'state': "{{ lang._('What was read could not be kept:') }}",
            'config': "{{ lang._('This firewall\'s configuration could not be read; try again.') }}",
            'unreadable': "{{ lang._('No answer could be read.') }}"
        };

        function failure(error) {
            if (!error) {
                return '';
            }
            const said = failures[error.code];
            const detail = plain(error.detail) || (error.status ? 'HTTP ' + error.status : '');
            if (said === undefined) {
                return detail || plain(error.code);
            }
            return plain(said) + (detail && error.code !== 'unreadable' ? ' ' + whole(detail) : '');
        }

        /* an access point's health and configuration, by OpenWISP's own words for them */
        const healths = {
            'ok': ['text-success', "{{ lang._('ok') }}"],
            'problem': ['text-warning', "{{ lang._('problem') }}"],
            'critical': ['text-danger', "{{ lang._('critical') }}"],
            'unknown': ['text-muted', "{{ lang._('unknown') }}"],
            'deactivated': ['text-muted', "{{ lang._('deactivated') }}"]
        };
        const configs = {
            'applied': "{{ lang._('applied') }}",
            'modified': "{{ lang._('modified') }}",
            'error': "{{ lang._('error') }}",
            'deactivating': "{{ lang._('deactivating') }}",
            'deactivated': "{{ lang._('deactivated') }}"
        };
        /* why an access point is or is not a RADIUS client (radius.php) */
        const radii = {
            'client': "{{ lang._('client %s') }}",
            'covered': "{{ lang._('covered by your client %s') }}",
            'shared': "{{ lang._('shares the address of %s') }}",
            'own': "{{ lang._('this firewall\'s address %s, left out') }}",
            'none': "{{ lang._('no address') }}",
            'deactivated': "{{ lang._('deactivated') }}"
        };

        function count(n) {
            return n === null || n === undefined || n === '' ? '-' : Number(n).toLocaleString();
        }

        /* a date, a name or the system's own words are one piece: in a line that runs from right to left each
           keeps its own order */
        function whole(text) {
            return '\u2068' + text + '\u2069';
        }

        /* text with such pieces in it: each in an element of its own, so that none is copied with a mark */
        function put($where, text) {
            return $where.html($('<span/>').text(text).html().replace(/\u2068/g, '<bdi>').replace(/\u2069/g, '</bdi>'));
        }

        function when(ts) {
            return ts ? whole(new Date(ts * 1000).toLocaleString()) : '-';
        }

        /* the host of the server's address, for the lines */
        function host(url) {
            const found = /^https:\/\/([^\/]+)/.exec(plain(url));
            return found ? found[1] : plain(url);
        }

        /* one quiet line under the cards: plain text, or hidden when there is none */
        function line(id, text) {
            if (!text) {
                $(id).hide().text('');
            } else {
                put($(id), text).show();
            }
        }

        /* the RADIUS line, plain text: what is on, and what the last putting in order found; whether it is a
           warning; and whether it is an explanation - what RADIUS clients would do while it is off - shown
           with full help */
        function radius_line(data) {
            const r = data.radius || {};
            if (!r.enabled) {
                /* turned off, and the plugin's clients still in FreeRADIUS: the self-check has it left as it is
                   (radius.php 'held'), or taking them out failed, or FreeRADIUS was not given it. cron's next off
                   (status.py off_due()) takes them out - within the hour, or after a later check passed */
                if (r.installed && r.status === 'held' && r.clients > 0) {
                    return [true, plain("{{ lang._('RADIUS: %s access points stay clients of Services: FreeRADIUS, which the self-check leaves as it is until a later check passes; they are taken out within the hour after that.') }}").replace('%s', count(r.clients))
                        + ' ' + plain("{{ lang._('The check looks again within the hour; each look, and what it found, is in the system log under os-openwisp.') }}")];
                }
                if (r.status === 'failed' && (r.clients > 0 || r.applied === false)) {
                    return [true, plain("{{ lang._('RADIUS clients could not be put in order:') }}") + ' ' + whole(plain(r.error))];
                }
                return [false, plain("{{ lang._('RADIUS: the access points can be made clients of Services: FreeRADIUS (Settings, RADIUS clients); OPNsense can take the server\'s own RADIUS for its logins in System: Access: Servers.') }}"), true];
            }
            /* held off by the self-check (radius.php 'held'), os-freeradius there: what its check found, as one
               sentence, and where each look of the check is - its lines in the system log, under the plugin's
               name, one look an hour while a part is off (cron.d/openwisp-selfcheck) */
            if (r.installed && r.status === 'held') {
                const found = plain(r.error || '').replace(/[\s.;]+$/, '');
                return [true, plain("{{ lang._('RADIUS clients is on, but the self-check switched it off until a later check passes: os-freeradius is installed, and FreeRADIUS is left as it is - no client added, changed or taken out. What the check found:') }}")
                    + (found ? ' ' + whole(found) + '.' : '')
                    + ' ' + plain("{{ lang._('The check looks again within the hour; each look, and what it found, is in the system log under os-openwisp.') }}")];
            }
            if (r.installed === false) {
                return [true, plain("{{ lang._('RADIUS clients is on, but os-freeradius is not installed, so no access point is made a client: it is in System: Firmware: Plugins.') }}")];
            }
            if (r.status === 'failed') {
                return [true, plain("{{ lang._('RADIUS clients could not be put in order:') }}") + ' ' + whole(plain(r.error))];
            }
            if (r.status === 'secret' || r.secret === false) {
                return [true, plain("{{ lang._('RADIUS clients is on without a secret: Settings, RADIUS secret.') }}")];
            }
            if (!r.at || r.status === 'waiting') {
                return [false, plain("{{ lang._('RADIUS: the access points are made clients of Services: FreeRADIUS after the first read.') }}")];
            }
            let text = plain("{{ lang._('RADIUS: %s access points are clients of Services: FreeRADIUS.') }}").replace('%s', count(r.clients));
            let warn = false;
            if (r.freeradius_on === false) {
                text += ' ' + plain("{{ lang._('FreeRADIUS itself is off in Services: FreeRADIUS.') }}");
                warn = true;
            }
            if (r.freeradius_running === false) {
                text += ' ' + plain("{{ lang._('FreeRADIUS is not running after the plugin\'s last change: its log is in Services: FreeRADIUS.') }}");
                warn = true;
            }
            /* radius.php's brake: what the server's answer would have taken out, and why it was not */
            if (r.held) {
                text += ' ' + plain("{{ lang._('%s of them are kept while their access points are missing from the server\'s answer: for an hour of reads that work, or until Apply.') }}").replace('%s', count(r.held));
                warn = true;
            }
            if (r.blocked) {
                text += ' ' + plain("{{ lang._('The server\'s last answer would take out %s of them, more than half: none is taken out until Apply.') }}").replace('%s', count(r.blocked));
                warn = true;
            }
            if (r.foreign && r.foreign.length) {
                text += ' ' + plain("{{ lang._('Your own clients with a name beginning openwisp-, left as they are: %s.') }}").replace('%s', r.foreign.map(plain).map(whole).join(', '));
            }
            return [warn, text];
        }

        /*
         * Four cards: the server - its state, and the time of the read or its error, in clear words
         * when it does not answer - then the access points with the healthy ones,
         * those with a problem or critical, and the clients now. A server without openwisp-monitoring
         * gives the access points only.
         */
        function draw(data) {
            const $cards = $('#ow-cards').empty();
            /* an Apply whose call failed hands the request itself, whose `state` is a function */
            if (!data || typeof data.state !== 'string' || data.state === 'unreadable') {
                $cards.append(card('bad', 'fa-server', "{{ lang._('Server') }}", "{{ lang._('Its status could not be read.') }}",
                    data && data.error ? failure(data.error) : ''));
                $.each(['#ow-busy', '#ow-read', '#ow-stale', '#ow-orgs', '#ow-truncated', '#ow-radius', '#ow-noclients',
                    '#ow-points-empty', '#ow-clients-empty'], function (i, id) {
                    line(id, '');
                });
                $('#ow-radius-help').toggle(false);
                return;
            }
            const state = states[data.state] || states.failing;
            let sub = state[2];
            if (data.state === 'connected') {
                sub = plain("{{ lang._('read at %s') }}").replace('%s', when(data.at));
            } else if (data.state === 'failing') {
                sub = failure(data.error);
            } else if (data.state === 'late') {
                /* since when: the last read tried - cron's reads have stopped, or the lock is held */
                sub = plain(state[2]).replace('%s', when(data.tried));
            }
            $cards.append(card(state[0], 'fa-server', "{{ lang._('Server') }}", state[1], sub));

            const c = data.counts || {};
            const has = !!data.at;
            const health = has && data.monitoring === true;
            $cards.append(card('', 'fa-wifi', "{{ lang._('Access points') }}", has ? count(c.points) : '-',
                !has ? '' : (health ? plain("{{ lang._('%s healthy') }}").replace('%s', count(c.ok)) :
                    "{{ lang._('health not reported') }}")));
            $cards.append(card(!health ? '' : (c.critical ? 'bad' : (c.problem ? 'warn' : 'ok')), 'fa-exclamation-triangle',
                "{{ lang._('Problem or critical') }}", health ? count((c.problem || 0) + (c.critical || 0)) : '-',
                !has ? '' : (!health ? "{{ lang._('no monitoring on the server') }}" :
                    plain("{{ lang._('%s critical') }}").replace('%s', count(c.critical)) + ' · ' +
                    plain("{{ lang._('%s with a problem') }}").replace('%s', count(c.problem)) +
                    (c.unknown ? ' · ' + plain("{{ lang._('%s unknown') }}").replace('%s', count(c.unknown)) : ''))));
            $cards.append(card('', 'fa-users', "{{ lang._('Clients now') }}", health ? count(c.clients) : '-',
                health ? plain("{{ lang._('on %s access points') }}").replace('%s', count(c.with_clients)) : ''));

            /* an Apply that found a read under way: what it saved is put in force by the next minute's read */
            line('#ow-busy', data.busy ? plain("{{ lang._('A read was under way: what Apply saved takes effect with the next minute\'s read.') }}") : '');
            line('#ow-read', data.enabled && data.url ? plain("{{ lang._('Read from %s every minute.') }}").replace('%s', whole(host(data.url))) : '');
            line('#ow-stale', data.state === 'failing' && has ?
                plain("{{ lang._('Shown: the read of %s - the server has not answered since.') }}").replace('%s', when(data.at)) : '');
            line('#ow-orgs', has && data.organizations_error ?
                plain("{{ lang._('Organization names could not be read, as the account may not see the organizations:') }}") + ' ' +
                failure(data.organizations_error) : '');
            line('#ow-truncated', has && data.truncated ?
                plain("{{ lang._('More than this page keeps: the first 5,000 access points and 20,000 clients are shown.') }}") : '');
            const r = radius_line(data);
            line('#ow-radius', r[2] ? '' : r[1]);
            $('#ow-radius').toggleClass('text-warning', r[0]);
            put($('#ow-radius-help-text'), r[2] ? r[1] : '');
            $('#ow-radius-help').toggle(!!r[2]);
            line('#ow-noclients', has && data.monitoring === false ?
                plain("{{ lang._('Server has no monitoring module: it reports no health and no clients.') }}") : '');

            /* an empty grid says why and what to do: off, not set, or nothing read yet, comes first. The
               grids list what the last read kept, and the status counts the same read; neither grid is
               edited here. Without a monitoring module the Clients tab's own line says why. Nothing read in
               any other state (null): no line, as no reason is known. */
            const why = data.state === 'off' ? "{{ lang._('OpenWISP is off: turn it on in Settings.') }}" :
                (data.state === 'unset' ? "{{ lang._('No server or no token is set: fill in Server and API token in Settings, then Apply.') }}" :
                    (!has ? (data.state === 'failing' ? "{{ lang._('Nothing read yet: the server does not answer, as the Server card says.') }}" :
                        (data.state === 'waiting' ? "{{ lang._('Nothing read yet: the first read comes within a minute.') }}" : null)) : ''));
            line('#ow-points-empty', !c.points && why !== null ? plain(why || "{{ lang._('No access point yet: the server lists none that this account can see.') }}") : '');
            line('#ow-clients-empty', !c.clients && why !== null && (why || data.monitoring !== false) ?
                plain(why || "{{ lang._('No client is on the access points now.') }}") : '');
        }

        let first = true;

        function refresh() {
            ajaxGet('/api/openwisp/service/status', {}, function (data) {
                draw(data);
                /* off or not set, and no tab asked for: the page opens on Settings */
                if (first && data && (data.state === 'off' || data.state === 'unset') && window.location.hash === '') {
                    $('a[href="#settings"]').tab('show');
                }
                first = false;
            });
        }

        function reload() {
            $('#grid-points').bootgrid('reload');
            $('#grid-clients').bootgrid('reload');
        }

        /* the grids' cells: every value written as text */
        function cell(value) {
            return value === null || value === undefined || value === '' ? '-' : put($('<span/>'), plain(value)).html();
        }

        /* a name or an address, in a cell of its own or not: one piece */
        function piece(value) {
            return value === null || value === undefined || value === '' ? '-' : cell(whole(plain(value)));
        }

        $('#grid-points').UIBootgrid({
            search: '/api/openwisp/service/points',
            options: {
                selection: false,
                responsive: true,
                formatters: {
                    text: function (column, row) {
                        return piece(row[column.id]);
                    },
                    health: function (column, row) {
                        const found = healths[row.health];
                        if (!found) {
                            return cell(row.health);
                        }
                        return $('<span/>').addClass(found[0]).text(plain(found[1])).prop('outerHTML');
                    },
                    config: function (column, row) {
                        const said = configs[row.config] !== undefined ? plain(configs[row.config]) : plain(row.config);
                        if (!said) {
                            return '-';
                        }
                        const $span = $('<span/>').text(said);
                        if (row.config_error) {
                            $span.attr('title', plain(row.config_error)).addClass('text-danger');
                        }
                        return $span.prop('outerHTML');
                    },
                    count: function (column, row) {
                        return cell(count(row[column.id]));
                    },
                    radius: function (column, row) {
                        const said = radii[row.radius];
                        if (said === undefined) {
                            return '-';
                        }
                        return cell(plain(said).replace('%s', whole(plain(row.radius_by))));
                    }
                }
            }
        });

        $('#grid-clients').UIBootgrid({
            search: '/api/openwisp/service/clients',
            options: {
                selection: false,
                responsive: true,
                formatters: {
                    text: function (column, row) {
                        return piece(row[column.id]);
                    },
                    standard: function (column, row) {
                        return row.standard ? cell('Wi-Fi ' + row.standard) : '-';
                    },
                    since: function (column, row) {
                        return row.since ? cell(when(row.since)) : '-';
                    }
                }
            }
        });

        $('#refreshAct').click(function () {
            refresh();
            reload();
        });

        mapDataToFormUI({'frm_general': '/api/openwisp/settings/get'}).done(function () {
            $('.selectpicker').selectpicker('refresh');
        });

        /* Apply: saved, then put in force - a read at once where it is on - and the page drawn from it */
        $('#applyAct').click(function () {
            const $button = $(this).prop('disabled', true);
            $('#frm_general_progress').addClass('fa fa-spinner fa-pulse');
            const done = function () {
                $('#frm_general_progress').removeClass('fa fa-spinner fa-pulse');
                $button.prop('disabled', false);
            };
            saveFormToEndpoint('/api/openwisp/settings/set', 'frm_general', function () {
                ajaxCall('/api/openwisp/service/reconfigure', {}, function (data) {
                    done();
                    draw(data);
                    reload();
                });
            }, false, done);
        });

        /* Test: the server, the token and the timeout saved - Enable and RADIUS clients wait for Apply -
           then one short question of each list with what was saved; nothing kept */
        function tested(data) {
            if (!data || data.ok !== true) {
                return ['text-danger', failure(data && data.error ? data.error : {code: 'unreadable', detail: ''})];
            }
            let said = plain("{{ lang._('Connected: %s access points.') }}").replace('%s', count(data.points));
            if (data.organizations !== null && data.organizations !== undefined) {
                said += ' ' + plain("{{ lang._('Organizations: %s.') }}").replace('%s', count(data.organizations));
            } else if (data.organizations_error) {
                said += ' ' + plain("{{ lang._('Organization names could not be read, as the account may not see the organizations:') }}") +
                    ' ' + failure(data.organizations_error);
            }
            if (data.monitoring) {
                said += ' ' + plain("{{ lang._('Clients now: %s.') }}").replace('%s', count(data.clients));
            } else {
                said += ' ' + plain("{{ lang._('Server has no monitoring module: it reports no health and no clients.') }}");
            }
            return ['text-success', said];
        }

        $('#testAct').click(function () {
            const $button = $(this).prop('disabled', true);
            $('#ow-test-progress').addClass('fa fa-spinner fa-pulse');
            line('#ow-test-result', '');
            const done = function () {
                $('#ow-test-progress').removeClass('fa fa-spinner fa-pulse');
                $button.prop('disabled', false);
            };
            saveFormToEndpoint('/api/openwisp/settings/connection', 'frm_general', function () {
                ajaxCall('/api/openwisp/service/test', {}, function (data) {
                    done();
                    const said = tested(data);
                    line('#ow-test-result', said[1]);
                    $('#ow-test-result').removeClass('text-success text-danger').addClass(said[0]);
                });
            }, false, done);
        });

        cards_wait('#ow-cards', ["{{ lang._('Server') }}", "{{ lang._('Access points') }}", "{{ lang._('Problem or critical') }}",
            "{{ lang._('Clients now') }}"]);
        refresh();
        full_help();
        keep_tab();
    });
</script>

<div class="xgs-cards xgs-top" id="ow-cards"></div>
<div class="text-muted clearfix ow-lines">
    <button id="refreshAct" class="btn btn-default btn-xs pull-right" type="button" title="{{ lang._('Refresh') }}"><i class="fa fa-fw fa-refresh"></i></button>
    {# explanations of the page: shown with full help; the RADIUS one only while RADIUS clients is off #}
    <div class="hidden" data-for="help_for_page">{{ lang._('Read only: the server\'s REST API is asked, and nothing on the server is changed. Health and clients are as the server last learned them from its checks and from its agent on each access point.') }}</div>
    <div id="ow-busy" class="text-warning" style="display: none;"></div>
    <div id="ow-read" style="display: none;"></div>
    <div id="ow-stale" class="text-warning" style="display: none;"></div>
    <div id="ow-orgs" class="text-warning" style="display: none;"></div>
    <div id="ow-truncated" class="text-warning" style="display: none;"></div>
    <div id="ow-radius" style="display: none;"></div>
    <div id="ow-radius-help" style="display: none;"><div id="ow-radius-help-text" class="hidden" data-for="help_for_page"></div></div>
</div>

<ul class="nav nav-tabs" data-tabs="tabs" id="maintabs">
    <li class="active"><a data-toggle="tab" href="#points">{{ lang._('Access points') }}</a></li>
    <li><a data-toggle="tab" href="#clients">{{ lang._('Clients') }}</a></li>
    <li><a data-toggle="tab" href="#settings">{{ lang._('Settings') }}</a></li>
</ul>

<div class="tab-content content-box">
    <div id="points" class="tab-pane active">
        <div class="ow-bar clearfix">
            <span class="pull-right">
                <span><i class="fa fa-info-circle fa-sm fa-fw text-primary"></i> <small>{{ lang._('full help') }}</small> <a href="#"><i class="fa fa-toggle-off fa-fw text-danger" id="show_all_help_points"></i></a></span>
            </span>
            <span class="text-muted">{{ lang._('Each access point the OpenWISP server manages, as it was last read.') }}</span>
        </div>
        <table id="grid-points" class="table table-condensed table-hover table-striped table-responsive">
            <thead>
                <tr>
                    <th data-column-id="id" data-type="string" data-identifier="true" data-visible="false">{{ lang._('ID') }}</th>
                    <th data-column-id="name" data-formatter="text" data-type="string">{{ lang._('Name') }}</th>
                    <th data-column-id="organization" data-formatter="text" data-type="string" data-visible="false">{{ lang._('Organization') }}</th>
                    <th data-column-id="health" data-formatter="health" data-type="string" data-width="8em">{{ lang._('Health') }}</th>
                    <th data-column-id="config" data-formatter="config" data-type="string" data-width="9em">{{ lang._('Configuration') }}</th>
                    <th data-column-id="clients" data-formatter="count" data-type="numeric" data-width="6em">{{ lang._('Clients') }}</th>
                    <th data-column-id="last_ip" data-formatter="text" data-type="string">{{ lang._('Last address') }}</th>
                    <th data-column-id="management_ip" data-formatter="text" data-type="string" data-visible="false">{{ lang._('Management address') }}</th>
                    <th data-column-id="model" data-formatter="text" data-type="string" data-visible="false">{{ lang._('Model') }}</th>
                    <th data-column-id="os" data-formatter="text" data-type="string" data-visible="false">{{ lang._('Firmware') }}</th>
                    <th data-column-id="mac" data-formatter="text" data-type="string" data-visible="false">{{ lang._('MAC address') }}</th>
                    <th data-column-id="radius" data-formatter="radius" data-type="string" data-sortable="false">{{ lang._('RADIUS') }}</th>
                </tr>
            </thead>
            <tbody></tbody>
            <tfoot></tfoot>
        </table>
        <div id="ow-points-empty" class="text-muted ow-note" style="display: none;"></div>
    </div>
    <div id="clients" class="tab-pane">
        <div class="ow-bar clearfix">
            <span class="pull-right">
                <span><i class="fa fa-info-circle fa-sm fa-fw text-primary"></i> <small>{{ lang._('full help') }}</small> <a href="#"><i class="fa fa-toggle-off fa-fw text-danger" id="show_all_help_clients"></i></a></span>
            </span>
            <span class="text-muted">{{ lang._('Each client on the access points, as the server last learned it.') }}</span>
        </div>
        <div id="ow-noclients" class="text-muted ow-note" style="display: none;"></div>
        <table id="grid-clients" class="table table-condensed table-hover table-striped table-responsive">
            <thead>
                <tr>
                    <th data-column-id="id" data-type="string" data-identifier="true" data-visible="false">{{ lang._('ID') }}</th>
                    <th data-column-id="mac" data-formatter="text" data-type="string">{{ lang._('MAC address') }}</th>
                    <th data-column-id="vendor" data-formatter="text" data-type="string">{{ lang._('Vendor') }}</th>
                    <th data-column-id="point" data-formatter="text" data-type="string">{{ lang._('Access point') }}</th>
                    <th data-column-id="ssid" data-formatter="text" data-type="string">{{ lang._('SSID') }}</th>
                    <th data-column-id="interface" data-formatter="text" data-type="string" data-visible="false">{{ lang._('Interface') }}</th>
                    <th data-column-id="standard" data-formatter="standard" data-type="string" data-width="7em">{{ lang._('Standard') }}</th>
                    <th data-column-id="since" data-formatter="since" data-type="numeric">{{ lang._('Since') }}</th>
                    <th data-column-id="organization" data-formatter="text" data-type="string" data-visible="false">{{ lang._('Organization') }}</th>
                </tr>
            </thead>
            <tbody></tbody>
            <tfoot></tfoot>
        </table>
        <div id="ow-clients-empty" class="text-muted ow-note" style="display: none;"></div>
    </div>
    <div id="settings" class="tab-pane">
        {{ partial("layout_partials/base_form", ['fields': generalForm, 'id': 'frm_general', 'apply_btn_id': 'applyAct']) }}
        <div class="ow-test">
            <button id="testAct" class="btn btn-default" type="button"><i id="ow-test-progress"></i> {{ lang._('Test connection') }}</button>
            <span id="ow-test-result" style="display: none;"></span>
            <div class="text-muted ow-test-note">{{ lang._('Test saves Server, API token and Timeout, then tries them; while OpenWISP is on, they are read from the next minute. Enable and RADIUS clients are put in force by Apply.') }}</div>
        </div>
    </div>
</div>

{{ partial("OPNsense/OpenWISP/credit") }}
