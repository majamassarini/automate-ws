# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

from ws.handler.event.int import handler


class Handler(handler.Handler):

    KLASS = str
    TEMPLATE = "event/str.html"
