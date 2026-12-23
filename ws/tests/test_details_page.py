"""Tests for the details-page data layer beyond trigger kind/details.

Covers:
- get_performers: the appliance's performers, from the configuration
- get_group_of_performers: the groups they join, with all their performers
- reactive vs scheduled: what reacts to the appliance, from the configuration
- Trigger-entry structure: name, kind, performers, events, event_displays fields
- Performer classification: trigger_performers vs command_performers
"""

import unittest

import home.appliance.light

from ws.handler.details import Handler
from ws.tests.testcase import Resources


def _appliance(name):
    for collection in _resources.appliances.values():
        for appliance in collection:
            if appliance.name == name:
                return appliance
    raise KeyError(name)


def setUpModule():  # noqa: N802
    global _resources, _handler, _entries, _zone_light, _reactive, _scheduled
    _resources = Resources(None, None, "ws", "brain")
    _handler = Handler(_resources)
    _zone_light = _appliance("zone light")
    _reactive, _scheduled = _handler.get_scheduler_triggers(_zone_light)
    _entries = {e["name"]: e for e in _reactive + _scheduled}


# ---------------------------------------------------------------------------
# get_performers
# ---------------------------------------------------------------------------


class TestGetPerformers(unittest.TestCase):

    def test_zone_light_performers(self):
        self.assertEqual(
            ["zone light triggers", "zone light commands"],
            [p.name for p in _handler.get_performers(_zone_light)],
        )

    def test_they_are_the_brain_performers(self):
        for performer in _handler.get_performers(_zone_light):
            self.assertIs(
                _resources.brain_performer(performer.name), performer
            )
            self.assertEqual(performer.appliance.name, "zone light")

    def test_unknown_appliance_returns_empty(self):
        dummy = home.appliance.light.Appliance("nonexistent", [])
        self.assertEqual(_handler.get_performers(dummy), [])
        self.assertEqual(_handler.get_group_of_performers(dummy), ({}, set()))
        self.assertEqual(_handler.get_scheduler_triggers(dummy), ([], []))


# ---------------------------------------------------------------------------
# get_group_of_performers
# ---------------------------------------------------------------------------


class TestGetGroupOfPerformers(unittest.TestCase):

    def setUp(self):
        groups, all_group = _handler.get_group_of_performers(_zone_light)
        self._groups = groups
        self._all_group = all_group

    def test_only_the_lights_group(self):
        self.assertEqual(["lights"], list(self._groups))

    def test_lights_group_has_five_performers(self):
        self.assertEqual(
            [
                "dimmerable light commands",
                "hue light lifx commands",
                "presence light commands",
                "simple light commands",
                "zone light commands",
            ],
            sorted(p.name for p in self._groups["lights"]),
        )

    def test_all_group_performers_contains_full_lights_group(self):
        self.assertEqual(set(self._groups["lights"]), self._all_group)


# ---------------------------------------------------------------------------
# reactive vs scheduled
# ---------------------------------------------------------------------------


class TestReactive(unittest.TestCase):
    """A schedule reacts to the appliance when it is a state trigger, or
    when the appliance's performers' protocol triggers start it."""

    def _names(self, entries):
        return {e["name"] for e in entries}

    def test_state_triggers_react(self):
        for name in (
            "entering on",
            "exiting on",
            "auto off after 30 min",
            "confirm off after 5 min",
            "auto off after state duration",
            "disable forced off on entry",
            "re-enable forced off after grace",
        ):
            with self.subTest(name=name):
                self.assertIn(name, self._names(_reactive))

    def test_started_by_its_own_performer(self):
        self.assertIn("reacts to sensor", self._names(_reactive))
        self.assertIn("close the curtain later", self._names(_reactive))

    def test_started_by_another_performer(self):
        self.assertIn("condition", self._names(_scheduled))
        self.assertNotIn("condition", self._names(_reactive))

    def test_time_and_weather_are_scheduled(self):
        for name in (
            "sunrise",
            "morning alarm",
            "temperature check",
            "will rain tomorrow",
        ):
            with self.subTest(name=name):
                self.assertIn(name, self._names(_scheduled))

    def test_entries_list_the_zone_lights_performers_they_reach(self):
        self.assertEqual(
            {"zone light commands"},
            {p for e in _reactive + _scheduled for p in e["performers"]},
        )


