<?php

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
 * The access points as clients of os-freeradius (library OPNsense\OpenWISP\Radius, and
 * scripts/openwisp/radius.php), with stand-ins for os-freeradius's Client model - an ArrayField of
 * clients with enabled, name, secret, ip and require_ma, as os-freeradius 1.10.3 has it - and, for
 * radius.php, for what it loads of OPNsense: the configuration and its lock, configd, the plugin's model.
 *
 * What is checked: which clients are the plugin's (made by it - their uuid in its list - and named so),
 * a client's name made from an access point's, never one of the owner's names, the addresses a NAS can
 * send from, an entry of the owner's covering an address (an address or a network, IPv4 and IPv6), this
 * firewall's own addresses; each access point's state - a client, deactivated, no address, this
 * firewall's address, covered by the owner's entry, sharing another's address - in name order, two names
 * alike told apart; the model put in order - added asking for Message-Authenticator, its address or
 * secret made the wanted one, renamed, removed, kept by the brake, the owner's untouched (one named
 * openwisp- among them), an entry switched off by hand left off; the brake - a client whose access point
 * is missing kept for an hour of reads that work, longer while the list is cut short, one whose access
 * point is there and is no client going at once, none going when more than half would, a successor not
 * counted, Apply forcing; and radius.php: os-freeradius absent, the configuration locked before it is
 * read, a first putting in order and its list of uuids, nothing saved when nothing changes, FreeRADIUS
 * restarted as its own Apply does - started only where it is on - and asked whether it runs, and again
 * by the next runs while it does not; its configuration not written - said, kept, done by the next run,
 * which leaves FreeRADIUS running until it can be; configd never asked while the configuration is locked;
 * an empty answer and the brake, Apply's --force, off, no secret, no read yet, a refusal of the model,
 * the secret in no answer; held off by the self-check - nothing read, saved or asked, what the last
 * answer said of the clients kept, and what the check found said.
 *
 *   php tools/test-radius.php
 */

namespace OPNsense\Freeradius {
    class Field
    {
        public $fields;
        public $uuid;

        public function __construct(array $fields, $uuid = '')
        {
            $this->fields = $fields;
            $this->uuid = $uuid;
        }

        public function __get($name)
        {
            return (string)($this->fields[$name] ?? '');
        }

        public function setNodes(array $values)
        {
            foreach ($values as $key => $value) {
                $this->fields[$key] = (string)$value;
            }
        }

        public function getAttribute($key)
        {
            return $key === 'uuid' ? $this->uuid : null;
        }
    }

    class Items
    {
        public $items = [];
        private $next = 1;

        public function iterateItems()
        {
            foreach ($this->items as $uuid => $node) {
                yield $uuid => $node;
            }
        }

        public function Add()
        {
            $uuid = sprintf('0c0c0c0c-0000-4000-8000-%012d', $this->next++);
            $this->items[$uuid] = new Field([], $uuid);
            return $this->items[$uuid];
        }

        public function del($uuid)
        {
            unset($this->items[$uuid]);
        }
    }

    class Model
    {
        public $clients;

        public function __construct(array $entries = [])
        {
            $this->clients = (object)['client' => new Items()];
            foreach ($entries as $uuid => $fields) {
                $this->clients->client->items[$uuid] = new Field($fields, $uuid);
            }
        }

        /* [uuid => fields] */
        public function rows()
        {
            $out = [];
            foreach ($this->clients->client->items as $uuid => $node) {
                $out[$uuid] = $node->fields;
            }
            return $out;
        }
    }
}

namespace {
    require dirname(__DIR__) . '/src/opnsense/mvc/app/library/OPNsense/OpenWISP/Radius.php';

    use OPNsense\Freeradius\Model;
    use OPNsense\OpenWISP\Radius;

    $failed = 0;
    $checks = 0;

    function check($ok, $what)
    {
        global $failed, $checks;
        $checks++;
        if (!$ok) {
            $failed++;
            echo "FAIL $what\n";
        } else {
            echo "ok   $what\n";
        }
    }

    function same($got, $want, $what)
    {
        check($got === $want, $what . ($got === $want ? '' : ' - got ' . json_encode($got) . ', want ' . json_encode($want)));
    }

    const U_OWNER = '00000000-0000-4000-8000-00000000000a';
    const U_MOVED = '00000000-0000-4000-8000-00000000000b';
    const U_RENAMED = '00000000-0000-4000-8000-00000000000c';
    const U_GONE = '00000000-0000-4000-8000-00000000000d';
    const U_NAMED = '00000000-0000-4000-8000-00000000000e';

    /* --- the library ------------------------------------------------------------------------------- */

