"""The schedules the details page shows for an appliance: their kind and
detail entries, read from the brain's graph (:mod:`home.explain.flow`).

The test configuration (``ws/tests/project``) schedules one scheduler
trigger of every type for the "lights" group, whose performers include the
"zone light"'s (``shared/details.yaml``).
"""

import datetime
import unittest

import home
from home.configuration.resource import Schedule, Source, Tagged
from home.explain import flow
from home.scheduler.delivery import Delivery, When

from ws.handler import schedule
from ws.handler.details import Handler
from ws.tests.testcase import Resources


def setUpModule():  # noqa: N802
    global _entries, _reactive
    resources = Resources(None, None, "ws", "brain")
    handler = Handler(resources)
    (zone_light,) = [
        a
        for collection in resources.appliances.values()
        for a in collection
        if a.name == "zone light"
    ]
    reactive, scheduled = handler.get_scheduler_triggers(zone_light)
    _reactive = [e["name"] for e in reactive]
    _entries = {e["name"]: e for e in reactive + scheduled}


SUN = [("Elevation", "280 m"), ("Latitude", "45.2"), ("Longitude", "13.2")]
POSITION = (
    "Position",
    "bottom_altitude: 10, max_azimuth: 160, min_azimuth: 10, upper_altitude: 90",
)

# Each schedule: its kind, and its details in order.
EXPECTED = {
    "sunrise": ("Sunrise", SUN),
    "sunset": ("Sunset", SUN),
    "sunhit south windows": ("Sunhit", SUN + [POSITION]),
    "sunleft south windows": ("Sun Left", SUN + [POSITION]),
    "civil twilight sunrise": ("Civil Sunrise", SUN),
    "civil twilight sunset": ("Civil Sunset", SUN),
    "astronomical twilight sunrise": ("Astronomical Sunrise", SUN),
    "astronomical twilight sunset": ("Astronomical Sunset", SUN),
    "morning alarm": ("Cron", [("hour", "7"), ("minute", "30")]),
    "temperature check": ("Interval", [("minutes", "10")]),
    "circadian rhythm": ("Circadian", []),
    "scheduled event": ("Date", [("Run date", "2099-01-01 07:30:00")]),
    "entering on": ("Entering State", [("State", "On")]),
    "exiting on": ("Exiting State", [("State", "On")]),
    "auto off after 30 min": (
        "Entering State (delayed)",
        [
            ("Timeout", "1800 s"),
            ("State", "On"),
            ("Cancelled", "if the appliance leaves the state first"),
        ],
    ),
    "confirm off after 5 min": (
        "Exiting State (delayed)",
        [
            ("Timeout", "300 s"),
            ("State", "On"),
            ("Cancelled", "if the appliance enters the state again first"),
        ],
    ),
    "auto off after state duration": (
        "Entering State (delayed by state duration)",
        [
            ("State", "On"),
            ("Timeout", "from state duration"),
            ("Cancelled", "if the appliance leaves the state first"),
        ],
    ),
    "disable forced off on entry": (
        "Entering State (disable events)",
        [("State", "On")],
    ),
    "re-enable forced off after grace": (
        "Entering State (re-enable events, delayed)",
        [("Timeout", "5 s"), ("State", "On")],
    ),
    "condition": (
        "Protocol",
        [("Triggered by performer", "simple light triggers")],
    ),
    "reacts to sensor": (
        "Protocol",
        [("Triggered by performer", "zone light triggers")],
    ),
    "delayed condition": (
        "Protocol Delay",
        [
            ("Triggered by performer", "presence light triggers"),
            ("Timeout", "30 s"),
        ],
    ),
    "delayed off": (
        "Protocol Delay (own events)",
        [
            ("Triggered by performer", "presence light triggers"),
            ("Timeout", "60 s"),
        ],
    ),
    "off unless switched on again": (
        "Protocol Delay (cancellable)",
        [
            ("Triggered by performer", "simple light triggers"),
            ("Cancelled by performer", "presence light triggers"),
            ("Timeout", "90 s"),
        ],
    ),
    "cycle mode": (
        "Protocol Enum",
        [
            ("Triggered by performer", "hue light trigger"),
            ("Direction", "next"),
            ("Selected", "home.event.user.Event.A"),
        ],
    ),
    "temp high": (
        "Protocol Mean >",
        [
            ("Triggered by performer", "sun brightness trigger"),
            ("Threshold", "25"),
            ("Samples", "10"),
            ("Timeout", "60 s"),
        ],
    ),
    "temp low": (
        "Protocol Mean <",
        [
            ("Triggered by performer", "sun brightness trigger"),
            ("Threshold", "18"),
            ("Samples", "10"),
            ("Timeout", "60 s"),
        ],
    ),
    "temp comfortable": (
        "Protocol Mean ↔",
        [
            ("Triggered by performer", "sun brightness trigger"),
            ("Max", "25"),
            ("Min", "18"),
            ("Samples", "10"),
            ("Timeout", "60 s"),
        ],
    ),
    "and condition": (
        "Protocol Multi",
        [
            ("Triggered by (A+)", "motion detected trigger"),
            ("Reset by (A-)", "no motion trigger"),
            ("Triggered by (B+)", "is raining trigger"),
            ("Reset by (B-)", "is not raining trigger"),
        ],
    ),
    "timed off": (
        "Protocol Timer",
        [
            ("Triggered by performer", "dimmerable light triggers"),
            ("Timeout", "120 s"),
        ],
    ),
    "close the curtain later": (
        "Protocol Timer",
        [
            ("Triggered by performer", "zone light triggers"),
            ("Timeout", "60 s"),
        ],
    ),
    "will rain tomorrow": (
        "Rain On",
        [
            ("Probability", "60"),
            ("url", "http://www.osmer.fvg.it/rss.php?ln=&id=7"),
            ("Zone", "4"),
        ],
    ),
    "will not rain tomorrow": (
        "Rain Off",
        [
            ("Probability", "60"),
            ("url", "http://www.osmer.fvg.it/rss.php?ln=&id=7"),
            ("Zone", "4"),
        ],
    ),
}


