# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The appliance page around its state machine (homino#208): now, what
can happen next, the state machine, every attribute, the inputs and the
outputs, the history; for a sound player (many states) and a thermometer
(one state)."""

import datetime
import unittest

from home.explain.appliance import Description
from home.record import Armed, Event, Outcome, ProtocolTrigger, Record, WebUI
from home.redis.records import id_at

from ws import machine
from ws.handler import schedule
from ws.tests.testcase import AuthenticatedTestCase, Resources

PLAYER = "a sound player in forced on"
FORCED = "home.appliance.light.event.forced.Event."


def setUpModule():  # noqa: N802
    global _resources
    _resources = Resources(None, None, "ws", "brain")


def appliance(name):
    (found,) = [
        a
        for collection in _resources.appliances.values()
        for a in collection
        if a.name == name
    ]
    return found


def cards(name, due):
    found = appliance(name)
    description = Description.of(_resources.configuration, name)
    kind = description.around.appliance.type
    return [
        machine.StateCard.of(
            s, found.state.VALUE, kind, machine.stored(found), due
        )
        for s in description.states
    ]


def no_timers(now):
    return machine.Due(_resources.brain_scheduler_triggers_named, [], now)


def card(found, name):
    (one,) = [c for c in found if c.name == name]
    return one


NOW = datetime.datetime(2026, 12, 25, 21, 30).timestamp()


class TestDue(unittest.TestCase):
    def test_a_time_trigger_says_when_it_fires_next(self):
        due, cancelled_when = no_timers(NOW).of("morning alarm")
        self.assertEqual(
            datetime.datetime(2026, 12, 26, 7, 30).timestamp(), due
        )
        self.assertIsNone(cancelled_when)

    def test_a_timer_the_state_armed(self):
        armed = [Armed("auto off after 30 min", "p", NOW + 600, "exiting")]
        due = machine.Due(
            _resources.brain_scheduler_triggers_named, armed, NOW
        )
        self.assertEqual(
            (NOW + 600, "exiting"), due.of("auto off after 30 min")
        )

    def test_a_timer_already_due_is_gone(self):
        armed = [Armed("auto off after 30 min", "p", NOW - 1, "exiting")]
        due = machine.Due(
            _resources.brain_scheduler_triggers_named, armed, NOW
        )
        self.assertEqual((None, None), due.of("auto off after 30 min"))

    def test_a_schedule_with_no_time(self):
        self.assertEqual((None, None), no_timers(NOW).of("entering on"))


class TestWays(unittest.TestCase):
    def test_who_sends_each_way_out_and_when(self):
        off = card(cards("simple light", no_timers(NOW)), "Off")
        (forced,) = [w for w in off.ways if w.event == "forced.On"]
        self.assertEqual(["Forced On"], forced.to)
        named = {s.name: s for s in forced.senders}
        self.assertEqual(
            "protocol trigger", named["simple light triggers"].kind
        )
        self.assertEqual(
            datetime.datetime(2026, 12, 26, 7, 30).timestamp(),
            named["morning alarm"].due,
        )
        # the soonest first
        dues = [s.due for s in forced.senders if s.due is not None]
        self.assertEqual(sorted(dues), dues)

    def test_a_way_nothing_sends(self):
        off = card(cards("simple light", no_timers(NOW)), "Off")
        (courtesy,) = [w for w in off.ways if w.event == "courtesy.On"]
        self.assertEqual([], courtesy.senders)
        self.assertIn(machine.Reacts("courtesy", False), off.reacts_to)
        text = machine.diagram(cards("simple light", no_timers(NOW)))
        self.assertIn(
            "s0 --> s2 : courtesy.On ✗, sun.brightness.DeepDark ✗", text
        )
        self.assertIn("s0 --> s1 : forced.On\n", text)

    def test_a_way_back_to_the_same_state_is_no_way_out(self):
        for each in cards(PLAYER, no_timers(NOW)):
            for way in each.ways:
                self.assertNotIn(each.name, way.to)


class TestStates(unittest.TestCase):
    def test_the_current_state(self):
        found = cards(PLAYER, no_timers(NOW))
        self.assertEqual(
            ["Sleepy Forced On"], [c.name for c in found if c.current]
        )

    def test_the_values_each_state_drives(self):
        found = cards(PLAYER, no_timers(NOW))
        sleepy = card(found, "Sleepy Forced On")
        self.assertIn(
            machine.Value("volume", "sleepy_volume", "10"), sleepy.values
        )
        self.assertIn(
            machine.Value("playlist", "playlist", "Common"), sleepy.values
        )
        self.assertIn(
            machine.Value("volume", "volume", "20"),
            card(found, "Forced On").values,
        )

    def test_the_diagram_highlights_the_current_state(self):
        text = machine.diagram(cards(PLAYER, no_timers(NOW)))
        self.assertTrue(text.startswith("stateDiagram-v2"))
        self.assertIn('state "Sleepy Forced On" as s2', text)
        self.assertIn("class s2 current", text)


class TestAttributes(unittest.TestCase):
    def test_every_attribute_whatever_the_state_grouped_by_name(self):
        found = {
            a.name: a
            for a in machine.attributes(
                "sound.player", machine.stored(appliance(PLAYER))
            )
        }
        volume = {
            event: (states, value)
            for states, event, value in found["volume"].by
        }
        self.assertEqual((["Sleepy Forced On"], "10"), volume["sleepy_volume"])
        self.assertIn("Forced On", volume["volume"][0])
        self.assertEqual("20", volume["volume"][1])
        self.assertEqual("1", volume["fade_in.volume"][1])

    def test_a_single_state_type_has_none(self):
        self.assertEqual([], machine.attributes("sensor.thermometer", {}))


class TestInputs(unittest.TestCase):
    def test_grouped_by_event_with_their_senders(self):
        found = {
            i.event: i
            for i in machine.inputs(
                _resources.brain_graph(), "simple light", "light"
            )
        }
        senders = schedule.senders(found["forced.On"].senders)
        named = {s["name"]: s for s in senders}
        self.assertEqual(
            "protocol trigger", named["simple light triggers"]["type"]
        )
        self.assertEqual("Cron", named["morning alarm"]["kind"])
        self.assertIn(
            {"label": "hour", "value": "7"}, named["morning alarm"]["details"]
        )

    def test_a_timer_shows_among_the_inputs_of_what_it_sends_to(self):
        names = {
            s["name"]
            for i in machine.inputs(
                _resources.brain_graph(), "outdoor curtain", "curtain.outdoor"
            )
            for s in schedule.senders(i.senders)
        }
        self.assertIn("close the curtain later", names)


class TestNow(unittest.TestCase):
    def test_since_and_why_from_the_record_that_entered_it(self):
        record = Record(
            id_at(NOW),
            NOW,
            PLAYER,
            WebUI(),
            "Off",
            "Sleepy Forced On",
            [],
            True,
            None,
            [],
            [],
            [],
        )
        found = machine.now("Sleepy Forced On", record, None)
        self.assertEqual((NOW, record.id), (found.since, found.why))

    def test_an_older_record_says_nothing(self):
        record = Record(
            id_at(NOW),
            NOW,
            PLAYER,
            WebUI(),
            "Sleepy Forced On",
            "Off",
            [],
            True,
            None,
            [],
            [],
            [],
        )
        found = machine.now("Sleepy Forced On", record, None)
        self.assertEqual((None, None), (found.since, found.why))


def url(name):
    return "/appliance/%s/details" % name.replace(" ", "%20")


class TestPage(AuthenticatedTestCase):
    async def page(self, name):
        response = await self.client.request("GET", url(name))
        self.assertEqual(200, response.status)
        return await response.text()

    async def test_every_section_of_a_sound_player(self):
        text = await self.page(PLAYER)
        for section in (
            'id="now"',
            'id="next"',
            'id="machine"',
            'id="attributes"',
            'id="inputs"',
            'id="outputs"',
            'id="history"',
            'id="events"',
        ):
            with self.subTest(section):
                self.assertIn(section, text)
        self.assertIn("stateDiagram-v2", text)
        self.assertIn("sleepy_volume", text)

    async def test_every_section_of_a_thermometer(self):
        text = await self.page("thermometer")
        for section in (
            'id="now"',
            'id="inputs"',
            'id="outputs"',
            'id="history"',
            'id="events"',
        ):
            with self.subTest(section):
                self.assertIn(section, text)
        # one state: no state machine to show
        self.assertNotIn('id="machine"', text)

    async def test_the_thermometer_shows_its_reading(self):
        now = datetime.datetime.now().timestamp()
        self.app.resources.feed.change(
            Record(
                id_at(now),
                now,
                "thermometer",
                ProtocolTrigger("thermometer triggers", "value", "knx"),
                "",
                "21.5 centigrade",
                [Event("sensor.event", "21.5", Outcome.STORED)],
                True,
                None,
                [],
                [],
                [],
            )
        )
        text = await self.page("thermometer")
        self.assertIn("21.5 centigrade", text)

    async def test_the_history_of_its_states_and_why(self):
        now = datetime.datetime.now().timestamp()
        record = Record(
            id_at(now),
            now,
            "simple light",
            WebUI(),
            "Off",
            "Forced On",
            [Event(FORCED + "On", None, Outcome.CHANGED)],
            True,
            None,
            [],
            [],
            [],
        )
        self.app.resources.feed.change(record)
        text = await self.page("simple light")
        history = text[text.index('id="history"') :]
        self.assertIn("/why/" + record.id, history)

    async def test_the_events_it_ignored_lately(self):
        now = datetime.datetime.now().timestamp()
        await self.app.resources.records.write(
            Record(
                id_at(now),
                now,
                "simple light",
                ProtocolTrigger("simple light triggers", "x", "knx"),
                "Off",
                "Off",
                [Event(FORCED + "Not", None, Outcome.IGNORED)],
                False,
                None,
                [],
                [],
                [],
            )
        )
        text = await self.page("simple light")
        self.assertIn("Ignored lately", text)
        self.assertIn('href="/event/forced.Not">forced.Not</a> arrived', text)

    async def test_the_old_history_page_goes_to_its_section(self):
        response = await self.client.request(
            "GET",
            "/appliance/simple%20light/history",
            allow_redirects=False,
        )
        self.assertEqual(301, response.status)
        self.assertTrue(
            response.headers["Location"].endswith("/details#history")
        )


if __name__ == "__main__":
    unittest.main()
