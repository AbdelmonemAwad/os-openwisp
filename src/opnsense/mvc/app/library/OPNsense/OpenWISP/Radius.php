<?php

/*
 * SPDX-License-Identifier: BSD-2-Clause
 * Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 *
 * The access points of the OpenWISP server as clients (NAS) of os-freeradius (settled point 8b): the
 * optional RADIUS setting of the plan, so that the access points the server configures for
 * WPA-Enterprise ask OPNsense's FreeRADIUS. Written in config.xml through os-freeradius's own Client
 * model (OPNsense/freeradius/client, os-freeradius 1.10.3: enabled, name, secret, ip, require_ma), as
 * os-quota writes its alias through OPNsense's.
 *
 * A client is the plugin's when its name begins "openwisp-"; every other one is the owner's, and is
 * never touched. An access point whose address an entry of the owner's already covers - the same
 * address, or a network holding it - is left to that entry: FreeRADIUS refuses a second client with the
 * same address, and the owner's secret stands. os-freeradius writes the name and the secret into
 * clients.conf between quotes as they are, so a name here is letters, digits, dots, dashes and
 * underscores, and the model's secret takes no quote, backslash or space.
 *
 * Nothing is saved here: scripts/openwisp/radius.php saves once, and applies as os-freeradius's own
 * Apply does.
 */

namespace OPNsense\OpenWISP;

class Radius
{
    const PREFIX = 'openwisp-';
    const LONGEST = 64;

    /**
     * A client of Services: FreeRADIUS is this plugin's: its name says so.
     */
    public static function owned($name)
    {
        return strpos((string)$name, self::PREFIX) === 0;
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
     * the owner's entries, [['name' => ..., 'ip' => ...], ...].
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
            for ($n = 2; isset($wanted[$name]); $n++) {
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
     * The model's clients made to be what is wanted, the plugin's alone: one of its clients keeps its
     * entry when its name is still wanted - its address and secret made the wanted ones - or else its
     * address (an access point renamed); the rest of the plugin's go, and what is left is added, on,
     * Message-Authenticator as os-freeradius leaves it by default. Switched off, or given
     * Message-Authenticator, by hand in Services: FreeRADIUS, a client of the plugin's stays so. The
     * owner's are never touched. Returns the changes, a line each, no secret in any. Nothing is saved.
     */
    public static function reconcile($model, array $wanted, $shared)
    {
        $changes = [];
        $mine = [];
        foreach ($model->clients->client->iterateItems() as $uuid => $node) {
            if (self::owned((string)$node->name)) {
                $mine[(string)$uuid] = $node;
            }
        }
        $left = $wanted;
        foreach ($mine as $uuid => $node) {
            $name = (string)$node->name;
            if (!array_key_exists($name, $left)) {
                continue;
            }
            $ip = $left[$name];
            $was = (string)$node->ip;
            if ($was !== $ip || (string)$node->secret !== (string)$shared) {
                $node->setNodes(['ip' => $ip, 'secret' => (string)$shared]);
                $changes[] = $name . ($was !== $ip ? ': address ' . $was . ' made ' . $ip : ': secret made the one in Settings');
            }
            unset($left[$name], $mine[$uuid]);
        }
        foreach ($mine as $uuid => $node) {
            $old = (string)$node->name;
            $name = array_search((string)$node->ip, $left, true);
            if ($name === false) {
                continue;
            }
            $node->setNodes(['name' => $name, 'secret' => (string)$shared]);
            $changes[] = $old . ': renamed ' . $name;
            unset($left[$name], $mine[$uuid]);
        }
        foreach ($mine as $uuid => $node) {
            $old = (string)$node->name;
            $model->clients->client->del($uuid);
            $changes[] = $old . ': removed';
        }
        foreach ($left as $name => $ip) {
            $node = $model->clients->client->Add();
            $node->setNodes([
                'enabled' => '1',
                'name' => $name,
                'secret' => (string)$shared,
                'ip' => $ip,
                'require_ma' => '0',
            ]);
            $changes[] = $name . ': added, ' . $ip;
        }
        return $changes;
    }

    /**
     * How many of the model's clients are the plugin's.
     */
    public static function count($model)
    {
        $found = 0;
        foreach ($model->clients->client->iterateItems() as $node) {
            $found += self::owned((string)$node->name) ? 1 : 0;
        }
        return $found;
    }

    /**
     * The owner's entries, [['name' => ..., 'ip' => ...], ...]: every one, on or off - FreeRADIUS takes
     * one switched on again with its address, which a second client would then share.
     */
    public static function others($model)
    {
        $out = [];
        foreach ($model->clients->client->iterateItems() as $node) {
            if (!self::owned((string)$node->name)) {
                $out[] = ['name' => (string)$node->name, 'ip' => (string)$node->ip];
            }
        }
        return $out;
    }
}
