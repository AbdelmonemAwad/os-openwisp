#!/usr/local/bin/php
<?php

/*
 * SPDX-License-Identifier: BSD-2-Clause
 * Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 *
 * The plugin's clients in Services: FreeRADIUS made what the access points of the last answer read
 * want (library OPNsense\OpenWISP\Radius), or taken out. status.py runs it: after a read whose answer
 * changes them, at each Apply, and once an hour while Settings has RADIUS clients on; the removal runs
 * it with off. Where os-freeradius is not installed it changes nothing and says so.
 *
 * Nothing is saved unless the model takes every change; the configuration is saved once, and then
 * FreeRADIUS is put in step as os-freeradius's own Apply does it: stopped, its configuration written
 * again, started where it is on. The answer is kept in /var/db/os-openwisp/radius.json for the page.
 *
 * Two writers: the configuration is locked before the models are read, as OPNsense's own API does
 * before a change (ApiMutableModelControllerBase::setAction()), so a save in the GUI meanwhile is
 * neither lost nor losing this one; and status.py hands it the plugin's lock, which it holds until it
 * ends, so a late radius.php is never joined by a second.
 *
 *   radius.php sync [--fingerprint X]   the access points of state.json made the plugin's clients
 *   radius.php off                      the plugin's clients taken out
 */

require_once('script/load_phalcon.php');

use OPNsense\Core\Backend;
use OPNsense\Core\Config;
use OPNsense\OpenWISP\OpenWISP;
use OPNsense\OpenWISP\Radius;

$base = getenv('OPENWISP_STATE_DIR') ?: '/var/db/os-openwisp';
define('STATE', $base . '/state.json');
define('KEPT', $base . '/radius.json');

/* the answer printed and kept for the page, written whole beside itself and renamed: 0640, root's */
function done($result)
{
    $text = json_encode($result);
    if (!is_dir(dirname(KEPT))) {
        @mkdir(dirname(KEPT), 0750, true);
    }
    if (@file_put_contents(KEPT . '.new', $text . "\n") !== false) {
        @chmod(KEPT . '.new', 0640);
        @rename(KEPT . '.new', KEPT);
    }
    echo $text . "\n";
    exit(0);
}

$mode = $argv[1] ?? '';
$at = array_search('--fingerprint', $argv, true);
$result = [
    'status' => 'ok', 'mode' => $mode, 'at' => time(),
    'fingerprint' => ($at !== false && isset($argv[$at + 1])) ? (string)$argv[$at + 1] : '',
    'installed' => false, 'freeradius_on' => null, 'clients' => 0, 'points' => [], 'changes' => [], 'error' => null,
];
if (!in_array($mode, ['sync', 'off'], true)) {
    echo json_encode(['status' => 'failed', 'error' => 'usage: radius.php sync|off [--fingerprint X]']) . "\n";
    exit(0);
}

if (!class_exists('OPNsense\Freeradius\Client')) {
    $result['status'] = 'absent';
    done($result);
}
$result['installed'] = true;
/* locked before the models read it; Config::save() lets it go, or the end of this run */
Config::getInstance()->lock();
$model = new \OPNsense\Freeradius\Client();
$general = class_exists('OPNsense\Freeradius\General') ? new \OPNsense\Freeradius\General() : null;
$result['freeradius_on'] = $general !== null && (string)$general->enabled === '1';

$wanted = [];
$shared = '';
if ($mode === 'sync') {
    $settings = new OpenWISP();
    $shared = (string)$settings->general->radius_secret->getValue();
    $state = json_decode((string)@file_get_contents(STATE), true);
    if ($shared === '') {
        /* the model refuses RADIUS clients on without a secret; one taken out of config.xml by hand */
        $result['status'] = 'secret';
        $result['clients'] = Radius::count($model);
        done($result);
    }
    if (!is_array($state) || empty($state['at']) || !is_array($state['points'] ?? null)) {
        /* no answer read yet from this server: the clients stay as they are */
        $result['status'] = 'waiting';
        $result['clients'] = Radius::count($model);
        done($result);
    }
    $field = (string)$settings->general->radius_address === 'management_ip' ? 'management_ip' : 'last_ip';
    $own = Radius::ownAddresses(function_exists('net_get_interfaces') ? net_get_interfaces() : []);
    $plan = Radius::wanted($state['points'], $field, $own, Radius::others($model));
    $wanted = $plan['wanted'];
    $result['points'] = $plan['points'];
}

$changes = Radius::reconcile($model, $wanted, $shared);
if (!empty($changes)) {
    $refused = [];
    foreach ($model->performValidation() as $message) {
        $refused[] = $message->getField() . ': ' . $message->getMessage();
    }
    if (!empty($refused)) {
        $result['status'] = 'failed';
        $result['error'] = implode('; ', $refused);
        $result['clients'] = Radius::count(new \OPNsense\Freeradius\Client());
        done($result);
    }
    $model->serializeToConfig();
    Config::getInstance()->save();
    $backend = new Backend();
    $backend->configdRun('freeradius stop');
    $backend->configdRun('template reload OPNsense/Freeradius');
    if ($result['freeradius_on']) {
        $backend->configdRun('freeradius start');
    }
}
$result['changes'] = $changes;
$result['clients'] = Radius::count($model);
done($result);
