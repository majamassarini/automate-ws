# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home
from ws.handler.event.appliance.event.str import Handler as Parent


class Handler(Parent):

    KLASS = home.appliance.sound.player.event.playlist.Event
    TEMPLATE = "event/str.html"
    LABEL = "Playlist"
