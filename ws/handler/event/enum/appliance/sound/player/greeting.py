# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.enum import Handler as Parent

greeting = home.appliance.sound.player.event.greeting


class Handler(Parent):
    """Whether this morning the sound player greets whoever gets up (yes)
    or wakes them up at a fixed time (no)."""

    KLASS = greeting.Event
    TEMPLATE = "event/enum.html"
    LABEL = "Greeting"
    ICON_GREETING = "ti ti-mood-happy"
    ICON_NOT_GREETING = "ti ti-mood-empty"

    def _get_str(self, e):
        if e == greeting.Event.On:
            return self.YES
        elif e == greeting.Event.Off:
            return self.NO
        return e

    def get_icon(self, e):
        if e == greeting.Event.On:
            return self.ICON_GREETING
        elif e == greeting.Event.Off:
            return self.ICON_NOT_GREETING
        return e
