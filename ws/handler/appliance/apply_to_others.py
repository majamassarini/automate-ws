# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import asyncio
from home.redis.gateway.client.appliance import DISABLE, ENABLE

from ws.handler.appliance.handler import _event_class

from ws.handler.appliance import Handler as Parent


class Handler(Parent):
    async def _post(self, data, appliance):
        module = data["module"]
        klass = data["klass"]
        enable = True if data["value"] == "true" else False
        k = _event_class(module, klass)

        event = None
        for event in appliance.events:
            if type(event) == k:
                break

        for collection in self._home_resources.appliances:
            for other in self._home_resources.appliances[collection]:
                if other.__class__ == appliance.__class__:
                    await self._ask(
                        other, [[ENABLE if enable else DISABLE, event]]
                    )
                    await asyncio.sleep(0.1)
