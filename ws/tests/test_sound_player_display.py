# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""Each sound player volume scale is shown, and editable, only in the states
that play it: volume_scale in Sleepy Forced On, fade_in.volume_scale in Fade
In and Greeting, fade_out.volume_scale in Fade Out."""

import unittest
from types import SimpleNamespace

import home
from ws.handler import event_mapper
from ws.handler.appliance.sound.player import Handler

event = home.appliance.sound.player.event
state = home.appliance.sound.player.state

# Each scale and the states that play it.
SCALES = [
    (event.volume_scale.Event(75), {state.forced.sleepy_on.State.VALUE}),
    (
        event.fade_in.volume_scale.Event(20),
        {state.fade_in.State.VALUE, state.greeting.State.VALUE},
    ),
    (event.fade_out.volume_scale.Event(45), {state.fade_out.State.VALUE}),
]
SCALED_STATES = set().union(*(states for _, states in SCALES))


def _appliance(value):
    return SimpleNamespace(
        state=SimpleNamespace(VALUE=value), forced_enum=event.forced.Event
    )


class TestSoundPlayerVolumeScaleDisplay(unittest.TestCase):
    def setUp(self):
        self.handler = Handler(None)

    def test_each_scale_has_an_event_handler(self):
        for scale, _ in SCALES:
            self.assertIn((None, type(scale)), event_mapper)

    def test_each_state_shows_only_its_own_scale(self):
        for value in SCALED_STATES:
            appliance = _appliance(value)
            for scale, states in SCALES:
                self.assertEqual(
                    self.handler.is_displayed(appliance, scale),
                    value in states,
                    f"{type(scale).__module__} in {value}",
                )

    def test_other_states_show_no_scale(self):
        for value in (
            state.off.State.VALUE,
            state.forced.on.State.VALUE,
            state.forced.off.State.VALUE,
            state.forced.circadian_rhythm.State.VALUE,
        ):
            for scale, _ in SCALES:
                self.assertFalse(
                    self.handler.is_displayed(_appliance(value), scale)
                )

    def test_fade_out_shows_its_volume_and_playlist(self):
        appliance = _appliance(state.fade_out.State.VALUE)
        self.assertTrue(
            self.handler.is_displayed(
                appliance, event.fade_out.volume.Event(20)
            )
        )
        self.assertTrue(
            self.handler.is_displayed(
                appliance, event.fade_out.playlist.Event("Fade out")
            )
        )
        self.assertFalse(
            self.handler.is_displayed(
                appliance, event.fade_in.volume.Event(30)
            )
        )


class TestSoundPlayerGreetingDisplay(unittest.TestCase):
    """Greeting ramps from the fade in volume to the regular volume: both
    are shown, with the scale and the regular playlist."""

    def setUp(self):
        self.handler = Handler(None)
        self.greeting = _appliance(state.greeting.State.VALUE)

    def test_it_shows_both_ends_of_the_ramp_and_the_playlist(self):
        for shown in (
            event.fade_in.volume.Event(30),
            event.volume.Event(35),
            event.fade_in.volume_scale.Event(40),
            event.playlist.Event("Radio"),
            home.event.elapsed.Event.Off,
        ):
            self.assertTrue(
                self.handler.is_displayed(self.greeting, shown), shown
            )

    def test_it_hides_the_other_states_values(self):
        for hidden in (
            event.fade_in.playlist.Event("Fade In"),
            event.sleepy_volume.Event(10),
            event.volume_scale.Event(75),
            event.fade_out.volume.Event(20),
        ):
            self.assertFalse(
                self.handler.is_displayed(self.greeting, hidden), hidden
            )

    def test_the_greeting_event_is_shown_and_editable_in_every_state(self):
        self.assertIn((None, event.greeting.Event), event_mapper)
        for value in (
            state.off.State.VALUE,
            state.fade_in.State.VALUE,
            state.greeting.State.VALUE,
            state.forced.on.State.VALUE,
        ):
            self.assertTrue(
                self.handler.is_displayed(
                    _appliance(value), event.greeting.Event.On
                ),
                value,
            )

    def test_label_and_icon(self):
        self.assertEqual(self.handler.get_label(self.greeting), "Greeting")
        self.assertEqual(
            self.handler.get_icon(self.greeting), "ti ti-mood-happy"
        )


if __name__ == "__main__":
    unittest.main()
