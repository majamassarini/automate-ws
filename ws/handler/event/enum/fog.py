# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.enum import Handler as Parent


class Handler(Parent):

    KLASS = home.event.fog.Event
    TEMPLATE = "event/enum.html"
    LABEL = "Is it foggy?"

    def _get_str(self, e):
        if e == home.event.fog.Event.On:
            return self.YES
        elif e == home.event.fog.Event.Off:
            return self.NO
        return e

    def get_icon(self, e):
        if e == home.event.fog.Event.On:
            return "ti ti-mist"
        elif e == home.event.fog.Event.Off:
            return "ti ti-mist-off"
        return e
