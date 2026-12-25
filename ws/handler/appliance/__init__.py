# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

from ws.handler.appliance import registry
from ws.handler.appliance.handler import Handler
from ws.handler.appliance import (
    customization,
    sensor,
    light,
    curtain,
    socket,
    thermostat,
    sound,
    enable,
    send_to_collection,
    send_to_others,
    send_modal,
    send_to_selected,
    apply_to_collection,
    apply_to_others,
    sprinkler,
)
