# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import home
from ws.handler.appliance.customization import Handler as Parent


class Handler(Parent):

    KLASS = home.appliance.sensor.thermometer.Appliance

    def get_icon(self, appliance):
        return None


from ws.handler.appliance.sensor.thermometer import float
