# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home
from ws.handler.appliance.light import Handler as Parent
from ws.handler.appliance.state_values import StateValues


state = home.appliance.sprinkler.state
sprinkler_event = home.appliance.sprinkler.event


class Handler(StateValues, Parent):

    KLASS = home.appliance.sprinkler.Appliance
    # The duration each state waters for.
    VALUES = {
        state.on.State.VALUE: (sprinkler_event.duration.Event,),
        state.forced.on.State.VALUE: (sprinkler_event.duration.Event,),
        state.partially_on.State.VALUE: (
            sprinkler_event.partially_on.duration.Event,
        ),
        state.forced.partially_on.State.VALUE: (
            sprinkler_event.partially_on.duration.Event,
        ),
    }
    LABEL_PARTIALLY_ON = "Partially On"
    LABEL_FORCED_PARTIALLY_ON = "Forced Partially On"
    ICON_ON = "ti ti-droplets"
    ICON_OFF = "ti ti-droplet-off"
    ICON_PARTIALLY_ON = "ti ti-droplet-half"
    ICON_FORCED_PARTIALLY_ON = "ti ti-hand-finger"

    def get_label(self, appliance):
        if (
            appliance.state.VALUE
            == home.appliance.sprinkler.state.on.State.VALUE
        ):
            return self.LABEL_ON
        elif (
            appliance.state.VALUE
            == home.appliance.sprinkler.state.off.State.VALUE
        ):
            return self.LABEL_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.sprinkler.state.partially_on.State.VALUE
        ):
            return self.LABEL_PARTIALLY_ON
        elif (
            appliance.state.VALUE
            == home.appliance.sprinkler.state.forced.on.State.VALUE
        ):
            return self.LABEL_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.sprinkler.state.forced.off.State.VALUE
        ):
            return self.LABEL_FORCED_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.sprinkler.state.forced.partially_on.State.VALUE
        ):
            return self.LABEL_FORCED_PARTIALLY_ON

    def get_icon(self, appliance):
        if (
            appliance.state.VALUE
            == home.appliance.sprinkler.state.on.State.VALUE
        ):
            return self.ICON_ON
        elif (
            appliance.state.VALUE
            == home.appliance.sprinkler.state.off.State.VALUE
        ):
            return self.ICON_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.sprinkler.state.partially_on.State.VALUE
        ):
            return self.ICON_PARTIALLY_ON
        elif (
            appliance.state.VALUE
            == home.appliance.sprinkler.state.forced.on.State.VALUE
        ):
            return self.ICON_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.sprinkler.state.forced.off.State.VALUE
        ):
            return self.ICON_FORCED_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.sprinkler.state.forced.partially_on.State.VALUE
        ):
            return self.ICON_FORCED_PARTIALLY_ON
