# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

from typing import ClassVar, Dict, Tuple

import home


class StateValues:
    """Shows each value event (a brightness, a volume, a setpoint…) only in
    the states that drive the device with it.

    VALUES maps a state VALUE to the classes of the value events that state
    uses. Classes are compared exactly, because value events subclass each
    other (a circadian brightness is a brightness). A state that isn't
    listed, such as Off, shows no value.

    Enum events (presence, forced, sleepiness…) are left to
    is_enum_displayed."""

    VALUES: ClassVar[Dict[str, Tuple[type, ...]]] = {}

    def is_displayed(self, appliance, event):
        if isinstance(event, home.event.Enum):
            return self.is_enum_displayed(appliance, event)
        return type(event) in self.VALUES.get(appliance.state.VALUE, ())

    def is_enum_displayed(self, appliance, event):
        return True
