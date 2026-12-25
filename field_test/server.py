#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""Field test server for automate-ws.

Starts a real aiohttp server using fixture appliance data from
the appliances in ws/tests/project, with cookie-based sessions so no
external Redis is needed.

Run from the repo root:
    python field_test/server.py

Or via make:
    make field-test

Then visit http://localhost:8080

Default credentials (from ws/authorization.py):
    admin / admin  — view + edit + configure
    user  / user   — view + edit
"""

import asyncio
import datetime
import json
import logging
import os
import time
import pathlib
import sys

from aiohttp import web
from aiohttp_security import SessionIdentityPolicy
from aiohttp_security import setup as setup_security
from aiohttp_session import SimpleCookieStorage
from aiohttp_session import setup as setup_session
import aiohttp_jinja2
import jinja2

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import ws  # noqa: E402 — must come after sys.path update
import ws.changes  # noqa: E402
import ws.events  # noqa: E402
import ws.links  # noqa: E402
import ws.pending  # noqa: E402
from home.pending import Delivery, Pending, Run, Timer  # noqa: E402
from home.pending import Event as Planned  # noqa: E402
from home.redis.pending import key_of  # noqa: E402
from home.record import (  # noqa: E402
    Armed,
    Event,
    Outcome,
    ProtocolTrigger,
    Record,
    Schedule,
    WebUI,
)
from home.redis.memory import Memory  # noqa: E402
from home.redis.records import Records, id_at  # noqa: E402
from ws.tests.testcase import Resources  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logging.getLogger("ws").setLevel(logging.DEBUG)


FORCED = "home.appliance.light.event.forced.Event."


def _change(at, appliance, old, new, source, events):
    return Record(
        id_at(at),
        at,
        appliance,
        source,
        old,
        new,
        events,
        True,
        None,
        [],
        [],
        [],
    )


def _reading(at, appliance, value, unit):
    return _change(
        at,
        appliance,
        "",
        "{:g} {}".format(round(value, 1), unit),
        ProtocolTrigger(appliance + " triggers", "value", "knx"),
        [
            Event(
                "sensor.event", "{:g}".format(round(value, 1)), Outcome.STORED
            )
        ],
    )


def demo_morning(now):
    """A morning of made-up records: lights switched, a dimmer dimmed,
    sensors reading."""
    found = []
    for minutes in range(0, 240, 10):
        at = now - (240 - minutes) * 60
        found.append(
            _reading(at, "thermometer", 18 + minutes / 60, "centigrade")
        )
        found.append(_reading(at + 1, "luxmeter", 200 + minutes * 5, "lux"))
    evening = Schedule("evening", "cron", "simple light commands")
    # a scene: one schedule to three lights at once, a burst
    for number, light in enumerate(
        ("zone light", "hue light", "presence light")
    ):
        found.append(
            _change(
                now - 1800 + 30 + number * 0.05,
                light,
                "Off",
                "Forced On",
                Schedule("scene evening", "cron", light + " commands"),
                [Event(FORCED + "On", None, Outcome.CHANGED)],
            )
        )
    # a chain: a button switches the simple light on, which switches the
    # zone light on, which arms a timer that switches it off 10 minutes on
    pressed = Record(
        id_at(now - 1500 + 7),
        now - 1500 + 7,
        "simple light",
        ProtocolTrigger("simple light triggers", "On", "1/1/1 On"),
        "Off",
        "Forced On",
        [Event(FORCED + "On", None, Outcome.CHANGED)],
        True,
        None,
        ["knx write 1/1/1 On"],
        [],
        [],
    )
    followed = Record(
        id_at(now - 1500 + 7.1),
        now - 1500 + 7.1,
        "zone light",
        Schedule(
            "follow the simple light", "state entering", "zone light commands"
        ),
        "Off",
        "Forced On",
        [Event(FORCED + "On", None, Outcome.CHANGED)],
        True,
        pressed.id,
        ["knx write 2/1/1 On"],
        [
            Armed(
                "zone light off later",
                "zone light commands",
                now - 900 + 7,
                "exiting",
            )
        ],
        [],
    )
    found.extend(
        [
            pressed,
            followed,
            Record(
                id_at(now - 900 + 7),
                now - 900 + 7,
                "zone light",
                Schedule(
                    "zone light off later",
                    "state entering delay",
                    "zone light commands",
                ),
                "Forced On",
                "Off",
                [Event(FORCED + "Off", None, Outcome.CHANGED)],
                True,
                followed.id,
                ["knx write 2/1/1 Off"],
                [],
                [],
            ),
        ]
    )
    # a press the state ignores
    found.append(
        Record(
            id_at(now - 600 + 30),
            now - 600 + 30,
            "simple light",
            ProtocolTrigger("simple light triggers", "enable", "knx"),
            "Off",
            "Off",
            [Event("home.event.enable.Event.On", None, Outcome.IGNORED)],
            False,
            None,
            [],
            [],
            [],
        )
    )
    found.extend(
        [
            _change(
                now - 9 * 3600 + 30,
                "simple light",
                "Off",
                "Forced On",
                evening,
                [Event(FORCED + "On", None, Outcome.CHANGED)],
            ),
            _change(
                now - 3 * 3600 + 30,
                "simple light",
                "Forced On",
                "Off",
                ProtocolTrigger("simple light triggers", "off", "knx"),
                [Event(FORCED + "Off", None, Outcome.CHANGED)],
            ),
            _change(
                now - 2 * 3600 + 30,
                "dimmerable light",
                "Off",
                "Forced On",
                WebUI(),
                [Event(FORCED + "On", None, Outcome.CHANGED)],
            ),
            Record(
                id_at(now - 3600 + 30),
                now - 3600 + 30,
                "dimmerable light",
                Schedule("dim at night", "cron", "dimmerable light commands"),
                "Forced On",
                "Forced On",
                [Event("light.event.brightness.Event", "40", Outcome.STORED)],
                False,
                None,
                [],
                [],
                [],
            ),
        ]
    )
    # a stream takes them in order, as the brain writes them; the
    # changes are 30 s off the readings, two records can't share an id
    return sorted(found, key=lambda record: record.time)


async def demo_pending_live(client):
    """The zone light's timer armed and cancelled in turn every 15 s, as
    the brain would publish it."""
    armed = False
    while True:
        await asyncio.sleep(15)
        armed = not armed
        now = time.time()
        found = demo_pending(now)
        if not armed:
            found = Pending(found.node, found.at, [], found.runs)
        await client.set(key_of("brain"), json.dumps(found.to_dict()))
        await client.publish(key_of("brain"), str(now))


def demo_pending(now):
    """What a brain would have pending: the next morning alarm, and the
    zone light's timer."""
    on = Delivery([Planned(FORCED + "On", None)], "notify", "fires")
    off = Delivery([Planned(FORCED + "Off", None)], "notify", "fires")
    tomorrow = datetime.datetime.fromtimestamp(now) + datetime.timedelta(
        days=1
    )
    alarm = tomorrow.replace(hour=7, minute=30, second=0).timestamp()
    return Pending(
        "brain",
        now,
        [
            Timer(
                "auto off after 30 min",
                "state.entering.delay",
                "zone light commands",
                "zone light",
                now + 1200,
                [off],
                "exiting",
                None,
            )
        ],
        [
            Run(
                "morning alarm",
                "cron",
                light + " commands",
                light,
                alarm,
                [on],
            )
            for light in ("simple light", "zone light")
        ],
    )


