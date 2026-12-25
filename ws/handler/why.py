# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The Why page of one record: the chain of causes, what it did, and
what it caused (homino#207)."""

import datetime
from typing import Any, Dict, List

import aiohttp_jinja2
from aiohttp import web

from home.record import ProtocolTrigger, Record

from ws.handler.events import Handler as EventsHandler
from ws.why import Caused, Causes, Consequences, fired, transition


def at(seconds: float) -> str:
    """A time as the Why page shows it, to the second."""
    return datetime.datetime.fromtimestamp(seconds).strftime("%d/%m %H:%M:%S")


class Handler(EventsHandler):
    def detail(self, request, record: Record) -> Dict[str, Any]:
        """A record, with all it did."""
        found = self.record(request, record)
        found["at"] = at(record.time)
        found["why_url"] = self.why_url(request, record.id)
        source = record.source
        found["message"] = (
            source.message if isinstance(source, ProtocolTrigger) else ""
        )
        found["transition"] = transition(
            record, self._home_resources.kinds.of(record.appliance)
        )
        found["commands"] = record.commands
        found["cancelled"] = record.cancelled
        return found

    def why_url(self, request, id: str) -> str:
        return str(request.app.router["why"].url_for(id=id))

    def caused(self, request, caused: List[Caused]) -> List[Dict[str, Any]]:
        return [
            {
                "record": self.detail(request, each.record),
                "caused": self.caused(request, each.caused),
            }
            for each in caused
        ]

    @aiohttp_jinja2.template("why.html")
    async def get(self, request):
        records = self._home_resources.records
        record = await records.find(request.match_info["id"])
        if record is None:
            raise web.HTTPNotFound(text="This record is no more kept")
        chain = await Causes(records).of(record)
        caused = await Consequences(records).of(record)
        armed = []
        for timer in record.armed:
            delivered = fired(timer, caused)
            armed.append(
                {
                    "timer": timer,
                    "due": at(timer.due),
                    "fired": (
                        None
                        if delivered is None
                        else self.why_url(request, delivered.id)
                    ),
                }
            )
        context = {
            "record": self.detail(request, record),
            "causes": [self.detail(request, r) for r in chain.records],
            "lost": chain.lost,
            "armed": armed,
            "caused": self.caused(request, caused),
            "user": await self.get_user(request),
        }
        return self.localize_context(request, context)
