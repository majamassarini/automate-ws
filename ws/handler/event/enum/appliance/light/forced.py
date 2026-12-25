# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.enum import forced


class Handler(forced.Handler):

    KLASS = home.appliance.light.event.forced.event.Event
    TEMPLATE = "event/forced_enum.html"
    FORCED_ON = "Forced on"
    FORCED_OFF = "Forced off"

    def _get_str(self, e):
        if e == home.appliance.light.event.forced.event.Event.On:
            return self.FORCED_ON
        elif e == home.appliance.light.event.forced.event.Event.Off:
            return self.OFF
        elif e == home.appliance.light.event.forced.event.Event.Not:
            return self.NO
        return e

    def get_description(self, e):
        if e == home.appliance.light.event.forced.event.Event.On:
            return self.FORCED_ON
        elif e == home.appliance.light.event.forced.event.Event.Off:
            return self.FORCED_OFF
        elif e == home.appliance.light.event.forced.event.Event.Not:
            return self.FORCED_NOT
        return e

    def get_icon(self, e):
        if e == home.appliance.light.event.forced.event.Event.On:
            return "ti ti-bulb"
        elif e == home.appliance.light.event.forced.event.Event.Off:
            return "ti ti-bulb-off"
        elif e == home.appliance.light.event.forced.event.Event.Not:
            return self.ICON_OK
        return e