    same([Radius::owned('openwisp-ap-hall', U_MOVED, [U_MOVED]), Radius::owned('openwisp-ap-hall', U_NAMED, [U_MOVED]),
          Radius::owned('ap-hall', U_MOVED, [U_MOVED]), Radius::owned('OpenWISP-ap', U_MOVED, [U_MOVED]),
          Radius::owned(' openwisp-x', U_MOVED, [U_MOVED])],
         [true, false, false, false, false], 'owned: made by the plugin (its uuid listed) and named openwisp-, as written - not the name alone');
    same(Radius::listed(' 00000000-0000-4000-8000-00000000000B,nope,,' . U_MOVED . ',' . U_GONE), [U_MOVED, U_GONE],
         'listed: the uuids of radius_clients, once each, in lower case; anything else left out');
    same([Radius::clientName('ap-hall', 'x'), Radius::clientName('AP Hall #2 "east"', 'x'), Radius::clientName('...', '9a1e-0c52-ffff-0000'),
          Radius::clientName('', ''), strlen(Radius::clientName(str_repeat('a', 100), 'x'))],
         ['openwisp-ap-hall', 'openwisp-AP-Hall-2-east', 'openwisp-9a1e0c52ffff', 'openwisp-ap', 64],
         'clientName: letters, digits, dots, dashes, underscores; the id where nothing is left; 64 at most');
    same(array_map([Radius::class, 'address'], ['192.0.2.21', ' 2001:DB8:0::23 ', '0.0.0.0', '127.0.0.1', '169.254.1.1', '224.0.0.1',
                                                 '255.255.255.255', '240.0.0.1', '::', '::1', 'fe80::1', 'febf::1', 'fec0::1', 'ff02::1',
                                                 '::ffff:192.0.2.21', 'fe80::1%em0', '192.0.2.0/24', 'nope', '']),
         ['192.0.2.21', '2001:db8::23', null, null, null, null, null, null, null, null, null, null, 'fec0::1', null, null, null, null,
          null, null], 'address: one a NAS sends from, compressed; none of the special ones, no zone, no network');
    same([Radius::covers('192.0.2.128/25', '192.0.2.200'), Radius::covers('192.0.2.128/25', '192.0.2.21'),
          Radius::covers('192.0.2.21', '192.0.2.21'), Radius::covers('192.0.2.21/32', '192.0.2.22'), Radius::covers('0.0.0.0/0', '198.51.100.1'),
          Radius::covers('2001:db8::/64', '2001:db8::23'), Radius::covers('2001:db8:1::/48', '2001:db8::23'),
          Radius::covers('192.0.2.0/24', '2001:db8::23'), Radius::covers('192.0.2.0/33', '192.0.2.1'), Radius::covers('192.0.2.0/x', '192.0.2.1'),
          Radius::covers('', '192.0.2.1'), Radius::covers('192.0.2.0/20', '192.0.15.255'), Radius::covers('192.0.2.0/23', '192.0.3.1')],
         [true, false, true, false, true, true, false, false, false, false, false, true, true],
         'covers: an address or a network holding it, IPv4 and IPv6; not across families, not a mask out of bounds');
    same(Radius::ownAddresses(['em0' => ['unicast' => [['family' => 18], ['family' => 2, 'address' => '192.0.2.1'],
                                                        ['family' => 28, 'address' => 'fe80::1%em0'], ['family' => 28, 'address' => '2001:DB8::1']]],
                               'lo0' => ['unicast' => [['family' => 2, 'address' => '127.0.0.1']]], 'odd' => 'x']),
         ['192.0.2.1', 'fe80::1', '2001:db8::1', '127.0.0.1'], 'ownAddresses: every address of every interface, the zone left out');

    $points = [
        ['id' => 'p3', 'name' => 'guest-lobby', 'last_ip' => '2001:db8::23', 'management_ip' => '', 'health' => 'problem', 'config' => 'modified'],
        ['id' => 'p1', 'name' => 'ap-hall', 'last_ip' => '192.0.2.21', 'management_ip' => '198.51.100.21', 'health' => 'ok', 'config' => 'applied'],
        ['id' => 'p2', 'name' => 'ap-roof', 'last_ip' => '192.0.2.200', 'management_ip' => '', 'health' => 'critical', 'config' => 'error'],
        ['id' => 'p4', 'name' => 'old-store', 'last_ip' => '192.0.2.40', 'management_ip' => '', 'health' => 'deactivated', 'config' => ''],
        ['id' => 'p5', 'name' => 'ap-hall-annex', 'last_ip' => '192.0.2.21', 'management_ip' => '', 'health' => 'ok', 'config' => 'applied'],
        ['id' => 'p6', 'name' => 'behind-nat', 'last_ip' => '203.0.113.1', 'management_ip' => '', 'health' => 'ok', 'config' => 'applied'],
        ['id' => 'p7', 'name' => 'ap.hall', 'last_ip' => '192.0.2.77', 'management_ip' => '', 'health' => 'unknown', 'config' => 'deactivating'],
        ['id' => 'p8', 'name' => 'no-ip', 'last_ip' => null, 'management_ip' => '', 'health' => 'ok', 'config' => 'applied'],
        ['id' => 'p9', 'name' => 'ap hall', 'last_ip' => '192.0.2.31', 'management_ip' => '', 'health' => 'ok', 'config' => 'applied'],
    ];
    $others = [['name' => 'switches', 'ip' => '192.0.2.128/25'], ['name' => 'old', 'ip' => '']];
    $plan = Radius::wanted($points, 'last_ip', ['203.0.113.1', '127.0.0.1'], $others);
    same($plan['wanted'], ['openwisp-ap-hall' => '192.0.2.31', 'openwisp-ap-hall-2' => '192.0.2.21', 'openwisp-guest-lobby' => '2001:db8::23'],
         'wanted: a client for each access point left, two names alike told apart ("ap hall" sorts before "ap-hall")');
    same($plan['points'], [
        'p9' => ['state' => 'client', 'by' => 'openwisp-ap-hall'],
        'p1' => ['state' => 'client', 'by' => 'openwisp-ap-hall-2'],
        'p5' => ['state' => 'shared', 'by' => 'openwisp-ap-hall-2'],
        'p2' => ['state' => 'covered', 'by' => 'switches'],
        'p7' => ['state' => 'deactivated', 'by' => ''],
        'p6' => ['state' => 'own', 'by' => '203.0.113.1'],
        'p3' => ['state' => 'client', 'by' => 'openwisp-guest-lobby'],
        'p8' => ['state' => 'none', 'by' => ''],
        'p4' => ['state' => 'deactivated', 'by' => ''],
    ], 'wanted: each access point\'s state in name order - shared, covered, deactivated (its health or its configuration), own, none');
    same(Radius::wanted(array_reverse($points), 'last_ip', ['203.0.113.1'], $others), $plan,
         'wanted: the same whatever order the server gave them in');
    $by = Radius::wanted($points, 'management_ip', [], []);
    same([$by['wanted'], $by['points']['p1'], $by['points']['p2']], [['openwisp-ap-hall' => '198.51.100.21'],
         ['state' => 'client', 'by' => 'openwisp-ap-hall'], ['state' => 'none', 'by' => '']], 'wanted: by the management address');
    $named = Radius::wanted($points, 'last_ip', ['203.0.113.1'], array_merge($others, [['name' => 'openwisp-guest-lobby', 'ip' => '']]));
    same([$named['points']['p3'], isset($named['wanted']['openwisp-guest-lobby'])], [['state' => 'client', 'by' => 'openwisp-guest-lobby-2'], false],
         'wanted: a name an entry of the owner\'s has is never a client\'s of the plugin\'s');

