# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

from home.redis.gateway.client.appliance import DISABLE, ENABLE

from ws.handler.appliance.handler import _event_class

from ws.handler.appliance import Handler as Parent


class Handler(Parent):
    async def _post(self, data, appliance):
        module = data["module"]
        klass = data["klass"]
        enable = True if data["value"] == "true" else False
        k = _event_class(module, klass)
        change = ENABLE if enable else DISABLE
        await self._ask(
            appliance, [[change, e] for e in appliance.events if type(e) == k]
        )
