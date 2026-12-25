# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home
from ws.handler.appliance.state_values import StateValues
from ws.handler.appliance.light import Handler as Parent


state = home.appliance.light.indoor.dimmerable.state
light_event = home.appliance.light.event


class Handler(StateValues, Parent):

    KLASS = home.appliance.light.indoor.dimmerable.Appliance
    VALUES = {
        state.forced.on.State.VALUE: (light_event.brightness.Event,),
        state.forced.show.State.VALUE: (
            light_event.show.period.Event,
            light_event.show.cycles.Event,
            light_event.show.starting_brightness.Event,
            light_event.show.ending_brightness.Event,
        ),
        state.forced.lux_balance.State.VALUE: (
            light_event.lux_balancing.brightness.Event,
        ),
        state.forced.circadian_rhythm.State.VALUE: (
            light_event.circadian_rhythm.brightness.Event,
        ),
    }
    LABEL_FORCED_SHOW = "In a show"
    LABEL_FORCED_CIRCADIAN_RHYTHM = "Following circadian rhythm"
    LABEL_FORCED_LUX_BALANCING = "Lux balancing"
    ICON_FORCED_SHOW = "ti ti-sparkles"
    ICON_FORCED_CIRCADIAN_RHYTHM = "ti ti-rotate-clockwise"
    ICON_FORCED_LUX_BALANCING = "ti ti-brightness-auto"

    def get_label(self, appliance):
        if (
            appliance.state.VALUE
            == home.appliance.light.indoor.dimmerable.state.on.State.VALUE
        ):
            return self.LABEL_ON
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.dimmerable.state.off.State.VALUE
        ):
            return self.LABEL_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.dimmerable.state.forced.on.State.VALUE
        ):
            return self.LABEL_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.dimmerable.state.forced.show.State.VALUE
        ):
            return self.LABEL_FORCED_SHOW
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.dimmerable.state.forced.circadian_rhythm.State.VALUE
        ):
            return self.LABEL_FORCED_CIRCADIAN_RHYTHM
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.dimmerable.state.forced.lux_balance.State.VALUE
        ):
            return self.LABEL_FORCED_LUX_BALANCING

    def get_icon(self, appliance):
        if (
            appliance.state.VALUE
            == home.appliance.light.indoor.dimmerable.state.on.State.VALUE
        ):
            return self.ICON_ON
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.dimmerable.state.off.State.VALUE
        ):
            return self.ICON_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.dimmerable.state.forced.on.State.VALUE
        ):
            return self.ICON_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.dimmerable.state.forced.show.State.VALUE
        ):
            return self.ICON_FORCED_SHOW
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.dimmerable.state.forced.circadian_rhythm.State.VALUE
        ):
            return self.ICON_FORCED_CIRCADIAN_RHYTHM
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.dimmerable.state.forced.lux_balance.State.VALUE
        ):
            return self.ICON_FORCED_LUX_BALANCING

    def is_enum_displayed(self, appliance, event):
        if isinstance(
            event,
            (
                home.event.presence.Event,
                home.event.sun.brightness.Event,
                appliance.forced_enum,
            ),
        ):
            return True
        return (
            isinstance(event, home.event.waveform.Event)
            and appliance.state.VALUE == state.forced.show.State.VALUE
        )
