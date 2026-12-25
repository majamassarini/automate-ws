# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""Rules every appliance handler follows, checked on every appliance type and
every state automate-home defines:

- each state has its own label and icon (not the generic fallback's);
- a state that exists in several appliances (Forced On, Forced Off, …) has
  the same icon in all of them;
- Off states show no value (brightness, volume, duration, setpoint…);
- every value an appliance stores is shown in at least one state, so it can
  be seen and changed."""

import importlib
import inspect
import pkgutil
import unittest
from types import SimpleNamespace

import home
from ws.handler import appliance_mapper
from ws.handler.appliance.customization import Handler as Fallback
from ws.handler.appliance.state_values import StateValues

SHARED_ICONS = {
    "Forced On": "ti ti-arrow-big-up",
    "Forced Off": "ti ti-arrow-big-down",
    "Forced Circadian Rhythm": "ti ti-rotate-clockwise",
    "Forced Lux Balancing": "ti ti-brightness-auto",
    "Forced Show": "ti ti-sparkles",
    "Alarmed On": "ti ti-bell-ringing",
    "Alarmed Off": "ti ti-bell",
}

OFF_STATES = ("Off", "Forced Off")


def _modules(package):
    yield package
    for info in pkgutil.walk_packages(
        package.__path__, package.__name__ + "."
    ):
        yield importlib.import_module(info.name)


def _appliance_types():
    for module in _modules(home.appliance):
        klass = getattr(module, "Appliance", None)
        if (
            inspect.isclass(klass)
            and klass.__module__ == module.__name__
            and hasattr(getattr(module, "state", None), "__path__")
            and klass in appliance_mapper
        ):
            yield klass, module.state


def _state_values(state_package):
    values = set()
    for module in _modules(state_package):
        if module is state_package:
            continue
        klass = getattr(module, "State", None)
        if inspect.isclass(klass) and isinstance(
            getattr(klass, "VALUE", None), str
        ):
            values.add(klass.VALUE)
    return sorted(values)


def _value_events(state_package):
    return [
        event
        for event in getattr(state_package.State, "DEFAULTS", [])
        if isinstance(event, home.event.Event)
        and not isinstance(event, home.event.Enum)
    ]


def _appliance(klass, value):
    return SimpleNamespace(
        state=SimpleNamespace(VALUE=value),
        forced_enum=klass("x", []).forced_enum,
        name="x",
    )


class TestStateValuesAndIcons(unittest.TestCase):
    def setUp(self):
        self.types = list(_appliance_types())
        self.assertTrue(self.types)

    def test_each_state_has_its_own_label_and_icon(self):
        fallback = Fallback(None).get_icon(None)
        for klass, states in self.types:
            handler = appliance_mapper[klass](None)
            for value in _state_values(states):
                appliance = _appliance(klass, value)
                with self.subTest(klass=klass.__module__, state=value):
                    self.assertTrue(handler.get_label(appliance))
                    icon = handler.get_icon(appliance)
                    self.assertTrue(icon)
                    self.assertNotEqual(icon, fallback)

    def test_shared_states_have_the_same_icon(self):
        for klass, states in self.types:
            handler = appliance_mapper[klass](None)
            for value in _state_values(states):
                if value in SHARED_ICONS:
                    with self.subTest(klass=klass.__module__, state=value):
                        self.assertEqual(
                            handler.get_icon(_appliance(klass, value)),
                            SHARED_ICONS[value],
                        )

    def test_off_states_show_no_value(self):
        for klass, states in self.types:
            handler = appliance_mapper[klass](None)
            for value in set(_state_values(states)) & set(OFF_STATES):
                for event in _value_events(states):
                    with self.subTest(
                        klass=klass.__module__, state=value, event=event
                    ):
                        self.assertFalse(
                            handler.is_displayed(
                                _appliance(klass, value), event
                            )
                        )

    def test_each_value_is_shown_in_some_state(self):
        for klass, states in self.types:
            handler = appliance_mapper[klass](None)
            if not isinstance(handler, StateValues):
                continue
            values = _state_values(states)
            for event in _value_events(states):
                with self.subTest(klass=klass.__module__, event=event):
                    self.assertTrue(
                        any(
                            handler.is_displayed(
                                _appliance(klass, value), event
                            )
                            for value in values
                        )
                    )


if __name__ == "__main__":
    unittest.main()
