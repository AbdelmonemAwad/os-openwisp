#!/usr/local/bin/php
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
 * The plugin's clients in Services: FreeRADIUS made what the access points of the last answer read
 * want (library OPNsense\OpenWISP\Radius), or taken out. status.py runs it when what they follow from
 * changed - the server's answer, at most once in ten minutes, or this side: the owner's entries,
 * FreeRADIUS on or off, os-freeradius installed - at each Apply, and once an hour while Settings has
 * RADIUS clients on; the removal runs it with off. Where os-freeradius is not installed, or the
 * self-check holds the RADIUS clients off, it changes nothing and says so.
 *
 * The answer is not followed blindly (Radius::brake()): a client whose access point the answer no
 * longer has is kept for an hour of reads, and none goes when more than half would; Apply (--force)
 * follows the answer as it is. The uuids of the clients the plugin made are kept in its own settings
 * (radius_clients), so a client of the owner's named "openwisp-..." is never taken for one of them.
 *
 * Nothing is saved unless the models take every change; the configuration is saved once, and then
 * FreeRADIUS is put in step as os-freeradius's own Apply does it: stopped, its configuration written
 * again, started where it is on - and asked whether it runs. Where that configuration was not written,
 * FreeRADIUS still has the clients of before: said as failed, and done again by the next run, which
 * has nothing to change by then. The answer is kept in /var/db/os-openwisp/radius.json for the page.
 *
 * Two writers: the configuration is locked before the models are read, as OPNsense's own API does
 * before a change (ApiMutableModelControllerBase::setAction()), so a save in the GUI meanwhile is
 * neither lost nor losing this one; and status.py hands it the plugin's lock, which it holds until it
 * ends, so a late radius.php is never joined by a second.
 *
 *   radius.php sync [--fingerprint X] [--local Y] [--force]   the access points of state.json made the
 *                                                              plugin's clients; X and Y kept for status.py
 *   radius.php off [--local Y]                                the plugin's clients taken out
 */

require_once('script/load_phalcon.php');

use OPNsense\Core\Backend;
use OPNsense\Core\Config;
use OPNsense\OpenWISP\OpenWISP;
use OPNsense\OpenWISP\Radius;

$base = getenv('OPENWISP_STATE_DIR') ?: '/var/db/os-openwisp';
define('STATE', $base . '/state.json');
define('KEPT', $base . '/radius.json');

/* the answer printed and kept for the page, written whole beside itself and renamed: 0600, root's alone */
function done($result)
{
    $text = json_encode($result);
    if (!is_dir(dirname(KEPT))) {
        @mkdir(dirname(KEPT), 0750, true);
    }
    if (@file_put_contents(KEPT . '.new', $text . "\n") !== false) {
        @chmod(KEPT . '.new', 0600);
        @rename(KEPT . '.new', KEPT);
    }
    echo $text . "\n";
    exit(0);
}

/*
 * Whether the self-check (selfcheck.py) switched the RADIUS clients off: null where it did not, else what its
 * checks found - its record names "radius" under "off" with the checks that failed, and keeps each check's
 * reason under "checks" (OPENWISP_SELFCHECK_RECORD, where defined, is the record read instead).
 */
function openwisp_selfcheck_held()
{
    $path = defined('OPENWISP_SELFCHECK_RECORD') ? OPENWISP_SELFCHECK_RECORD : '/var/db/os-openwisp/selfcheck.json';
    if ($path === '' || !is_readable($path)) {
        return null;
    }
    $record = json_decode((string)@file_get_contents($path), true);
    if (!is_array($record) || !is_array($record['off'] ?? null) || !is_array($record['off']['radius'] ?? null)) {
        return null;
    }
    $failed = array_values(array_filter((array)($record['off']['radius']['checks'] ?? []), 'is_string'));
    $reasons = [];
    foreach ((array)($record['checks'] ?? []) as $check) {
        $reason = is_array($check) && in_array($check['id'] ?? null, $failed, true) ? $check['reason'] ?? '' : '';
        if (is_string($reason) && $reason !== '') {
            $reasons[] = $reason;
        }
    }
    if (empty($reasons)) {
        $reasons[] = empty($failed) ? 'no reason kept in its record' : 'failed: ' . implode(', ', $failed);
    }
    return implode('; ', array_unique($reasons));
}

/* FreeRADIUS's configuration written from config.xml again: '' where it was, else that it was not, with what
   configd answered */
function written($backend)
{
    $said = trim((string)$backend->configdRun('template reload OPNsense/Freeradius'));
    return $said === 'OK' ? '' : 'the configuration of FreeRADIUS was not written ' .
        '(template reload OPNsense/Freeradius: ' . ($said === '' ? 'no answer' : $said) . ')';
}

/* whether FreeRADIUS runs, by the words os-freeradius's own page reads (its ServiceController::statusAction());
   null where nothing answered */
function running($backend)
{
    $said = (string)$backend->configdRun('freeradius status');
    return trim($said) === '' ? null : strpos($said, 'is running') !== false && strpos($said, 'not running') === false;
}

/* what follows an option on the command line, or '' */
function option(array $argv, $name)
{
    $at = array_search($name, $argv, true);
    return ($at !== false && isset($argv[$at + 1])) ? (string)$argv[$at + 1] : '';
}

/* each refusal of a model, field and words */
function refusals($model)
{
    $out = [];
    foreach ($model->performValidation() as $message) {
        $out[] = $message->getField() . ': ' . $message->getMessage();
    }
    return $out;
}

$mode = $argv[1] ?? '';
$force = in_array('--force', $argv, true);
$before = json_decode((string)@file_get_contents(KEPT), true);
$before = is_array($before) ? $before : [];
/* what an earlier run left undone, kept in every answer until it is done: a change config.xml took and
   FreeRADIUS was not given ('applied' false), FreeRADIUS not running after one ('freeradius_running' false) */
