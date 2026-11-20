<?php

/*
 * SPDX-License-Identifier: BSD-2-Clause
 * Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 *
 * The access points as clients of os-freeradius (library OPNsense\OpenWISP\Radius, and
 * scripts/openwisp/radius.php), with stand-ins for os-freeradius's Client model - an ArrayField of
 * clients with enabled, name, secret, ip and require_ma, as os-freeradius 1.10.3 has it - and, for
 * radius.php, for what it loads of OPNsense: the configuration, configd, the plugin's model.
 *
 * What is checked: which clients are the plugin's (their name), a client's name made from an access
 * point's, the addresses a NAS can send from, an entry of the owner's covering an address (an address
 * or a network, IPv4 and IPv6), this firewall's own addresses; each access point's state - a client,
 * deactivated, no address, this firewall's address, covered by the owner's entry, sharing another's
 * address - in name order, two names alike told apart; the model put in order - added, its address or
 * secret made the wanted one, renamed, removed, the owner's untouched, an entry switched off by hand left
 * off; and radius.php: os-freeradius absent, a first putting in order, nothing saved when nothing
 * changes, FreeRADIUS restarted as its own Apply does - started only where it is on -, off, no secret,
 * no read yet, a refusal of the model, the secret in no answer.
 *
 *   php tools/test-radius.php
 */

namespace OPNsense\Freeradius {
    class Field
    {
        public $fields;

