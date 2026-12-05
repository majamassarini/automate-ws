import home
from ws.handler.appliance.light.zone import Handler as Parent

light_event = home.appliance.light.event
state = home.appliance.light.zone.hue.state

# The brightness, hue, saturation and temperature each state uses.
VALUES = {
    state.on.State.VALUE: (
        light_event.circadian_rhythm.brightness.Event,
        light_event.circadian_rhythm.hue.Event,
        light_event.circadian_rhythm.saturation.Event,
        light_event.circadian_rhythm.temperature.Event,
    ),
    state.forced.on.State.VALUE: (
        light_event.brightness.Event,
        light_event.hue.Event,
        light_event.saturation.Event,
        light_event.temperature.Event,
    ),
    state.alarmed.on.State.VALUE: (
        light_event.alarm.brightness.Event,
        light_event.alarm.hue.Event,
        light_event.alarm.saturation.Event,
    ),
}


class Handler(Parent):
    """A zone light with brightness and colour: it shows the zone events
    and the brightness, hue, saturation and temperature of its state."""

    KLASS = home.appliance.light.zone.hue.Appliance

    def is_displayed(self, appliance, event):
        if isinstance(
            event,
            (
                home.event.presence.Event,
                home.event.courtesy.Event,
                home.event.alarm.armed.Event,
                home.event.sun.brightness.Event,
                home.event.toggle.Event,
                appliance.forced_enum,
            ),
        ):
            return True
        return type(event) in VALUES.get(appliance.state.VALUE, ())


from ws.handler.appliance.light.zone.hue import home_event_presence
