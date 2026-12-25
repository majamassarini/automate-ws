# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The Why page (homino#207): the chain of causes and the consequences of
a record, both ways."""

import datetime
import unittest

from home.record import (
    Armed,
    Cancelled,
    Event,
    Outcome,
    ProtocolTrigger,
    Record,
    Schedule,
)
from home.redis.memory import Memory
from home.redis.records import Records, id_at

from ws import why
from ws.tests.testcase import AuthenticatedTestCase, Resources

FORCED = "home.appliance.light.event.forced.Event."
EVENING = datetime.datetime(2026, 12, 25, 21, 30).timestamp()
LATER = "zone light off later"


def setUpModule():  # noqa: N802
    global _resources
    _resources = Resources(None, None, "ws", "brain")


def record(
    at, appliance, old, new, source, event, caused_by, armed, cancelled
):
    return Record(
        id_at(at),
        at,
        appliance,
        source,
        old,
        new,
        [Event(FORCED + event, None, Outcome.CHANGED)],
        old != new,
        caused_by,
        ["%s %s" % (appliance, event)],
        armed,
        cancelled,
    )


def chain(start):
    """A button switches the simple light on, which switches the zone
    light on, which arms a timer that switches it off 10 minutes later."""
    pressed = record(
        start,
        "simple light",
        "Off",
        "Forced On",
        ProtocolTrigger("simple light triggers", "On", "1/1/1 On"),
        "On",
        None,
        [],
        [],
    )
    followed = record(
        start + 0.1,
        "zone light",
        "Off",
        "Forced On",
        Schedule(
            "follow the simple light", "state entering", "zone light commands"
        ),
        "On",
        pressed.id,
        [Armed(LATER, "zone light commands", start + 600, "exiting")],
        [Cancelled("zone light morning", "zone light commands")],
    )
    off = record(
        start + 600,
        "zone light",
        "Forced On",
        "Off",
        Schedule(LATER, "state entering delay", "zone light commands"),
        "Off",
        followed.id,
        [],
        [],
    )
    return pressed, followed, off


def unrelated(at):
    return record(
        at,
        "dimmerable light",
        "Off",
        "Forced On",
        Schedule("evening", "cron", "dimmerable light commands"),
        "On",
        None,
        [],
        [],
    )


async def written(records, found):
    for each in sorted(found, key=lambda r: r.time):
        await records.write(each)


class TestTransition(unittest.TestCase):
    def test_the_transition_taken_from_the_contract(self):
        pressed, _, _ = chain(EVENING)
        kind = _resources.kinds.of("simple light")
        self.assertEqual("forced.On", why.transition(pressed, kind))

    def test_no_transition_without_a_change_or_a_contract(self):
        pressed, _, _ = chain(EVENING)
        self.assertIsNone(why.transition(pressed, None))
        same = record(
            EVENING,
            "simple light",
            "Off",
            "Off",
            Schedule("evening", "cron", "c"),
            "Not",
            None,
            [],
            [],
        )
        kind = _resources.kinds.of("simple light")
        self.assertIsNone(why.transition(same, kind))


class TestBothWays(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.records = Records(Memory().client(), 7 * 86400)
        self.pressed, self.followed, self.off = chain(EVENING)
        await written(
            self.records,
            [
                self.pressed,
                self.followed,
                self.off,
                unrelated(EVENING + 0.05),
                unrelated(EVENING + 300),
            ],
        )

    async def test_the_causes_back_to_the_start(self):
        found = await why.Causes(self.records).of(self.off)
        self.assertEqual([self.pressed, self.followed], found.records)
        self.assertIsNone(found.lost)

    async def test_the_consequences_through_the_timer(self):
        (followed,) = await why.Consequences(self.records).of(self.pressed)
        self.assertEqual(self.followed, followed.record)
        self.assertEqual([self.off], [c.record for c in followed.caused])

    async def test_the_timer_links_to_the_record_it_delivered(self):
        caused = await why.Consequences(self.records).of(self.followed)
        (armed,) = self.followed.armed
        self.assertEqual(self.off, why.fired(armed, caused))

    async def test_the_last_record_caused_nothing(self):
        self.assertEqual([], await why.Consequences(self.records).of(self.off))


class TestLimits(unittest.IsolatedAsyncioTestCase):
    async def test_a_cause_no_more_kept(self):
        records = Records(Memory().client(), 7 * 86400)
        _, followed, off = chain(EVENING)
        await written(records, [followed, off])
        found = await why.Causes(records).of(off)
        self.assertEqual([followed], found.records)
        self.assertEqual(followed.caused_by, found.lost)

    async def test_a_loop_stops(self):
        records = Records(Memory().client(), 7 * 86400)
        first = record(
            EVENING,
            "simple light",
            "Off",
            "On",
            Schedule("a", "cron", "c"),
            "On",
            id_at(EVENING + 1),
            [],
            [],
        )
        second = record(
            EVENING + 1,
            "zone light",
            "Off",
            "On",
            Schedule("b", "cron", "c"),
            "On",
            first.id,
            [],
            [],
        )
        await written(records, [first, second])
        found = await why.Causes(records).of(second)
        self.assertEqual([first], found.records)

    async def test_a_timer_not_fired_yet(self):
        _, followed, _ = chain(EVENING)
        self.assertIsNone(why.fired(followed.armed[0], []))


class TestPage(AuthenticatedTestCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        start = datetime.datetime.now().timestamp() - 3600
        self.pressed, self.followed, self.off = chain(start)
        await written(
            self.app.resources.records, [self.pressed, self.followed, self.off]
        )

    async def page(self, record):
        response = await self.client.request("GET", "/why/" + record.id)
        self.assertEqual(200, response.status)
        return await response.text()

    async def test_the_middle_record_both_ways(self):
        text = await self.page(self.followed)
        self.assertIn("/why/" + self.pressed.id, text)
        self.assertIn("/why/" + self.off.id, text)
        self.assertIn("1/1/1 On", text)
        self.assertIn("Off → Forced On on forced.On", text)
        self.assertIn("zone light On", text)
        self.assertIn(LATER, text)
        self.assertIn("cancelled when exiting", text)
        self.assertIn("zone light morning", text)

    async def test_the_first_record_shows_the_whole_tree(self):
        text = await self.page(self.pressed)
        self.assertIn("Nothing led to it", text)
        self.assertIn("/why/" + self.followed.id, text)
        self.assertIn("/why/" + self.off.id, text)

    async def test_a_record_no_more_kept(self):
        response = await self.client.request("GET", "/why/1-0")
        self.assertEqual(404, response.status)

    async def test_changes_and_events_link_here(self):
        self.app.resources.feed.change(self.followed)
        changes = await (await self.client.request("GET", "/")).text()
        self.assertIn("/why/" + self.followed.id, changes)
        minute = "%Y-%m-%dT%H:%M"
        start = datetime.datetime.fromtimestamp(self.pressed.time - 60)
        end = datetime.datetime.fromtimestamp(self.off.time + 60)
        events = await (
            await self.client.request(
                "GET",
                "/events/list?range=custom&start=%s&end=%s"
                % (start.strftime(minute), end.strftime(minute)),
            )
        ).text()
        self.assertIn("/why/" + self.off.id, events)


if __name__ == "__main__":
    unittest.main()
