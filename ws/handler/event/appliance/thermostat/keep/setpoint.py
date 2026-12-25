# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.appliance.thermostat.setpoint import Handler as Parent


class Handler(Parent):

    KLASS = home.appliance.thermostat.presence.event.keep.setpoint.Event
    LABEL = "Setpoint maintenance"
