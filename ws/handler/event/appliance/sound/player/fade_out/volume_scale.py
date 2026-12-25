# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home

from ws.handler.event.appliance.sound.player.volume import Handler as Parent


class Handler(Parent):

    KLASS = home.appliance.sound.player.event.fade_out.volume_scale.Event
    LABEL = "Fade Out Volume Scale"
