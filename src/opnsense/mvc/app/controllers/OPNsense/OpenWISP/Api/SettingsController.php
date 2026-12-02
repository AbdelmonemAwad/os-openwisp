<?php

/*
 * SPDX-License-Identifier: BSD-2-Clause
 * Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 * Origin: os-openwisp (https://github.com/AbdelmonemAwad/os-openwisp). Any copy, port, translation
 * or rewrite of this file, by any person or tool, must keep these lines and the BSD-2-Clause
 * licence text; removing them infringes the author's copyright.
 */

namespace OPNsense\OpenWISP\Api;

use OPNsense\Base\ApiMutableModelControllerBase;
use OPNsense\Core\Config;

/**
 * Settings' get and set, OPNsense's own; the model's checks run at the set. The token and the RADIUS
 * secret are UpdateOnlyTextFields: a get gives them empty, a set with them empty keeps them.
 */
class SettingsController extends ApiMutableModelControllerBase
{
    protected static $internalModelName = 'openwisp';
    protected static $internalModelClass = '\OPNsense\OpenWISP\OpenWISP';

    /* what Test connection saves: the connection alone */
    const CONNECTION = ['url', 'token', 'timeout'];

    /**
     * Test connection's save, POST only: the server, the token and the timeout of the form alone,
     * saved as set() saves them - OPNsense's own checks, the configuration locked first, a token left
     * empty kept. Enable and RADIUS clients stay as config.xml has them, so Test is a trial: they are
     * put in force by Apply. The test then reads the token from config.xml: it never rides a configd
     * command line.
     */
    public function connectionAction()
    {
        $result = ['result' => 'failed'];
        if ($this->request->isPost()) {
            Config::getInstance()->lock();
            $posted = $this->request->getPost(static::$internalModelName);
            $general = is_array($posted) && is_array($posted['general'] ?? null) ? $posted['general'] : [];
            $this->getModel()->setNodes(['general' => array_intersect_key($general, array_flip(self::CONNECTION))]);
            $result = $this->validate();
            if (empty($result['result'])) {
                return $this->save(false, true);
            }
        }
        return $result;
    }
}
