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


# Each shuffle and the states that play it.
SHUFFLES = [
    (
        event.shuffle.Event.On,
        {state.forced.on.State.VALUE, state.greeting.State.VALUE},
    ),
    (event.sleepy_shuffle.Event.On, {state.forced.sleepy_on.State.VALUE}),
    (
        event.forced.circadian_rhythm.shuffle.Event.On,
        {state.forced.circadian_rhythm.State.VALUE},
    ),
    (event.fade_in.shuffle.Event.On, {state.fade_in.State.VALUE}),
    (event.fade_out.shuffle.Event.On, {state.fade_out.State.VALUE}),
]
PLAYING_STATES = set().union(*(states for _, states in SHUFFLES))
SILENT_STATES = (state.off.State.VALUE, state.forced.off.State.VALUE)


class TestSoundPlayerShuffleAndRepeatDisplay(unittest.TestCase):
    """Each state shows only the shuffle it plays, and the repeat while it
    plays; Off and Forced Off show neither."""

    def setUp(self):
        self.handler = Handler(None)

    def test_each_shuffle_and_the_repeat_have_an_event_handler(self):
        for shuffle, _ in SHUFFLES:
            self.assertIn((None, type(shuffle)), event_mapper)
        self.assertIn((None, event.repeat.Event), event_mapper)

    def test_each_state_shows_only_its_own_shuffle(self):
        for value in PLAYING_STATES | set(SILENT_STATES):
            for shuffle, states in SHUFFLES:
                self.assertEqual(
                    self.handler.is_displayed(_appliance(value), shuffle),
                    value in states,
                    f"{type(shuffle).__module__} in {value}",
                )

    def test_the_repeat_is_shown_while_playing(self):
        for value in PLAYING_STATES | set(SILENT_STATES):
            self.assertEqual(
                self.handler.is_displayed(
                    _appliance(value), event.repeat.Event.All
                ),
                value in PLAYING_STATES,
                value,
            )

    def test_labels_and_icons(self):
        shuffle = event_mapper[(None, event.fade_in.shuffle.Event)](None)
        self.assertEqual(
            shuffle.get(event.fade_in.shuffle.Event.On).value, "yes"
        )
        self.assertEqual(
            shuffle.get_icon(event.fade_in.shuffle.Event.Off),
            "ti ti-list-numbers",
        )
        repeat = event_mapper[(None, event.repeat.Event)](None)
        self.assertEqual(repeat.get(event.repeat.Event.One).value, "the track")
        self.assertEqual(
            repeat.get_icon(event.repeat.Event.Off), "ti ti-repeat-off"
        )


if __name__ == "__main__":
    unittest.main()
