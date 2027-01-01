# SPDX-FileCopyrightText: 2027 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.enum import Handler as Parent

event = home.appliance.sound.player.event


class Handler(Parent):
    """Whether the sound player plays its playlist in random order (yes) or
    in order (no). Each state has its own: see the subclasses."""

    KLASS = event.shuffle.Event
    TEMPLATE = "event/enum.html"
    LABEL = "Shuffle"
    ICON_SHUFFLE = "ti ti-arrows-shuffle"
    ICON_IN_ORDER = "ti ti-list-numbers"

    def _get_str(self, e):
        if e.value == "On":
            return self.YES
        elif e.value == "Off":
            return self.NO
        return e

    def get_icon(self, e):
        if e.value == "On":
            return self.ICON_SHUFFLE
        elif e.value == "Off":
            return self.ICON_IN_ORDER
        return e


class SleepyHandler(Handler):
    KLASS = event.sleepy_shuffle.Event


class FadeInHandler(Handler):
    KLASS = event.fade_in.shuffle.Event


class FadeOutHandler(Handler):
    KLASS = event.fade_out.shuffle.Event


class CircadianRhythmHandler(Handler):
    KLASS = event.forced.circadian_rhythm.shuffle.Event
