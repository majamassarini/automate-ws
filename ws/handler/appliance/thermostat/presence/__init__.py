# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home
from ws.handler.appliance.light import Handler as Parent
from ws.handler.appliance.state_values import StateValues


state = home.appliance.thermostat.presence.state
thermostat_event = home.appliance.thermostat.presence.event


class Handler(StateValues, Parent):

    KLASS = home.appliance.thermostat.presence.Appliance
    # The setpoint each state heats to.
    VALUES = {
        state.on.State.VALUE: (thermostat_event.setpoint.Event,),
        state.forced.on.State.VALUE: (thermostat_event.setpoint.Event,),
        state.keep.State.VALUE: (thermostat_event.keep.setpoint.Event,),
        state.forced.keep.State.VALUE: (thermostat_event.keep.setpoint.Event,),
    }
    LABEL_KEEP = "Keeping"
    LABEL_FORCED_KEEP = "Forced keeping"
    ICON_ON = "ti ti-flame"
    ICON_OFF = "ti ti-power"
    ICON_KEEP = "ti ti-temperature"
    ICON_FORCED_KEEP = "ti ti-hand-finger"

    def get_label(self, appliance):
        if (
            appliance.state.VALUE
            == home.appliance.thermostat.presence.state.on.State.VALUE
        ):
            return self.LABEL_ON
        elif (
            appliance.state.VALUE
            == home.appliance.thermostat.presence.state.off.State.VALUE
        ):
            return self.LABEL_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.thermostat.presence.state.keep.State.VALUE
        ):
            return self.LABEL_KEEP
        elif (
            appliance.state.VALUE
            == home.appliance.thermostat.presence.state.forced.on.State.VALUE
        ):
            return self.LABEL_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.thermostat.presence.state.forced.off.State.VALUE
        ):
            return self.LABEL_FORCED_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.thermostat.presence.state.forced.keep.State.VALUE
        ):
            return self.LABEL_FORCED_KEEP

    def get_icon(self, appliance):
        if (
            appliance.state.VALUE
            == home.appliance.thermostat.presence.state.on.State.VALUE
        ):
            return self.ICON_ON
        elif (
            appliance.state.VALUE
            == home.appliance.thermostat.presence.state.off.State.VALUE
        ):
            return self.ICON_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.thermostat.presence.state.keep.State.VALUE
        ):
            return self.ICON_KEEP
        elif (
            appliance.state.VALUE
            == home.appliance.thermostat.presence.state.forced.on.State.VALUE
        ):
            return self.ICON_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.thermostat.presence.state.forced.off.State.VALUE
        ):
            return self.ICON_FORCED_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.thermostat.presence.state.forced.keep.State.VALUE
        ):
            return self.ICON_FORCED_KEEP
