# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home
from ws.handler.appliance.light import Handler as Parent


class Handler(Parent):

    KLASS = home.appliance.socket.energy_guard.Appliance
    LABEL_ON = "On"
    LABEL_OFF = "Off"
    LABEL_DETACHABLE = "Detachable"
    LABEL_FORCED_ON = "Forced On"
    LABEL_FORCED_OFF = "Forced Off"
    ICON_ON = "ti ti-plug-connected"
    ICON_OFF = "ti ti-plug-x"
    ICON_FORCED_ON = "ti ti-arrow-big-up"
    ICON_FORCED_OFF = "ti ti-arrow-big-down"
    ICON_DETACHABLE = "ti ti-alert-triangle"

    def get_label(self, appliance):
        if (
            appliance.state.VALUE
            == home.appliance.socket.energy_guard.state.off.State.VALUE
        ):
            return self.LABEL_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.socket.energy_guard.state.on.State.VALUE
        ):
            return self.LABEL_ON
        elif (
            appliance.state.VALUE
            == home.appliance.socket.energy_guard.state.detachable.State.VALUE
        ):
            return self.LABEL_DETACHABLE
        elif (
            appliance.state.VALUE
            == home.appliance.socket.energy_guard.state.forced.on.State.VALUE
        ):
            return self.LABEL_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.socket.energy_guard.state.forced.off.State.VALUE
        ):
            return self.LABEL_FORCED_OFF

    def get_icon(self, appliance):
        if (
            appliance.state.VALUE
            == home.appliance.socket.energy_guard.state.off.State.VALUE
        ):
            return self.ICON_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.socket.energy_guard.state.on.State.VALUE
        ):
            return self.ICON_ON
        elif (
            appliance.state.VALUE
            == home.appliance.socket.energy_guard.state.detachable.State.VALUE
        ):
            return self.ICON_DETACHABLE
        elif (
            appliance.state.VALUE
            == home.appliance.socket.energy_guard.state.forced.on.State.VALUE
        ):
            return self.ICON_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.socket.energy_guard.state.forced.off.State.VALUE
        ):
            return self.ICON_FORCED_OFF
