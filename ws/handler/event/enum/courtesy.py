# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.enum import Handler as Parent


class Handler(Parent):

    KLASS = home.event.courtesy.Event
    TEMPLATE = "event/enum.html"
    LABEL = "Is coming someone?"
    COMING = "Someone is coming"
    GOING = "No one is coming"

    def _get_str(self, e):
        if e == home.event.courtesy.Event.On:
            return self.YES
        elif e == home.event.courtesy.Event.Off:
            return self.NO
        return e

    def get_description(self, e):
        if e == home.event.courtesy.Event.On:
            return self.COMING
        elif e == home.event.courtesy.Event.Off:
            return self.GOING

    def get_icon(self, e):
        if e == home.event.courtesy.Event.On:
            return "ti ti-walk"
        elif e == home.event.courtesy.Event.Off:
            return "ti ti-user-off"
        return e
