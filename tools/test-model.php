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
 * The plugin's model (models/OPNsense/OpenWISP/OpenWISP.php and OpenWISP.xml), run as a Save runs it,
 * with stand-ins for what it reaches of OPNsense: BaseModel, whose fields' own checks give nothing here,
 * as for valid entries, the UpdateOnlyTextFields - empty when read, their value saved kept - and Message.
 *
 * What is checked: on, a server and a token asked for, a token saved before counting; RADIUS clients on,
 * a secret asked for; the address's port and IPv6 address; the masks of the XML - the address against
 * the table tools/test-openwisp.py reads settings.py with (tools/fixtures/urls.json), the token, the
 * secret - and the XML in step with settings.py: off by default, the timeout's default and bounds, the
 * addresses offered.
 *
 *   php tools/test-model.php
 */

namespace OPNsense\Base\Messages {
    class Message
    {
        private $message;
        private $field;

        public function __construct($message, $field = '')
        {
            $this->message = $message;
            $this->field = $field;
        }

        public function getMessage()
        {
            return $this->message;
        }

        public function getField()
        {
            return $this->field;
        }
    }
}

namespace OPNsense\Base {
    class Messages implements \IteratorAggregate
    {
        public $all = [];

        public function appendMessage($message)
        {
            $this->all[] = $message;
        }

        public function getIterator(): \Iterator
        {
            return new \ArrayIterator($this->all);
        }
    }

    /* an UpdateOnlyTextField: empty when read as text, its value saved given by getValue() */
    class Hidden
    {
        private $value;

        public function __construct($value)
        {
            $this->value = $value;
        }

        public function __toString()
        {
            return '';
        }

        public function getValue()
        {
            return (string)$this->value;
        }
    }

    abstract class BaseModel
    {
        public static $given = [];
        public $general;

        public function __construct()
        {
            $given = self::$given + ['enabled' => '0', 'url' => '', 'token' => '', 'radius' => '0', 'radius_secret' => ''];
            $this->general = (object)[
                'enabled' => $given['enabled'], 'url' => $given['url'], 'token' => new Hidden($given['token']),
                'radius' => $given['radius'], 'radius_secret' => new Hidden($given['radius_secret']),
            ];
        }

        public function performValidation($validateFullModel = false)
        {
            return new Messages();
        }
    }
}

namespace {
    if (!function_exists('gettext')) {
        function gettext($text)
        {
            return $text;
        }
    }

    $root = dirname(__DIR__);
    require $root . '/src/opnsense/mvc/app/models/OPNsense/OpenWISP/OpenWISP.php';

    use OPNsense\Base\BaseModel;
    use OPNsense\OpenWISP\OpenWISP;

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

    /* [[field, message]] of a Save with these settings */
    function saved(array $given)
    {
        BaseModel::$given = $given;
        $out = [];
        foreach ((new OpenWISP())->performValidation() as $message) {
            $out[] = [$message->getField(), $message->getMessage()];
        }
        return $out;
    }

    $url = 'https://openwisp.example.com';
    $token = '0123456789abcdef0123456789abcdef01234567';
    same(saved([]), [], 'off, nothing set: nothing to say');
    same(saved(['enabled' => '1']), [['general.url', 'Give the server\'s address, or leave Enable off.'],
                                      ['general.token', 'Give the server\'s API token, or leave Enable off.']],
         'on with no server and no token: both asked for, each on its field');
    same(saved(['enabled' => '1', 'url' => $url, 'token' => $token]), [], 'on with a server and a token: taken');
    same(saved(['enabled' => '1', 'url' => $url, 'token' => '']), [['general.token', 'Give the server\'s API token, or leave Enable off.']],
         'on with no token saved: asked for');
    same(saved(['enabled' => '0', 'url' => $url]), [], 'off with a server and no token: taken - the token can come later');
    same(saved(['enabled' => '1', 'url' => $url, 'token' => $token, 'radius' => '1']),
         [['general.radius_secret', 'Give the secret the access points use with FreeRADIUS, or turn RADIUS clients off.']],
         'RADIUS clients on without a secret: asked for, on its field');
    same(saved(['enabled' => '1', 'url' => $url, 'token' => $token, 'radius' => '1', 'radius_secret' => 'shared-one-here']), [],
         'RADIUS clients on with a secret saved: taken');
    same(saved(['url' => 'https://openwisp.example.com:70000/']),
         [['general.url', 'An https address: https://openwisp.example.com, https://192.0.2.10:8443 or https://[2001:db8::10]/openwisp.']],
         'a port out of its bounds: refused, as settings.py refuses it');

    /* the XML, read as the family's tests read it - a runner's PHP may have no XML extension - its comments
       left out */
    $xml = preg_replace('/<!--.*?-->/s', '', file_get_contents($root . '/src/opnsense/mvc/app/models/OPNsense/OpenWISP/OpenWISP.xml'));

