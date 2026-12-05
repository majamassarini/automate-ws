import home
from ws.handler.appliance.light.zone.home_event_presence import (
    Handler as Parent,
)


class Handler(Parent):

    APPLIANCE_KLASS = home.appliance.light.zone.hue.Appliance
