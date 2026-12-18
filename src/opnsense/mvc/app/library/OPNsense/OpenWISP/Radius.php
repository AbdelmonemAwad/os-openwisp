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
 * The access points of the OpenWISP server as clients (NAS) of os-freeradius (settled point 8b): the
 * optional RADIUS setting of the plan, so that the access points the server configures for
 * WPA-Enterprise ask OPNsense's FreeRADIUS. Written in config.xml through os-freeradius's own Client
 * model (OPNsense/freeradius/client, os-freeradius 1.10.3: enabled, name, secret, ip, require_ma), as
 * os-quota writes its alias through OPNsense's.
 *
 * A client is the plugin's when the plugin made it - its uuid is in the plugin's own list, the hidden
 * field radius_clients of Settings, so in config.xml, its backups and a restore - and its name still
 * begins "openwisp-"; every other one is the owner's, and is never touched, one he named "openwisp-..."
 * too. An access point whose address an entry of the owner's already covers - the same address, or a
 * network holding it - is left to that entry: FreeRADIUS refuses a second client with the same address,
 * and the owner's secret stands. os-freeradius writes the name and the secret into clients.conf between
 * quotes as they are, so a name here is letters, digits, dots, dashes and underscores, and the model's
 * secret takes no quote, backslash, dollar sign or space.
 *
 * What the server answers is not followed blindly (brake()): a client whose access point the answer no
 * longer has is kept for an hour of reads, and none is taken out when more than half would be - until
 * Apply, which follows the answer as it is.
 *
 * Nothing is saved here: scripts/openwisp/radius.php saves once, and applies as os-freeradius's own
 * Apply does.
 */

namespace OPNsense\OpenWISP;

class Radius
{
    const PREFIX = 'openwisp-';
    const LONGEST = 64;
    /* how long a client whose access point the answer no longer has is kept */
    const HOLD = 3600;

    /**
     * A client of Services: FreeRADIUS is this plugin's: the plugin made it ($listed, its uuids) and
     * its name says so.
     */
    public static function owned($name, $uuid, array $listed)
    {
        return strpos((string)$name, self::PREFIX) === 0 && in_array((string)$uuid, $listed, true);
    }

    /**
     * The plugin's list of the clients it made, from Settings' radius_clients (uuids, comma separated).
     */
    public static function listed($csv)
    {
        $out = [];
        foreach (explode(',', (string)$csv) as $uuid) {
            $uuid = strtolower(trim($uuid));
            if (preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/', $uuid)) {
                $out[] = $uuid;
            }
        }
        return array_values(array_unique($out));
    }

    /**
     * An access point's client name: "openwisp-" and its name, letters, digits, dots, dashes and
     * underscores, every other run of characters a dash; its id's where nothing of the name is left.
     */
    public static function clientName($name, $id)
    {
        $plain = trim((string)preg_replace('/[^A-Za-z0-9._-]+/', '-', (string)$name), '-.');
        if ($plain === '') {
            $plain = substr((string)preg_replace('/[^A-Za-z0-9]/', '', (string)$id), 0, 12);
        }
        if ($plain === '') {
            $plain = 'ap';
        }
        return substr(self::PREFIX . $plain, 0, self::LONGEST);
    }

    /**
     * An address a NAS sends from, in its compressed form, or null: not unspecified, loopback,
     * link-local, multicast, the IPv4 broadcast or class E, nor an IPv4-mapped IPv6 one; no zone.
     */
    public static function address($text)
    {
        $text = trim((string)$text);
        if ($text === '' || strpos($text, '%') !== false || strpos($text, '/') !== false) {
            return null;
        }
        $packed = @inet_pton($text);
        if ($packed === false) {
            return null;
        }
        $first = ord($packed[0]);
        if (strlen($packed) === 4) {
            if ($first === 0 || $first === 127 || $first >= 224 || ($first === 169 && ord($packed[1]) === 254)) {
                return null;
            }
        } else {
            $zero = str_repeat("\0", 15);
            if ($packed === $zero . "\0" || $packed === $zero . "\1" || $first === 0xff) {
                return null;
            }
            if ($first === 0xfe && (ord($packed[1]) & 0xc0) === 0x80) {
                return null;
            }
            if (substr($packed, 0, 12) === str_repeat("\0", 10) . "\xff\xff") {
                return null;
            }
        }
        return inet_ntop($packed);
    }

