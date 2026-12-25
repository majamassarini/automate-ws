# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""Why a record happened, and what it caused (homino#207).

Each record (:class:`home.record.Record`) names the record that led to it
(``caused_by``). :class:`Causes` follows those back to where the chain
started. No record names what it caused, so :class:`Consequences` reads
the deliveries that follow a record: what it caused comes at once, or
when a timer it armed is due, so the reading goes on until the latest of
those, and grows with every consequence that arms a timer of its own.
"""

import asyncio
from dataclasses import dataclass
from typing import Dict, List, Optional

from home.explain.events import short
from home.record import Armed, Record
from home.redis.records import DELIVERIES

from ws.changes import Kind


def transition(record: Record, kind: Optional[Kind]) -> Optional[str]:
    """The event the record's transition was taken on, as the contract
    says it, short: ``"enable.Off"`` for On → Off. None when the state
    didn't change, or the contract has no such transition."""
    if record.old_state == record.new_state:
        return None
    if kind is None or kind.contract is None:
        return None
    for event in reversed(record.events):
        for taken in kind.contract.transitions:
            if (
                taken.source == record.old_state
                and taken.target == record.new_state
                and taken.event == event.name
            ):
                return short(event.name, kind.type)
    return None


class Causes(object):
    """Follows ``caused_by`` back from a record."""

    #: the longest chain followed: a loop or a broken brain stops here
    MOST = 20

    def __init__(self, records):
        self._records = records

    async def of(self, record: Record) -> "Chain":
        """The records that led to this one, the first cause first."""
        found: List[Record] = []
        seen = {record.id}
        cause = record.caused_by
        while cause is not None and len(found) < self.MOST:
            if cause in seen:
                break
            older = await self._records.find(cause)
            if older is None:
                return Chain(list(reversed(found)), cause)
            found.append(older)
            seen.add(older.id)
            cause = older.caused_by
        return Chain(list(reversed(found)), None)


@dataclass(frozen=True)
class Chain:
    """The causes of a record, the first first."""

    records: List[Record]
    #: the id of the cause that is no more kept, or None
    lost: Optional[str]


@dataclass(frozen=True)
class Caused:
    """A record and what it caused, in turn."""

    record: Record
    caused: List["Caused"]


class Consequences(object):
    """Finds what a record caused, and what that caused in turn."""

    #: how long after a record, or a timer it armed, its consequences can
    #: come, in seconds
    SETTLE = 60.0
    #: how far after the record to read at most, in seconds
    LONGEST = 86400.0
    #: how much to read at once, in seconds
    CHUNK = 900.0
    #: the most consequences found
    MOST = 500

    def __init__(self, records):
        self._records = records

    async def of(self, record: Record) -> List[Caused]:
        """What the record caused, oldest first, each with what it
        caused."""
        family = {record.id}
        children: Dict[str, List[Record]] = {}
        end = self._until(record, record.time)
        start = record.time
        count = 0
        while start < end and count < self.MOST:
            upper = min(end, start + self.CHUNK)
            for later in await self._records.between(DELIVERIES, start, upper):
                if later.caused_by in family and later.id not in family:
                    family.add(later.id)
                    children.setdefault(later.caused_by, []).append(later)
                    end = max(end, self._until(later, record.time))
                    count += 1
            start = upper
            await asyncio.sleep(0)
        return self._tree(record.id, children)

    def _until(self, record: Record, first: float) -> float:
        due = [armed.due for armed in record.armed] + [record.time]
        return min(first + self.LONGEST, max(due) + self.SETTLE)

    def _tree(
        self, id: str, children: Dict[str, List[Record]]
    ) -> List[Caused]:
        return [
            Caused(child, self._tree(child.id, children))
            for child in children.get(id, [])
        ]


def fired(armed: Armed, caused: List[Caused]) -> Optional[Record]:
    """The record a timer delivered once it was due: the record it caused
    whose source is the timer's schedule, for the timer's performer."""
    for each in caused:
        source = each.record.source
        if (
            getattr(source, "name", None) == armed.schedule
            and getattr(source, "performer", None) == armed.performer
        ):
            return each.record
    return None
