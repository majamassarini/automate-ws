# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""Every delivery the brain made, and what each event did (homino#206).

The Events page reads ``records:deliveries`` (:mod:`home.redis.records`):
each record is one delivery to an appliance, with its source and its
events, each with its outcome (:class:`home.record.Outcome`). This module
says what an outcome means (:class:`Said`), finds the records a page asks
for (:class:`Query`, :class:`Search`), gathers the records one source sent
at once into a :class:`Burst`, and follows the new ones (:class:`Live`).
"""

import asyncio
import datetime
import logging
from dataclasses import dataclass
from typing import Awaitable, Callable, List, Optional, Protocol

from home.explain.contracts import event_type
from home.explain.events import short
from home.record import Outcome, ProtocolTrigger, Record, Schedule
from home.redis.records import DELIVERIES

from ws.changes import Kind, Kinds


def source_name(record: Record) -> str:
    """Who sent the record: the schedule, the button's performer, or
    nothing for the web UI."""
    source = record.source
    if isinstance(source, Schedule):
        return source.name
    if isinstance(source, ProtocolTrigger):
        return source.performer
    return ""


@dataclass(frozen=True)
class Said:
    """One event of a delivery, as the page says it: its short name, its
    value, its outcome, and why when the appliance ignored it."""

    name: str
    value: Optional[str]
    outcome: str
    #: for an ignored event, the state that has no reaction to it
    ignored_by: str

    @classmethod
    def each(cls, record: Record, kind: Optional[Kind]) -> List["Said"]:
        """Each event of a record. A state ignores an event when it has no
        callable for the event's type (its contract's ``reacts_to``)."""
        found = []
        for event in record.events:
            ignored_by = ""
            if event.outcome is Outcome.IGNORED and kind is not None:
                states = kind.contract.states if kind.contract else {}
                state = states.get(record.old_state)
                if state is not None and (
                    event_type(event.name) not in state.reacts_to
                ):
                    ignored_by = state.name
            found.append(
                cls(
                    short(event.name, kind.type if kind else None),
                    event.value,
                    event.outcome.value,
                    ignored_by,
                )
            )
        return found


class Burst(object):
    """The records one source sent at once: a scene, a schedule sending
    to ten appliances. One record is a burst too."""

    #: records of the same source this close, in seconds, are one burst
    WITHIN = 1.0

    def __init__(self, record: Record):
        self.records = [record]

    @property
    def id(self) -> str:
        """The id of its first record: it names its row."""
        return self.records[0].id

    @property
    def key(self) -> tuple:
        return key_of(self.records[0])

    def takes(self, record: Record) -> bool:
        """Whether the record belongs to it: the same source, close in
        time. The web UI's records are each its own."""
        first = self.records[0]
        return (
            key_of(record) == self.key
            and first.source.KIND != "web UI"
            and abs(record.time - first.time) <= self.WITHIN
        )

    def add(self, record: Record) -> None:
        self.records.append(record)


def key_of(record: Record) -> tuple:
    """What a burst's records share: their source."""
    source = record.source
    if isinstance(source, ProtocolTrigger):
        return (source.KIND, source.performer, source.trigger)
    return (source.KIND, source_name(record))


def bursts(records: List[Record]) -> List[Burst]:
    """
    The records, newest first, gathered into bursts, newest first.
    """
    found: List[Burst] = []
    for record in records:
        for burst in found[-3:]:
            if burst.takes(record):
                burst.add(record)
                break
        else:
            found.append(Burst(record))
    return found


class Takes(Protocol):
    """What a query asks for: whether it takes a record."""

    def takes(self, record: Record, kind: Optional[Kind]) -> bool: ...


@dataclass(frozen=True)
class Search:
    """What a page asks for, besides the time: each empty field takes
    every record."""

    appliance: str
    collection: str
    event: str
    source: str
    outcome: str
    text: str

    def takes(self, record: Record, kind: Optional[Kind]) -> bool:
        """Whether the record is one the page asks for: all the fields
        must match."""
        events = [
            short(e.name, kind.type if kind else None) for e in record.events
        ]
        words = " ".join(
            [
                record.appliance,
                source_name(record),
                record.old_state,
                record.new_state,
            ]
            + events
        ).lower()
        return (
            (not self.appliance or record.appliance == self.appliance)
            and (
                not self.collection
                or (kind is not None and kind.collection == self.collection)
            )
            and (
                not self.event
                or any(self.event.lower() in e.lower() for e in events)
            )
            and (not self.source or record.source.KIND == self.source)
            and (
                not self.outcome
                or any(e.outcome.value == self.outcome for e in record.events)
            )
            and (not self.text or self.text.lower() in words)
        )


class Query(object):
    """Reads the records a page asks for from Redis, newest first: back
    from the end of the range, a chunk at a time, until it has enough."""

    #: how much to read at once, in seconds
    CHUNK = 900.0

    def __init__(self, records, kinds: Kinds):
        self._records = records
        self._kinds = kinds

    async def between(
        self, start: float, end: float, search: Takes, most: int
    ) -> List[Record]:
        """At most ``most`` records from start to end that the search
        takes, newest first."""
        found: List[Record] = []
        upper = end
        while upper > start and len(found) < most:
            lower = max(start, upper - self.CHUNK)
            chunk = await self._records.between(DELIVERIES, lower, upper)
            for record in reversed(chunk):
                # a chunk's bounds are both in: a record on one is read once
                if record.time >= upper and upper != end:
                    continue
                if search.takes(record, self._kinds.of(record.appliance)):
                    found.append(record)
                    if len(found) == most:
                        break
            upper = lower
            await asyncio.sleep(0)
        return found


def range_of(name: str, now: datetime.datetime, start: str, end: str) -> tuple:
    """A page's time range as POSIX timestamps: the last 15 minutes, the
    last hour, today, or from start to end (``YYYY-MM-DDTHH:MM``, as a
    browser's datetime-local input sends them)."""
    if name == "hour":
        return (now - datetime.timedelta(hours=1)).timestamp(), now.timestamp()
    if name == "today":
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return midnight.timestamp(), now.timestamp()
    if name == "custom":
        try:
            return (
                datetime.datetime.fromisoformat(start).timestamp(),
                datetime.datetime.fromisoformat(end).timestamp(),
            )
        except ValueError:
            pass
    return (now - datetime.timedelta(minutes=15)).timestamp(), now.timestamp()


#: what Live does with a burst: a new one, or one that grew
OnBurst = Callable[[Burst, bool], Awaitable[None]]


class Live(object):
    """Follows ``records:deliveries`` from now, gathering the new records
    into bursts: a record joining the newest burst grows it."""

    BLOCK = 5000

    def __init__(self, records, on_burst: OnBurst):
        self._records = records
        self._on_burst = on_burst
        self._last: Optional[Burst] = None
        self._logger = logging.getLogger(__name__)

    async def add(self, record: Record) -> None:
        """A new record: it grows the newest burst, or starts one."""
        if self._last is not None and self._last.takes(record):
            self._last.add(record)
            await self._on_burst(self._last, False)
        else:
            self._last = Burst(record)
            await self._on_burst(self._last, True)

    async def run(self, now: float) -> None:
        last_id = "%d-0" % int(now * 1000)
        while True:
            try:
                found = await self._records.after(
                    DELIVERIES, last_id, self.BLOCK
                )
            except Exception as error:
                self._logger.warning("can't follow the deliveries: %s", error)
                await asyncio.sleep(self.BLOCK / 1000)
                continue
            for record in found:
                last_id = record.id
                await self.add(record)