    /**
     * Whether an entry's ip - an address, or a network as os-freeradius's NetworkField takes it - holds
     * the address $ip.
     */
    public static function covers($entry, $ip)
    {
        $parts = explode('/', trim((string)$entry), 2);
        $net = @inet_pton(trim($parts[0]));
        $one = @inet_pton((string)$ip);
        if ($net === false || $one === false || strlen($net) !== strlen($one)) {
            return false;
        }
        $max = strlen($net) * 8;
        $bits = $max;
        if (isset($parts[1])) {
            $bits = ctype_digit(trim($parts[1])) ? (int)trim($parts[1]) : -1;
        }
        if ($bits < 0 || $bits > $max) {
            return false;
        }
        $whole = intdiv($bits, 8);
        $rest = $bits % 8;
        if (substr($net, 0, $whole) !== substr($one, 0, $whole)) {
            return false;
        }
        if ($rest === 0) {
            return true;
        }
        $mask = (0xff << (8 - $rest)) & 0xff;
        return (ord($net[$whole]) & $mask) === (ord($one[$whole]) & $mask);
    }

    /**
     * This firewall's own addresses, from PHP's net_get_interfaces(): what the server sees as an access
     * point's address when it reaches the server through this firewall's NAT.
     */
    public static function ownAddresses($interfaces)
    {
        $out = [];
        foreach (is_array($interfaces) ? $interfaces : [] as $interface) {
            foreach (is_array($interface['unicast'] ?? null) ? $interface['unicast'] : [] as $entry) {
                $text = explode('%', (string)($entry['address'] ?? ''))[0];
                $packed = @inet_pton($text);
                if ($packed !== false) {
                    $out[] = inet_ntop($packed);
                }
            }
        }
        return array_values(array_unique($out));
    }

    /**
     * What the plugin's clients are to be, from the access points of the last answer read:
     * ['wanted' => [client name => address], 'points' => [id => ['state' => ..., 'by' => ...]]]. Each
     * access point's state: client (by its client's name); deactivated in OpenWISP; none, no usable
     * address; own, an address of this firewall (by it); covered by an entry of the owner's (by its
     * name); shared, its address another access point's client already has (by that client's name).
     * Taken in name order, so which one names a shared address does not change between two reads.
     * $field is the address used - last_ip or management_ip -, $own this firewall's addresses, $others
     * the owner's entries, [['name' => ..., 'ip' => ...], ...], whose names a client of the plugin's
     * never takes.
     */
    public static function wanted(array $points, $field, array $own, array $others)
    {
        usort($points, function ($a, $b) {
            return strcasecmp((string)($a['name'] ?? ''), (string)($b['name'] ?? '')) ?:
                strcmp((string)($a['id'] ?? ''), (string)($b['id'] ?? ''));
        });
        $wanted = [];
        $byAddress = [];
        $states = [];
        $taken = [];
        foreach ($others as $other) {
            $taken[(string)($other['name'] ?? '')] = true;
        }
        foreach ($points as $point) {
            $id = (string)($point['id'] ?? '');
            if ($id === '' || isset($states[$id])) {
                continue;
            }
            if (($point['health'] ?? '') === 'deactivated' ||
                in_array((string)($point['config'] ?? ''), ['deactivating', 'deactivated'], true)) {
                $states[$id] = ['state' => 'deactivated', 'by' => ''];
                continue;
            }
            $ip = self::address($point[$field] ?? '');
            if ($ip === null) {
                $states[$id] = ['state' => 'none', 'by' => ''];
                continue;
            }
            if (in_array($ip, $own, true)) {
                $states[$id] = ['state' => 'own', 'by' => $ip];
                continue;
            }
            $owner = null;
            foreach ($others as $other) {
                if (self::covers($other['ip'] ?? '', $ip)) {
                    $owner = (string)($other['name'] ?? '');
                    break;
                }
            }
            if ($owner !== null) {
                $states[$id] = ['state' => 'covered', 'by' => $owner];
                continue;
            }
            if (isset($byAddress[$ip])) {
                $states[$id] = ['state' => 'shared', 'by' => $byAddress[$ip]];
                continue;
            }
            $base = self::clientName($point['name'] ?? '', $id);
            $name = $base;
            for ($n = 2; isset($wanted[$name]) || isset($taken[$name]); $n++) {
                $suffix = '-' . $n;
                $name = substr($base, 0, self::LONGEST - strlen($suffix)) . $suffix;
            }
            $wanted[$name] = $ip;
            $byAddress[$ip] = $name;
            $states[$id] = ['state' => 'client', 'by' => $name];
        }
        return ['wanted' => $wanted, 'points' => $states];
    }

