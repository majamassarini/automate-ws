# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.enum import Handler as Parent


class Handler(Parent):

    KLASS = home.event.sun.hit.Event
    TEMPLATE = "event/enum.html"
    LABEL = "Is the sun coming in through the window?"
    LABEL1 = "Sun is coming in through the window"
    LABEL2 = "Sun is no longer coming in through the window"

    def _get_str(self, e):
        if e == home.event.sun.hit.Event.Sunhit:
            return self.YES
        elif e == home.event.sun.hit.Event.Sunleft:
            return self.NO
        return e

    def get_description(self, e):
        if e == home.event.sun.hit.Event.Sunhit:
            return self.LABEL1
        elif e == home.event.sun.hit.Event.Sunleft:
            return self.LABEL2

    def get_icon(self, e):
        if e == home.event.sun.hit.Event.Sunhit:
            return "ti ti-sun"
        elif e == home.event.sun.hit.Event.Sunleft:
            return "ti ti-window"
        return e
