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
 * The page's API (Api/ServiceController and Api/SettingsController) and its index, run as OPNsense runs
 * them, with stand-ins for what they reach of OPNsense's MVC: ApiControllerBase - the request and
 * searchRecordsetBase(), which is OPNsense's to search, sort and page with - ApiMutableModelControllerBase,
 * IndexController's forms and view, and configd (Backend).
 *
 * What is checked: the status from the summary action, without the lists, which the grids have from
 * status; each grid given its rows, the fields a search looks in and the sort it opens with; an answer
 * that cannot be read said; Apply and Test POST only, each its configd action and nothing else; Settings
 * on the plugin's own model, and Test's save of the connection alone - the configuration locked, the
 * server, token and timeout set, checked, saved, a refusal answered; the page's form and view; the
 * configd actions the API asks for are the plugin's.
 *
 *   php tools/test-mvc.php
 */

namespace OPNsense\Base {
    class Request
    {
        public $post = true;
        public $posted = [];

        public function isPost()
        {
            return $this->post;
        }

        public function getPost($name)
        {
            return $this->posted[$name] ?? null;
        }
    }

    class ApiControllerBase
    {
        public $request;

        public function __construct()
        {
            $this->request = new Request();
        }

        protected function searchRecordsetBase($records, $fields = null, $defaultSort = null)
        {
            return ['rows' => $records, 'fields' => $fields, 'sort' => $defaultSort];
        }
    }

    /* OPNsense's mutable controller as far as the plugin's own action reaches it: the model's setNodes(),
       validate() and save() written down in order, a validation failure when asked for */
    class ApiMutableModelControllerBase extends ApiControllerBase
    {
        public static $done = [];
        public static $refuse = false;

        public function names()
        {
            return [static::$internalModelName, static::$internalModelClass];
        }

        protected function getModel()
        {
            return new class {
                public function setNodes($data)
                {
                    ApiMutableModelControllerBase::$done[] = ['setNodes', $data];
                }
            };
        }

        protected function validate()
        {
            self::$done[] = ['validate'];
            return self::$refuse ? ['result' => 'failed', 'validations' => ['openwisp.general.url' => 'An https address']] : ['result' => ''];
        }

        protected function save($validateFullModel = false, $disable_validation = false)
        {
            self::$done[] = ['save'];
            return ['result' => 'saved'];
        }
    }

    class IndexController
    {
        public $view;

        public function __construct()
        {
            $this->view = new class {
                public $picked;
                public $generalForm;

                public function pick($name)
                {
                    $this->picked = $name;
                }
            };
        }

        protected function getForm($name)
        {
            return 'form:' . $name;
        }
    }
}

namespace OPNsense\Core {
    class Config
    {
        private static $one = null;

        public static function getInstance()
        {
            return self::$one ?: (self::$one = new Config());
        }

        public function lock()
        {
            \OPNsense\Base\ApiMutableModelControllerBase::$done[] = ['lock'];
            return $this;
        }
    }

    class Backend
    {
        public static $answers = [];
        public static $asked = [];

