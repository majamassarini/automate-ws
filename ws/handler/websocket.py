# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

from urllib.parse import urlparse

import aiohttp_jinja2
from aiohttp import web

from ws.handler import Handler as Parent
from ws.handler.appliance.handler import Handler as ApplianceHandler
from ws.handler.changes import Handler as ChangesHandler
from ws.handler.events import Handler as EventsHandler
from ws.handler.whats_next import Handler as NextHandler


#: the message telling a page to reload itself (static/homino.js)
RELOAD = "reload"


class Handler(Parent):
    async def get(self, request):
        websocket = web.WebSocketResponse()

        await websocket.prepare(request)
        entry = (websocket, request)
        self._home_resources.websockets.append(entry)
        self._logger.info(
            "WebSocket connected, total: %d",
            len(self._home_resources.websockets),
        )
        try:
            while True:
                await websocket.receive()
        except RuntimeError as e:
            self._logger.debug(e)
        finally:
            self._home_resources.websockets.remove(entry)
            self._logger.info(
                "WebSocket disconnected, total: %d",
                len(self._home_resources.websockets),
            )

        return websocket

    async def _render_oob_partial(self, request, appliance):
        appliance_handler = ApplianceHandler(self._home_resources)
        context = await appliance_handler._get_response_data(
            request, appliance
        )
        context["oob"] = True
        html = aiohttp_jinja2.render_string(
            "appliance_partial.html", request, context
        )
        return html

    def _render_bean_oob(self, request, appliance):
        bean = self.get_appliance_bean(appliance)
        ctx = self.localize_context(request, {"bean": bean})
        return aiohttp_jinja2.render_string("bean_oob.html", request, ctx)

    async def on_appliance_update(self, new_appliance):
        appliance = self._home_resources.appliances.find(new_appliance.name)
        old_state, new_state = appliance.update(new_appliance)
        self._logger.debug(
            "Appliance %s: old=%s new=%s", appliance.name, old_state, new_state
        )
        if old_state != new_state:
            self._logger.info(
                "Appliance %s state changed, pushing to %d WebSocket(s)",
                appliance.name,
                len(self._home_resources.websockets),
            )
            for websocket, request in list(self._home_resources.websockets):
                try:
                    parts = [
                        await self._render_oob_partial(request, appliance),
                        self._render_bean_oob(request, appliance),
                    ]
                    await websocket.send_str("\n".join(parts))
                    self._logger.debug(
                        "OOB update sent for appliance %s", appliance.name
                    )
                except Exception:
                    self._logger.warning(
                        "Could not send OOB update for appliance %s",
                        appliance.name,
                        exc_info=True,
                    )

    async def on_change(self, found):
        """A new row of the Changes page, or a sensor's new value
        (:mod:`ws.changes`): send it to every open page."""
        changes = ChangesHandler(self._home_resources)
        for websocket, request in list(self._home_resources.websockets):
            try:
                await websocket.send_str(changes.render_oob(request, found))
            except Exception:
                self._logger.warning(
                    "Could not send a change to a page", exc_info=True
                )

    async def on_pending(self):
        """The brain published what it has pending (:mod:`ws.pending`):
        the list again, to the open What's next pages."""
        found = NextHandler(self._home_resources)
        for websocket, request in list(self._home_resources.websockets):
            referer = request.headers.get("Referer", "")
            if urlparse(referer).path != "/next":
                continue
            try:
                await websocket.send_str(await found.render_oob(request))
            except Exception:
                self._logger.warning(
                    "Could not send what's next to a page", exc_info=True
                )

    async def on_burst(self, burst, new):
        """New deliveries (:mod:`ws.events`): to the open Events pages."""
        events = EventsHandler(self._home_resources)
        for websocket, request in list(self._home_resources.websockets):
            referer = request.headers.get("Referer", "")
            if urlparse(referer).path != "/events":
                continue
            try:
                await websocket.send_str(
                    events.render_oob(request, burst, new)
                )
            except Exception:
                self._logger.warning(
                    "Could not send deliveries to a page", exc_info=True
                )

    async def reload(self):
        """Tell every open page to reload itself: the brain published a
        new configuration, and the appliances may have changed."""
        for websocket, _ in list(self._home_resources.websockets):
            try:
                await websocket.send_str(RELOAD)
            except Exception:
                self._logger.warning(
                    "Could not tell a page to reload", exc_info=True
                )

    async def on_shutdown(self, app):
        for websocket, _ in self._home_resources.websockets:
            await websocket.close(code=999, message="Server shutdown")