    /* reconcile */
    $listed = [U_MOVED, U_RENAMED, U_GONE];
    $model = new Model([
        U_OWNER => ['enabled' => '1', 'name' => 'switches', 'secret' => 'owners-own', 'ip' => '192.0.2.128/25', 'require_ma' => '1'],
        U_MOVED => ['enabled' => '1', 'name' => 'openwisp-ap-hall', 'secret' => 'old-one-here', 'ip' => '192.0.2.99', 'require_ma' => '0'],
        U_RENAMED => ['enabled' => '0', 'name' => 'openwisp-was-the-lobby', 'secret' => 'shared-one-here', 'ip' => '2001:db8::23', 'require_ma' => '1'],
        U_GONE => ['enabled' => '1', 'name' => 'openwisp-removed-ap', 'secret' => 'shared-one-here', 'ip' => '192.0.2.50', 'require_ma' => '0'],
        U_NAMED => ['enabled' => '1', 'name' => 'openwisp-server', 'secret' => 'owners-other', 'ip' => '198.51.100.5', 'require_ma' => '0'],
    ]);
    same(Radius::match($model, $plan['wanted'], $listed), [[U_MOVED => 'openwisp-ap-hall'], [U_RENAMED => 'openwisp-guest-lobby'],
         [U_GONE => 'openwisp-removed-ap'], ['openwisp-ap-hall-2' => '192.0.2.21']],
         'match: by name, by address, going, to add - the owner\'s openwisp-server none of them');
    $done = Radius::reconcile($model, $plan['wanted'], 'shared-one-here', $listed);
    same($done['changes'], ['openwisp-ap-hall: address 192.0.2.99 made 192.0.2.31', 'openwisp-was-the-lobby: renamed openwisp-guest-lobby',
                            'openwisp-removed-ap: removed', 'openwisp-ap-hall-2: added, 192.0.2.21'],
         'reconcile: an address made the wanted one, a client renamed by its address, one removed, one added');
    $added = '0c0c0c0c-0000-4000-8000-000000000001';
    same($done['listed'], [U_MOVED, U_RENAMED, $added], 'reconcile: the plugin\'s list after it - kept, renamed, added; the removed one out');
    $rows = $model->rows();
    same([$rows[U_OWNER], $rows[U_NAMED]['name'], $rows[U_NAMED]['secret']],
         [['enabled' => '1', 'name' => 'switches', 'secret' => 'owners-own', 'ip' => '192.0.2.128/25', 'require_ma' => '1'], 'openwisp-server',
          'owners-other'], 'reconcile: the owner\'s entries untouched, his openwisp-server among them');
    same([$rows[U_MOVED]['secret'], $rows[U_RENAMED]['enabled'], $rows[U_RENAMED]['require_ma'], isset($rows[U_GONE])],
         ['shared-one-here', '0', '1', false], 'reconcile: the secret made Settings\' one; switched off or given Message-Authenticator by hand, left so');
    same($rows[$added], ['enabled' => '1', 'name' => 'openwisp-ap-hall-2', 'secret' => 'shared-one-here', 'ip' => '192.0.2.21', 'require_ma' => '1'],
         'reconcile: a client added on, asking for Message-Authenticator (every EAP request carries it; BlastRADIUS closed)');
    $listed = $done['listed'];
    same(Radius::reconcile($model, $plan['wanted'], 'shared-one-here', $listed)['changes'], [], 'reconcile again: nothing to change');
    same(Radius::reconcile($model, $plan['wanted'], 'another-secret!', $listed)['changes'],
         ['openwisp-ap-hall: secret made the one in Settings', 'openwisp-guest-lobby: secret made the one in Settings',
          'openwisp-ap-hall-2: secret made the one in Settings'], 'reconcile: a new secret - each client given it, said without it');
    same([Radius::count($model, $listed), Radius::others($model, $listed), Radius::foreign($model, $listed)],
         [3, [['name' => 'switches', 'ip' => '192.0.2.128/25'], ['name' => 'openwisp-server', 'ip' => '198.51.100.5']], ['openwisp-server']],
         'count, others - the owner\'s openwisp-server his - and foreign: named as the plugin\'s, not made by it');
    $kept = Radius::reconcile($model, [], 'another-secret!', $listed, ['openwisp-guest-lobby']);
    same([$kept['changes'], $kept['listed']], [['openwisp-ap-hall: removed', 'openwisp-ap-hall-2: removed'], [U_RENAMED]],
         'reconcile with nothing wanted, one kept by the brake: the rest removed, the kept one listed still');
    same(Radius::reconcile($model, [], '', $kept['listed'])['changes'], ['openwisp-guest-lobby: removed'], 'and nothing kept: it goes too');
    same(array_keys($model->rows()), [U_OWNER, U_NAMED], 'and only the owner\'s left');

