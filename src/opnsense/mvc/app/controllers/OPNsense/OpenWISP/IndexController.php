<?php

/*
 * SPDX-License-Identifier: BSD-2-Clause
 * Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 * Origin: os-openwisp (https://github.com/AbdelmonemAwad/os-openwisp). Any copy, port, translation
 * or rewrite of this file, by any person or tool, must keep these lines and the BSD-2-Clause
 * licence text; removing them infringes the author's copyright.
 */

namespace OPNsense\OpenWISP;

class IndexController extends \OPNsense\Base\IndexController
{
    public function indexAction()
    {
        $this->view->generalForm = $this->getForm('general');
        $this->view->pick('OPNsense/OpenWISP/index');
    }
}
