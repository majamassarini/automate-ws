# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.enum.holiday import christmas as definition


class Handler(definition.Handler):

    KLASS = home.event.holiday.epiphany.Event
    TEMPLATE = "event/enum.html"
    LABEL = "Epiphany"

    def _get_str(self, e):
        if e == home.event.holiday.epiphany.Event.Day:
            return self.DAY
        elif e == home.event.holiday.epiphany.Event.Eve:
            return self.EVE
        elif e == home.event.holiday.epiphany.Event.Over:
            return self.OVER
        return e

    def get_icon(self, e):
        if e == home.event.holiday.epiphany.Event.Day:
            return "ti ti-crown"
        elif e == home.event.holiday.epiphany.Event.Eve:
            return "ti ti-star"
        elif e == home.event.holiday.epiphany.Event.Over:
            return "ti ti-calendar-x"
        return e