    /* the brake: what the server answers is not followed blindly */
    $before = ['points' => ['p1' => ['state' => 'client', 'by' => 'openwisp-a'], 'p2' => ['state' => 'client', 'by' => 'openwisp-b'],
                            'p3' => ['state' => 'client', 'by' => 'openwisp-c'], 'p4' => ['state' => 'client', 'by' => 'openwisp-d']]];
    $going = ['u1' => 'openwisp-a', 'u2' => 'openwisp-b', 'u3' => 'openwisp-c', 'u4' => 'openwisp-d'];
    $now = 1795162530;
    $b = Radius::brake($going, [], $before, 4, $now, true, false, false);
    same([$b['keep'], array_keys($b['held']), $b['held']['openwisp-a'], $b['blocked'], $b['recheck']],
         [['openwisp-a', 'openwisp-b', 'openwisp-c', 'openwisp-d'], ['openwisp-a', 'openwisp-b', 'openwisp-c', 'openwisp-d'],
          ['point' => 'p1', 'since' => $now], 0, $now + 3600],
         'brake, an empty answer that worked: every client kept, each held since now, looked at again in an hour');
    $b = Radius::brake($going, [], $b, 4, $now + 1800, true, false, false);
    same([count($b['keep']), $b['held']['openwisp-a']['since'], $b['recheck']], [4, $now, $now + 3600],
         'brake, half an hour on: kept still, since when unchanged');
    $later = Radius::brake($going, [], $b, 4, $now + 3600, true, false, false);
    same([count($later['keep']), $later['blocked'], $later['recheck'], count($later['held'])], [4, 4, null, 4],
         'brake, an hour on: every one would go - more than half: none goes (blocked), not looked at each minute');
    same(Radius::brake($going, [], $b, 4, $now + 3600, true, false, true), ['keep' => [], 'held' => [], 'blocked' => 0, 'recheck' => null],
         'brake, Apply (forced): the answer followed as it is');
    $states = ['p1' => ['state' => 'client', 'by' => 'openwisp-a'], 'p2' => ['state' => 'client', 'by' => 'openwisp-b'],
               'p3' => ['state' => 'client', 'by' => 'openwisp-c']];
    $one = Radius::brake(['u4' => 'openwisp-d'], $states, $b, 4, $now + 3600, true, false, false);
    same([$one['keep'], $one['held'], $one['blocked']], [[], [], 0], 'brake, one of four missing for an hour: it goes');
    same(Radius::brake(['u4' => 'openwisp-d'], $states, $b, 4, $now + 3600, false, false, false)['keep'], ['openwisp-d'],
         'brake, its hour up but the last read failed: kept until a read works');
    $cut = Radius::brake(['u4' => 'openwisp-d'], $states, $b, 4, $now + 7200, true, true, false);
    same([$cut['keep'], $cut['recheck']], [['openwisp-d'], null], 'brake, the answer\'s access points cut short: a missing one kept, no hour counted');
    $there = $states + ['p4' => ['state' => 'deactivated', 'by' => '']];
    same(Radius::brake(['u4' => 'openwisp-d'], $there, $before, 4, $now, true, false, false)['keep'], [],
         'brake, its access point there and deactivated: it goes at once');
    $all = ['p1' => ['state' => 'none', 'by' => ''], 'p2' => ['state' => 'none', 'by' => ''], 'p3' => ['state' => 'none', 'by' => ''],
            'p4' => ['state' => 'none', 'by' => '']];
    $b3 = Radius::brake($going, $all, $before, 4, $now, true, false, false);
    same([count($b3['keep']), $b3['blocked'], $b3['held']], [4, 4, []], 'brake, every access point there without an address: more than half - none goes');
    $moved = ['p1' => ['state' => 'client', 'by' => 'openwisp-a2'], 'p2' => ['state' => 'client', 'by' => 'openwisp-b2'],
              'p3' => ['state' => 'client', 'by' => 'openwisp-c2'], 'p4' => ['state' => 'client', 'by' => 'openwisp-d2']];
    same(Radius::brake($going, $moved, $before, 4, $now, true, false, false)['keep'], [],
         'brake, every access point renamed and moved: each old client has a successor, so none is held back');
    $acts = ['p1' => ['state' => 'covered', 'by' => 'hall'], 'p2' => ['state' => 'covered', 'by' => 'hall'],
             'p3' => ['state' => 'deactivated', 'by' => ''], 'p4' => ['state' => 'deactivated', 'by' => '']];
    same(Radius::brake($going, $acts, $before, 4, $now, true, false, false), ['keep' => [], 'held' => [], 'blocked' => 0, 'recheck' => null],
         'brake, every access point covered by the owner\'s entry or deactivated in OpenWISP: all go - acts, not a short answer; '
         . 'a covered one left would stop FreeRADIUS once his entry is on');
    same(Radius::brake(['u1' => 'openwisp-a'], [], ['points' => $before['points'], 'held' => ['openwisp-a' => ['point' => 'p1', 'since' => $now + 99]]],
                       1, $now, true, false, false)['held']['openwisp-a']['since'], $now, 'brake, a since in the future: now');
    same(Radius::brake(['u4' => 'openwisp-d'], $there, [], 4, $now, true, false, false, ['openwisp-d' => 'p4'])['keep'], [],
         'brake, the last answer lost: which access point a client is for taken from the answer (whose()), so it goes as it should');
    $whose = new Model([U_MOVED => ['name' => 'openwisp-ap-hall', 'ip' => '192.0.2.99'], U_GONE => ['name' => 'openwisp-x', 'ip' => '192.0.2.21'],
                        U_NAMED => ['name' => 'openwisp-y', 'ip' => '192.0.2.250']]);
    same(Radius::whose($whose, [U_MOVED => 'openwisp-ap-hall', U_GONE => 'openwisp-x', U_NAMED => 'openwisp-y'], $points, 'last_ip'),
         ['openwisp-ap-hall' => 'p1', 'openwisp-x' => 'p1'], 'whose: by the name an access point gives, or by its address; none for a stranger');

    /* --- radius.php, run with a stand-in of what it loads ------------------------------------------- */

