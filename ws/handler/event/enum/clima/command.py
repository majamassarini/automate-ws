# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.enum import Handler as Parent


class Handler(Parent):

    KLASS = home.event.clima.command.Event
    TEMPLATE = "event/enum.html"
    LABEL = "Command"

    def _get_str(self, e):
        if e == home.event.clima.command.Event.On:
            return "on"
        elif e == home.event.clima.command.Event.Off:
            return "off"
        elif e == home.event.clima.command.Event.Keep:
            return "keep"
        return e

    def get_icon(self, e):
        if e == home.event.clima.command.Event.On:
            return "ti ti-toggle-right"
        elif e == home.event.clima.command.Event.Off:
            return "ti ti-toggle-left"
        elif e == home.event.clima.command.Event.Keep:
            return "ti ti-circle-dotted"
        return e