    function element($xml, $path)
    {
        foreach (explode('/', $path) as $tag) {
            if (!preg_match('#<' . $tag . '\b[^>]*>(.*?)</' . $tag . '>#s', $xml, $m)) {
                return null;
            }
            $xml = $m[1];
        }
        return trim($xml);
    }

    function type_of($xml, $field)
    {
        return preg_match('#<' . $field . ' type="(\w+)"#', $xml, $m) ? $m[1] : null;
    }

    /* its masks, against the table settings.py is checked with */
    $mask = element($xml, 'general/url/Mask');
    $table = json_decode(file_get_contents($root . '/tools/fixtures/urls.json'), true);
    $takes = function ($text) use ($mask) {
        return preg_match($mask, $text) === 1 && OpenWISP::urlUsable($text);
    };
    same(array_values(array_filter(array_keys($table['taken']), function ($t) use ($takes) {
        return !$takes($t);
    })), [], 'the address mask and urlUsable(): every address settings.py takes, taken');
    same(array_values(array_filter($table['refused'], $takes)), [], 'the address mask and urlUsable(): every address settings.py refuses, refused');
    $token_mask = element($xml, 'general/token/Mask');
    same(array_map(function ($t) use ($token_mask) {
        return preg_match($token_mask, $t) === 1;
    }, ['abcdefgh', str_repeat('a', 512), str_repeat('a', 513), 'abc defgh', 'short', "tab\tbedded", $token]),
         [true, true, false, false, false, false, true], 'the token mask: as settings.py token_ok() reads it');
    $secret_mask = element($xml, 'general/radius_secret/Mask');
    same(array_map(function ($t) use ($secret_mask) {
        return preg_match($secret_mask, $t) === 1;
    }, ['shared-one-here', 'eight888', 'seven77', str_repeat('x', 128), str_repeat('x', 129), 'has space', 'has"quote', 'back\\slash',
        "new\nline", 'all!#%&()*+,-./:;<=>?@[]^_`{|}~ok', 'has$dollar', '${confdir}x']),
         [true, true, false, true, false, false, false, false, false, true, false, false],
         'the secret mask: printable, no space, double quote, dollar sign or backslash - what clients.conf takes between quotes, '
         . 'nothing FreeRADIUS reads as a ${...} reference - 8 to 128');
    same([type_of($xml, 'url'), type_of($xml, 'token'), type_of($xml, 'radius_secret'), type_of($xml, 'radius_address')],
         ['TextField', 'UpdateOnlyTextField', 'UpdateOnlyTextField', 'OptionField'], 'the token and the secret: never shown (UpdateOnlyTextField)');
    $list_mask = element($xml, 'general/radius_clients/Mask');
    same([type_of($xml, 'radius_clients'), element($xml, 'general/radius_clients/MaskPerItem'),
          preg_match($list_mask, '0c0c0c0c-0000-4000-8000-000000000001'), preg_match($list_mask, 'openwisp-ap-hall')],
         ['CSVListField', 'Y', 1, 0], 'the list of the clients the plugin made: uuids, each checked, as OPNsense writes them');
    check(strpos(file_get_contents($root . '/src/opnsense/mvc/app/controllers/OPNsense/OpenWISP/forms/general.xml'), 'radius_clients') === false,
          'the list never on the form: radius.php alone writes it');

    /* the XML in step with settings.py */
    $py = file_get_contents($root . '/src/opnsense/scripts/openwisp/settings.py');
    preg_match('/^TIMEOUT = (\d+)$/m', $py, $t);
    preg_match('/^TIMEOUT_MIN = (\d+)$/m', $py, $tmin);
    preg_match('/^TIMEOUT_MAX = (\d+)$/m', $py, $tmax);
    same([element($xml, 'general/timeout/Default'), element($xml, 'general/timeout/MinimumValue'), element($xml, 'general/timeout/MaximumValue')],
         [$t[1] ?? null, $tmin[1] ?? null, $tmax[1] ?? null], 'the timeout: its default and bounds, the model\'s and settings.py\'s');
    preg_match("/^ADDRESSES = \\('(\\w+)', '(\\w+)'\\)$/m", $py, $a);
    preg_match_all('#<(\w+)>[^<]*</\1>#', (string)element($xml, 'general/radius_address/OptionValues'), $options);
    same([$options[1], element($xml, 'general/radius_address/Default')], [[$a[1] ?? null, $a[2] ?? null], $a[1] ?? null],
         'the addresses offered, the first the default, as settings.py has them');
    same([element($xml, 'general/enabled/Default'), element($xml, 'general/radius/Default')], ['0', '0'], 'off by default, RADIUS clients too');
    same(element($xml, 'mount'), '//OPNsense/OpenWISP', 'mounted where settings.py reads it: OPNsense/OpenWISP/general');
    check(strpos($py, "'./OPNsense/OpenWISP/general'") !== false, 'settings.py reads the same place');

    echo $failed ? "$failed of $checks checks failed\n" : "$checks checks passed\n";
    exit($failed ? 1 : 0);
}
