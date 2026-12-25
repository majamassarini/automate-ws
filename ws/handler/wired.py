# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The pages of performers, groups, schedules and events, linked to each
other wherever a page names one (homino#209)."""

import datetime
from typing import Any, Dict, List, Optional

import aiohttp_jinja2
from aiohttp import web

from home.configuration.wiring import Wired
from home.explain import flow

from ws import wired
from ws.events import Query
from ws.handler import Handler as Parent
from ws.handler.events import Handler as EventsHandler
from ws.handler.schedule import KINDS, naming_details, senders
from ws.handler.why import at

#: how far back a page looks for what a resource sent, in seconds
RECENT_FOR = 86400.0
#: how many records it shows
RECENT = 20


def timing(sent: List[flow.Flow]) -> Optional[Dict[str, Any]]:
    """When a schedule delivers, as the page puts it in words: when (it
    fires, the appliance enters, leaves, stays in a state…), the state,
    how long after, who starts it, what cancels it first."""
    for each in sent:
        if isinstance(each.sender, flow.ScheduleSending):
            found = each.sender.timing()
            return {
                "when": found.when.name.lower(),
                "state": found.state,
                "after": found.after,
                "started_by": [str(s) for s in found.started_by],
                "cancelled_when": (
                    found.cancelled_when.name.lower()
                    if found.cancelled_when is not None
                    else None
                ),
            }
    return None


class Handler(Parent):
    def _states(self) -> Dict[str, str]:
        """Each appliance's state now."""
        return {
            appliance.name: appliance.state.VALUE
            for collection in self._home_resources.appliances.values()
            for appliance in collection
        }

    async def _recent(self, request, kind: str, name: str) -> List[Any]:
        """What the resource sent lately, newest first."""
        resources = self._home_resources
        end = datetime.datetime.now().timestamp()
        found = await Query(resources.records, resources.kinds).between(
            end - RECENT_FOR, end, wired.BySource(kind, name), RECENT
        )
        events = EventsHandler(resources)
        return [events.record(request, record) for record in found]

    def _reaches(self, sent: List[flow.Flow]) -> List[wired.Reach]:
        states = self._states()
        return [wired.reach(each, states) for each in sent]

    def _render(self, request, template: str, context: Dict[str, Any]):
        context["at"] = at
        return aiohttp_jinja2.render_template(
            template, request, self.localize_context(request, context)
        )

    async def get_performer(self, request):
        name = request.match_info["name"]
        configuration = self._home_resources.configuration
        performer = configuration.performer(name)
        if performer is None:
            raise web.HTTPNotFound(text="No performer %s" % name)
        graph = self._home_resources.brain_graph()
        received = [
            f
            for f in wired.flows_to_performer(graph, name)
            if isinstance(f.sender, flow.ScheduleSending)
        ]
        appliance = configuration.appliance(performer.for_appliance)
        return self._render(
            request,
            "performer.html",
            {
                "user": await self.get_user(request),
                "performer": performer,
                "type": appliance.type if appliance else None,
                "triggers": wired.triggers(performer),
                "commands": [wired.written(c) for c in performer.commands],
                "groups": sorted(performer.in_groups),
                "receives": senders(received),
                "starts": Wired.to(configuration, [performer]).started,
                "recent": await self._recent(request, "performer", name),
            },
        )

    async def get_group(self, request):
        name = request.match_info["name"]
        configuration = self._home_resources.configuration
        group = configuration.group(name)
        if group is None:
            raise web.HTTPNotFound(text="No group %s" % name)
        graph = self._home_resources.brain_graph()
        return self._render(
            request,
            "group.html",
            {
                "user": await self.get_user(request),
                "group": group,
                "performers": configuration.performers_in(name),
                "receives": senders(wired.flows_through(graph, name)),
                "starts": [
                    s
                    for s in configuration.schedules
                    if name in s.starter_references()
                ],
            },
        )

    async def get_schedule(self, request):
        name = request.match_info["name"]
        configuration = self._home_resources.configuration
        schedule = configuration.schedule(name)
        if schedule is None:
            raise web.HTTPNotFound(text="No schedule %s" % name)
        graph = self._home_resources.brain_graph()
        sent = wired.flows_of_schedule(graph, name)
        merged = senders(sent)
        pending = await self._home_resources.pending.latest()
        return self._render(
            request,
            "schedule.html",
            {
                "user": await self.get_user(request),
                "schedule": schedule,
                "kind": KINDS.get(schedule.type, schedule.type),
                "details": (
                    merged[0]["details"]
                    if merged
                    else naming_details(schedule)
                ),
                "timing": timing(sent),
                "reaches": self._reaches(sent),
                "runs": (
                    [r for r in pending.runs if r.schedule == name]
                    if pending
                    else []
                ),
                "timers": (
                    [t for t in pending.timers if t.schedule == name]
                    if pending
                    else []
                ),
                "recent": await self._recent(request, "schedule", name),
            },
        )

    async def get_event(self, request):
        name = request.match_info["name"]
        graph = self._home_resources.brain_graph()
        found = wired.receivers(graph, name, self._states())
        return self._render(
            request,
            "event.html",
            {
                "user": await self.get_user(request),
                "query": name,
                "events": [
                    {
                        "name": event,
                        "receivers": [
                            {
                                "receiver": receiver,
                                "senders": senders(receiver.senders),
                            }
                            for receiver in receivers
                        ],
                    }
                    for event, receivers in found.items()
                ],
            },
        )
