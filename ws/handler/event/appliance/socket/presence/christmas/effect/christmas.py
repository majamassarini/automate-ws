# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home
from ws.handler.event.appliance.event.str import Handler as Parent


class Handler(Parent):

    KLASS = (
        home.appliance.socket.presence.christmas.effect.event.effect.christmas.Event
    )
    TEMPLATE = "event/str.html"
    LABEL = "Christmas effect"
