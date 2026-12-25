# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home
from ws.handler.appliance.light.indoor.dimmerable import Handler as Parent


state = home.appliance.light.indoor.hue.state
light_event = home.appliance.light.event


class Handler(Parent):

    KLASS = home.appliance.light.indoor.hue.Appliance
    VALUES = {
        state.forced.on.State.VALUE: (
            light_event.brightness.Event,
            light_event.hue.Event,
            light_event.saturation.Event,
            light_event.temperature.Event,
        ),
        state.forced.show.State.VALUE: (
            light_event.show.period.Event,
            light_event.show.cycles.Event,
            light_event.show.starting_brightness.Event,
            light_event.show.starting_hue.Event,
            light_event.show.starting_saturation.Event,
            light_event.show.ending_brightness.Event,
            light_event.show.ending_hue.Event,
            light_event.show.ending_saturation.Event,
        ),
        # Lux balancing changes the brightness only: the colour is the user's.
        state.forced.lux_balance.State.VALUE: (
            light_event.lux_balancing.brightness.Event,
            light_event.hue.Event,
            light_event.saturation.Event,
            light_event.temperature.Event,
        ),
        state.forced.circadian_rhythm.State.VALUE: (
            light_event.circadian_rhythm.brightness.Event,
            light_event.circadian_rhythm.hue.Event,
            light_event.circadian_rhythm.saturation.Event,
            light_event.circadian_rhythm.temperature.Event,
        ),
    }

    def get_label(self, appliance):
        if (
            appliance.state.VALUE
            == home.appliance.light.indoor.hue.state.on.State.VALUE
        ):
            return self.LABEL_ON
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.hue.state.off.State.VALUE
        ):
            return self.LABEL_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.hue.state.forced.on.State.VALUE
        ):
            return self.LABEL_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.hue.state.forced.show.State.VALUE
        ):
            return self.LABEL_FORCED_SHOW
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.hue.state.forced.circadian_rhythm.State.VALUE
        ):
            return self.LABEL_FORCED_CIRCADIAN_RHYTHM
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.hue.state.forced.lux_balance.State.VALUE
        ):
            return self.LABEL_FORCED_LUX_BALANCING

    def get_icon(self, appliance):
        if (
            appliance.state.VALUE
            == home.appliance.light.indoor.hue.state.on.State.VALUE
        ):
            return self.ICON_ON
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.hue.state.off.State.VALUE
        ):
            return self.ICON_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.hue.state.forced.on.State.VALUE
        ):
            return self.ICON_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.hue.state.forced.show.State.VALUE
        ):
            return self.ICON_FORCED_SHOW
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.hue.state.forced.circadian_rhythm.State.VALUE
        ):
            return self.ICON_FORCED_CIRCADIAN_RHYTHM
        elif (
            appliance.state.VALUE
            == home.appliance.light.indoor.hue.state.forced.lux_balance.State.VALUE
        ):
            return self.ICON_FORCED_LUX_BALANCING
