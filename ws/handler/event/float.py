# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

from typing import ClassVar, Optional

from ws.handler.event import handler


class Bean(handler.Bean):
    def __init__(self, label, module, klass, template, icon, value):
        super(Bean, self).__init__(label, module, klass, template, icon)
        self.value = value


class Handler(handler.Handler):

    KLASS = float
    TEMPLATE = "event/float.html"
    LABEL: ClassVar[Optional[str]] = "Value: "

    def get(self, event):
        return Bean(
            self.LABEL,
            self.get_module_str(),
            self.get_class_str(),
            self.TEMPLATE,
            self.get_icon(event),
            event,
        )

    def post(self, request_data):
        value = request_data["value"]
        event = self.KLASS(value)
        return event

    def get_description(self, event):
        label = (self.LABEL or "").strip(" :")
        if label and label.lower() != "value":
            return "{}: {}".format(label, event)
        return str(event)

    def get_description_for_history(self, event):
        label = (self._translator(self.LABEL) or "").strip(" :")
        if label and label.lower() not in ("value", "valore"):
            return "{}: {}".format(label, event)
        return str(event)

    def get_description_for_index(self, event):
        label = (self._translator(self.LABEL) or "").strip(" :")
        if label and label.lower() not in ("value", "valore"):
            return "{}: {}".format(label, event)
        return str(event)

    def get_icon(self, event):
        return ""