class TestLaterEvents(unittest.TestCase):
    """A protocol.timer sends its later events to its "to performers"."""

    def test_the_curtain_shows_the_timer(self):
        reactive, scheduled = _handler.get_scheduler_triggers(
            _appliance("outdoor curtain")
        )
        timers = [
            e for e in scheduled if e["name"] == "close the curtain later"
        ]
        self.assertTrue(timers)
        for entry in timers:
            self.assertEqual(["outdoor curtain commands"], entry["performers"])
        self.assertNotIn(
            "close the curtain later", {e["name"] for e in reactive}
        )


# ---------------------------------------------------------------------------
# Trigger-entry structure
# ---------------------------------------------------------------------------


class TestTriggerEntryStructure(unittest.TestCase):

    REQUIRED_KEYS = {
        "name",
        "kind",
        "performers",
        "events",
        "event_displays",
        "details",
    }

    def _check_entry(self, name):
        entry = _entries[name]
        for key in self.REQUIRED_KEYS:
            self.assertIn(key, entry, f"key '{key}' missing in '{name}' entry")

    def test_sunrise_has_all_keys(self):
        self._check_entry("sunrise")

    def test_condition_has_all_keys(self):
        self._check_entry("condition")

    def test_entering_on_has_all_keys(self):
        self._check_entry("entering on")

    def test_name_matches_trigger_name(self):
        for name in ("sunrise", "condition", "entering on", "morning alarm"):
            with self.subTest(name=name):
                self.assertEqual(_entries[name]["name"], name)

    def test_performers_field_contains_zone_light(self):
        # Every trigger found for zone light should list it in 'performers'
        for name, entry in _entries.items():
            with self.subTest(name=name):
                self.assertEqual(["zone light commands"], entry["performers"])

    def test_kind_is_non_empty_string(self):
        for name, entry in _entries.items():
            with self.subTest(name=name):
                self.assertIsInstance(entry["kind"], str)
                self.assertTrue(entry["kind"])

    def test_events_is_list(self):
        for name, entry in _entries.items():
            with self.subTest(name=name):
                self.assertIsInstance(entry["events"], list)

    def test_event_displays_is_list(self):
        for name, entry in _entries.items():
            with self.subTest(name=name):
                self.assertIsInstance(entry["event_displays"], list)

    def test_events_and_displays_have_same_length(self):
        for name, entry in _entries.items():
            with self.subTest(name=name):
                self.assertEqual(
                    len(entry["events"]), len(entry["event_displays"])
                )

    def test_details_is_list(self):
        for name, entry in _entries.items():
            with self.subTest(name=name):
                self.assertIsInstance(entry["details"], list)

    def test_each_detail_has_label_and_value(self):
        for name, entry in _entries.items():
            for detail in entry["details"]:
                with self.subTest(trigger=name, label=detail.get("label")):
                    self.assertIn("label", detail)
                    self.assertIn("value", detail)


# ---------------------------------------------------------------------------
# Performer classification (trigger_performers vs command_performers)
# ---------------------------------------------------------------------------


class TestPerformerClassification(unittest.TestCase):

    def test_zone_light_has_one_trigger_performer(self):
        performers = _handler.get_performers(_zone_light)
        self.assertEqual(
            ["zone light triggers"], [p.name for p in performers if p.triggers]
        )

    def test_zone_light_has_one_command_performer(self):
        performers = _handler.get_performers(_zone_light)
        self.assertEqual(
            ["zone light commands"], [p.name for p in performers if p.commands]
        )


if __name__ == "__main__":
    unittest.main()
