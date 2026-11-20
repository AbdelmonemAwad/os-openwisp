<?php

/*
 * SPDX-License-Identifier: BSD-2-Clause
 * Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 */

namespace OPNsense\OpenWISP\Api;

use OPNsense\Base\ApiMutableModelControllerBase;

/**
 * Settings' get and set, OPNsense's own; the model's checks run at the set. The token and the RADIUS
 * secret are UpdateOnlyTextFields: a get gives them empty, a set with them empty keeps them.
 */
class SettingsController extends ApiMutableModelControllerBase
{
    protected static $internalModelName = 'openwisp';
    protected static $internalModelClass = '\OPNsense\OpenWISP\OpenWISP';
}