        public function __construct(array $fields)
        {
            $this->fields = $fields;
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
            $this->items[$uuid] = new Field([]);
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
                $this->clients->client->items[$uuid] = new Field($fields);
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

    /* --- the library ------------------------------------------------------------------------------- */

    same([Radius::owned('openwisp-ap-hall'), Radius::owned('OpenWISP-ap'), Radius::owned('switches'), Radius::owned(' openwisp-x')],
         [true, false, false, false], 'owned: a name beginning openwisp-, as written');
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

    /* reconcile */
    $model = new Model([
        'u-owner' => ['enabled' => '1', 'name' => 'switches', 'secret' => 'owners-own', 'ip' => '192.0.2.128/25', 'require_ma' => '1'],
        'u-moved' => ['enabled' => '1', 'name' => 'openwisp-ap-hall', 'secret' => 'old-one-here', 'ip' => '192.0.2.99', 'require_ma' => '0'],
        'u-renamed' => ['enabled' => '0', 'name' => 'openwisp-was-the-lobby', 'secret' => 'shared-one-here', 'ip' => '2001:db8::23', 'require_ma' => '1'],
        'u-gone' => ['enabled' => '1', 'name' => 'openwisp-removed-ap', 'secret' => 'shared-one-here', 'ip' => '192.0.2.50', 'require_ma' => '0'],
    ]);
    $changes = Radius::reconcile($model, $plan['wanted'], 'shared-one-here');
    same($changes, ['openwisp-ap-hall: address 192.0.2.99 made 192.0.2.31', 'openwisp-was-the-lobby: renamed openwisp-guest-lobby',
                    'openwisp-removed-ap: removed', 'openwisp-ap-hall-2: added, 192.0.2.21'],
         'reconcile: an address made the wanted one, a client renamed by its address, one removed, one added');
    $rows = $model->rows();
    same($rows['u-owner'], ['enabled' => '1', 'name' => 'switches', 'secret' => 'owners-own', 'ip' => '192.0.2.128/25', 'require_ma' => '1'],
         'reconcile: the owner\'s entry untouched');
    same([$rows['u-moved']['secret'], $rows['u-renamed']['enabled'], $rows['u-renamed']['require_ma'], isset($rows['u-gone'])],
         ['shared-one-here', '0', '1', false], 'reconcile: the secret made Settings\' one; switched off or given Message-Authenticator by hand, left so');
    $added = array_values(array_filter($rows, function ($r) {
        return $r['name'] === 'openwisp-ap-hall-2';
    }));
    same($added, [['enabled' => '1', 'name' => 'openwisp-ap-hall-2', 'secret' => 'shared-one-here', 'ip' => '192.0.2.21', 'require_ma' => '0']],
         'reconcile: a client added on, Message-Authenticator as os-freeradius leaves it');
    same(Radius::reconcile($model, $plan['wanted'], 'shared-one-here'), [], 'reconcile again: nothing to change');
    same(Radius::reconcile($model, $plan['wanted'], 'another-secret!'),
         ['openwisp-ap-hall: secret made the one in Settings', 'openwisp-guest-lobby: secret made the one in Settings',
          'openwisp-ap-hall-2: secret made the one in Settings'], 'reconcile: a new secret - each client given it, said without it');
    same([Radius::count($model), Radius::others($model)], [3, [['name' => 'switches', 'ip' => '192.0.2.128/25']]], 'count and others');
    same(Radius::reconcile($model, [], ''), ['openwisp-ap-hall: removed', 'openwisp-guest-lobby: removed', 'openwisp-ap-hall-2: removed'],
         'reconcile with nothing wanted: every client of the plugin\'s removed');
    same(array_keys($model->rows()), ['u-owner'], 'and only the owner\'s left');

    /* --- radius.php, run with a stand-in of what it loads ------------------------------------------- */

    $tmp = sys_get_temp_dir() . '/owisp-radius-' . getmypid();
    @mkdir($tmp . '/script', 0700, true);
    @mkdir($tmp . '/db', 0750, true);
    $library = dirname(__DIR__) . '/src/opnsense/mvc/app/library/OPNsense/OpenWISP/Radius.php';
    $world = $tmp . '/world.json';
    file_put_contents($tmp . '/script/load_phalcon.php', '<?php
namespace OPNsense\Core {
    class Config {
        private static $one = null;
        public static function getInstance() { return self::$one ?: (self::$one = new Config()); }
        public function lock() { $w = json_decode(file_get_contents(getenv("OPENWISP_WORLD")), true); $w["events"][] = "lock"; file_put_contents(getenv("OPENWISP_WORLD"), json_encode($w)); return $this; }
        public function save() { $w = json_decode(file_get_contents(getenv("OPENWISP_WORLD")), true); $w["clients"] = $GLOBALS["serialized"]; $w["saves"]++; $w["events"][] = "save"; file_put_contents(getenv("OPENWISP_WORLD"), json_encode($w)); }
    }
    class Backend {
        public function configdRun($event) { $w = json_decode(file_get_contents(getenv("OPENWISP_WORLD")), true); $w["configd"][] = $event; file_put_contents(getenv("OPENWISP_WORLD"), json_encode($w)); return "OK"; }
    }
}
namespace OPNsense\OpenWISP {
    require ' . var_export($library, true) . ';
    class Secret { private $v; public function __construct($v) { $this->v = $v; } public function getValue() { return $this->v; } public function __toString() { return ""; } }
    class OpenWISP { public $general; public function __construct() { $w = json_decode(file_get_contents(getenv("OPENWISP_WORLD")), true); $this->general = (object)["radius_secret" => new Secret($w["secret"]), "radius_address" => $w["address"]]; } }
}
namespace OPNsense\Freeradius {
    $w = json_decode(file_get_contents(getenv("OPENWISP_WORLD")), true);
    if ($w["installed"]) {
        class F { public $fields; public function __construct($f) { $this->fields = $f; } public function __get($n) { return (string)($this->fields[$n] ?? ""); } public function setNodes($v) { foreach ($v as $k => $x) { $this->fields[$k] = (string)$x; } } }
        class I { public $items = []; private $n = 1; public function iterateItems() { foreach ($this->items as $k => $v) { yield $k => $v; } } public function Add() { $u = "added-" . $this->n++; $this->items[$u] = new F([]); return $this->items[$u]; } public function del($u) { unset($this->items[$u]); } }
        class Client {
            public $clients;
            public function __construct() { $w = json_decode(file_get_contents(getenv("OPENWISP_WORLD")), true); $this->clients = (object)["client" => new I()]; foreach ($w["clients"] as $u => $f) { $this->clients->client->items[$u] = new F($f); } $w["events"][] = "read"; file_put_contents(getenv("OPENWISP_WORLD"), json_encode($w)); }
            public function performValidation() { $w = json_decode(file_get_contents(getenv("OPENWISP_WORLD")), true); $out = []; foreach ($w["refuse"] as $m) { $out[] = new Msg($m); } return $out; }
            public function serializeToConfig() { $out = []; foreach ($this->clients->client->items as $u => $n) { $out[$u] = $n->fields; } $GLOBALS["serialized"] = $out; }
        }
        class Msg { private $m; public function __construct($m) { $this->m = $m; } public function getField() { return "clients.client.name"; } public function getMessage() { return $this->m; } }
        class General { public $enabled; public function __construct() { $w = json_decode(file_get_contents(getenv("OPENWISP_WORLD")), true); $this->enabled = $w["freeradius_on"] ? "1" : "0"; } }
    }
}
');

    function world($changes = [])
    {
        global $world;
        $base = ['installed' => true, 'freeradius_on' => true, 'secret' => 'shared-one-here', 'address' => 'last_ip', 'refuse' => [],
                 'clients' => ['u-owner' => ['enabled' => '1', 'name' => 'switches', 'secret' => 'owners-own', 'ip' => '192.0.2.128/25',
                                             'require_ma' => '0']], 'configd' => [], 'saves' => 0, 'events' => []];
        file_put_contents($world, json_encode(array_merge($base, $changes)));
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
        return [$rc, $answer, implode("\n", $out), json_decode(file_get_contents($world), true)];
    }

    $state = ['server' => 'https://openwisp.example.com/', 'at' => 1795162530, 'ok' => true, 'points' => $points];
    file_put_contents($tmp . '/db/state.json', json_encode($state));

    world(['installed' => false]);
    [$rc, $answer, $text, $w] = radius('sync', '--fingerprint', 'f1');
    same([$rc, $answer['status'], $answer['installed'], $w['saves'], $w['configd']], [0, 'absent', false, 0, []],
         'radius.php, os-freeradius not installed: absent, nothing saved, configd not asked');
    same(json_decode(file_get_contents($tmp . '/db/radius.json'), true)['status'], 'absent', 'radius.php: its answer kept for the page');

    world();
    [$rc, $answer, $text, $w] = radius('sync', '--fingerprint', 'f1');
    same([$rc, $answer['status'], $answer['mode'], $answer['fingerprint'], $answer['clients'], $answer['freeradius_on']], [0, 'ok', 'sync', 'f1', 4, true],
         'radius.php sync: ok, the fingerprint kept, four clients');
    same([$w['saves'], $w['configd']], [1, ['freeradius stop', 'template reload OPNsense/Freeradius', 'freeradius start']],
         'radius.php sync: saved once, FreeRADIUS put in step as its own Apply does');
    same($w['events'], ['lock', 'read', 'save'], 'radius.php: the configuration locked before the model is read, as OPNsense\'s API does, then saved');
    same(array_values(array_map(function ($c) {
        return [$c['name'], $c['ip'], $c['secret']];
    }, $w['clients'])), [['switches', '192.0.2.128/25', 'owners-own'], ['openwisp-ap-hall', '192.0.2.31', 'shared-one-here'],
                         ['openwisp-ap-hall-2', '192.0.2.21', 'shared-one-here'], ['openwisp-behind-nat', '203.0.113.1', 'shared-one-here'],
                         ['openwisp-guest-lobby', '2001:db8::23', 'shared-one-here']],
         'radius.php sync: the access points\' clients beside the owner\'s');
    same([$answer['points']['p2'], $answer['points']['p6'] ?? null], [['state' => 'covered', 'by' => 'switches'],
                                                                       ['state' => 'client', 'by' => 'openwisp-behind-nat']],
         'radius.php sync: each access point\'s state for the page (203.0.113.1 is not this machine\'s)');
    check(strpos($text, 'shared-one-here') === false && strpos(file_get_contents($tmp . '/db/radius.json'), 'shared-one-here') === false,
          'radius.php: the secret in no answer and nothing kept');
    same(decoct(fileperms($tmp . '/db/radius.json') & 0777), '640', 'radius.php: its answer 0640');

    $w['configd'] = [];
    file_put_contents($world, json_encode($w));
    [$rc, $answer, $text, $w] = radius('sync', '--fingerprint', 'f2');
    same([$answer['changes'], $w['saves'], $w['configd']], [[], 1, []], 'radius.php sync again: nothing changed, nothing saved, FreeRADIUS left');

    $w['freeradius_on'] = false;
    file_put_contents($world, json_encode($w));
    [$rc, $answer, $text, $w] = radius('off');
    same([$answer['mode'], $answer['clients'], count($w['clients']), $w['saves'], $w['configd']],
         ['off', 0, 1, 2, ['freeradius stop', 'template reload OPNsense/Freeradius']],
         'radius.php off: the plugin\'s clients out, the owner\'s left; FreeRADIUS off - not started');

    world(['secret' => '']);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $w['saves']], ['secret', 0], 'radius.php sync without a secret: said, nothing changed');
    world();
    @unlink($tmp . '/db/state.json');
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $w['saves']], ['waiting', 0], 'radius.php sync before a first read: waiting, nothing changed');
    file_put_contents($tmp . '/db/state.json', json_encode(array_merge($state, ['at' => null, 'ok' => false])));
    [$rc, $answer, $text, $w] = radius('sync');
    same($answer['status'], 'waiting', 'radius.php sync with a state of no good read: waiting');
    file_put_contents($tmp . '/db/state.json', json_encode(array_merge($state, ['ok' => false, 'error' => ['code' => 'timeout']])));
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $answer['clients']], ['ok', 4], 'radius.php sync after a failed read: from the last good answer kept');
    world(['refuse' => ['a name is needed']]);
    [$rc, $answer, $text, $w] = radius('sync');
    same([$answer['status'], $answer['error'], $w['saves'], $w['configd']], ['failed', 'clients.client.name: a name is needed', 0, []],
         'radius.php: a change the model refuses - nothing saved, the refusal said');
    world(['address' => 'management_ip']);
    [$rc, $answer, $text, $w] = radius('sync');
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
