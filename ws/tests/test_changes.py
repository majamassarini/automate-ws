# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The Changes page (homino#205): its feed of the brain's records
(:mod:`ws.changes`), the follower filling it from Redis, and the page."""

import asyncio
import datetime
import time
import unittest

from home.record import (
    Event,
    Outcome,
    ProtocolTrigger,
    Record,
    Schedule,
    WebUI,
)
from home.redis.memory import Memory
from home.redis.records import CHANGES, Records, id_at

from ws import changes
from ws.handler.changes import PAGE
from ws.tests.testcase import AuthenticatedTestCase, Resources

FORCED = "home.appliance.light.event.forced.Event."
BRIGHTNESS = "light.event.brightness.Event"
#: 2026-12-25 07:15 here
MORNING = datetime.datetime(2026, 12, 25, 7, 15).timestamp()


def setUpModule():  # noqa: N802
    global _resources
    _resources = Resources("ws", "brain")


def a_feed():
    return changes.Feed(
        changes.Kinds(lambda: _resources.configuration), changes.local_day
    )


def a_change(at, appliance, old, new, source, events):
    return Record(
        id_at(at),
        at,
        appliance,
        source,
        old,
        new,
        events,
        True,
        None,
        [],
        [],
        [],
    )


def a_delivery(at, appliance, state, events):
    return Record(
        id_at(at),
        at,
        appliance,
        Schedule("dim", "cron", "dimmerable light commands"),
        state,
        state,
        events,
        False,
        None,
        [],
        [],
        [],
    )


def a_reading(at, value):
    return a_change(
        at,
        "thermometer",
        "",
        "{} centigrade".format(value),
        ProtocolTrigger("thermometer triggers", "t", "knx"),
        [
            Event(
                "sensor.thermometer.event.temperature.Event",
                str(value),
                Outcome.STORED,
            )
        ],
    )


def switched(at, old, new, event):
    return a_change(
        at,
        "simple light",
        old,
        new,
        Schedule("evening", "cron", "simple light commands"),
        [Event(FORCED + event, None, Outcome.CHANGED)],
    )


class TestStateChanges(unittest.TestCase):
    def test_a_state_change_says_its_cause(self):
        row = a_feed().change(switched(MORNING, "Off", "Forced On", "On"))
        self.assertEqual("state", row.KIND)
        self.assertEqual("Lights", row.kind.collection)
        self.assertEqual(
            changes.Cause("schedule", "evening", ["forced.On"]), row.cause
        )

    def test_how_long_the_old_state_lasted(self):
        feed = a_feed()
        first = feed.change(switched(MORNING, "Off", "Forced On", "On"))
        then = feed.change(
            switched(MORNING + 9 * 3600, "Forced On", "Off", "Off")
        )
        self.assertIsNone(first.lasted)
        self.assertEqual(9 * 3600, then.lasted)

    def test_a_button_and_the_web_ui(self):
        feed = a_feed()
        button = feed.change(
            a_change(
                MORNING,
                "simple light",
                "Off",
                "Forced On",
                ProtocolTrigger("simple light triggers", "on", "knx"),
                [Event(FORCED + "On", None, Outcome.CHANGED)],
            )
        )
        web_ui = feed.change(
            a_change(
                MORNING + 1,
                "simple light",
                "Forced On",
                "Off",
                WebUI(),
                [Event(FORCED + "Off", None, Outcome.CHANGED)],
            )
        )
        self.assertEqual("simple light triggers", button.cause.by)
        self.assertEqual("web UI", web_ui.cause.kind)

    def test_an_appliance_no_more_configured_is_left_out(self):
        record = switched(MORNING, "Off", "On", "On")
        record.appliance = "a light removed"
        self.assertIsNone(a_feed().change(record))

    def test_a_record_read_twice_is_one_row(self):
        feed = a_feed()
        record = switched(MORNING, "Off", "Forced On", "On")
        feed.change(record)
        self.assertIsNone(feed.change(record))
        self.assertEqual(1, len(feed.newest(PAGE)))


class TestSensors(unittest.TestCase):
    def test_readings_update_one_row(self):
        feed = a_feed()
        for minutes, value in ((0, 20.5), (1, 21.0), (2, 19.5)):
            feed.change(a_reading(MORNING + minutes * 60, value))
        self.assertEqual([], feed.newest(PAGE))
        sensor = feed.sensors["thermometer"]
        self.assertEqual("19.5 centigrade", sensor.record.new_state)
        self.assertEqual("down", sensor.trend)
        self.assertEqual((19.5, 21.0), (sensor.minimum, sensor.maximum))

    def test_the_minimum_and_maximum_are_the_days(self):
        feed = a_feed()
        feed.change(a_reading(MORNING, 10.0))
        feed.change(a_reading(MORNING + 86400, 15.0))
        sensor = feed.sensors["thermometer"]
        self.assertEqual((15.0, 15.0), (sensor.minimum, sensor.maximum))
        self.assertEqual("up", sensor.trend)

    def test_a_reading_without_a_number(self):
        feed = a_feed()
        record = a_reading(MORNING, 10.0)
        record.events = []
        feed.change(record)
        sensor = feed.sensors["thermometer"]
        self.assertIsNone(sensor.minimum)
        self.assertEqual("steady", sensor.trend)


class TestValueChanges(unittest.TestCase):
    def test_a_value_the_state_drives(self):
        row = a_feed().delivery(
            a_delivery(
                MORNING,
                "dimmerable light",
                "Forced On",
                [Event(BRIGHTNESS, "40", Outcome.STORED)],
            )
        )
        self.assertEqual("value", row.KIND)
        self.assertEqual([("brightness", "40")], row.values)

    def test_a_value_another_state_drives_is_no_row(self):
        # in Forced Circadian Rhythm the brightness is the circadian one's
        self.assertIsNone(
            a_feed().delivery(
                a_delivery(
                    MORNING,
                    "dimmerable light",
                    "Forced Circadian Rhythm",
                    [Event(BRIGHTNESS, "40", Outcome.STORED)],
                )
            )
        )

    def test_a_delivery_changing_the_state_is_the_state_change(self):
        record = switched(MORNING, "Off", "Forced On", "On")
        self.assertIsNone(a_feed().delivery(record))

    def test_a_sensors_delivery_is_no_row(self):
        self.assertIsNone(a_feed().delivery(a_reading(MORNING, 10.0)))


class TestPages(unittest.TestCase):
    def test_newest_first_and_older_pages(self):
        feed = a_feed()
        for minutes in (2, 0, 1):  # out of order: two streams
            feed.change(
                switched(MORNING + minutes * 60, "Off", "Forced On", "On")
            )
        newest = feed.newest(2)
        self.assertEqual(
            [MORNING + 120, MORNING + 60], [r.record.time for r in newest]
        )
        older = feed.before(newest[-1].record.id, 2)
        self.assertEqual([MORNING], [r.record.time for r in older])


class TestFollower(unittest.IsolatedAsyncioTestCase):
    async def test_it_loads_then_follows(self):
        memory = Memory()
        brain = Records(memory.client(), 7 * 86400)
        feed = a_feed()
        seen = []

        async def on_row(row):
            seen.append(row)

        # The brain trims what is older than a week before the real
        # clock, so this morning must be recent, not MORNING.
        morning = time.time() - 2 * 3600
        now = morning + 3600
        await brain.write(switched(morning, "Off", "Forced On", "On"))
        await brain.write(
            a_delivery(
                morning + 1,
                "dimmerable light",
                "Forced On",
                [Event(BRIGHTNESS, "40", Outcome.STORED)],
            )
        )
        follower = changes.Follower(
            Records(memory.client(), 7 * 86400),
            feed,
            7 * 86400,
            86400.0,
            on_row,
        )
        follower.BLOCK = 50
        last = await follower.load(now)
        self.assertEqual(2, len(feed.newest(PAGE)))
        self.assertEqual([], seen)

        following = asyncio.create_task(
            follower.follow(CHANGES, last[CHANGES])
        )
        await brain.write(switched(now + 1, "Forced On", "Off", "Off"))
        for _ in range(100):
            if seen:
                break
            await asyncio.sleep(0.01)
        following.cancel()
        self.assertEqual(["Off"], [r.record.new_state for r in seen])
        self.assertEqual(3600 + 1, seen[0].lasted)


class TestPage(AuthenticatedTestCase):
    async def test_the_home_page_shows_the_changes_and_the_sensors(self):
        feed = self.app.resources.feed
        feed.change(switched(MORNING, "Off", "Forced On", "On"))
        feed.change(a_reading(MORNING + 1, 20.5))
        response = await self.client.request("GET", "/")
        self.assertEqual(200, response.status)
        text = await response.text()
        self.assertIn("simple light", text)
        self.assertIn("evening", text)
        self.assertIn("20.5 centigrade", text)

    async def test_load_older(self):
        feed = self.app.resources.feed
        for minutes in range(PAGE + 1):
            feed.change(
                switched(MORNING + minutes * 60, "Off", "Forced On", "On")
            )
        response = await self.client.request("GET", "/")
        text = await response.text()
        self.assertIn("/changes/more?before=", text)
        oldest = feed.newest(PAGE)[-1].record.id
        response = await self.client.request(
            "GET", "/changes/more?before=" + oldest
        )
        text = await response.text()
        self.assertEqual(1, text.count('class="box mb-2 changes-row'))
        self.assertNotIn("/changes/more", text)

    async def test_a_new_row_goes_to_the_open_pages(self):
        sent = []

        class Page:
            async def send_str(self, text):
                sent.append(text)

        request = await self._a_request()
        resources = self.app.resources
        resources.websockets.append((Page(), request))
        try:
            from ws.handler.websocket import Handler

            handler = Handler(resources)
            row = resources.feed.change(
                switched(MORNING, "Off", "Forced On", "On")
            )
            await handler.on_change(row)
            sensor = resources.feed.change(a_reading(MORNING + 1, 20.5))
            await handler.on_change(sensor)
        finally:
            resources.websockets.clear()
        self.assertIn('hx-swap-oob="afterbegin:#changes-list"', sent[0])
        self.assertIn('hx-swap-oob="outerHTML"', sent[1])
        self.assertIn('id="sensor-thermometer"', sent[1])

    async def _a_request(self):
        from aiohttp.test_utils import make_mocked_request

        request = make_mocked_request("GET", "/", app=self.app)
        return request


if __name__ == "__main__":
    unittest.main()
