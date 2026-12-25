# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""A zone hue light shows the zone events in every state, and the brightness,
hue, saturation and temperature only of the state that uses them: the
circadian ones in On, the user's in Forced On, the alarm ones in Alarmed
On."""

import unittest
from types import SimpleNamespace

import home
from ws.handler import appliance_mapper, event_mapper
from ws.handler.appliance.light.zone.hue import Handler

event = home.appliance.light.event
state = home.appliance.light.zone.hue.state
FORCED = home.appliance.light.indoor.dimmerable.event.forced.Event

VALUES = {
    state.on.State.VALUE: [
        event.circadian_rhythm.brightness.Event(40),
        event.circadian_rhythm.hue.Event(40),
        event.circadian_rhythm.saturation.Event(40),
        event.circadian_rhythm.temperature.Event(2700),
    ],
    state.forced.on.State.VALUE: [
        event.brightness.Event(60),
        event.hue.Event(60),
        event.saturation.Event(60),
        event.temperature.Event(4000),
    ],
    state.alarmed.on.State.VALUE: [
        event.alarm.brightness.Event(100),
        event.alarm.hue.Event(0),
        event.alarm.saturation.Event(100),
    ],
}


def _appliance(value):
    return SimpleNamespace(
        state=SimpleNamespace(VALUE=value), forced_enum=FORCED
    )


class TestZoneHueLightDisplay(unittest.TestCase):
    def setUp(self):
        self.handler = Handler(None)

    def test_the_appliance_has_its_own_handler(self):
        self.assertIs(
            appliance_mapper[home.appliance.light.zone.hue.Appliance], Handler
        )

    def test_each_value_has_an_event_handler(self):
        for values in VALUES.values():
            for value in values:
                self.assertIn((None, type(value)), event_mapper)

    def test_presence_reads_as_someone_in_the_zone(self):
        self.assertIn(
            (
                home.appliance.light.zone.hue.Appliance,
                home.event.presence.Event,
            ),
            event_mapper,
        )

    def test_each_state_shows_only_its_own_values(self):
        for value in VALUES:
            appliance = _appliance(value)
            for owner, values in VALUES.items():
                for shown in values:
                    self.assertEqual(
                        self.handler.is_displayed(appliance, shown),
                        owner == value,
                        f"{shown} in {value}",
                    )

    def test_the_off_states_show_no_values(self):
        for value in (
            state.off.State.VALUE,
            state.forced.off.State.VALUE,
            state.alarmed.off.State.VALUE,
        ):
            appliance = _appliance(value)
            for values in VALUES.values():
                for shown in values:
                    self.assertFalse(
                        self.handler.is_displayed(appliance, shown)
                    )

    def test_the_zone_events_are_always_shown(self):
        for value in list(VALUES) + [state.off.State.VALUE]:
            appliance = _appliance(value)
            for shown in (
                home.event.presence.Event.On,
                home.event.courtesy.Event.On,
                home.event.alarm.armed.Event.On,
                home.event.sun.brightness.Event.DeepDark,
                home.event.toggle.Event.On,
                FORCED.On,
            ):
                self.assertTrue(self.handler.is_displayed(appliance, shown))

    def test_labels_follow_the_zone_states(self):
        self.assertEqual(
            self.handler.get_label(_appliance(state.alarmed.on.State.VALUE)),
            "Alarmed On",
        )
        self.assertEqual(
            self.handler.get_label(_appliance(state.forced.on.State.VALUE)),
            "Forced On",
        )
