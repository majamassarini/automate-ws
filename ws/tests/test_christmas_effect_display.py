# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""A Christmas socket whose lights play an effect shows the effects' names in
On and Forced On, the states that play one, and none in Off or Forced Off.
The season and fog events have their own handlers."""

import unittest
from types import SimpleNamespace

import home
from ws.handler import appliance_mapper, event_mapper
from ws.handler.appliance.socket.presence.christmas_effect import Handler

TYPE = home.appliance.socket.presence.christmas.effect
effect = TYPE.event.effect
NAMES = [
    effect.clear.Event("clear"),
    effect.fog.Event("fog"),
    effect.rain.Event("rain"),
    effect.christmas.Event("christmas"),
    effect.new_year.Event("new year"),
    effect.epiphany.Event("epiphany"),
]


def _appliance(value):
    return SimpleNamespace(state=SimpleNamespace(VALUE=value))


class TestChristmasEffectDisplay(unittest.TestCase):
    def setUp(self):
        self.handler = Handler(None)

    def test_the_appliance_has_its_own_handler(self):
        self.assertIs(appliance_mapper[TYPE.Appliance], Handler)

    def test_each_event_has_a_handler(self):
        for event in NAMES + [
            home.event.fog.Event.On,
            home.event.holiday.season.Event.Time,
        ]:
            self.assertIn((None, type(event)), event_mapper)

    def test_the_states_playing_an_effect_show_the_names(self):
        for state in (TYPE.state.on.State, TYPE.state.forced.on.State):
            for name in NAMES:
                self.assertTrue(
                    self.handler.is_displayed(_appliance(state.VALUE), name)
                )

    def test_the_off_states_show_no_name(self):
        for state in (TYPE.state.off.State, TYPE.state.forced.off.State):
            for name in NAMES:
                self.assertFalse(
                    self.handler.is_displayed(_appliance(state.VALUE), name)
                )

    def test_the_labels_and_icons_are_the_christmas_sockets(self):
        for state in (
            TYPE.state.on.State,
            TYPE.state.off.State,
            TYPE.state.forced.on.State,
            TYPE.state.forced.off.State,
        ):
            appliance = _appliance(state.VALUE)
            self.assertEqual(self.handler.get_label(appliance), state.VALUE)
            self.assertIsNotNone(self.handler.get_icon(appliance))
