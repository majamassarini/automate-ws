# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

from ws.handler import event_mapper as mapper


def register_class(klass):
    mapper[(klass.APPLIANCE_KLASS, klass.KLASS)] = klass


class Registry(type):
    def __new__(mcs, name, bases, class_dict):
        cls = super().__new__(mcs, name, bases, class_dict)
        register_class(cls)
        return cls
