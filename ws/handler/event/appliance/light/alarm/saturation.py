# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home
from ws.handler.event.appliance.light.saturation import Handler as Parent


class Handler(Parent):

    KLASS = home.appliance.light.event.alarm.saturation.Event
