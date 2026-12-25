# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""An appliance around its state machine (homino#208).

What the appliance page shows, from the configuration, its type's
contract and the brain (:mod:`home.explain`), and the records
(:mod:`home.redis.records`):

- :class:`Now`: the state, since when, the record that put it there, and
  the values the state drives;
- :class:`Way`: a way out of a state: the event, the states it leads to,
  and who sends it, with when it's next due (:class:`Sender`);
- :class:`StateCard`: each state, what it reacts to (and what nothing
  sends), its values and its ways out;
- :func:`diagram`: the state machine as a Mermaid state diagram;
- :class:`Attribute`: every attribute, whatever the state, grouped by
  name;
- :class:`Input`: the events sent to the appliance, each with its
  senders.
"""

import datetime
import logging
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

import home
from home.configuration.resource import Performer
from home.configuration.wiring import Sending
from home.explain import appliance as described
from home.explain import flow
from home.explain.contracts import properties
from home.explain.events import event_name, event_type, short
from home.record import Armed, Record

#: the scheduler triggers that fire on an event, not at a time
EVENT_TRIGGERS = (
    home.scheduler.trigger.state.Trigger,
    home.scheduler.trigger.protocol.Trigger,
)

#: how to find the brain's scheduler triggers of a schedule, by its name
TriggersNamed = Callable[[str], List[Any]]

_logger = logging.getLogger(__name__)


def stored(appliance: Any) -> Dict[str, Any]:
    """The events the appliance keeps, by the name of their type."""
    return {event_type(event): event for event in appliance.events}


def shown(event: Any, appliance_type: str) -> str:
    """An event kept by the appliance, as the page shows it: an enum by
    its member (``sleepiness.Sleepy``), a valued event by its value."""
    value = getattr(event, "value", None)
    name = event_name(event)
    if name != event_type(event):
        return short(name, appliance_type)
    return str(value)


class Due(object):
    """When a schedule next sends to the appliance: a time trigger's next
    fire time, or a timer the current state armed, still pending."""

    def __init__(
        self, triggers_named: TriggersNamed, armed: List[Armed], now: float
    ):
        self._triggers_named = triggers_named
        self._armed = armed
        self._now = now

    def of(self, schedule: str) -> Tuple[Optional[float], Optional[str]]:
        """When it's next due, and what would cancel it first (``exiting``
        the state, ``entering`` it again), or (None, None)."""
        for timer in self._armed:
            if timer.schedule == schedule and timer.due > self._now:
                return timer.due, timer.cancelled_when
        found = [self._next(t) for t in self._triggers_named(schedule)]
        times = [t for t in found if t is not None]
        return (min(times), None) if times else (None, None)

    def _next(self, trigger: Any) -> Optional[float]:
        # a state or a protocol trigger fires on events, not at a time
        if isinstance(trigger, EVENT_TRIGGERS) or not hasattr(
            trigger, "get_next_fire_time"
        ):
            return None
        now = datetime.datetime.fromtimestamp(self._now).astimezone()
        try:
            fires = trigger.get_next_fire_time(None, now)
        except Exception:
            # a trigger that can't say (a state trigger, a crawler…)
            _logger.debug("no next fire time for %s", trigger, exc_info=True)
            return None
        return fires.timestamp() if fires is not None else None


@dataclass(frozen=True)
class Sender:
    """Who sends an event: a performer's protocol trigger (a button, a
    sensor) or a schedule, where the configuration writes it, and when
    it's next due."""

    kind: str
    name: str
    #: the group or performer a schedule sends through
    through: str
    source: str
    due: Optional[float]
    cancelled_when: Optional[str]

    @classmethod
    def of(cls, sending: Sending, due: Due) -> "Sender":
        by = sending.by
        if isinstance(by, Performer):
            return cls(
                "protocol trigger", by.name, "", str(by.source), None, None
            )
        when, cancelled_when = due.of(by.name)
        return cls(
            "schedule",
            by.name,
            sending.through,
            str(by.source),
            when,
            cancelled_when,
        )


@dataclass(frozen=True)
class Way:
    """A way out of a state: the event, the states it can lead to, and
    who sends it."""

    event: str
    to: List[str]
    senders: List[Sender]

    @classmethod
    def each(
        cls, state: described.State, appliance_type: str, due: Due
    ) -> List["Way"]:
        found = [
            cls(
                short(change.event, appliance_type),
                [to for to in change.to if to != state.name],
                sorted(
                    (Sender.of(s, due) for s in change.sent_by),
                    key=lambda s: (s.due is None, s.due or 0, s.name),
                ),
            )
            for change in state.changes
        ]
        return [way for way in found if way.to]


