# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.enum import Handler as Parent


class Handler(Parent):

    KLASS = home.event.rain.forecast.Event
    TEMPLATE = "event/enum.html"
    LABEL = "Will it rain?"
    WILL_RAIN = "Will rain"
    WILL_NOT_RAIN = "Will not rain"

    def _get_str(self, e):
        if e == home.event.rain.forecast.Event.Off:
            return self.NO
        else:
            return self.YES

    def get_description(self, e):
        if e == home.event.rain.forecast.Event.Off:
            return self.WILL_NOT_RAIN
        else:
            return self.WILL_RAIN

    def get_icon(self, e):
        if e == home.event.rain.forecast.Event.Off:
            return "ti ti-sun"
        else:
            return "ti ti-cloud-rain"
