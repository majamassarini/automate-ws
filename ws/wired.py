# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The pages of performers, groups, schedules and events (homino#209),
from the configuration (:mod:`home.configuration.wiring`), the brain's
graph of deliveries (:mod:`home.explain.flow`) and the types' contracts.

What an event does in an appliance depends on the state the appliance is
in: :func:`effect` says it, from the contract.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from home.appliance import contract
from home.configuration.resource import Tagged
from home.configuration.wiring import trigger_events
from home.explain import flow
from home.explain.contracts import contract_of
from home.explain.events import event_name, event_type, short
from home.record import ProtocolTrigger, Record, Schedule


def written(tagged: Any) -> str:
    """A protocol trigger or a command as the configuration writes it:
    its tag and its addresses."""
    if not isinstance(tagged, Tagged):
        return str(tagged)
    addresses = []
    if isinstance(tagged.value, dict):
        for address in tagged.value.get("addresses") or []:
            addresses.append(
                address.value if isinstance(address, Tagged) else str(address)
            )
    return " ".join([tagged.tag] + [str(a) for a in addresses])


@dataclass(frozen=True)
class Effect:
    """What an event does in a state: it ``changes`` the state (to
    ``to``), the state ``reacts`` to it and stays, ``keeps`` it for later,
    or does ``nothing``; ``unknown`` for a type automate-home doesn't
    have."""

    kind: str
    to: List[str]


def effect(
    found: Optional[contract.Contract], state: str, name: str
) -> Effect:
    """What the event named ``name`` (``home.event.presence.Event.On``)
    does in the state."""
    if found is None or state not in found.states:
        return Effect("unknown", [])
    to = [
        t.target
        for t in found.transitions
        if t.source == state and t.event == name and t.target != state
    ]
    if to:
        return Effect("changes", to)
    kept = found.states[state]
    # an enum event's type is its name without the member
    types = {name, name.rsplit(".", 1)[0]}
    if types & set(kept.reacts_to):
        return Effect("reacts", [])
    if types & set(kept.stores):
        return Effect("keeps", [])
    return Effect("nothing", [])


@dataclass(frozen=True)
class Sent:
    """An event of a delivery, and what it does in the appliance now."""

    name: str
    short: str
    value: Optional[str]
    effect: Effect


@dataclass(frozen=True)
class Reach:
    """A delivery to an appliance: through which performer, its events
    in order, and what each does in the appliance's current state."""

    appliance: str
    state: Optional[str]
    performer: str
    through: str
    action: str
    sent: List[Sent]


def reach(sent: flow.Flow, states: Dict[str, str]) -> Reach:
    appliance = sent.appliance
    state = states.get(appliance.name)
    found = contract_of(appliance.type)
    through = (
        sent.sender.through
        if isinstance(sent.sender, flow.ScheduleSending)
        else ""
    )
    return Reach(
        appliance.name,
        state,
        sent.performer.name,
        through,
        sent.action.name.lower(),
        [
            Sent(
                event_name(event),
                short(event_name(event), appliance.type),
                (
                    None
                    if event_name(event) != event_type(event)
                    else str(getattr(event, "value", ""))
                ),
                (
                    effect(found, state, event_name(event))
                    if state is not None
                    else Effect("unknown", [])
                ),
            )
            for event in sent.events
        ],
    )


def flows_of_schedule(graph: flow.Graph, name: str) -> List[flow.Flow]:
    return [
        f
        for f in graph.flows
        if isinstance(f.sender, flow.ScheduleSending)
        and f.sender.schedule.name == name
    ]


def flows_through(graph: flow.Graph, group: str) -> List[flow.Flow]:
    return [
        f
        for f in graph.flows
        if isinstance(f.sender, flow.ScheduleSending)
        and f.sender.through == group
    ]


def flows_to_performer(graph: flow.Graph, name: str) -> List[flow.Flow]:
    return [f for f in graph.flows if f.performer.name == name]


@dataclass(frozen=True)
class Trigger:
    """A performer's protocol trigger: its tag and addresses, and the
    events it delivers."""

    written: str
    events: List[str]


def triggers(performer: Any) -> List[Trigger]:
    return [
        Trigger(
            written(trigger),
            [
                e.tag if isinstance(e, Tagged) else str(e)
                for e in trigger_events(trigger)
            ],
        )
        for trigger in performer.triggers
    ]


@dataclass(frozen=True)
class InState:
    """What an event does in each state of a receiving appliance."""

    state: str
    current: bool
    effect: Effect


@dataclass(frozen=True)
class Receiver:
    """An appliance an event is sent to, who sends it there, and what it
    does in each of the appliance's states."""

    appliance: str
    type: str
    senders: List[flow.Flow]
    states: List[InState]


#: the parts of an event's name a page may leave out
LEFT_OUT = {"home", "appliance", "event", "Event"}


def bare(name: str) -> str:
    """An event's name without what a page may leave out: the full name,
    a short one (``light.forced.On``) and the module's
    (``home.appliance.light.event.forced.event.Event.On``) are the same."""
    return ".".join(p for p in name.split(".") if p not in LEFT_OUT)


def named(event: Any, query: str) -> bool:
    """Whether a page's event name, full or short, names the event."""
    found, asked = bare(event_name(event)), bare(query)
    return found == asked or found.endswith("." + asked)


def receivers(
    graph: flow.Graph, query: str, states: Dict[str, str]
) -> Dict[str, List[Receiver]]:
    """Each event a query names (``forced.On``, ``presence``, a full
    name), with the appliances receiving it."""
    found: Dict[str, Dict[str, Receiver]] = {}
    for sent, event in (
        (each, event)
        for each in graph.flows
        for event in each.events
        if named(event, query)
    ):
        name = event_name(event)
        appliance = sent.appliance
        by_appliance = found.setdefault(name, {})
        if appliance.name not in by_appliance:
            known = contract_of(appliance.type)
            by_appliance[appliance.name] = Receiver(
                appliance.name,
                appliance.type,
                [],
                [
                    InState(
                        state,
                        state == states.get(appliance.name),
                        effect(known, state, name),
                    )
                    for state in (known.states if known else {})
                ],
            )
        senders = by_appliance[appliance.name].senders
        if sent not in senders:
            senders.append(sent)
    return {
        name: list(by_appliance.values())
        for name, by_appliance in sorted(found.items())
    }


class BySource(object):
    """Takes the records a resource sent: a performer's (its protocol
    triggers, or a schedule through it) or a schedule's."""

    def __init__(self, kind: str, name: str):
        self._kind = kind
        self._name = name

    def takes(self, record: Record, kind: Any) -> bool:
        source = record.source
        if self._kind == "schedule":
            return isinstance(source, Schedule) and source.name == self._name
        return (
            isinstance(source, (ProtocolTrigger, Schedule))
            and source.performer == self._name
        )
