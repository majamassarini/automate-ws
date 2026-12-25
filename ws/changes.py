# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""What changed in the house, from the brain's records (homino#205).

The brain writes a record for each delivery (:mod:`home.record`) in two
Redis streams (:mod:`home.redis.records`): ``records:deliveries`` has
them all, ``records:changes`` those that changed a state's VALUE or a
single-state appliance's value (a thermometer). The Changes page shows:

- a :class:`StateChange` for each state change: the old and the new
  state, the cause, how long the old state lasted;
- a :class:`ValueChange` for each delivery that changed a value the
  current state drives (a dimmer's brightness while On): it changes no
  state, so it is only in ``records:deliveries``;
- a :class:`Sensor` for each single-state appliance (a thermometer, a
  luxmeter): one row, updated in place, with the current value, its
  trend, and the day's minimum and maximum. A sensor reports every few
  seconds: a row for each reading would flood the page.

A :class:`Feed` keeps them in memory; a :class:`Follower` fills it from
the streams, then follows them.
"""

import asyncio
import bisect
import datetime
import logging
from dataclasses import dataclass
from typing import Awaitable, Callable, Dict, List, Optional, Tuple, Union

from home.appliance import contract
from home.configuration import Configuration
from home.explain.contracts import contract_of
from home.explain.events import short
from home.record import Outcome, ProtocolTrigger, Record, Schedule
from home.redis.records import CHANGES, DELIVERIES


def local_day(time: float) -> datetime.date:
    """The day of a POSIX timestamp, here: a sensor's minimum and maximum
    are the day's."""
    return datetime.date.fromtimestamp(time)


def duration(seconds: float) -> str:
    """How long, short: ``"45s"``, ``"3m 20s"``, ``"2h 5m"``, ``"1d 3h"``."""
    s = int(seconds)
    if s < 60:
        return f"{s}s"
    m, s = divmod(s, 60)
    if m < 60:
        return f"{m}m {s}s" if s else f"{m}m"
    h, m = divmod(m, 60)
    if h < 24:
        return f"{h}h {m}m" if m else f"{h}h"
    d, h = divmod(h, 24)
    return f"{d}d {h}h" if h else f"{d}d"


def order(id: str) -> Tuple[int, int]:
    """A record's id as numbers, to sort by: ``<milliseconds>-<sequence>``."""
    milliseconds, _, sequence = id.partition("-")
    return int(milliseconds), int(sequence or 0)


@dataclass(frozen=True)
class Kind:
    """An appliance of the configuration: its collection, its type, and
    the type's contract (None for a type automate-home doesn't have)."""

    name: str
    collection: str
    type: str
    contract: Optional[contract.Contract]

    @property
    def single_state(self) -> bool:
        """Whether only its values change, as a thermometer's."""
        return self.contract is not None and len(self.contract.states) == 1

    def driven(self, state: str) -> Dict[str, str]:
        """The event types backing the values a state drives, with the
        value each backs: ``{"light.event.brightness.Event": "brightness"}``.
        """
        if self.contract is None or state not in self.contract.states:
            return {}
        return {
            event: attribute
            for attribute, event in self.contract.states[
                state
            ].attributes.items()
            if isinstance(event, str)
        }


class Kinds(object):
    """The appliances of the configuration the node runs, by name: asked
    each time, as the brain can publish a new one."""

    def __init__(self, configuration_of: Callable[[], Configuration]):
        self._configuration_of = configuration_of
        self._configuration: Optional[Configuration] = None
        self._found: Dict[str, Optional[Kind]] = {}

    def of(self, name: str) -> Optional[Kind]:
        """The appliance with that name, or None when the configuration
        has none (a record of an appliance since removed)."""
        configuration = self._configuration_of()
        if configuration is not self._configuration:
            self._configuration, self._found = configuration, {}
        if name not in self._found:
            appliance = configuration.appliance(name)
            self._found[name] = (
                None
                if appliance is None
                else Kind(
                    appliance.name,
                    appliance.collection,
                    appliance.type,
                    contract_of(appliance.type),
                )
            )
        return self._found[name]


@dataclass(frozen=True)
class Cause:
    """Who delivered the events, and the events, short: ``'sveglia
    camere'`` (a schedule) sent ``['sleepiness.Awake']``."""

    kind: str
    by: str
    events: List[str]

    @classmethod
    def of(cls, record: Record, kind: Kind, outcome: Outcome) -> "Cause":
        """The cause of a record: its source, and its events with that
        outcome."""
        source = record.source
        if isinstance(source, Schedule):
            by = source.name
        elif isinstance(source, ProtocolTrigger):
            by = source.performer
        else:
            by = ""
        return cls(
            source.KIND,
            by,
            [
                short(event.name, kind.type)
                + ("" if event.value is None else " = " + event.value)
                for event in record.events
                if event.outcome is outcome
            ],
        )


@dataclass(frozen=True)
class StateChange:
    """An appliance went from a state to another."""

    record: Record
    kind: Kind
    cause: Cause
    #: how long the old state lasted, in seconds, if its start is known
    lasted: Optional[float]

    KIND = "state"


@dataclass(frozen=True)
class ValueChange:
    """A delivery changed values the current state drives."""

    record: Record
    kind: Kind
    cause: Cause
    #: the values, as (name, value): ``[("brightness", "40")]``
    values: List[Tuple[str, str]]

    KIND = "value"


Row = Union[StateChange, ValueChange]


class Sensor(object):
    """A single-state appliance: its current value, the previous one, and
    the day's minimum and maximum."""

    KIND = "sensor"

    def __init__(self, kind: Kind, record: Record, day: datetime.date):
        self.kind = kind
        self.record = record
        self.number = number(record)
        self.previous: Optional[float] = None
        self.day = day
        self.minimum = self.number
        self.maximum = self.number

    def update(self, record: Record, day: datetime.date) -> None:
        """A new value: the day's minimum and maximum start again on a new
        day."""
        found = number(record)
        self.previous = self.number
        self.record = record
        self.number = found
        if day != self.day:
            self.day = day
            self.minimum = self.maximum = found
        elif found is not None:
            self.minimum = (
                found if self.minimum is None else min(self.minimum, found)
            )
            self.maximum = (
                found if self.maximum is None else max(self.maximum, found)
            )

    @property
    def trend(self) -> str:
        """``up``, ``down`` or ``steady``, from the previous value."""
        if self.number is None or self.previous is None:
            return "steady"
        if self.number > self.previous:
            return "up"
        if self.number < self.previous:
            return "down"
        return "steady"


def number(record: Record) -> Optional[float]:
    """A sensor's reading: the first event's value that is a number."""
    for event in record.events:
        try:
            return float(event.value)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            continue
    return None


class Feed(object):
    """The rows of the Changes page, oldest first, and the sensors."""

    def __init__(self, kinds: Kinds, day_of: Callable[[float], datetime.date]):
        self._kinds = kinds
        self._day_of = day_of
        self._rows: List[Row] = []
        self._orders: List[Tuple[int, int]] = []
        self._ids: set = set()
        self._started: Dict[str, float] = {}
        self.sensors: Dict[str, Sensor] = {}

    def change(self, record: Record) -> Union[Row, Sensor, None]:
        """A record of ``records:changes``: a state change, or a sensor's
        new value. None for an appliance not in the configuration."""
        kind = self._kinds.of(record.appliance)
        if kind is None:
            return None
        if kind.single_state:
            day = self._day_of(record.time)
            sensor = self.sensors.get(kind.name)
            if sensor is None:
                sensor = self.sensors[kind.name] = Sensor(kind, record, day)
            else:
                sensor.update(record, day)
            return sensor
        if record.id in self._ids:
            return None
        started = self._started.get(kind.name)
        self._started[kind.name] = record.time
        row = StateChange(
            record,
            kind,
            Cause.of(record, kind, Outcome.CHANGED),
            None if started is None else record.time - started,
        )
        self._insert(row)
        return row

    def delivery(self, record: Record) -> Optional[ValueChange]:
        """A record of ``records:deliveries``: a row when it changed
        values the current state drives, and no state."""
        kind = self._kinds.of(record.appliance)
        if kind is None or record.changes or kind.single_state:
            return None
        driven = kind.driven(record.new_state)
        values = [
            (driven[event.name], event.value or "")
            for event in record.events
            if event.outcome is Outcome.STORED and event.name in driven
        ]
        if not values or record.id in self._ids:
            return None
        row = ValueChange(
            record, kind, Cause.of(record, kind, Outcome.STORED), values
        )
        self._insert(row)
        return row

    def _insert(self, row: Row) -> None:
        at = order(row.record.id)
        where = bisect.bisect(self._orders, at)
        self._orders.insert(where, at)
        self._rows.insert(where, row)
        self._ids.add(row.record.id)

    def newest(self, count: int) -> List[Row]:
        """The newest rows, newest first."""
        return list(reversed(self._rows[-count:]))

    def changes_of(self, appliance: str, count: int) -> List[StateChange]:
        """The appliance's newest changes of state, newest first."""
        found: List[StateChange] = []
        for row in reversed(self._rows):
            if isinstance(row, StateChange) and row.kind.name == appliance:
                found.append(row)
                if len(found) == count:
                    break
        return found

    def before(self, id: str, count: int) -> List[Row]:
        """The rows older than the record with that id, newest first."""
        end = bisect.bisect_left(self._orders, order(id))
        return list(reversed(self._rows[max(0, end - count) : end]))


#: what a follower does with a row it adds or a sensor it updates
OnRow = Callable[[Union[Row, Sensor]], Awaitable[None]]


class Follower(object):
    """Fills a feed from the streams, then follows them.

    It reads ``records:changes`` for as long as the brain keeps them, and
    ``records:deliveries`` for the last ``deliveries_for`` seconds only:
    there are many more, and few of them are rows. It reads an hour at a
    time, letting the page serve in between.
    """

    #: how long to wait for new records, in milliseconds
    BLOCK = 5000
    #: how much to read at once at the start, in seconds
    CHUNK = 3600.0

    def __init__(
        self,
        records,
        feed: Feed,
        kept_for: float,
        deliveries_for: float,
        on_row: OnRow,
    ):
        self._records = records
        self._feed = feed
        self._kept_for = kept_for
        self._deliveries_for = deliveries_for
        self._on_row = on_row
        self._logger = logging.getLogger(__name__)

    async def load(self, now: float) -> Dict[str, str]:
        """Fill the feed with what was kept until now; the last id read
        in each stream, to follow it from."""
        last = {CHANGES: "%d-0" % int(now * 1000)}
        last[DELIVERIES] = last[CHANGES]
        start = now - self._kept_for
        while start < now:
            end = min(start + self.CHUNK, now)
            for record in await self._records.between(CHANGES, start, end):
                self._feed.change(record)
            if end > now - self._deliveries_for:
                for record in await self._records.between(
                    DELIVERIES, start, end
                ):
                    self._feed.delivery(record)
            start = end
            await asyncio.sleep(0)
        return last

    async def follow(self, stream: str, last_id: str) -> None:
        """Add the stream's new records, for ever."""
        add = self._feed.change if stream == CHANGES else self._feed.delivery
        while True:
            try:
                found = await self._records.after(stream, last_id, self.BLOCK)
            except Exception as error:
                self._logger.warning("can't follow %s: %s", stream, error)
                await asyncio.sleep(self.BLOCK / 1000)
                continue
            for record in found:
                last_id = record.id
                row = add(record)
                if row is not None:
                    await self._on_row(row)

    async def run(self, now: float) -> None:
        """Load, then follow both streams."""
        last = await self.load(now)
        await asyncio.gather(
            self.follow(CHANGES, last[CHANGES]),
            self.follow(DELIVERIES, last[DELIVERIES]),
        )