async def demo_live(records):
    """A new reading every few seconds, a light switched now and then."""
    state = "Off"
    count = 0
    while True:
        await asyncio.sleep(5)
        count += 1
        at = time.time()
        await records.write(
            _reading(at, "thermometer", 20 + (count % 7) / 2, "centigrade")
        )
        if count % 4 == 0:
            new = "Forced On" if state == "Off" else "Off"
            await records.write(
                _change(
                    at + 0.001,
                    "simple light",
                    state,
                    new,
                    Schedule(
                        "every 20 seconds", "interval", "simple light commands"
                    ),
                    [
                        Event(
                            FORCED + ("On" if new != "Off" else "Off"),
                            None,
                            Outcome.CHANGED,
                        )
                    ],
                )
            )
            state = new


async def make_app() -> web.Application:
    app = web.Application()

    # Cookie-based sessions — no Redis required
    setup_session(app, SimpleCookieStorage())

    # Security
    policy = SessionIdentityPolicy()
    brain_policy = ws.authorization.Policy()
    setup_security(app, policy, brain_policy)
    app["credentials"] = brain_policy.credentials

    # Fixture appliances from ws/tests/project/
    resources = Resources(None, None, "ws", "brain")

    websocket_handler = ws.handler.websocket.Handler(resources)
    on_redis_msg = ws.OnRedisMsg(websocket_handler, resources)
    resources.redis_gateway.run(
        on_redis_msg.on_appliance_updated,
        on_redis_msg.on_performer_updated,
    )
    app.on_shutdown.append(websocket_handler.on_shutdown)

    # The Changes page: made-up records in an in-memory Redis, loaded and
    # followed as the brain's would be, and a new one every few seconds.
    client = Memory().client()
    records = Records(client, 7 * 86400)
    now = time.time()
    for record in demo_morning(now):
        await records.write(record)
    resources.records = records
    # what the brain has pending: the next morning alarm, and a timer
    await client.set(key_of("brain"), json.dumps(demo_pending(now).to_dict()))
    resources.pending = ws.pending.Plans(client, "brain")
    live = ws.events.Live(records, websocket_handler.on_burst)
    follower = ws.changes.Follower(
        records,
        resources.feed,
        7 * 86400,
        86400.0,
        websocket_handler.on_change,
    )

    async def start_demo(application: web.Application) -> None:
        application["demo"] = [
            asyncio.get_running_loop().create_task(follower.run(time.time())),
            asyncio.get_running_loop().create_task(demo_live(records)),
            asyncio.get_running_loop().create_task(live.run(time.time())),
            asyncio.get_running_loop().create_task(demo_pending_live(client)),
            asyncio.get_running_loop().create_task(
                resources.pending.follow(websocket_handler.on_pending)
            ),
        ]

    async def stop_demo(application: web.Application) -> None:
        for task in application.get("demo", []):
            task.cancel()

    app.on_startup.append(start_demo)
    app.on_cleanup.append(stop_demo)

    ws.routes.setup(app, resources, websocket_handler)

    app.add_routes([web.static("/static", str(ROOT / "ws" / "static"))])
    aiohttp_jinja2.setup(
        app,
        loader=jinja2.FileSystemLoader(str(ROOT / "ws" / "templates")),
    )
    from ws.__main__ import make_loki_url

    loki_base = os.environ.get("LOKI_BASE_URL", "")
    loki_uid = os.environ.get("LOKI_DATASOURCE_UID", "")
    aiohttp_jinja2.get_env(app).globals["loki_base_url"] = loki_base
    aiohttp_jinja2.get_env(app).globals["loki_datasource_uid"] = loki_uid
    aiohttp_jinja2.get_env(app).globals["make_loki_url"] = make_loki_url
    ws.links.install(aiohttp_jinja2.get_env(app))

    return app


if __name__ == "__main__":
    print()
    print("  automate-ws field test server")
    print("  ─────────────────────────────")
    print("  URL  : http://localhost:8080")
    print("  Login: admin / admin  (full access)")
    print("         user  / user   (view + edit)")
    print()
    web.run_app(make_app(), host="0.0.0.0", port=8080)