class TestEverySchedule(unittest.TestCase):
    def test_every_schedule_has_one_entry(self):
        self.assertEqual(sorted(EXPECTED), sorted(_entries))

    def test_kind_and_details(self):
        for name, (kind, details) in EXPECTED.items():
            with self.subTest(name):
                entry = _entries[name]
                self.assertEqual(kind, entry["kind"])
                self.assertEqual(
                    details,
                    [(d["label"], d["value"]) for d in entry["details"]],
                )

    def test_each_entry_keeps_its_scheduler_trigger(self):
        # the history page asks it when it could have fired
        for name, entry in _entries.items():
            with self.subTest(name):
                self.assertIsNotNone(entry["_trigger"])

    def test_schedules_reacting_to_the_appliance_come_first(self):
        self.assertIn("entering on", _reactive)
        self.assertIn("reacts to sensor", _reactive)
        self.assertNotIn("morning alarm", _reactive)


FORCED = "home.appliance.light.event.forced.event.Event."


class TestDeliveriesMerged(unittest.TestCase):
    def test_a_schedule_built_per_protocol_trigger_sends_both_events(self):
        # one scheduler trigger for each of the performer's two triggers
        self.assertEqual(
            [FORCED + "On", FORCED + "Off"],
            _entries["reacts to sensor"]["events"],
        )

    def test_a_timer_sends_its_later_events_too(self):
        self.assertIn(FORCED + "Off", _entries["timed off"]["events"])


class TestEventStrings(unittest.TestCase):
    def test_an_enum_event(self):
        on = home.appliance.light.event.forced.Event.On
        self.assertEqual(FORCED + "On", schedule.event_str(on))
        self.assertEqual(schedule.event_str(on), schedule.event_display(on))

    def test_an_event_with_a_value(self):
        volume = home.appliance.sound.player.event.volume.Event(15)
        self.assertEqual(
            "home.appliance.sound.player.event.volume.Event (Volume: 15%)",
            schedule.event_display(volume),
        )


class TestWrittenValue(unittest.TestCase):
    def test_values(self):
        for value, expected in (
            (1800.0, "1800"),
            (7, "7"),
            ("On", "On"),
            (["a", "b"], "a, b"),
            ({"x": 1.5}, "x: 1.5"),
            (Tagged("home.event.user.Event.A", ""), "home.event.user.Event.A"),
            (Tagged("Position", {"min": 10.0}), "min: 10"),
            (datetime.datetime(2099, 1, 1, 7, 30), "2099-01-01 07:30:00"),
        ):
            with self.subTest(value):
                self.assertEqual(expected, schedule.written_value(value))


class TestTimingDetails(unittest.TestCase):
    def test_an_unknown_field_shows_its_name(self):
        fade = Schedule(
            "fade",
            "state.entering.delay",
            [],
            [],
            {"steps": 3},
            Source("f", 1),
        )
        timing = flow.ScheduleSending(fade, "p", Delivery(())).timing()
        self.assertEqual(
            [{"label": "steps", "value": "3"}],
            schedule.timing_details(timing),
        )

    def test_a_delivery_cancelled_on_entering_again(self):
        fade = Schedule(
            "fade", "state.exiting.delay", [], [], {}, Source("f", 1)
        )
        timing = flow.ScheduleSending(
            fade,
            "p",
            Delivery(
                (),
                When.EXITING,
                state="On",
                after=8,
                cancelled_when=When.ENTERING,
            ),
        ).timing()
        self.assertEqual(
            [
                {
                    "label": "Cancelled",
                    "value": "if the appliance enters the state again first",
                }
            ],
            schedule.timing_details(timing),
        )


if __name__ == "__main__":
    unittest.main()
