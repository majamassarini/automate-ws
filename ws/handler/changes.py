# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The Changes page, the home page: what changed in the house, and why
(homino#205). Its rows come from the feed the brain's records fill
(:mod:`ws.changes`); new ones arrive through the websocket."""

import datetime
from typing import Any, Callable, Dict, List, Union

import aiohttp_jinja2

from ws.changes import Row, Sensor, StateChange, ValueChange, duration
from ws.handler import Handler as Parent
from ws.i18n import get_locale, make_format_ts_short

#: the rows a page shows at once
PAGE = 50

FormatTs = Callable[[datetime.datetime, datetime.datetime], str]


def _number(value: Any) -> str:
    return "" if value is None else "{:g}".format(value)


class Handler(Parent):
    def _url(self, request, name: str) -> str:
        return str(request.app.router["appliance"].url_for(name=name))

    def row(self, request, row: Row, format_ts: FormatTs) -> Dict[str, Any]:
        """A state or a value change, as the templates show it."""
        record = row.record
        return {
            "id": record.id,
            "kind": row.KIND,
            "appliance": record.appliance,
            "collection": row.kind.collection,
            # a state or value change links to why it happened
            "url": str(request.app.router["why"].url_for(id=record.id)),
            "appliance_url": self._url(request, record.appliance),
            "time": format_ts(
                datetime.datetime.fromtimestamp(record.time),
                datetime.datetime.now(),
            ),
            "old_state": record.old_state,
            "new_state": record.new_state,
            "cause": row.cause,
            "lasted": (
                duration(row.lasted)
                if isinstance(row, StateChange) and row.lasted is not None
                else ""
            ),
            "values": row.values if isinstance(row, ValueChange) else [],
        }

    def sensor(
        self, request, sensor: Sensor, format_ts: FormatTs
    ) -> Dict[str, Any]:
        """A sensor's row, as the templates show it."""
        return {
            "id": "sensor-" + self.get_html_id(sensor.kind.name),
            "appliance": sensor.kind.name,
            "collection": sensor.kind.collection,
            "url": self._url(request, sensor.kind.name),
            "time": format_ts(
                datetime.datetime.fromtimestamp(sensor.record.time),
                datetime.datetime.now(),
            ),
            "value": sensor.record.new_state,
            "trend": sensor.trend,
            "minimum": _number(sensor.minimum),
            "maximum": _number(sensor.maximum),
        }

    def _rows(self, request, rows: List[Row]) -> Dict[str, Any]:
        format_ts = make_format_ts_short(get_locale(request))
        return {
            "rows": [self.row(request, row, format_ts) for row in rows],
            "more": rows[-1].record.id if len(rows) == PAGE else "",
        }

    @aiohttp_jinja2.template("changes.html")
    async def get(self, request):
        feed = self._home_resources.feed
        format_ts = make_format_ts_short(get_locale(request))
        sensors = sorted(
            feed.sensors.values(),
            key=lambda s: (s.kind.collection, s.kind.name),
        )
        context = self._rows(request, feed.newest(PAGE))
        context.update(
            {
                "sensors": [
                    self.sensor(request, s, format_ts) for s in sensors
                ],
                "collections": sorted(self._home_resources.appliances),
                "appliances": sorted(
                    a.name
                    for collection in self._home_resources.appliances.values()
                    for a in collection
                ),
                "user": await self.get_user(request),
            }
        )
        return self.localize_context(request, context)

    async def get_more(self, request):
        """The rows older than ``before``, and a button for more."""
        before = request.rel_url.query.get("before", "")
        rows = self._home_resources.feed.before(before, PAGE) if before else []
        return aiohttp_jinja2.render_template(
            "changes_rows.html",
            request,
            self.localize_context(request, self._rows(request, rows)),
        )

    def render_oob(self, request, found: Union[Row, Sensor]) -> str:
        """A new row, or a sensor's new value, for an open page: the row
        goes first in the list, the sensor's row is replaced."""
        format_ts = make_format_ts_short(get_locale(request))
        context: Dict[str, Any]
        if isinstance(found, Sensor):
            context = {"sensor": self.sensor(request, found, format_ts)}
            template = "changes_sensor.html"
        else:
            context = {"row": self.row(request, found, format_ts)}
            template = "changes_row.html"
        context["oob"] = True
        return aiohttp_jinja2.render_string(
            template, request, self.localize_context(request, context)
        )
