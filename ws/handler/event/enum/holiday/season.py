# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.enum import Handler as Parent

SEASON = home.event.holiday.season.Event


class Handler(Parent):

    KLASS = SEASON
    TEMPLATE = "event/enum.html"
    LABEL = "Christmas season"

    STRINGS = {
        SEASON.Time: "time",
        SEASON.Christmas: "Christmas",
        SEASON.NewYear: "New Year",
        SEASON.Epiphany: "Epiphany",
        SEASON.Over: "is over",
    }
    ICONS = {
        SEASON.Time: "ti ti-calendar-check",
        SEASON.Christmas: "ti ti-christmas-tree",
        SEASON.NewYear: "ti ti-confetti",
        SEASON.Epiphany: "ti ti-star",
        SEASON.Over: "ti ti-calendar-x",
    }

    def _get_str(self, e):
        return self.STRINGS.get(e, e)

    def get_icon(self, e):
        return self.ICONS.get(e, e)
