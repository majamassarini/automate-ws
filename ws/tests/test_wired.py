# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The pages of performers, groups, schedules and events, linked to each
other (homino#209)."""

import datetime
import json
import unittest

from home.explain.contracts import contract_of
from home.pending import Delivery, Event as Planned, Pending, Run, Timer
from home.record import Event, Outcome, ProtocolTrigger, Record, Schedule
from home.redis.pending import key_of
from home.redis.records import id_at

from ws import links, wired
from ws.tests.testcase import AuthenticatedTestCase, Resources

FORCED = "home.appliance.light.event.forced.Event."


def setUpModule():  # noqa: N802
    global _resources
    _resources = Resources(None, None, "ws", "brain")


class TestLinks(unittest.TestCase):
    def test_a_name_is_quoted_whole(self):
        self.assertEqual(
            "/schedule/wake%20up", links.url_of("schedule", "wake up")
        )
        self.assertEqual("/performer/a%2Fb", links.url_of("performer", "a/b"))

    def test_the_source_of_a_record(self):
        self.assertEqual(
            "/performer/p", links.url_of_source("protocol trigger", "p")
        )
        self.assertEqual("/schedule/s", links.url_of_source("schedule", "s"))
        self.assertEqual("", links.url_of_source("web UI", ""))


class TestEffect(unittest.TestCase):
    def test_what_an_event_does_in_each_state(self):
        light = contract_of("light")
        self.assertEqual(
            wired.Effect("changes", ["Forced On"]),
            wired.effect(light, "Off", FORCED + "On"),
        )
        self.assertEqual(
            wired.Effect("keeps", []),
            wired.effect(
                contract_of("sound.player"),
                "Off",
                "sound.player.event.volume.Event",
            ),
        )
        self.assertEqual("unknown", wired.effect(None, "Off", "x").kind)
        self.assertEqual("unknown", wired.effect(light, "Nope", "x").kind)

    def test_an_event_a_state_ignores_does_nothing(self):
        self.assertEqual(
            "nothing",
            wired.effect(
                contract_of("light"), "Off", "home.event.alarm.armed.Event.On"
            ).kind,
        )


class TestReceivers(unittest.TestCase):
    def test_who_receives_an_event_and_what_it_does_by_state(self):
        found = wired.receivers(
            _resources.brain_graph(), "forced.On", {"simple light": "Off"}
        )
        receivers = {r.appliance: r for r in found[FORCED + "On"]}
        light = receivers["simple light"]
        states = {s.state: s for s in light.states}
        self.assertTrue(states["Off"].current)
        self.assertEqual(["Forced On"], states["Off"].effect.to)
        self.assertTrue(light.senders)


class TestNamed(unittest.TestCase):
    def test_every_way_a_page_names_an_event(self):
        import home

        on = home.appliance.light.event.forced.Event.On
        for query in (
            FORCED + "On",
            "forced.On",
            "light.forced.On",
            "home.appliance.light.event.forced.event.Event.On",
            "On",
        ):
            with self.subTest(query):
                self.assertTrue(wired.named(on, query))
        for query in ("presence.On", "forced.Off", "dimmerable.forced.On"):
            with self.subTest(query):
                self.assertFalse(wired.named(on, query))


class TestBySource(unittest.TestCase):
    def test_a_performers_and_a_schedules_records(self):
        pressed = ProtocolTrigger("simple light triggers", "On", "knx")
        cron = Schedule("morning alarm", "cron", "simple light commands")
        self.assertTrue(
            wired.BySource("performer", "simple light triggers").takes(
                record(0, pressed), None
            )
        )
        self.assertTrue(
            wired.BySource("performer", "simple light commands").takes(
                record(0, cron), None
            )
        )
        self.assertTrue(
            wired.BySource("schedule", "morning alarm").takes(
                record(0, cron), None
            )
        )
        self.assertFalse(
            wired.BySource("schedule", "morning alarm").takes(
                record(0, pressed), None
            )
        )


def record(at, source):
    return Record(
        id_at(at),
        at,
        "simple light",
        source,
        "Off",
        "Forced On",
        [Event(FORCED + "On", None, Outcome.CHANGED)],
        True,
        None,
        [],
        [],
        [],
    )


class TestPages(AuthenticatedTestCase):
    async def page(self, path):
        response = await self.client.request("GET", path)
        self.assertEqual(200, response.status, path)
        return await response.text()

    def sections(self, text, names):
        for name in names:
            with self.subTest(name):
                self.assertIn('id="%s"' % name, text)

    async def test_a_performer(self):
        now = datetime.datetime.now().timestamp()
        await self.app.resources.records.write(
            record(
                now - 60,
                ProtocolTrigger("simple light triggers", "On", "1/1/1"),
            )
        )
        text = await self.page("/performer/simple%20light%20triggers")
        self.sections(
            text, ["triggers", "commands", "receives", "starts", "recent"]
        )
        self.assertIn('href="/appliance/simple%20light"', text)
        self.assertIn("knx_plugin.trigger.dpt_switch.On", text)
        self.assertIn('href="/event/', text)
        self.assertIn("forced.On", text[text.index('id="recent"') :])

    async def test_a_performer_receiving_schedules(self):
        text = await self.page("/performer/zone%20light%20commands")
        receives = text[
            text.index('id="receives"') : text.index('id="starts"')
        ]
        self.assertIn('href="/schedule/morning%20alarm"', receives)
        self.assertIn("hour: 7", receives)
        self.assertIn('href="/group/lights"', text)

    async def test_a_group(self):
        text = await self.page("/group/lights")
        self.sections(text, ["members", "receives", "starts"])
        self.assertIn('href="/performer/zone%20light%20commands"', text)
        self.assertIn('href="/schedule/morning%20alarm"', text)

    async def test_a_schedule(self):
        due = datetime.datetime.now().timestamp() + 3600
        pending = Pending(
            "brain",
            due - 3600,
            [
                Timer(
                    "morning alarm",
                    "cron",
                    "zone light commands",
                    "zone light",
                    due,
                    [],
                    "exiting",
                    "1-0",
                )
            ],
            [
                Run(
                    "morning alarm",
                    "cron",
                    "zone light commands",
                    "zone light",
                    due,
                    [
                        Delivery(
                            [Planned(FORCED + "On", None)], "notify", "fires"
                        )
                    ],
                )
            ],
        )
        client = self.app.resources.records._client
        await client.set(key_of("brain"), json.dumps(pending.to_dict()))
        text = await self.page("/schedule/morning%20alarm")
        self.sections(text, ["words", "reaches", "pending", "recent"])
        self.assertIn("at its times", text)
        self.assertIn('href="/appliance/zone%20light"', text)
        self.assertIn('href="/performer/zone%20light%20commands"', text)
        reaches = text[text.index('id="reaches"') : text.index('id="pending"')]
        self.assertIn("→", reaches)
        pending_section = text[
            text.index('id="pending"') : text.index('id="recent"')
        ]
        self.assertIn("cancelled when exiting", pending_section)
        self.assertIn("/why/1-0", pending_section)

    async def test_a_delayed_schedule_in_words(self):
        text = await self.page("/schedule/auto%20off%20after%2030%20min")
        words = text[text.index('id="words"') : text.index('id="reaches"')]
        self.assertIn("1800 s after", words)
        self.assertIn("entering", words)
        self.assertIn("unless it leaves", words)

    async def test_an_event(self):
        text = await self.page("/event/forced.On")
        self.assertIn(FORCED + "On", text)
        self.assertIn("What it does, by state", text)
        self.assertIn('href="/appliance/simple%20light"', text)

    async def test_nothing_sends_it(self):
        text = await self.page("/event/nothing.like.this")
        self.assertIn("Nothing sends an event named so", text)

    async def test_an_unknown_resource(self):
        for path in ("/performer/x", "/group/x", "/schedule/x"):
            with self.subTest(path):
                response = await self.client.request("GET", path)
                self.assertEqual(404, response.status)


if __name__ == "__main__":
    unittest.main()


class TestLinkedEverywhere(AuthenticatedTestCase):
    """Every resource a page names is a link."""

    async def text(self, path):
        response = await self.client.request("GET", path)
        return await response.text()

    async def test_the_changes_page(self):
        now = datetime.datetime.now().timestamp()
        self.app.resources.feed.change(
            record(
                now, Schedule("morning alarm", "cron", "simple light commands")
            )
        )
        text = await self.text("/")
        self.assertIn('href="/schedule/morning%20alarm"', text)
        self.assertIn('href="/event/forced.On"', text)
        self.assertIn('href="/appliance/simple%20light"', text)

    async def test_the_events_and_why_pages(self):
        now = datetime.datetime.now().timestamp()
        pressed = record(
            now - 60, ProtocolTrigger("simple light triggers", "On", "1/1/1")
        )
        await self.app.resources.records.write(pressed)
        events = await self.text("/events/list?range=hour")
        self.assertIn('href="/performer/simple%20light%20triggers"', events)
        self.assertIn('href="/event/forced.On"', events)
        why = await self.text("/why/" + pressed.id)
        self.assertIn('href="/performer/simple%20light%20triggers"', why)
        self.assertIn('href="/event/forced.On"', why)

    async def test_the_appliance_page(self):
        text = await self.text("/appliance/zone%20light/details")
        self.assertIn('href="/schedule/morning%20alarm"', text)
        self.assertIn('href="/performer/zone%20light%20triggers"', text)
        self.assertIn('href="/performer/zone%20light%20commands"', text)
        self.assertIn('href="/event/', text)
