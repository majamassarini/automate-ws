# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home
from ws.handler.appliance.light.zone.home_event_presence import (
    Handler as Parent,
)


class Handler(Parent):

    APPLIANCE_KLASS = home.appliance.light.zone.hue.Appliance