    $tmp = sys_get_temp_dir() . '/owisp-radius-' . getmypid();
    @mkdir($tmp . '/script', 0700, true);
    @mkdir($tmp . '/db', 0750, true);
    $library = dirname(__DIR__) . '/src/opnsense/mvc/app/library/OPNsense/OpenWISP/Radius.php';
    $world = $tmp . '/world.json';
    file_put_contents($tmp . '/script/load_phalcon.php', '<?php
namespace {
    /* the self-check\'s record of these runs, there only where a check writes one; not this machine\'s */
    define("OPENWISP_SELFCHECK_RECORD", dirname(getenv("OPENWISP_WORLD")) . "/selfcheck.json");
}
namespace OPNsense\Core {
    function w() { return json_decode(file_get_contents(getenv("OPENWISP_WORLD")), true); }
    function put($w) { file_put_contents(getenv("OPENWISP_WORLD"), json_encode($w)); }
    class Config {
        private static $one = null;
        public static function getInstance() { return self::$one ?: (self::$one = new Config()); }
        public function lock() { $w = w(); $w["events"][] = "lock"; $w["locked"] = true; put($w); return $this; }
        public function unlock() { $w = w(); $w["events"][] = "unlock"; $w["locked"] = false; put($w); return $this; }
        public function save() { $w = w(); $w["clients"] = $GLOBALS["serialized"]; $w["listed"] = $GLOBALS["__stand_in_listed"] ?? $w["listed"]; $w["saves"]++; $w["events"][] = "save"; $w["locked"] = false; put($w); }
    }
    /* configdRun() gives what configd answered with two line ends after it, and nothing at all for an action that broke */
    class Backend {
        public function configdRun($event) {
            $w = w();
            $w["configd"][] = $event;
            $w["asked_locked"] = $w["asked_locked"] || $w["locked"];
            put($w);
            if ($event === "freeradius status") {
                return $w["running"] === null ? "" : ($w["running"] ? "radiusd is running as pid 4242.\n\n" : "radiusd is not running.\n\n");
            }
            if (strpos($event, "template reload ") === 0) {
                return $w["template"] === "" ? "" : $w["template"] . "\n\n";
            }
            return "OK\n\n";
        }
    }
}
namespace OPNsense\OpenWISP {
    require ' . var_export($library, true) . ';
    class Secret { private $v; public function __construct($v) { $this->v = $v; } public function getValue() { return $this->v; } public function __toString() { return ""; } }
    class Msg { private $m; public function __construct($m) { $this->m = $m; } public function getField() { return "general.url"; } public function getMessage() { return $this->m; } }
    class OpenWISP {
        public $general;
        public function __construct() { $w = \OPNsense\Core\w(); $this->general = (object)["radius_secret" => new Secret($w["secret"]), "radius_address" => $w["address"], "radius_clients" => $w["listed"]]; }
        public function performValidation() { $w = \OPNsense\Core\w(); $out = []; foreach ($w["refuse_own"] as $m) { $out[] = new Msg($m); } return $out; }
        public function serializeToConfig() { $GLOBALS["__stand_in_listed"] = (string)$this->general->radius_clients; }
    }
}
namespace OPNsense\Freeradius {
    $w = \OPNsense\Core\w();
    if ($w["installed"]) {
        class F { public $fields; public $uuid; public function __construct($f, $u) { $this->fields = $f; $this->uuid = $u; } public function __get($n) { return (string)($this->fields[$n] ?? ""); } public function setNodes($v) { foreach ($v as $k => $x) { $this->fields[$k] = (string)$x; } } public function getAttribute($k) { return $k === "uuid" ? $this->uuid : null; } }
        class I { public $items = []; public function iterateItems() { foreach ($this->items as $k => $v) { yield $k => $v; } } public function Add() { $w = \OPNsense\Core\w(); $u = sprintf("0c0c0c0c-0000-4000-8000-%012d", ++$w["made"]); \OPNsense\Core\put($w); $this->items[$u] = new F([], $u); return $this->items[$u]; } public function del($u) { unset($this->items[$u]); } }
        class Client {
            public $clients;
            public function __construct() { $w = \OPNsense\Core\w(); $this->clients = (object)["client" => new I()]; foreach ($w["clients"] as $u => $f) { $this->clients->client->items[$u] = new F($f, $u); } $w["events"][] = "read"; \OPNsense\Core\put($w); }
            public function performValidation() { $w = \OPNsense\Core\w(); $out = []; foreach ($w["refuse"] as $m) { $out[] = new Msg($m); } return $out; }
            public function serializeToConfig() { $out = []; foreach ($this->clients->client->items as $u => $n) { $out[$u] = $n->fields; } $GLOBALS["serialized"] = $out; }
        }
        class Msg { private $m; public function __construct($m) { $this->m = $m; } public function getField() { return "clients.client.name"; } public function getMessage() { return $this->m; } }
        class General { public $enabled; public function __construct() { $w = \OPNsense\Core\w(); $this->enabled = $w["freeradius_on"] ? "1" : "0"; } }
    }
}
');

    function world($changes = [])
    {
        global $world;
        $base = ['installed' => true, 'freeradius_on' => true, 'running' => true, 'template' => 'OK', 'locked' => false,
                 'asked_locked' => false, 'secret' => 'shared-one-here', 'address' => 'last_ip',
                 'refuse' => [], 'refuse_own' => [], 'listed' => '', 'made' => 0,
                 'clients' => [U_OWNER => ['enabled' => '1', 'name' => 'switches', 'secret' => 'owners-own', 'ip' => '192.0.2.128/25',
                                           'require_ma' => '0']], 'configd' => [], 'saves' => 0, 'events' => []];
        file_put_contents($world, json_encode(array_merge($base, $changes)));
    }

    function now_world()
    {
        global $world;
        return json_decode(file_get_contents($world), true);
    }

    function put_world($w)
    {
        global $world;
        file_put_contents($world, json_encode($w));
    }

    function radius(...$args)
    {
        global $tmp, $world;
        $script = dirname(__DIR__) . '/src/opnsense/scripts/openwisp/radius.php';
        $command = 'OPENWISP_WORLD=' . escapeshellarg($world) . ' OPENWISP_STATE_DIR=' . escapeshellarg($tmp . '/db') . ' ' .
            escapeshellarg(PHP_BINARY) . ' -d include_path=' . escapeshellarg($tmp) . ' ' . escapeshellarg($script);
        foreach ($args as $arg) {
            $command .= ' ' . escapeshellarg($arg);
        }
        exec($command . ' 2>&1', $out, $rc);
        $answer = json_decode((string)end($out), true);
        return [$rc, $answer, implode("\n", $out), now_world()];
    }

    function names($w)
    {
        return array_values(array_map(function ($c) {
            return $c['name'];
        }, $w['clients']));
    }

    function state($changes = [])
    {
        global $tmp, $points;
        $state = array_merge(['server' => 'https://openwisp.example.com/', 'at' => 1795162530, 'ok' => true, 'points' => $points], $changes);
        file_put_contents($tmp . '/db/state.json', json_encode($state));
    }

    state();

    world(['installed' => false]);
    [$rc, $answer, $text, $w] = radius('sync', '--fingerprint', 'f1');
    same([$rc, $answer['status'], $answer['installed'], $w['saves'], $w['configd'], $w['events']], [0, 'absent', false, 0, [], []],
         'radius.php, os-freeradius not installed: absent, nothing locked or saved, configd not asked');
    same(json_decode(file_get_contents($tmp . '/db/radius.json'), true)['status'], 'absent', 'radius.php: its answer kept for the page');

    world();
    [$rc, $answer, $text, $w] = radius('sync', '--fingerprint', 'f1', '--local', 'l1');
    same([$rc, $answer['status'], $answer['mode'], $answer['fingerprint'], $answer['local'], $answer['clients'], $answer['freeradius_on'],
          $answer['freeradius_running']], [0, 'ok', 'sync', 'f1', 'l1', 4, true, true],
         'radius.php sync: ok, the two digests kept, four clients, FreeRADIUS running after it');
    same([$w['saves'], $w['configd']], [1, ['freeradius stop', 'template reload OPNsense/Freeradius', 'freeradius start', 'freeradius status']],
         'radius.php sync: saved once, FreeRADIUS put in step as its own Apply does, then asked whether it runs');
    same($w['events'], ['lock', 'read', 'save'], 'radius.php: the configuration locked before the model is read, as OPNsense\'s API does, then saved');
    same(array_values(array_map(function ($c) {
        return [$c['name'], $c['ip'], $c['secret'], $c['require_ma']];
    }, $w['clients'])), [['switches', '192.0.2.128/25', 'owners-own', '0'], ['openwisp-ap-hall', '192.0.2.31', 'shared-one-here', '1'],
                         ['openwisp-ap-hall-2', '192.0.2.21', 'shared-one-here', '1'], ['openwisp-behind-nat', '203.0.113.1', 'shared-one-here', '1'],
                         ['openwisp-guest-lobby', '2001:db8::23', 'shared-one-here', '1']],
         'radius.php sync: the access points\' clients beside the owner\'s, asking for Message-Authenticator');
    same(Radius::listed($w['listed']), array_slice(array_keys($w['clients']), 1), 'radius.php sync: the uuids of the clients it made kept in its settings');
    same([$answer['points']['p2'], $answer['points']['p6'] ?? null], [['state' => 'covered', 'by' => 'switches'],
                                                                       ['state' => 'client', 'by' => 'openwisp-behind-nat']],
         'radius.php sync: each access point\'s state for the page (203.0.113.1 is not this machine\'s)');
    check(strpos($text, 'shared-one-here') === false && strpos(file_get_contents($tmp . '/db/radius.json'), 'shared-one-here') === false,
          'radius.php: the secret in no answer and nothing kept');
    same(decoct(fileperms($tmp . '/db/radius.json') & 0777), '600', 'radius.php: its answer 0600, root\'s alone');

    $w['configd'] = [];
    put_world($w);
    [$rc, $answer, $text, $w] = radius('sync', '--fingerprint', 'f2');
    same([$answer['changes'], $w['saves'], $w['configd'], $answer['freeradius_running']], [[], 1, [], null],
         'radius.php sync again: nothing changed, nothing saved, FreeRADIUS left and not asked');

    /* FreeRADIUS's configuration not written: its own Apply does not read that answer, and FreeRADIUS goes on
       with the clients of before while config.xml has the new ones */
    $step = 'template reload OPNsense/Freeradius';
    $unwritten = 'the configuration of FreeRADIUS was not written (template reload OPNsense/Freeradius: ';
    @unlink($tmp . '/db/radius.json');
    world(['template' => 'ERR']);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $answer['error'], $answer['applied'], $answer['clients'], $answer['freeradius_running'], $w['saves'], $w['configd']],
         ['failed', $unwritten . 'ERR)', false, 4, true, 1, ['freeradius stop', $step, 'freeradius start', 'freeradius status']],
         'radius.php, FreeRADIUS\'s configuration not written after a change: said as failed, FreeRADIUS started all the same');
    $w['configd'] = [];
    $w['template'] = '';
    put_world($w);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $answer['error'], $answer['applied'], $answer['changes'], $w['saves'], $w['configd']],
         ['failed', $unwritten . 'no answer)', false, [], 1, [$step, 'freeradius status']],
         'radius.php, the next run, nothing left to change and it still cannot be written: said again, FreeRADIUS left running');
    same($w['asked_locked'], false, 'radius.php: configd asked with the configuration\'s lock let go, saved or not');
    $w['configd'] = [];
    $w['installed'] = false;
    put_world($w);
    [$rc, $answer, $text, $w] = radius('off');
    same([$answer['status'], $answer['applied'], $w['configd']], ['absent', false, []],
         'radius.php, os-freeradius taken out meanwhile: what is left to do still kept');
    $w['installed'] = true;
    $w['template'] = 'OK';
    put_world($w);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $answer['error'], $answer['applied'], $answer['changes'], $w['saves'], $w['configd']],
         ['ok', null, true, [], 1, [$step, 'freeradius stop', $step, 'freeradius start', 'freeradius status']],
         'radius.php, a run once it can be written: FreeRADIUS given the change of before, though nothing changed since');
    $w['configd'] = [];
    put_world($w);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $answer['applied'], $w['configd']], ['ok', null, []], 'radius.php, the run after it: FreeRADIUS left alone again');
    world(['template' => 'ERR', 'freeradius_on' => false]);
    radius('sync');
    $w = now_world();
    $w['configd'] = [];
    $w['template'] = 'OK';
    put_world($w);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['applied'], $w['configd'], $answer['freeradius_running']], [true, ['freeradius stop', $step], null],
         'radius.php, the same with FreeRADIUS off: stopped before its configuration says so, as its own Apply does, and not started');

    /* FreeRADIUS not running after a change: asked again by each run until it does */
    @unlink($tmp . '/db/radius.json');
    world(['running' => false]);
    radius('sync');
    $w = now_world();
    $w['configd'] = [];
    put_world($w);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $answer['freeradius_running'], $w['configd'], $w['asked_locked']], ['ok', false, ['freeradius status'], false],
         'radius.php, FreeRADIUS not running after the last change and still not: asked again, said again, not restarted');
    $w['installed'] = false;
    put_world($w);
    [$rc, $answer] = radius('sync');
    same([$answer['status'], $answer['freeradius_running']], ['absent', false],
         'radius.php, os-freeradius taken out meanwhile: that FreeRADIUS was not running still kept, for the run that can ask it');
    $w['installed'] = true;
    $w['running'] = null;
    put_world($w);
    [$rc, $answer] = radius('sync');
    same($answer['freeradius_running'], null, 'radius.php, no answer whether FreeRADIUS runs: not known, not "not running"');
    world(['running' => false]);
    radius('sync');
    $w = now_world();
    $w['running'] = true;
    $w['configd'] = [];
    put_world($w);
    [$rc, $answer] = radius('sync');
    [$rc, $again, $text, $w] = radius('sync');
    same([$answer['freeradius_running'], $again['freeradius_running'], $w['configd']], [true, null, ['freeradius status']],
         'radius.php, FreeRADIUS running again: said once, then not asked any more');

    /* held off by the self-check */
    $record = $tmp . '/selfcheck.json';
    $hold = function ($off, $found = []) use ($record) {
        file_put_contents($record, json_encode(['selfcheck' => 1, 'off' => $off, 'checks' => $found]));
    };
    world();
    @unlink($tmp . '/db/radius.json');
    radius('sync');
    $kept = json_decode(file_get_contents($tmp . '/db/radius.json'), true);
    $kept['held'] = ['openwisp-ap-hall' => ['point' => 'p1', 'since' => 1795160000]];
    file_put_contents($tmp . '/db/radius.json', json_encode($kept));
    $w = now_world();
    $w['configd'] = [];
    $w['events'] = [];
    put_world($w);
    $found = [
        ['id' => 'freeradius', 'ok' => false, 'reason' => 'its client model has no secret'],
        ['id' => 'other', 'ok' => false, 'reason' => 'not this part\'s'],
        ['id' => 'contract', 'ok' => false, 'reason' => 'no configd action template reload'],
    ];
    $hold(['radius' => ['since' => 1, 'checks' => ['freeradius', 'contract']]], $found);
    [$rc, $answer, $text, $w] = radius('off', '--fingerprint', 'f1', '--local', 'l1');
    same([$rc, $answer['status'], $answer['installed'], $answer['error'], $answer['mode'], $answer['fingerprint'], $answer['local']],
         [0, 'held', true, 'its client model has no secret; no configd action template reload', 'off', 'f1', 'l1'],
         'radius.php, held off by the self-check: said, with what its checks found');
    same([$w['events'], $w['saves'], $w['configd'], count($w['clients'])], [[], 1, [], 5],
         'radius.php, held off: nothing locked, read, saved or asked - FreeRADIUS and its clients as they were');
    same([$answer['clients'], $answer['points'], $answer['held']], [4, $kept['points'], $kept['held']],
         'radius.php, held off: the clients still counted, each access point\'s state and those kept since when, as the last answer had them');
    $hold(['radius' => ['since' => 1, 'checks' => ['freeradius']]]);
    [$rc, $answer] = radius('sync');
    same([$answer['status'], $answer['error']], ['held', 'failed: freeradius'], 'radius.php, held off, no reason beside the check: the check named');
    $hold(['radius' => ['since' => 1, 'checks' => []]]);
    [$rc, $answer] = radius('sync');
    same([$answer['status'], $answer['error']], ['held', 'no reason kept in its record'], 'radius.php, held off, no check named: that said');
    $w = now_world();
    $w['installed'] = false;
    put_world($w);
    [$rc, $answer] = radius('sync');
    same([$answer['status'], $answer['installed']], ['absent', false], 'radius.php, held off without os-freeradius: absent, not held');
    $w['installed'] = true;
    put_world($w);
    $hold(['other' => ['since' => 1, 'checks' => []]]);
    [$rc, $answer, $text, $w] = radius('off');
    same([$answer['status'], $answer['clients'], names($w)], ['ok', 0, ['switches']],
         'radius.php off, held no longer: the plugin\'s clients out, which it left while it was');
    file_put_contents($record, '{"off": {"radius"');
    [$rc, $answer] = radius('off');
    same($answer['status'], 'ok', 'radius.php, a record that is not whole: nothing held');
    @unlink($record);
    world();
    @unlink($tmp . '/db/radius.json');
    radius('sync');
    $w = now_world();

    /* an empty answer that worked: kept for an hour, then held back as more than half; Apply takes them out */
    $full = $w;
    state(['points' => []]);
    [$rc, $answer, $text, $w] = radius('sync');
    same([count($w['clients']), $w['saves'], count($answer['held']), $answer['blocked'], is_int($answer['recheck']), $answer['clients']],
         [5, 1, 4, 0, true, 4], 'radius.php, an answer with no access point: every client kept and held, nothing saved, looked at again in an hour');
    $kept = json_decode(file_get_contents($tmp . '/db/radius.json'), true);
    foreach ($kept['held'] as $name => $held) {
        $kept['held'][$name]['since'] -= 3601;
    }
    file_put_contents($tmp . '/db/radius.json', json_encode($kept));
    [$rc, $answer, $text, $w] = radius('sync');
    same([count($w['clients']), $w['saves'], $answer['blocked'], $answer['recheck'], $answer['changes']], [5, 1, 4, null, []],
         'radius.php, an hour on: all four would go, more than half - none goes, said as blocked');
    [$rc, $answer, $text, $w] = radius('sync', '--force');
    same([names($w), $w['saves'], $answer['blocked'], $answer['forced']], [['switches'], 2, 0, true],
         'radius.php --force (Apply): the answer followed as it is - every client of the plugin\'s out');
    same($w['listed'], '', 'and its list emptied with them');

    /* one access point missing of four: held, then gone */
    put_world($full);
    @unlink($tmp . '/db/radius.json');
    state();
    radius('sync');
    $three = array_values(array_filter($points, function ($p) {
        return $p['id'] !== 'p6';
    }));
    state(['points' => $three]);
    [$rc, $answer, $text, $w] = radius('sync');
    same([in_array('openwisp-behind-nat', names($w), true), array_keys($answer['held']), $answer['held']['openwisp-behind-nat']['point']],
         [true, ['openwisp-behind-nat'], 'p6'], 'radius.php, one access point no longer in the answer: its client held, by its access point');
    $kept = json_decode(file_get_contents($tmp . '/db/radius.json'), true);
    $kept['held']['openwisp-behind-nat']['since'] -= 3601;
    file_put_contents($tmp . '/db/radius.json', json_encode($kept));
    [$rc, $answer, $text, $w] = radius('sync');
    same([in_array('openwisp-behind-nat', names($w), true), $answer['changes'], $answer['held'], count(Radius::listed($w['listed']))],
         [false, ['openwisp-behind-nat: removed'], [], 3], 'radius.php, an hour on, a read that worked: that one goes, one of four');

    /* an access point there, now deactivated: at once */
    $off = array_map(function ($p) {
        return $p['id'] === 'p3' ? array_merge($p, ['health' => 'deactivated']) : $p;
    }, $three);
    state(['points' => $off]);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['changes'], $answer['held']], [['openwisp-guest-lobby: removed'], []], 'radius.php, an access point deactivated in OpenWISP: its client out at once');

    /* the owner's openwisp-server, there before: his, left, named on the page */
    world(['clients' => [U_OWNER => ['enabled' => '1', 'name' => 'switches', 'secret' => 'owners-own', 'ip' => '192.0.2.128/25', 'require_ma' => '0'],
                         U_NAMED => ['enabled' => '1', 'name' => 'openwisp-server', 'secret' => 'owners-other', 'ip' => '198.51.100.5',
                                     'require_ma' => '0']]]);
    @unlink($tmp . '/db/radius.json');
    state(['points' => array_merge($points, [['id' => 'p10', 'name' => 'server', 'last_ip' => '192.0.2.60', 'health' => 'ok', 'config' => 'applied']])]);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$w['clients'][U_NAMED], $answer['points']['p10'], $answer['foreign']],
         [['enabled' => '1', 'name' => 'openwisp-server', 'secret' => 'owners-other', 'ip' => '198.51.100.5', 'require_ma' => '0'],
          ['state' => 'client', 'by' => 'openwisp-server-2'], ['openwisp-server']],
         'radius.php: an entry of the owner\'s named openwisp-server left as it is, said; the access point "server" another name');
    [$rc, $answer, $text, $w] = radius('off');
    same([names($w), $w['listed'], $answer['clients']], [['switches', 'openwisp-server'], '', 0],
         'radius.php off: the plugin\'s clients out, the owner\'s left - his openwisp-server too; the list emptied');

    /* the owner adds his own entry, switched off, at the address of the plugin's only client: the plugin's goes */
    world(['clients' => [U_MOVED => ['enabled' => '1', 'name' => 'openwisp-hall', 'secret' => 'shared-one-here', 'ip' => '192.0.2.21', 'require_ma' => '1'],
                         U_OWNER => ['enabled' => '0', 'name' => 'hall', 'secret' => 'owners-own', 'ip' => '192.0.2.21', 'require_ma' => '1']],
           'listed' => U_MOVED]);
    @unlink($tmp . '/db/radius.json');
    state(['points' => [['id' => 'p1', 'name' => 'hall', 'last_ip' => '192.0.2.21', 'health' => 'ok', 'config' => 'applied']]]);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['changes'], $answer['points']['p1'], $answer['blocked'], names($w), $w['saves']],
         [['openwisp-hall: removed'], ['state' => 'covered', 'by' => 'hall'], 0, ['hall'], 1],
         'radius.php: an entry of the owner\'s at the address of the plugin\'s only client - the plugin\'s goes at once, no brake, '
         . 'so FreeRADIUS takes his when he switches it on');

    world(['running' => false]);
    @unlink($tmp . '/db/radius.json');
    state();
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $answer['freeradius_running']], ['ok', false], 'radius.php: FreeRADIUS not running after its change - said for the page');
    $w['freeradius_on'] = false;
    put_world($w);
    [$rc, $answer, $text, $w] = radius('off');
    same([$answer['mode'], $answer['clients'], count($w['clients']), $w['saves'], array_slice($w['configd'], -2), $answer['freeradius_running']],
         ['off', 0, 1, 2, ['freeradius stop', 'template reload OPNsense/Freeradius'], null],
         'radius.php off: the plugin\'s clients out, the owner\'s left; FreeRADIUS off - not started, not asked');

    world(['secret' => '']);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $w['saves']], ['secret', 0], 'radius.php sync without a secret: said, nothing changed');
    world();
    @unlink($tmp . '/db/state.json');
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $w['saves']], ['waiting', 0], 'radius.php sync before a first read: waiting, nothing changed');
    state(['at' => null, 'ok' => false]);
    [$rc, $answer, $text, $w] = radius('sync');
    same($answer['status'], 'waiting', 'radius.php sync with a state of no good read: waiting');
    state(['ok' => false, 'error' => ['code' => 'timeout']]);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $answer['clients']], ['ok', 4], 'radius.php sync after a failed read: from the last good answer kept');
    world(['refuse' => ['a name is needed']]);
    @unlink($tmp . '/db/radius.json');
    state();
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $answer['error'], $w['saves'], $w['configd']], ['failed', 'clients.client.name: a name is needed', 0, []],
         'radius.php: a change the model refuses - nothing saved, the refusal said');
    world(['refuse_own' => ['Give the server\'s address, or leave Enable off.']]);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $w['saves']], ['failed', 0], 'radius.php sync: its own settings refusing - nothing saved, it could not keep its list');
    $w = now_world();
    $w['clients'][U_MOVED] = ['enabled' => '1', 'name' => 'openwisp-ap-hall', 'secret' => 'x', 'ip' => '192.0.2.31', 'require_ma' => '1'];
    $w['listed'] = U_MOVED;
    put_world($w);
    [$rc, $answer, $text, $w] = radius('off');
    same([$answer['status'], names($w), $w['listed']], ['ok', ['switches'], U_MOVED],
         'radius.php off: its own settings refusing - the clients out all the same, the list left (a uuid with no client is no one\'s)');
    world(['address' => 'management_ip']);
    [$rc, $answer, $text, $w] = radius('sync', '--force');
    same(array_values(array_map(function ($c) {
        return $c['ip'];
    }, $w['clients'])), ['192.0.2.128/25', '198.51.100.21'], 'radius.php: by the management address as Settings asks');
    [$rc, $answer, $text, $w] = radius('elsewhere');
    same([$rc, $answer['status']], [0, 'failed'], 'radius.php with no mode it knows: failed, exit 0');

    foreach (glob($tmp . '/db/*') as $file) {
        @unlink($file);
    }
    @unlink($tmp . '/script/load_phalcon.php');
    @unlink($world);
    @rmdir($tmp . '/db');
    @rmdir($tmp . '/script');
    @rmdir($tmp);

    echo $failed ? "$failed of $checks checks failed\n" : "$checks checks passed\n";
    exit($failed ? 1 : 0);
}
