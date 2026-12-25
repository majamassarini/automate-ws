# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.enum.appliance.light import forced


class Handler(forced.Handler):

    KLASS = home.appliance.thermostat.presence.event.forced.event.Event
    TEMPLATE = "event/forced_enum.html"
    KEEPING = "keeping"
    FORCED_KEEPING = "Forced keeping"
    ICON_KEEPING = "ti ti-temperature"

    def _get_str(self, e):
        if e == home.appliance.thermostat.presence.event.forced.event.Event.On:
            return self.ON
        elif (
            e
            == home.appliance.thermostat.presence.event.forced.event.Event.Off
        ):
            return self.OFF
        elif (
            e
            == home.appliance.thermostat.presence.event.forced.event.Event.Keep
        ):
            return self.KEEPING
        elif (
            e
            == home.appliance.thermostat.presence.event.forced.event.Event.Not
        ):
            return self.NO
        return e

    def get_description(self, e):
        if e == home.appliance.thermostat.presence.event.forced.event.Event.On:
            return self.FORCED_ON
        elif (
            e
            == home.appliance.thermostat.presence.event.forced.event.Event.Off
        ):
            return self.FORCED_OFF
        elif (
            e
            == home.appliance.thermostat.presence.event.forced.event.Event.Keep
        ):
            return self.FORCED_KEEPING
        elif (
            e
            == home.appliance.thermostat.presence.event.forced.event.Event.Not
        ):
            return self.FORCED_NOT
        return e

    def get_icon(self, e):
        if e == home.appliance.thermostat.presence.event.forced.event.Event.On:
            return "ti ti-flame"
        elif (
            e
            == home.appliance.thermostat.presence.event.forced.event.Event.Off
        ):
            return "ti ti-snowflake"
        elif (
            e
            == home.appliance.thermostat.presence.event.forced.event.Event.Keep
        ):
            return self.ICON_KEEPING
        elif (
            e
            == home.appliance.thermostat.presence.event.forced.event.Event.Not
        ):
            return self.ICON_OK
        return e
