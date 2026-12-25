import aiohttp_jinja2
from ws.i18n import get_locale, make_translator
from home.configuration import wiring
from home.explain import flow

from ws.handler.appliance import Handler as Parent
from ws.handler.event import registry as event_registry
from ws.handler.schedule import Entry, event_display, event_str


class Handler(Parent):

    ENCODING = "utf-8"

    def _around(self, appliance):
        """What the configuration wires to the appliance, or None when the
        configuration has no such appliance."""
        try:
            return wiring.Around.of(
                self._home_resources.configuration, appliance.name
            )
        except KeyError:
            return None

    def _built(self, performers):
        """The brain's performers for the configuration's ones."""
        found = []
        for performer in performers:
            built = self._home_resources.brain_performer(performer.name)
            if built is not None:
                found.append(built)
        return found

    def get_performers(self, appliance):
        around = self._around(appliance)
        if around is None:
            return []
        return self._built(around.performers)

    def get_group_of_performers(self, appliance):
        """The groups the appliance's performers join, by name, with all
        their performers; and every performer of those groups."""
        around = self._around(appliance)
        if around is None:
            return {}, set()
        configuration = self._home_resources.configuration
        groups = {
            group.name: self._built(
                wiring.performers_named(configuration, group.name)
            )
            for group in around.groups
        }
        all_group_performers = {p for ps in groups.values() for p in ps}
        return groups, all_group_performers

    @staticmethod
    def _reacts(schedule, around):
        """Whether the schedule reacts to the appliance: to its state, or
        to its performers' protocol triggers."""
        return schedule.type.startswith("state.") or schedule.name in {
            s.name for s in around.started
        }

    def get_scheduler_triggers(self, appliance):
        """The schedules sending to the appliance, as two lists of entries
        (:mod:`ws.handler.schedule`): those reacting to it (to its state
        or its performers' protocol triggers), then the others. Each
        schedule has one entry, with all its deliveries to the appliance's
        performers, as the brain's graph has them (:mod:`home.explain`).
        """
        around = self._around(appliance)
        if around is None or not around.performers:
            return [], []
        own = [p.name for p in around.performers]
        found = {}
        for sent in self._home_resources.brain_graph().to(appliance.name):
            if not isinstance(sent.sender, flow.ScheduleSending):
                continue
            schedule = sent.sender.schedule
            if schedule.name not in found:
                triggers = self._home_resources.brain_scheduler_triggers_named(
                    schedule.name
                )
                found[schedule.name] = Entry(
                    schedule, triggers[0] if triggers else None
                )
            found[schedule.name].add(sent)
        reactive = []
        scheduled = []
        for schedule in around.configuration.schedules:
            if schedule.name not in found:
                continue
            entry = found[schedule.name].to_dict(own)
            if self._reacts(schedule, around):
                reactive.append(entry)
            else:
                scheduled.append(entry)
        return reactive, scheduled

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

    async def _get_response_data(self, request, appliance):
        performers = self.get_performers(appliance)
        groups, _ = self.get_group_of_performers(appliance)
        reactive_triggers, scheduled_triggers = self.get_scheduler_triggers(
            appliance
        )
        await self._home_resources.redis_gateway.update(appliance)
        translator = make_translator(get_locale(request))
        bean = self.get_appliance_bean(appliance)
        event_beans = self.get_event_beans_with_str(appliance)
        event_panel_items = self.get_event_panel_items(appliance, translator)
        collection = self._home_resources.appliances.collection_for(appliance)
        collection_url = request.app.router["collection"].url_for(
            name=collection
        )
        history_url = request.app.router["history"].url_for(
            name=appliance.name
        )
        user = await self.get_user(request)
        trigger_performers = []
        command_performers = []
        for performer in performers:
            p_groups = [
                group_name
                for group_name, group_performers_list in groups.items()
                if group_name != performer.name
                and any(
                    gp is performer or gp.name == performer.name
                    for gp in group_performers_list
                )
            ]
            if performer.triggers:
                performer_events = sorted(
                    {
                        event_str(e)
                        for t in performer.triggers
                        for e in t.events
                    }
                )
                trigger_event_strs = [
                    (t, [event_display(e) for e in t.events])
                    for t in performer.triggers
                ]
                trigger_performers.append(
                    (performer, p_groups, performer_events, trigger_event_strs)
                )
            if performer.commands:
                command_performers.append((performer, p_groups))

        ctx = {
            "user": user,
            "appliance": appliance,
            "id": self.get_html_id(appliance.name),
            "appliance_url": request.app.router["appliance"].url_for(
                name=appliance.name
            ),
            "collection_url": collection_url,
            "history_url": history_url,
            "collection": collection,
            "bean": bean,
            "event_beans": event_beans,
            "event_panel_items": event_panel_items,
            "trigger_performers": trigger_performers,
            "command_performers": command_performers,
            "reactive_triggers": reactive_triggers,
            "scheduled_triggers": scheduled_triggers,
        }
        return self.localize_context(request, ctx)

    @aiohttp_jinja2.template("details.html")
    async def get(self, request):
        appliance = await self.get_appliance(request)
        response_data = await self._get_response_data(request, appliance)
        return response_data
