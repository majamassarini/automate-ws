# SPDX-FileCopyrightText: 2027 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.enum import Handler as Parent

repeat = home.appliance.sound.player.event.repeat


class Handler(Parent):
    """What the sound player plays again once its playlist ends: nothing,
    the whole playlist or the same track."""

    KLASS = repeat.Event
    TEMPLATE = "event/enum.html"
    LABEL = "Repeat"
    NAMES = {
        repeat.Event.Off: "no",
        repeat.Event.All: "the playlist",
        repeat.Event.One: "the track",
    }
    ICONS = {
        repeat.Event.Off: "ti ti-repeat-off",
        repeat.Event.All: "ti ti-repeat",
        repeat.Event.One: "ti ti-repeat-once",
    }

    def _get_str(self, e):
        return self.NAMES.get(e, e)

    def get_icon(self, e):
        return self.ICONS.get(e, e)