$undone = ($before['applied'] ?? null) === false;
$down = ($before['freeradius_running'] ?? null) === false;
$result = [
    'status' => 'ok', 'mode' => $mode, 'at' => time(), 'fingerprint' => option($argv, '--fingerprint'),
    'local' => option($argv, '--local'), 'forced' => $force, 'installed' => false, 'freeradius_on' => null,
    'freeradius_running' => $down ? false : null, 'applied' => $undone ? false : null, 'clients' => 0, 'points' => [],
    'held' => [], 'blocked' => 0, 'recheck' => null, 'foreign' => [], 'changes' => [], 'error' => null,
];
if (!in_array($mode, ['sync', 'off'], true)) {
    echo json_encode(['status' => 'failed', 'error' => 'usage: radius.php sync|off [--fingerprint X] [--local Y] [--force]']) . "\n";
    exit(0);
}

/* os-freeradius first, so that the answer says whether it is there: held off, it still is */
if (!class_exists('OPNsense\Freeradius\Client')) {
    $result['status'] = 'absent';
    done($result);
}
$result['installed'] = true;
$held = openwisp_selfcheck_held();
if ($held !== null) {
    /* FreeRADIUS as it was, and what the last answer said of the plugin's clients with it - how many, each
       access point's, those the brake keeps and since when: os-freeradius's model is not read */
    $result['status'] = 'held';
    $result['error'] = $held;
    $result['clients'] = is_int($before['clients'] ?? null) ? $before['clients'] : 0;
    foreach (['points', 'held'] as $key) {
        $result[$key] = is_array($before[$key] ?? null) ? $before[$key] : [];
    }
    done($result);
}
/* locked before the models read it; Config::save() lets it go, or unlock() where nothing is saved, or the
   end of this run */
Config::getInstance()->lock();
$model = new \OPNsense\Freeradius\Client();
$general = class_exists('OPNsense\Freeradius\General') ? new \OPNsense\Freeradius\General() : null;
$result['freeradius_on'] = $general !== null && (string)$general->enabled === '1';
$settings = new OpenWISP();
$listed = Radius::listed((string)$settings->general->radius_clients);
$result['foreign'] = array_slice(Radius::foreign($model, $listed), 0, 20);

$wanted = [];
$shared = '';
$keep = [];
if ($mode === 'sync') {
    $shared = (string)$settings->general->radius_secret->getValue();
    $state = json_decode((string)@file_get_contents(STATE), true);
    if ($shared === '') {
        /* the model refuses RADIUS clients on without a secret; one taken out of config.xml by hand */
        $result['status'] = 'secret';
        $result['clients'] = Radius::count($model, $listed);
        done($result);
    }
    if (!is_array($state) || empty($state['at']) || !is_array($state['points'] ?? null)) {
        /* no answer read yet from this server: the clients stay as they are */
        $result['status'] = 'waiting';
        $result['clients'] = Radius::count($model, $listed);
        done($result);
    }
    $field = (string)$settings->general->radius_address === 'management_ip' ? 'management_ip' : 'last_ip';
    $own = Radius::ownAddresses(function_exists('net_get_interfaces') ? net_get_interfaces() : []);
    $plan = Radius::wanted($state['points'], $field, $own, Radius::others($model, $listed));
    $wanted = $plan['wanted'];
    $result['points'] = $plan['points'];
    [, , $going, ] = Radius::match($model, $wanted, $listed);
    $brake = Radius::brake($going, $plan['points'], $before, Radius::count($model, $listed), time(), !empty($state['ok']),
                           !empty($state['points_truncated']), $force, Radius::whose($model, $going, $state['points'], $field));
    $keep = $brake['keep'];
    foreach (['held', 'blocked', 'recheck'] as $key) {
        $result[$key] = $brake[$key];
    }
}

$done = Radius::reconcile($model, $wanted, $shared, $listed, $keep);
if (!empty($done['changes'])) {
    $settings->general->radius_clients = implode(',', $done['listed']);
    /* the plugin's own settings refusing (changed by hand) stop a sync, which must keep its list; an
       off takes the clients out all the same - a uuid of the list with no client left is no one's */
    $mine = refusals($settings);
    $refused = array_merge(refusals($model), $mode === 'sync' ? $mine : []);
    if (!empty($refused)) {
        $result['status'] = 'failed';
        $result['error'] = implode('; ', $refused);
        $result['clients'] = Radius::count(new \OPNsense\Freeradius\Client(), $listed);
        done($result);
    }
    $model->serializeToConfig();
    if (empty($mine)) {
        $settings->serializeToConfig();
    }
    Config::getInstance()->save();
} else {
    Config::getInstance()->unlock();
}
$backend = new Backend();
if (!empty($done['changes']) || $undone) {
    /* A change of an earlier run alone: FreeRADIUS, which runs with what it has, is stopped for it only once
       its configuration can be written. What its stop and start answer is not read: a stop of one that was
       not running is an error too, and whether it runs is asked below. */
    $why = empty($done['changes']) && $result['freeradius_on'] ? written($backend) : '';
    if ($why === '') {
        $backend->configdRun('freeradius stop');
        $why = written($backend);
        if ($result['freeradius_on']) {
            $backend->configdRun('freeradius start');
        }
    }
    $result['applied'] = $why === '';
    if ($why !== '') {
        $result['status'] = 'failed';
        $result['error'] = $why;
    }
}
$asked = $result['freeradius_on'] && (!empty($done['changes']) || $undone || $down);
$result['freeradius_running'] = $asked ? running($backend) : null;
$result['changes'] = $done['changes'];
$result['clients'] = Radius::count($model, $done['listed']);
done($result);
