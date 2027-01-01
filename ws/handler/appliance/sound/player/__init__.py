# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home
from ws.handler.appliance.light.indoor.dimmerable import Handler as Parent

state = home.appliance.sound.player.state
player_event = home.appliance.sound.player.event
circadian_rhythm = player_event.forced.circadian_rhythm


class Handler(Parent):

    KLASS = home.appliance.sound.player.Appliance
    # The playlist, volume and volume scale each state plays.
    VALUES = {
        state.forced.on.State.VALUE: (
            player_event.playlist.Event,
            player_event.volume.Event,
        ),
        state.forced.sleepy_on.State.VALUE: (
            player_event.playlist.Event,
            player_event.sleepy_volume.Event,
            player_event.volume_scale.Event,
        ),
        state.forced.circadian_rhythm.State.VALUE: (
            player_event.volume.Event,
            circadian_rhythm.playlist_a.Event,
            circadian_rhythm.playlist_b.Event,
            circadian_rhythm.playlist_c.Event,
        ),
        state.fade_in.State.VALUE: (
            player_event.fade_in.playlist.Event,
            player_event.fade_in.volume.Event,
            player_event.fade_in.volume_scale.Event,
        ),
        # Ramps from the fade in volume to the regular volume as the fade
        # in volume scale goes from 0 to 100.
        state.greeting.State.VALUE: (
            player_event.playlist.Event,
            player_event.fade_in.volume.Event,
            player_event.volume.Event,
            player_event.fade_in.volume_scale.Event,
        ),
        state.fade_out.State.VALUE: (
            player_event.fade_out.playlist.Event,
            player_event.fade_out.volume.Event,
            player_event.fade_out.volume_scale.Event,
        ),
    }
    # The shuffle each state plays; Off and Forced Off play nothing.
    SHUFFLES = {
        state.forced.on.State.VALUE: player_event.shuffle.Event,
        state.greeting.State.VALUE: player_event.shuffle.Event,
        state.forced.sleepy_on.State.VALUE: player_event.sleepy_shuffle.Event,
        state.forced.circadian_rhythm.State.VALUE: circadian_rhythm.shuffle.Event,
        state.fade_in.State.VALUE: player_event.fade_in.shuffle.Event,
        state.fade_out.State.VALUE: player_event.fade_out.shuffle.Event,
    }
    LABEL_FADE_IN = "Fade In"
    LABEL_FADE_OUT = "Fade Out"
    LABEL_GREETING = "Greeting"
    ICON_GREETING = "ti ti-mood-happy"
    ICON_FADE_IN = "ti ti-volume"
    ICON_FADE_OUT = "ti ti-volume-off"
    ICON_SLEEPY_FORCED_ON = "ti ti-moon"
    LABEL_SLEEPY_FORCED_ON = "Sleepy Forced On"
    ICON_OFF = "ti ti-player-stop-filled"

    def get_label(self, appliance):
        if (
            appliance.state.VALUE
            == home.appliance.sound.player.state.off.State.VALUE
        ):
            return self.LABEL_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.sound.player.state.fade_in.State.VALUE
        ):
            return self.LABEL_FADE_IN
        elif (
            appliance.state.VALUE
            == home.appliance.sound.player.state.fade_out.State.VALUE
        ):
            return self.LABEL_FADE_OUT
        elif appliance.state.VALUE == state.greeting.State.VALUE:
            return self.LABEL_GREETING
        elif (
            appliance.state.VALUE
            == home.appliance.sound.player.state.forced.on.State.VALUE
        ):
            return self.LABEL_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.sound.player.state.forced.circadian_rhythm.State.VALUE
        ):
            return self.LABEL_FORCED_CIRCADIAN_RHYTHM
        elif (
            appliance.state.VALUE
            == home.appliance.sound.player.state.forced.sleepy_on.State.VALUE
        ):
            return self.LABEL_SLEEPY_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.sound.player.state.forced.off.State.VALUE
        ):
            return self.LABEL_FORCED_OFF

    def get_icon(self, appliance):
        if (
            appliance.state.VALUE
            == home.appliance.sound.player.state.off.State.VALUE
        ):
            return self.ICON_OFF
        elif (
            appliance.state.VALUE
            == home.appliance.sound.player.state.fade_in.State.VALUE
        ):
            return self.ICON_FADE_IN
        elif (
            appliance.state.VALUE
            == home.appliance.sound.player.state.fade_out.State.VALUE
        ):
            return self.ICON_FADE_OUT
        elif appliance.state.VALUE == state.greeting.State.VALUE:
            return self.ICON_GREETING
        elif (
            appliance.state.VALUE
            == home.appliance.sound.player.state.forced.on.State.VALUE
        ):
            return self.ICON_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.sound.player.state.forced.circadian_rhythm.State.VALUE
        ):
            return self.ICON_FORCED_CIRCADIAN_RHYTHM
        elif (
            appliance.state.VALUE
            == home.appliance.sound.player.state.forced.sleepy_on.State.VALUE
        ):
            return self.ICON_SLEEPY_FORCED_ON
        elif (
            appliance.state.VALUE
            == home.appliance.sound.player.state.forced.off.State.VALUE
        ):
            return self.ICON_FORCED_OFF

    def is_enum_displayed(self, appliance, event):
        if isinstance(
            event,
            (
                home.event.presence.Event,
                home.event.sleepiness.Event,
                player_event.greeting.Event,
                appliance.forced_enum,
            ),
        ):
            return True
        if isinstance(event, home.event.user.Event):
            return (
                appliance.state.VALUE
                == state.forced.circadian_rhythm.State.VALUE
            )
        if isinstance(event, player_event.repeat.Event):
            return appliance.state.VALUE in self.SHUFFLES
        if type(event) in set(self.SHUFFLES.values()):
            return type(event) is self.SHUFFLES.get(appliance.state.VALUE)
        if isinstance(event, home.event.elapsed.Event):
            return appliance.state.VALUE in (
                state.fade_in.State.VALUE,
                state.fade_out.State.VALUE,
                state.greeting.State.VALUE,
            )
        return False
