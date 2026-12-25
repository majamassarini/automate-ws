# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The Events page (homino#206): every delivery, each event's outcome,
filters that combine, bursts collapsed, live with a pause."""

import dataclasses
import datetime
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
from home.redis.records import Records, id_at

from ws import events
from ws.tests.testcase import AuthenticatedTestCase, Resources

FORCED = "home.appliance.light.event.forced.Event."
#: 2026-12-25 21:30 here
EVENING = datetime.datetime(2026, 12, 25, 21, 30).timestamp()


def setUpModule():  # noqa: N802
    global _resources
    _resources = Resources(None, None, "ws", "brain")


def delivered(at, appliance, old, new, source, events_):
    return Record(
        id_at(at),
        at,
        appliance,
        source,
        old,
        new,
        events_,
        old != new,
        None,
        [],
        [],
        [],
    )


def evening(at, appliance):
    return delivered(
        at,
        appliance,
        "Off",
        "Forced On",
        Schedule("evening", "cron", appliance + " commands"),
        [Event(FORCED + "On", None, Outcome.CHANGED)],
    )


def pressed(at, outcome):
    return delivered(
        at,
        "simple light",
        "Forced Off",
        "Forced Off",
        ProtocolTrigger("simple light triggers", "enable", "knx"),
        [Event("home.event.enable.Event.On", None, outcome)],
    )


#: a search that takes every record
EVERYTHING = events.Search("", "", "", "", "", "")


class TestSaid(unittest.TestCase):
    def test_an_event_its_state_has_no_reaction_to_says_so(self):
        kind = _resources.kinds.of("simple light")
        (said,) = events.Said.each(pressed(EVENING, Outcome.IGNORED), kind)
        self.assertEqual("ignored", said.outcome)
        self.assertEqual("Forced Off", said.ignored_by)
        self.assertEqual("enable.On", said.name)

    def test_each_outcome(self):
        kind = _resources.kinds.of("simple light")
        for outcome in Outcome:
            with self.subTest(outcome):
                (said,) = events.Said.each(pressed(EVENING, outcome), kind)
                self.assertEqual(outcome.value, said.outcome)

    def test_an_ignored_event_the_state_reacts_to_names_no_state(self):
        kind = _resources.kinds.of("simple light")
        record = delivered(
            EVENING,
            "simple light",
            "Off",
            "Off",
            Schedule("evening", "cron", "simple light commands"),
            [Event(FORCED + "Not", None, Outcome.IGNORED)],
        )
        (said,) = events.Said.each(record, kind)
        self.assertEqual("", said.ignored_by)

    def test_an_appliance_no_more_configured(self):
        record = evening(EVENING, "a light removed")
        (said,) = events.Said.each(record, None)
        self.assertEqual("changed", said.outcome)


class TestBursts(unittest.TestCase):
    def test_a_schedule_sending_to_many_appliances_is_one_burst(self):
        records = [
            evening(EVENING + 0.2, "zone light"),
            evening(EVENING + 0.1, "simple light"),
            evening(EVENING, "dimmerable light"),
        ]
        (burst,) = events.bursts(records)
        self.assertEqual(3, len(burst.records))

    def test_a_burst_is_close_in_time(self):
        records = [
            evening(EVENING + 5, "zone light"),
            evening(EVENING, "simple light"),
        ]
        self.assertEqual(2, len(events.bursts(records)))

    def test_other_sources_are_other_bursts(self):
        records = [
            evening(EVENING + 0.2, "zone light"),
            pressed(EVENING + 0.1, Outcome.CHANGED),
            evening(EVENING, "simple light"),
        ]
        found = events.bursts(records)
        self.assertEqual([2, 1], [len(b.records) for b in found])

    def test_the_web_ui_changes_are_each_their_own(self):
        records = [
            delivered(
                EVENING + 0.1, "zone light", "Off", "Forced On", WebUI(), []
            ),
            delivered(
                EVENING, "simple light", "Off", "Forced On", WebUI(), []
            ),
        ]
        self.assertEqual(2, len(events.bursts(records)))


class TestSearch(unittest.TestCase):
    def takes(self, record, fields):
        return dataclasses.replace(EVERYTHING, **fields).takes(
            record, _resources.kinds.of(record.appliance)
        )

    def test_each_field(self):
        record = pressed(EVENING, Outcome.IGNORED)
        for fields, expected in (
            ({}, True),
            ({"appliance": "simple light"}, True),
            ({"appliance": "zone light"}, False),
            ({"collection": "Lights"}, True),
            ({"collection": "Sensors"}, False),
            ({"event": "enable"}, True),
            ({"event": "forced"}, False),
            ({"source": "protocol trigger"}, True),
            ({"source": "schedule"}, False),
            ({"outcome": "ignored"}, True),
            ({"outcome": "changed"}, False),
            ({"text": "TRIGGERS"}, True),
            ({"text": "evening"}, False),
        ):
            with self.subTest(fields):
                self.assertEqual(expected, self.takes(record, fields))

    def test_the_fields_combine(self):
        record = pressed(EVENING, Outcome.IGNORED)
        self.assertTrue(
            self.takes(
                record, {"appliance": "simple light", "outcome": "ignored"}
            )
        )
        self.assertFalse(
            self.takes(
                record, {"appliance": "simple light", "outcome": "changed"}
            )
        )


class TestQuery(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.records = Records(Memory().client(), 7 * 86400)
        # one every 10 minutes for 2 hours: more than one chunk
        found = [
            pressed(EVENING + minutes * 60, Outcome.IGNORED)
            for minutes in range(0, 120, 10)
        ]
        found.append(evening(EVENING + 3600 + 1, "zone light"))
        # a stream takes them in order, as the brain writes them
        for record in sorted(found, key=lambda r: r.time):
            await self.records.write(record)
        self.query = events.Query(self.records, _resources.kinds)

    async def test_newest_first_across_chunks(self):
        found = await self.query.between(
            EVENING, EVENING + 7200, EVERYTHING, 100
        )
        self.assertEqual(13, len(found))
        self.assertEqual(
            sorted((r.time for r in found), reverse=True),
            [r.time for r in found],
        )
        self.assertEqual(len(found), len({r.id for r in found}))

    async def test_at_most(self):
        found = await self.query.between(
            EVENING, EVENING + 7200, EVERYTHING, 3
        )
        self.assertEqual(3, len(found))
        self.assertEqual(EVENING + 110 * 60, found[0].time)

    async def test_filtered(self):
        found = await self.query.between(
            EVENING,
            EVENING + 7200,
            dataclasses.replace(EVERYTHING, source="schedule"),
            100,
        )
        self.assertEqual(["zone light"], [r.appliance for r in found])


class TestRanges(unittest.TestCase):
    NOW = datetime.datetime(2026, 12, 25, 21, 30)

    def test_ranges(self):
        now = self.NOW.timestamp()
        self.assertEqual(
            (now - 900, now), events.range_of("15m", self.NOW, "", "")
        )
        self.assertEqual(
            (now - 3600, now), events.range_of("hour", self.NOW, "", "")
        )
        midnight = datetime.datetime(2026, 12, 25).timestamp()
        self.assertEqual(
            (midnight, now), events.range_of("today", self.NOW, "", "")
        )
        self.assertEqual(
            (midnight, midnight + 3600),
            events.range_of(
                "custom", self.NOW, "2026-12-25T00:00", "2026-12-25T01:00"
            ),
        )

    def test_a_wrong_custom_range_is_the_last_15_minutes(self):
        now = self.NOW.timestamp()
        self.assertEqual(
            (now - 900, now), events.range_of("custom", self.NOW, "x", "")
        )


class TestLive(unittest.IsolatedAsyncioTestCase):
    async def test_a_record_joining_the_newest_burst_grows_it(self):
        seen = []

        async def on_burst(burst, new):
            seen.append((len(burst.records), new))

        live = events.Live(None, on_burst)
        await live.add(evening(EVENING, "simple light"))
        await live.add(evening(EVENING + 0.1, "zone light"))
        await live.add(pressed(EVENING + 0.2, Outcome.CHANGED))
        self.assertEqual([(1, True), (2, False), (1, True)], seen)


class TestPage(AuthenticatedTestCase):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        now = datetime.datetime.now().timestamp()
        records = self.app.resources.records
        await records.write(evening(now - 60, "simple light"))
        await records.write(evening(now - 59.9, "zone light"))
        await records.write(pressed(now - 30, Outcome.IGNORED))

    async def test_the_page_shows_each_delivery(self):
        response = await self.client.request("GET", "/events")
        self.assertEqual(200, response.status)
        text = await response.text()
        self.assertIn("2 appliances", text)
        self.assertIn("Forced Off doesn&#39;t react to enable.On", text)
        self.assertIn("Off → Forced On", text)

    async def test_the_list_follows_the_filters(self):
        response = await self.client.request(
            "GET", "/events/list?range=hour&outcome=ignored"
        )
        text = await response.text()
        self.assertIn("simple light triggers", text)
        self.assertNotIn("evening", text)

    async def test_nothing_in_the_range(self):
        response = await self.client.request(
            "GET",
            "/events/list?range=custom&start=2020-01-01T00:00"
            "&end=2020-01-01T01:00",
        )
        self.assertIn("No events in this time", await response.text())

    async def test_new_deliveries_go_to_the_open_events_pages_only(self):
        from aiohttp.test_utils import make_mocked_request

        from ws.handler.websocket import Handler

        sent = {"events": [], "changes": []}

        class Page:
            def __init__(self, name):
                self.name = name

            async def send_str(self, text):
                sent[self.name].append(text)

        resources = self.app.resources
        for name, path in (("events", "/events"), ("changes", "/")):
            request = make_mocked_request(
                "GET",
                "/ws",
                headers={"Referer": "http://h" + path},
                app=self.app,
            )
            resources.websockets.append((Page(name), request))
        try:
            burst = events.Burst(evening(EVENING, "simple light"))
            await Handler(resources).on_burst(burst, True)
            burst.add(evening(EVENING + 0.1, "zone light"))
            await Handler(resources).on_burst(burst, False)
        finally:
            resources.websockets.clear()
        self.assertEqual([], sent["changes"])
        self.assertIn(
            'hx-swap-oob="afterbegin:#events-list"', sent["events"][0]
        )
        self.assertIn('hx-swap-oob="outerHTML"', sent["events"][1])
        self.assertIn("2 appliances", sent["events"][1])


if __name__ == "__main__":
    unittest.main()