        public function configdRun($event, $detach = false)
        {
            self::$asked[] = $event;
            return self::$answers[$event] ?? null;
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

    $root = dirname(__DIR__) . '/src/opnsense/mvc/app/controllers/OPNsense/OpenWISP';
    require $root . '/Api/ServiceController.php';
    require $root . '/Api/SettingsController.php';
    require $root . '/IndexController.php';

    use OPNsense\Core\Backend;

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

    function fresh()
    {
        Backend::$asked = [];
    }

    $answer = ['state' => 'connected', 'counts' => ['points' => 2], 'points' => [['id' => 'a', 'name' => 'ap-hall'], ['id' => 'b', 'name' => 'ap-roof']],
               'clients' => [['id' => 'c', 'point' => 'ap-hall']], 'radius' => ['enabled' => false]];
    Backend::$answers['openwisp status'] = json_encode($answer);
    Backend::$answers['openwisp summary'] = json_encode(array_diff_key($answer, ['points' => 1, 'clients' => 1]));
    $service = new OPNsense\OpenWISP\Api\ServiceController();

    fresh();
    $got = $service->statusAction();
    check($got['state'] === 'connected' && !isset($got['points']) && !isset($got['clients']) && $got['counts'] === ['points' => 2] &&
          Backend::$asked === ['openwisp summary'], 'status: the summary action - the rows never cross configd for the cards');
    fresh();
    $got = $service->pointsAction();
    check($got['rows'] === $answer['points'] && $got['sort'] === 'name' && Backend::$asked === ['openwisp status'],
          'the Access points grid: its rows from the status, sorted by name');
    check($got['fields'] === ['name', 'organization', 'health', 'config', 'last_ip', 'management_ip', 'model', 'os', 'mac', 'radius_by'],
          'the Access points grid: what a search looks in');
    $got = $service->clientsAction();
    check($got['rows'] === $answer['clients'] && $got['sort'] === 'point' &&
          $got['fields'] === ['mac', 'vendor', 'point', 'organization', 'ssid', 'interface'],
          'the Clients grid: its rows, sorted by access point, what a search looks in');

    Backend::$answers['openwisp status'] = 'Execute error';
    Backend::$answers['openwisp summary'] = 'Execute error';
    $got = $service->statusAction();
    check($got['state'] === 'unreadable' && $got['error']['code'] === 'unreadable' && $got['error']['detail'] === 'No answer could be read.',
          'status: an answer that is no JSON said as such');
    check($service->pointsAction()['rows'] === [] && $service->clientsAction()['rows'] === [], 'the grids: empty, not broken, on such an answer');
    Backend::$answers['openwisp status'] = json_encode(['state' => 'off', 'points' => 'not a list']);
    check($service->pointsAction()['rows'] === [], 'the grids: a list that is not one taken as empty');

    $service->request->post = false;
    fresh();
    check($service->reconfigureAction() === ['status' => 'failed'] && $service->testAction() === ['status' => 'failed'] && Backend::$asked === [],
          'Apply and Test: nothing for a GET');
    $service->request->post = true;

    Backend::$answers['openwisp refresh'] = json_encode($answer);
    fresh();
    $got = $service->reconfigureAction();
    check(Backend::$asked === ['openwisp refresh'] && $got['status'] === 'ok' && $got['state'] === 'connected' && !isset($got['points']),
          'Apply: the refresh action alone - a read, the RADIUS clients put in order - its answer without the lists');
    Backend::$answers['openwisp test'] = json_encode(['ok' => true, 'points' => 4]);
    fresh();
    $got = $service->testAction();
    check(Backend::$asked === ['openwisp test'] && $got['ok'] === true && $got['points'] === 4 && $got['status'] === 'ok',
          'Test: the test action alone, its answer');
    Backend::$answers['openwisp test'] = '';
    $got = $service->testAction();
    check($got['state'] === 'unreadable' && !isset($got['ok']), 'Test: no answer said as such');

    $settings = new OPNsense\OpenWISP\Api\SettingsController();
    check($settings->names() === ['openwisp', '\OPNsense\OpenWISP\OpenWISP'], 'Settings: the plugin\'s own model, openwisp');

    /* Test connection's save: the connection alone, as set() saves it */
    $done = \OPNsense\Base\ApiMutableModelControllerBase::$done = [];
    $settings->request->posted = ['openwisp' => ['general' => ['enabled' => '1', 'url' => 'https://openwisp.example.com', 'token' => '',
                                                              'timeout' => '7', 'radius' => '1', 'radius_secret' => 'x', 'radius_address' => 'management_ip']]];
    $got = $settings->connectionAction();
    check($got === ['result' => 'saved'] && \OPNsense\Base\ApiMutableModelControllerBase::$done === [
              ['lock'], ['setNodes', ['general' => ['url' => 'https://openwisp.example.com', 'token' => '', 'timeout' => '7']]], ['validate'], ['save']],
          'Test\'s save: the configuration locked, the server, token and timeout alone set - Enable and RADIUS clients left for Apply - checked, saved');
    \OPNsense\Base\ApiMutableModelControllerBase::$done = [];
    \OPNsense\Base\ApiMutableModelControllerBase::$refuse = true;
    $got = $settings->connectionAction();
    check(($got['result'] ?? '') === 'failed' && isset($got['validations']['openwisp.general.url']) &&
          !in_array(['save'], \OPNsense\Base\ApiMutableModelControllerBase::$done, true),
          'Test\'s save, the model refusing: the refusal answered for the form, nothing saved');
    \OPNsense\Base\ApiMutableModelControllerBase::$refuse = false;
    \OPNsense\Base\ApiMutableModelControllerBase::$done = [];
    $settings->request->posted = ['openwisp' => 'not a form'];
    $got = $settings->connectionAction();
    check(\OPNsense\Base\ApiMutableModelControllerBase::$done[1] === ['setNodes', ['general' => []]], 'Test\'s save: a post that is no form sets nothing');
    $settings->request->post = false;
    \OPNsense\Base\ApiMutableModelControllerBase::$done = [];
    check($settings->connectionAction() === ['result' => 'failed'] && \OPNsense\Base\ApiMutableModelControllerBase::$done === [],
          'Test\'s save: nothing for a GET');
    $settings->request->post = true;

    $index = new OPNsense\OpenWISP\IndexController();
    $index->indexAction();
    check($index->view->picked === 'OPNsense/OpenWISP/index' && $index->view->generalForm === 'form:general',
          'the page: its view and its Settings form');

    /* every configd action the API asks for is the plugin's, and each script's own command */
    $actions = file_get_contents(dirname(__DIR__) . '/src/opnsense/service/conf/actions.d/actions_openwisp.conf');
    preg_match_all('/^\[(\w+)\]\ncommand:(\S+) (\w+)$/m', $actions, $found);
    check($found[1] === ['status', 'summary', 'refresh', 'test'] && $found[3] === ['status', 'summary', 'refresh', 'test'] &&
          array_unique($found[2]) === ['/usr/local/opnsense/scripts/openwisp/status.py'],
          'configd: status, summary, refresh and test, each status.py\'s command of the same name');
    /* and the self-check's, which the page does not ask for: selfcheck.py, os-xgs-npu's kit writes it */
    check(preg_match_all('/^\[(\w+)\]$/m', $actions, $all) === 5 && $all[1][4] === 'selfcheck' &&
          preg_match('/^\[selfcheck\]\ncommand:\/usr\/local\/opnsense\/scripts\/openwisp\/selfcheck\.py$/m', $actions) === 1,
          'configd: beside them the self-check\'s alone, selfcheck.py');
    check(preg_match_all('/^errors:no$/m', $actions) === 5 && preg_match_all('/^type:script_output$/m', $actions) === 5 &&
          preg_match_all('/^message:\S/m', $actions) === 5, 'configd: each errors:no, script_output and a message, as the standard asks');

    echo $failed ? "$failed of $checks checks failed\n" : "$checks checks passed\n";
    exit($failed ? 1 : 0);
}
