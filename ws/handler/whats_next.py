# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The What's next page: the timers the brain has armed and the next runs
of its time schedules, from what it publishes (homino#203, homino#210),
live as they're armed, fired and cancelled."""

import datetime
from typing import Any, Dict, List, Optional

import aiohttp_jinja2

from home.explain.events import short
from home.pending import Delivery, Pending

from ws.handler import Handler as Parent
from ws.handler.schedule import KINDS
from ws.i18n import get_locale, make_format_ts_short


class Handler(Parent):
    def _events(self, deliveries: List[Delivery], kind: Any) -> List[Dict]:
        return [
            {
                "name": event.name,
                "short": short(event.name, kind.type if kind else None),
                "value": event.value,
            }
            for delivery in deliveries
            for event in delivery.events
        ]

    def entries(self, request, pending: Optional[Pending]) -> List[Dict]:
        """The timers and the runs, the soonest first."""
        if pending is None:
            return []
        kinds = self._home_resources.kinds
        format_ts = make_format_ts_short(get_locale(request))
        now = datetime.datetime.now()
        found = []
        for timer in pending.timers:
            kind = kinds.of(timer.appliance)
            found.append(
                {
                    "kind": "timer",
                    "at": timer.due,
                    "schedule": timer.schedule,
                    "type": KINDS.get(timer.type, timer.type),
                    "appliance": timer.appliance,
                    "collection": kind.collection if kind else "",
                    "performer": timer.performer,
                    "events": self._events(timer.deliveries, kind),
                    "cancelled_when": timer.cancelled_when,
                    "caused_by": timer.caused_by,
                }
            )
        for run in pending.runs:
            kind = kinds.of(run.appliance)
            found.append(
                {
                    "kind": "run",
                    "at": run.at,
                    "schedule": run.schedule,
                    "type": KINDS.get(run.type, run.type),
                    "appliance": run.appliance,
                    "collection": kind.collection if kind else "",
                    "performer": run.performer,
                    "events": self._events(run.deliveries, kind),
                    "cancelled_when": None,
                    "caused_by": None,
                }
            )
        found.sort(key=lambda entry: entry["at"])
        for entry in found:
            entry["time"] = format_ts(
                datetime.datetime.fromtimestamp(entry["at"]), now
            )
        return found

    async def _context(self, request) -> Dict[str, Any]:
        pending = await self._home_resources.pending.latest()
        return {
            "entries": self.entries(request, pending),
            "published": pending is not None,
        }

    @aiohttp_jinja2.template("next.html")
    async def get(self, request):
        context = await self._context(request)
        appliances: List[str] = sorted(
            a.name
            for collection in self._home_resources.appliances.values()
            for a in collection
        )
        context.update(
            {
                "collections": sorted(self._home_resources.appliances),
                "appliances": appliances,
                "user": await self.get_user(request),
            }
        )
        return self.localize_context(request, context)

    async def render_oob(self, request) -> str:
        """The whole list, to replace the one an open page shows."""
        context = await self._context(request)
        context["oob"] = True
        return aiohttp_jinja2.render_string(
            "next_list.html", request, self.localize_context(request, context)
        )
