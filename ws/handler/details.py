import aiohttp_jinja2
from ws.i18n import get_locale, make_translator
import home.scheduler.trigger.protocol.delay
import home.scheduler.trigger.state.delay
from home.configuration import wiring
from home.configuration.resource import Schedule

from ws.handler.appliance import Handler as Parent
from ws.handler.event import registry as event_registry


def _event_str(event):
    if hasattr(event, "name"):
        return f"{type(event).__module__}.{type(event).__name__}.{event.name}"
    return f"{type(event).__module__}.{type(event).__name__}"


def _event_display(event):
    if hasattr(event, "name"):
        return f"{type(event).__module__}.{type(event).__name__}.{event.name}"
    type_str = f"{type(event).__module__}.{type(event).__name__}"
    value = str(event).strip()
    return f"{type_str} ({value})" if value else type_str


# The fields naming the performers whose protocol triggers start, reset or
# cancel a schedule, with the label the page shows them with.
NAMING_FIELDS = (
    ("when triggered performers", "Triggered by performer"),
    ("when A is triggered by performer", "Triggered by (A+)"),
    ("and A is not reset by performer", "Reset by (A-)"),
    ("and B is triggered by performer", "Triggered by (B+)"),
    ("and B is not reset by performer", "Reset by (B-)"),
    ("unless before triggered performers", "Cancelled by performer"),
)


def _naming_details(schedule):
    """The performers (or groups) the schedule names, as detail entries."""
    return [
        {"label": label, "value": schedule.fields[field]}
        for field, label in NAMING_FIELDS
        if schedule.fields.get(field)
    ]


def _trigger_events(trigger):
    """Return the effective events for a trigger.

    Delay triggers (state.delay and protocol.delay subclasses) carry their
    events inside the Delay helper object rather than on trigger.events
    itself (which is always []). Fall back to _delay._scheduler_trigger_events
    when trigger.events is empty.

    Crawler triggers may perform network I/O inside the events property; any
    exception is silenced so that a transient network error never breaks the
    detail page.
    """
    try:
        events = list(trigger.events)
    except Exception:
        events = []
    if not events and isinstance(
        trigger,
        (
            home.scheduler.trigger.state.delay.Trigger,
            home.scheduler.trigger.protocol.delay.Trigger,
        ),
    ):
        events = list(trigger._delay._scheduler_trigger_events)
    return events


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

    @staticmethod
    def _sending(around):
        """The schedules sending to the appliance, in the configuration's
        order, each with the names of the appliance's performers it
        reaches: at once, or later (a protocol.timer's "to performers")."""
        configuration = around.configuration
        own = [p.name for p in around.performers]
        reached = {}
        for schedule in around.schedules:
            reached[schedule.name] = {
                p.name
                for _, p in wiring.reached_by(configuration, schedule)
                if p.name in own
            }
        for sending in around.sendings():
            if not isinstance(sending.by, Schedule):
                continue
            reached.setdefault(sending.by.name, set()).update(
                p.name
                for p in wiring.performers_named(
                    configuration, sending.through
                )
                if p.name in own
            )
        return [
            (
                schedule,
                [name for name in own if name in reached[schedule.name]],
            )
            for schedule in configuration.schedules
            if schedule.name in reached
        ]

    def get_scheduler_triggers(self, appliance):
        """The schedules sending to the appliance, as two lists of entries:
        those reacting to it (to its state or its performers' protocol
        triggers), then the others. A schedule built as more than one
        scheduler trigger (one per protocol trigger) has one entry for each.
        """
        from ws.handler.scheduler import registry as scheduler_registry

        around = self._around(appliance)
        if around is None or not around.performers:
            return [], []
        reactive = []
        scheduled = []
        for schedule, performers in self._sending(around):
            for trigger in self._home_resources.brain_scheduler_triggers_named(
                schedule.name
            ):
                kind = schedule.type
                details = []
                handler_class = scheduler_registry.mapper.get(type(trigger))
                if handler_class:
                    h = handler_class()
                    kind = h.get_kind(trigger)
                    details = h.get_details(trigger)
                evts = _trigger_events(trigger)
                entry = {
                    "name": schedule.name,
                    "kind": kind,
                    "performers": performers,
                    "events": [_event_str(e) for e in evts],
                    "event_displays": [_event_display(e) for e in evts],
                    "details": _naming_details(schedule) + details,
                    "_trigger": trigger,
                }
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
                bean.event_str = _event_str(event)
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
                        _event_str(e)
                        for t in performer.triggers
                        for e in t.events
                    }
                )
                trigger_event_strs = [
                    (t, [_event_display(e) for e in t.events])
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
