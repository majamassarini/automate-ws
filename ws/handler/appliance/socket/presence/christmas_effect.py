# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

from typing import ClassVar, Dict, Tuple

import home
from ws.handler.appliance.socket.presence.christmas import Handler as Parent
from ws.handler.appliance.state_values import StateValues

effect = home.appliance.socket.presence.christmas.effect.event.effect
state = home.appliance.socket.presence.christmas.effect.state

EFFECTS = (
    effect.clear.Event,
    effect.fog.Event,
    effect.rain.Event,
    effect.christmas.Event,
    effect.new_year.Event,
    effect.epiphany.Event,
)


class Handler(StateValues, Parent):
    """A Christmas socket whose lights play an effect: the Christmas socket's
    labels and icons (the state names are the same), and the effects' names
    in the states that play one, On and Forced On."""

    KLASS = home.appliance.socket.presence.christmas.effect.Appliance

    VALUES: ClassVar[Dict[str, Tuple[type, ...]]] = {
        state.on.State.VALUE: EFFECTS,
        state.forced.on.State.VALUE: EFFECTS,
    }