@dataclass(frozen=True)
class Value:
    """A value a state drives: its attribute, the event backing it there,
    and the value the appliance keeps."""

    attribute: str
    event: str
    value: Optional[str]


def values(
    state: described.State, appliance_type: str, kept: Dict[str, Any]
) -> List[Value]:
    return [
        Value(
            p.attribute,
            short(p.event, appliance_type),
            shown(kept[p.event], appliance_type) if p.event in kept else None,
        )
        for p in state.properties
    ]


@dataclass(frozen=True)
class Reacts:
    """An event type a state reacts to, and whether anything sends it."""

    event: str
    sent: bool


@dataclass(frozen=True)
class StateCard:
    name: str
    current: bool
    reacts_to: List[Reacts]
    values: List[Value]
    ways: List[Way]
    flags: Dict[str, bool]

    @classmethod
    def of(
        cls,
        state: described.State,
        current: str,
        appliance_type: str,
        kept: Dict[str, Any],
        due: Due,
    ) -> "StateCard":
        return cls(
            state.name,
            state.name == current,
            [
                Reacts(short(e, appliance_type), e not in state.never_sent)
                for e in state.reacts_to
            ],
            values(state, appliance_type, kept),
            Way.each(state, appliance_type, due),
            state.flags,
        )


def diagram(cards: List[StateCard]) -> str:
    """The state machine as a Mermaid state diagram: one arrow for each
    pair of states, with the events leading along it (✗ for those nothing
    sends), and the current state highlighted."""
    ids = {card.name: "s%d" % number for number, card in enumerate(cards)}
    lines = ["stateDiagram-v2"]
    for card in cards:
        lines.append('    state "%s" as %s' % (card.name, ids[card.name]))
    arrows: Dict[Tuple[str, str], List[str]] = {}
    for card in cards:
        for way in card.ways:
            label = way.event + ("" if way.senders else " ✗")
            for to in way.to:
                if to in ids:
                    events = arrows.setdefault((card.name, to), [])
                    if label not in events:
                        events.append(label)
    for (source, target), events in arrows.items():
        lines.append(
            "    %s --> %s : %s"
            % (ids[source], ids[target], ", ".join(events))
        )
    for card in cards:
        if card.current:
            lines.append(
                "    classDef current font-weight:bold,stroke-width:3px"
            )
            lines.append("    class %s current" % ids[card.name])
    return "\n".join(lines)


@dataclass(frozen=True)
class Attribute:
    """An attribute in every state that has it: ``volume``: Off, Forced
    On from ``volume`` (20), Sleepy Forced On from ``sleepy_volume`` (10).
    """

    name: str
    #: (states, event, value kept) for each event backing it
    by: List[Tuple[List[str], str, Optional[str]]]


def attributes(appliance_type: str, kept: Dict[str, Any]) -> List[Attribute]:
    grouped: Dict[str, List[Tuple[List[str], str, Optional[str]]]] = {}
    for event, backed in properties(appliance_type).items():
        for attribute, states in backed.items():
            grouped.setdefault(attribute, []).append(
                (
                    states,
                    short(event, appliance_type),
                    (
                        shown(kept[event], appliance_type)
                        if event in kept
                        else None
                    ),
                )
            )
    return [Attribute(name, grouped[name]) for name in sorted(grouped)]


@dataclass(frozen=True)
class Input:
    """An event sent to the appliance, and each of its senders as the
    brain has it: a protocol trigger (its performer, its tag and
    addresses) or a schedule (its timing)."""

    event: str
    senders: List[flow.Flow]


def inputs(graph: flow.Graph, name: str, appliance_type: str) -> List[Input]:
    grouped: Dict[str, List[flow.Flow]] = {}
    for sent in graph.to(name):
        for event in sent.names(appliance_type):
            if sent not in grouped.setdefault(event, []):
                grouped[event].append(sent)
    return [Input(event, grouped[event]) for event in sorted(grouped)]


@dataclass(frozen=True)
class Now:
    """The appliance now: its state, since when and why (the record that
    put it there, when still kept), and the values the state drives."""

    state: str
    since: Optional[float]
    why: Optional[str]
    values: List[Value]


def now(state: str, last: Optional[Record], card: Optional[StateCard]) -> Now:
    entered = last if last is not None and last.new_state == state else None
    return Now(
        state,
        entered.time if entered else None,
        entered.id if entered else None,
        card.values if card else [],
    )
