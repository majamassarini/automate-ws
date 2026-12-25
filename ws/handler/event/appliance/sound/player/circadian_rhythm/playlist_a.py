# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.appliance.sound.player.playlist import Handler as Parent


class Handler(Parent):

    KLASS = (
        home.appliance.sound.player.event.forced.circadian_rhythm.playlist_a.Event
    )
    LABEL = "Playlist user A"
