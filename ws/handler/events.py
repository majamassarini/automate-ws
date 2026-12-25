# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The Events page: every delivery and what each event did (homino#206).
It reads ``records:deliveries`` for the time range a page asks for
(:mod:`ws.events`); new deliveries arrive through the websocket."""

import datetime
from typing import Any, Dict, List

import aiohttp_jinja2

from home.record import Record

from ws.events import Burst, Query, Said, Search, bursts, range_of, source_name
from ws.handler import Handler as Parent
from ws.i18n import get_locale, make_format_ts_short

#: the records a page shows at most
MOST = 300

#: each time range, with its label
RANGES = {
    "15m": "Last 15 minutes",
    "hour": "Last hour",
    "today": "Today",
    "custom": "From … to …",
}
SOURCES = ("protocol trigger", "schedule", "web UI")
OUTCOMES = ("changed", "stored", "unchanged", "ignored", "disabled")


class Handler(Parent):
    def record(self, request, record: Record) -> Dict[str, Any]:
        """One delivery, as the templates show it."""
        kind = self._home_resources.kinds.of(record.appliance)
        format_ts = make_format_ts_short(get_locale(request))
        return {
            "id": record.id,
            "time": format_ts(
                datetime.datetime.fromtimestamp(record.time),
                datetime.datetime.now(),
            ),
            "seconds": datetime.datetime.fromtimestamp(record.time).strftime(
                "%H:%M:%S"
            ),
            "source": record.source.KIND,
            "by": source_name(record),
            "appliance": record.appliance,
            "collection": kind.collection if kind else "",
            "url": str(
                request.app.router["appliance"].url_for(name=record.appliance)
            ),
            "old_state": record.old_state,
            "new_state": record.new_state,
            "events": Said.each(record, kind),
            "why_url": str(request.app.router["why"].url_for(id=record.id)),
        }

    def burst(self, request, burst: Burst) -> Dict[str, Any]:
        """A burst, as the templates show it: its records, and what the
        page's filters look at, for every record."""
        records = [self.record(request, r) for r in burst.records]
        first = records[0]
        return {
            "id": "burst-" + burst.id,
            "time": first["time"],
            "seconds": first["seconds"],
            "source": first["source"],
            "by": first["by"],
            "records": records,
            "appliances": "|".join(r["appliance"] for r in records),
            "collections": "|".join(r["collection"] for r in records),
            "outcomes": "|".join(
                e.outcome for r in records for e in r["events"]
            ),
            "names": "|".join(e.name for r in records for e in r["events"]),
        }

    def _search(self, request) -> Search:
        query = request.rel_url.query
        return Search(
            query.get("appliance", ""),
            query.get("collection", ""),
            query.get("event", "").strip(),
            query.get("source", ""),
            query.get("outcome", ""),
            query.get("text", "").strip(),
        )

    async def _bursts(self, request) -> Dict[str, Any]:
        query = request.rel_url.query
        start, end = range_of(
            query.get("range", "15m"),
            datetime.datetime.now(),
            query.get("start", ""),
            query.get("end", ""),
        )
        found = await Query(
            self._home_resources.records, self._home_resources.kinds
        ).between(start, end, self._search(request), MOST)
        return {
            "bursts": [self.burst(request, b) for b in bursts(found)],
            "truncated": len(found) == MOST,
            "most": MOST,
        }

    @aiohttp_jinja2.template("events.html")
    async def get(self, request):
        context = await self._bursts(request)
        appliances: List[str] = sorted(
            a.name
            for collection in self._home_resources.appliances.values()
            for a in collection
        )
        context.update(
            {
                "ranges": RANGES,
                "sources": SOURCES,
                "outcomes": OUTCOMES,
                "collections": sorted(self._home_resources.appliances),
                "appliances": appliances,
                "user": await self.get_user(request),
                # the filters the URL asks for, shown selected
                "asked": {
                    field: request.rel_url.query.get(field, "")
                    for field in (
                        "range",
                        "collection",
                        "appliance",
                        "source",
                        "outcome",
                        "event",
                        "text",
                    )
                },
            }
        )
        return self.localize_context(request, context)

    async def get_list(self, request):
        """The bursts for the filters the page sends."""
        return aiohttp_jinja2.render_template(
            "events_list.html",
            request,
            self.localize_context(request, await self._bursts(request)),
        )

    def render_oob(self, request, burst: Burst, new: bool) -> str:
        """A new burst goes first in the list; one that grew replaces its
        row."""
        context = {"burst": self.burst(request, burst), "oob": True}
        context["swap"] = "afterbegin:#events-list" if new else "outerHTML"
        return aiohttp_jinja2.render_string(
            "events_burst.html",
            request,
            self.localize_context(request, context),
        )