    /**
     * How the plugin's clients meet what is wanted: [by name, by address, going, to add] - its clients
     * whose name is still wanted [uuid => name], those whose address is (an access point renamed)
     * [uuid => new name], the rest of its clients [uuid => name], and what no client of its meets yet
     * [name => address].
     */
    public static function match($model, array $wanted, array $listed)
    {
        $mine = [];
        foreach ($model->clients->client->iterateItems() as $uuid => $node) {
            if (self::owned((string)$node->name, (string)$uuid, $listed)) {
                $mine[(string)$uuid] = $node;
            }
        }
        $left = $wanted;
        $byName = [];
        foreach ($mine as $uuid => $node) {
            $name = (string)$node->name;
            if (array_key_exists($name, $left)) {
                $byName[$uuid] = $name;
                unset($left[$name], $mine[$uuid]);
            }
        }
        $byAddress = [];
        foreach ($mine as $uuid => $node) {
            $name = array_search((string)$node->ip, $left, true);
            if ($name !== false) {
                $byAddress[$uuid] = $name;
                unset($left[$name], $mine[$uuid]);
            }
        }
        $going = [];
        foreach ($mine as $uuid => $node) {
            $going[$uuid] = (string)$node->name;
        }
        return [$byName, $byAddress, $going, $left];
    }

    /**
     * Which of the plugin's clients that would go ($going, [uuid => name]) are kept this time. One whose
     * access point the answer no longer has at all - an account taken out of an organization's
     * managers, an organization deactivated, a server that answers with less - is kept until it has
     * been missing for HOLD seconds and the last read worked, and while the answer's access points were
     * cut short; one whose access point is still there goes at once - it is no client any more (no
     * address, this firewall's, shared, deactivated, covered by an entry of the owner's), or has a
     * client of another name, its successor. Then, when those going without a successor are more than
     * half of the plugin's $total clients, none of them goes (blocked) - but for those the owner's
     * entry now covers and those OpenWISP deactivated, which go whatever: each is an act, of his or of
     * the server's, not an answer that came short, and a covered one left would stop FreeRADIUS once
     * his entry is on. Apply ($force) follows the answer as it is. $states are each access point's
     * state in the answer (wanted()'s points), $before radius.php's last answer (each access point's
     * client, the clients held and since when), $now the time, $ok whether the last read worked,
     * $truncated whether its list of access points was cut, $known which access point of the answer
     * a client is for where $before does not say (whose()). Returns ['keep' => [name, ...], 'held' =>
     * [name => ['point' => id, 'since' => t]], 'blocked' => n, 'recheck' => the time a held one's hour
     * ends, or null].
     */
    public static function brake(array $going, array $states, array $before, $total, $now, $ok, $truncated, $force, array $known = [])
    {
        $out = ['keep' => [], 'held' => [], 'blocked' => 0, 'recheck' => null];
        if ($force || empty($going)) {
            return $out;
        }
        $whose = [];
        foreach (is_array($before['points'] ?? null) ? $before['points'] : [] as $id => $state) {
            if (is_array($state) && ($state['state'] ?? '') === 'client' && !empty($state['by'])) {
                $whose[(string)$state['by']] = (string)$id;
            }
        }
        $held = is_array($before['held'] ?? null) ? $before['held'] : [];
        $lost = [];
        foreach ($going as $name) {
            $id = (string)($held[$name]['point'] ?? '');
            $id = $id !== '' ? $id : (string)($whose[$name] ?? '');
            $id = $id !== '' ? $id : (string)($known[$name] ?? '');
            if ($id !== '' && isset($states[$id])) {
                if (!in_array($states[$id]['state'] ?? '', ['client', 'covered', 'deactivated'], true)) {
                    $lost[] = $name;            /* no successor: its access point is left without one */
                }
                continue;
            }
            $since = (int)($held[$name]['since'] ?? $now);
            $since = $since > $now ? $now : $since;
            $out['held'][$name] = ['point' => $id, 'since' => $since];
            if ($truncated || !$ok || $now - $since < self::HOLD) {
                $out['keep'][] = $name;
                if (!$truncated) {
                    $end = $since + self::HOLD;
                    $out['recheck'] = $out['recheck'] === null ? $end : min($out['recheck'], $end);
                }
            } else {
                $lost[] = $name;
            }
        }
        if (count($lost) * 2 > $total) {
            $out['blocked'] = count($lost);
            $out['keep'] = array_merge($out['keep'], $lost);
        }
        foreach (array_keys($out['held']) as $name) {
            if (!in_array($name, $out['keep'], true)) {
                unset($out['held'][$name]);
            }
        }
        return $out;
    }

