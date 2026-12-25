"""The schedules sending to an appliance, as the details page shows them.

Everything comes from :mod:`home.explain.flow`: the graph of the brain's
home says which schedules deliver which events to the appliance's
performers, and when (:class:`home.explain.flow.Timing`): the schedule's
type, its own fields as written (a cron's hour and minute, a timeout, a
state), and when a pending delivery is cancelled. The page shows them with
its own labels, which it translates.
"""

import datetime
from typing import Any, Dict, List

from home.configuration.resource import Schedule, Tagged
from home.explain import flow
from home.scheduler.delivery import When

# The label of each schedule type.
KINDS = {
    "circadian_rhythm": "Circadian",
    "crawler.osmer_fvg.will_rain.on": "Rain On",
    "crawler.osmer_fvg.will_rain.off": "Rain Off",
    "cron": "Cron",
    "date": "Date",
    "interval": "Interval",
    "protocol": "Protocol",
    "protocol.delay": "Protocol Delay",
    "protocol.delay.own_events": "Protocol Delay (own events)",
    "protocol.delay.cancellable": "Protocol Delay (cancellable)",
    "protocol.enum": "Protocol Enum",
    "protocol.mean.GreaterThan": "Protocol Mean >",
    "protocol.mean.LesserThan": "Protocol Mean <",
    "protocol.mean.InBetween": "Protocol Mean ↔",
    "protocol.multi": "Protocol Multi",
    "protocol.timer": "Protocol Timer",
    "state.entering": "Entering State",
    "state.exiting": "Exiting State",
    "state.entering.delay": "Entering State (delayed)",
    "state.exiting.delay": "Exiting State (delayed)",
    "state.entering.disable_events": "Entering State (disable events)",
    "state.entering.delay.enable_events": (
        "Entering State (re-enable events, delayed)"
    ),
    "state.entering.delay.duration": (
        "Entering State (delayed by state duration)"
    ),
    "sun.sunrise": "Sunrise",
    "sun.sunset": "Sunset",
    "sun.sunhit": "Sunhit",
    "sun.sunleft": "Sun Left",
    "sun.twilight.civil.sunrise": "Civil Sunrise",
    "sun.twilight.civil.sunset": "Civil Sunset",
    "sun.twilight.astronomical.sunrise": "Astronomical Sunrise",
    "sun.twilight.astronomical.sunset": "Astronomical Sunset",
}

# The label of each field a schedule writes; a field without one shows
# its own name.
FIELD_LABELS = {
    "latitude": "Latitude",
    "longitude": "Longitude",
    "elevation": "Elevation",
    "position": "Position",
    "run_date": "Run date",
    "events_in_a_day": "Events/day",
    "when appliance state became": "State",
    "when appliance state is no more": "State",
    "when appliance state became (and appliance state duration elapsed)": (
        "State"
    ),
    "and timeout expires": "Timeout",
    "timeout seconds": "Timeout",
    "wait for seconds": "Timeout",
    "hit value": "Threshold",
    "num of samples": "Samples",
    "min value": "Min",
    "max value": "Max",
    "probability": "Probability",
    "zone": "Zone",
    "plus selected event": "Selected",
    "or": "Direction",
}

# The unit of each field a schedule writes with one.
FIELD_UNITS = {
    "elevation": "m",
    "and timeout expires": "s",
    "timeout seconds": "s",
    "wait for seconds": "s",
}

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

# What cancels a delivery still pending.
CANCELLED = {
    When.EXITING: "if the appliance leaves the state first",
    When.ENTERING: "if the appliance enters the state again first",
}


def event_str(event: Any) -> str:
    """An event's name, as the page's filters and history match it."""
    if hasattr(event, "name"):
        return "{}.{}.{}".format(
            type(event).__module__, type(event).__name__, event.name
        )
    return "{}.{}".format(type(event).__module__, type(event).__name__)


def event_display(event: Any) -> str:
    """An event's name, with the value it carries."""
    if hasattr(event, "name"):
        return event_str(event)
    value = str(event).strip()
    return (
        "{} ({})".format(event_str(event), value)
        if value
        else event_str(event)
    )


def written_value(value: Any) -> str:
    """A field's value as the configuration writes it."""
    if isinstance(value, Tagged):
        return written_value(value.value) if value.value else value.tag
    if isinstance(value, dict):
        return ", ".join(
            "{}: {}".format(k, written_value(v)) for k, v in value.items()
        )
    if isinstance(value, (list, tuple)):
        return ", ".join(written_value(one) for one in value)
    if isinstance(value, float):
        return "{:g}".format(value)
    if isinstance(value, datetime.datetime):
        return value.isoformat(sep=" ")
    return str(value)


def naming_details(schedule: Schedule) -> List[Dict[str, str]]:
    """The performers (or groups) the schedule names, as detail entries."""
    return [
        {"label": label, "value": str(schedule.fields[field])}
        for field, label in NAMING_FIELDS
        if schedule.fields.get(field)
    ]


def timing_details(timing: flow.Timing) -> List[Dict[str, str]]:
    """When a delivery arrives, as detail entries: the schedule's own
    fields, and what cancels it while pending."""
    details = [
        {
            "label": FIELD_LABELS.get(name, name),
            "value": " ".join(
                filter(None, [written_value(value), FIELD_UNITS.get(name)])
            ),
        }
        for name, value in timing.written.items()
    ]
    if timing.when is When.ENTERING_FOR_ITS_DURATION:
        details.append({"label": "Timeout", "value": "from state duration"})
    if timing.cancelled_when in CANCELLED:
        details.append(
            {"label": "Cancelled", "value": CANCELLED[timing.cancelled_when]}
        )
    return details


class Entry:
    """One schedule sending to the appliance: its deliveries, merged."""

    def __init__(self, schedule: Schedule, trigger: Any):
        self.schedule = schedule
        self.trigger = trigger
        self.performers: List[str] = []
        self.events: List[Any] = []
        self.details = naming_details(schedule)

    def add(self, sent: flow.Flow) -> None:
        """Add one of its deliveries to one of the appliance's
        performers."""
        sender = sent.sender
        assert isinstance(sender, flow.ScheduleSending)
        if sent.performer.name not in self.performers:
            self.performers.append(sent.performer.name)
        names = [event_str(event) for event in self.events]
        for event in sent.events:
            if event_str(event) not in names:
                names.append(event_str(event))
                self.events.append(event)
        for detail in timing_details(sender.timing()):
            if detail not in self.details:
                self.details.append(detail)

    def to_dict(self, own: List[str]) -> Dict[str, Any]:
        """The entry the page renders, with the appliance's performers in
        their order."""
        return {
            "name": self.schedule.name,
            "kind": KINDS.get(self.schedule.type, self.schedule.type),
            "performers": [p for p in own if p in self.performers],
            "events": [event_str(e) for e in self.events],
            "event_displays": [event_display(e) for e in self.events],
            "details": self.details,
            "_trigger": self.trigger,
        }
