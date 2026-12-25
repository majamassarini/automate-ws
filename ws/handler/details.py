# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The appliance page around its state machine (homino#208): now, what
can happen next, the state machine, every attribute, the inputs and the
outputs, the history of its states, and the events it keeps.
"""

import datetime
from typing import Any, Dict, List, Optional

import aiohttp_jinja2
from aiohttp import web

from home.explain.appliance import Description
from home.record import Outcome, Record

from ws import machine
from ws.events import Query, Said, Search
from ws.handler.appliance import Handler as Parent
from ws.handler.changes import Handler as ChangesHandler
from ws.handler.event import registry as event_registry
from ws.handler.schedule import event_str, senders
from ws.i18n import get_locale, make_format_ts_short, make_translator
from ws.handler.why import at

#: the changes of state the page shows
HISTORY = 50
#: how far back to look for events the appliance ignored, in seconds
IGNORED_FOR = 86400.0
#: how many of them
IGNORED = 5


class Handler(Parent):

    ENCODING = "utf-8"

    def get_event_beans_with_str(self, appliance):
        beans = []
        appliance_handler = self.get_appliance_handler(appliance)
        for num, event in enumerate(appliance.events):
            handler = self.get_event_handler(appliance, event)
            if handler:
                bean = handler.get(event)
                appliance_id = self.get_html_id(appliance.name)
                bean.set_enabled(appliance, event)
                bean.set_id(appliance_id, num)
                bean.set_id_enabled(appliance_id, num)
                bean.set_id_icon(appliance_id, num)
                bean.set_id_label(appliance_id, num)
                bean.set_is_displayed(
                    appliance_handler.is_displayed(appliance, event)
                )
                bean.event_str = event_str(event)
                beans.append(bean)
        beans.reverse()
        return beans

    def get_event_panel_items(self, appliance, translator):
        """Return (description, icon, enabled) for every event in the appliance.

        Same format as the history page's all_event_details so the shared
        event_state_panel.html renders identical rows in both places.
        """
        items = []
        for event in appliance.events:
            try:
                handler_cls = event_registry.mapper[
                    self.get_registry_key(appliance, event)
                ]
            except KeyError:
                try:
                    handler_cls = event_registry.mapper[
                        self.get_registry_key(None, event)
                    ]
                except KeyError:
                    handler_cls = None
            if handler_cls:
                h = handler_cls.with_translator(
                    self._home_resources, translator
                )
                desc = h.get_description_for_history(event) or ""
                icon = h.get_icon(event)
                enabled = appliance.is_enabled(event)
                if desc or (icon and icon != ""):
                    items.append((desc, icon, enabled))
        return items

    def _last(self, name: str) -> Optional[Record]:
        """The record that last changed the appliance, still in the feed."""
        feed = self._home_resources.feed
        if name in feed.sensors:
            return feed.sensors[name].record
        found = feed.changes_of(name, 1)
        return found[0].record if found else None

    async def _ignored(self, request, name: str) -> List[Dict[str, Any]]:
        """The events the appliance ignored lately, each with the state
        that doesn't react to it."""
        kinds = self._home_resources.kinds
        end = datetime.datetime.now().timestamp()
        found = await Query(self._home_resources.records, kinds).between(
            end - IGNORED_FOR,
            end,
            Search(name, "", "", "", Outcome.IGNORED.value, ""),
            IGNORED,
        )
        return [
            {
                "at": at(record.time),
                "why_url": str(
                    request.app.router["why"].url_for(id=record.id)
                ),
                "events": [
                    said
                    for said in Said.each(record, kinds.of(name))
                    if said.outcome == Outcome.IGNORED.value
                ],
            }
            for record in found
        ]

    async def _machine(self, request, appliance) -> Dict[str, Any]:
        """Everything the page says about the appliance's state machine."""
        resources = self._home_resources
        name = appliance.name
        description = Description.of(resources.configuration, name)
        kind = description.around.appliance.type
        state = appliance.state.VALUE
        last = self._last(name)
        due = machine.Due(
            resources.brain_scheduler_triggers_named,
            last.armed if last is not None and last.new_state == state else [],
            datetime.datetime.now().timestamp(),
        )
        kept = machine.stored(appliance)
        cards = [
            machine.StateCard.of(s, state, kind, kept, due)
            for s in description.states
        ]
        current = next((c for c in cards if c.current), None)
        graph = resources.brain_graph()
        changes = ChangesHandler(resources)
        format_ts = make_format_ts_short(get_locale(request))
        sensor = resources.feed.sensors.get(name)
        found_now = machine.now(state, last, current)
        return {
            "now": found_now,
            "since": None if found_now.since is None else at(found_now.since),
            "current": current,
            "single_state": len(cards) == 1,
            "cards": cards,
            "diagram": machine.diagram(cards) if len(cards) > 1 else "",
            "attributes": machine.attributes(kind, kept),
            "not_used": description.not_used,
            "inputs": [
                {
                    "event": found.event,
                    "senders": senders(found.senders),
                }
                for found in machine.inputs(graph, name, kind)
            ],
            "outputs": [
                {"performer": performer.name, "commands": commands}
                for performer, commands in graph.commands(name)
            ],
            "history": [
                changes.row(request, row, format_ts)
                for row in resources.feed.changes_of(name, HISTORY)
            ],
            "sensor": (
                changes.sensor(request, sensor, format_ts) if sensor else None
            ),
            "ignored": await self._ignored(request, name),
        }

    async def _get_response_data(self, request, appliance):
        await self._home_resources.redis_gateway.update(appliance)
        translator = make_translator(get_locale(request))
        collection = self._home_resources.appliances.collection_for(appliance)
        context = {
            "user": await self.get_user(request),
            "appliance": appliance,
            "id": self.get_html_id(appliance.name),
            "appliance_url": request.app.router["appliance"].url_for(
                name=appliance.name
            ),
            "collection_url": request.app.router["collection"].url_for(
                name=collection
            ),
            "collection": collection,
            # to show a time to the second
            "at": at,
            "bean": self.get_appliance_bean(appliance),
            "event_beans": self.get_event_beans_with_str(appliance),
            "event_panel_items": self.get_event_panel_items(
                appliance, translator
            ),
        }
        try:
            context.update(await self._machine(request, appliance))
            context["known"] = True
        except KeyError:
            # an appliance the configuration doesn't have
            context["known"] = False
        return self.localize_context(request, context)

    async def get_history(self, request):
        """The old history page: its section of this page."""
        url = request.app.router["details"].url_for(
            name=request.match_info["name"]
        )
        raise web.HTTPMovedPermanently(str(url) + "#history")

    @aiohttp_jinja2.template("details.html")
    async def get(self, request):
        appliance = await self.get_appliance(request)
        return await self._get_response_data(request, appliance)