    /**
     * Which access point of the answer each client going ($going, [uuid => name]) is for, where
     * radius.php's last answer does not say (radius.json lost, say): the one whose name gives the
     * client's name, or whose address ($field) is the client's. [client name => access point id].
     */
    public static function whose($model, array $going, array $points, $field)
    {
        $ips = [];
        foreach ($model->clients->client->iterateItems() as $uuid => $node) {
            $ips[(string)$uuid] = (string)$node->ip;
        }
        $out = [];
        foreach ($going as $uuid => $name) {
            foreach ($points as $point) {
                $id = (string)($point['id'] ?? '');
                if ($id === '') {
                    continue;
                }
                $ip = self::address($point[$field] ?? '');
                if (self::clientName($point['name'] ?? '', $id) === $name || ($ip !== null && $ip === ($ips[$uuid] ?? null))) {
                    $out[$name] = $id;
                    break;
                }
            }
        }
        return $out;
    }

    /**
     * The model's clients made to be what is wanted, the plugin's alone ($listed, the uuids it made):
     * one of its clients keeps its entry when its name is still wanted - its address and secret made
     * the wanted ones - or else its address (an access point renamed); the rest of the plugin's go but
     * those in $keep (brake()), which keep their address and take the secret; what is left is added,
     * on, asking for Message-Authenticator - every EAP request carries one (RFC 3579), and asking for
     * it closes the attack named BlastRADIUS (CVE-2024-3596). Switched off, or Message-Authenticator
     * changed, by hand in Services: FreeRADIUS, a client of the plugin's stays so. The owner's are
     * never touched. Returns ['changes' => a line each, no secret in any, 'listed' => the uuids of the
     * plugin's clients after]. Nothing is saved.
     */
    public static function reconcile($model, array $wanted, $shared, array $listed, array $keep = [])
    {
        [$byName, $byAddress, $going, $left] = self::match($model, $wanted, $listed);
        $nodes = [];
        foreach ($model->clients->client->iterateItems() as $uuid => $node) {
            $nodes[(string)$uuid] = $node;
        }
        $changes = [];
        $after = [];
        foreach ($byName as $uuid => $name) {
            $node = $nodes[$uuid];
            $ip = $wanted[$name];
            $was = (string)$node->ip;
            if ($was !== $ip || (string)$node->secret !== (string)$shared) {
                $node->setNodes(['ip' => $ip, 'secret' => (string)$shared]);
                $changes[] = $name . ($was !== $ip ? ': address ' . $was . ' made ' . $ip : ': secret made the one in Settings');
            }
            $after[] = $uuid;
        }
        foreach ($byAddress as $uuid => $name) {
            $node = $nodes[$uuid];
            $changes[] = (string)$node->name . ': renamed ' . $name;
            $node->setNodes(['name' => $name, 'secret' => (string)$shared]);
            $after[] = $uuid;
        }
        foreach ($going as $uuid => $name) {
            if (in_array($name, $keep, true)) {
                if ((string)$nodes[$uuid]->secret !== (string)$shared) {
                    $nodes[$uuid]->setNodes(['secret' => (string)$shared]);
                    $changes[] = $name . ': secret made the one in Settings';
                }
                $after[] = $uuid;
                continue;
            }
            $model->clients->client->del($uuid);
            $changes[] = $name . ': removed';
        }
        foreach ($left as $name => $ip) {
            $node = $model->clients->client->Add();
            $node->setNodes([
                'enabled' => '1',
                'name' => $name,
                'secret' => (string)$shared,
                'ip' => $ip,
                'require_ma' => '1',
            ]);
            $after[] = (string)$node->getAttribute('uuid');
            $changes[] = $name . ': added, ' . $ip;
        }
        return ['changes' => $changes, 'listed' => $after];
    }

    /**
     * How many of the model's clients are the plugin's.
     */
    public static function count($model, array $listed)
    {
        $found = 0;
        foreach ($model->clients->client->iterateItems() as $uuid => $node) {
            $found += self::owned((string)$node->name, (string)$uuid, $listed) ? 1 : 0;
        }
        return $found;
    }

    /**
     * The owner's entries, [['name' => ..., 'ip' => ...], ...]: every one, on or off - FreeRADIUS takes
     * one switched on again with its address, which a second client would then share.
     */
    public static function others($model, array $listed)
    {
        $out = [];
        foreach ($model->clients->client->iterateItems() as $uuid => $node) {
            if (!self::owned((string)$node->name, (string)$uuid, $listed)) {
                $out[] = ['name' => (string)$node->name, 'ip' => (string)$node->ip];
            }
        }
        return $out;
    }

    /**
     * The owner's entries named as the plugin names its own, which it did not make and leaves as they
     * are: their names, for the page to say so.
     */
    public static function foreign($model, array $listed)
    {
        $out = [];
        foreach ($model->clients->client->iterateItems() as $uuid => $node) {
            $name = (string)$node->name;
            if (strpos($name, self::PREFIX) === 0 && !self::owned($name, (string)$uuid, $listed)) {
                $out[] = $name;
            }
        }
        sort($out);
        return $out;
    }
}
