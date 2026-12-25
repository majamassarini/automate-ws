# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home
from ws.handler.event.appliance.event.float import Handler as Parent


class Handler(Parent):

    KLASS = home.appliance.thermostat.presence.event.setpoint.Event
    TEMPLATE = "event/float.html"
    LABEL = "Setpoint"
