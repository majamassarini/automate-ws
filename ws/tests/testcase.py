# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import os
import copy
import datetime
import functools
import pathlib
import aiohttp_jinja2
import jinja2
import logging
import home
from home.configuration.published import Published
import knx_plugin  # noqa: F401 the test configuration's KNX triggers
import ws
import ws.changes
import ws.links
import ws.pending
import home.redis.memory
import home.redis.records
import ws.authorization

from aiohttp.test_utils import AioHTTPTestCase
from aiohttp import web
from aiohttp_security import setup as setup_security
from aiohttp_security import SessionIdentityPolicy
from aiohttp_session import setup as setup_session
from aiohttp_session import SimpleCookieStorage

LOGGER_NAME = "ws tests"


class RedisGatewayStub:
    _timestamp = 0

    def __init__(self):
        # the changes the web UI asked the brain for, and the appliances
        # it saved itself
        self.asked = []
        self.saved = []

    async def send_changes(self, appliance, changes):
        self.asked.append((appliance.name, changes))

    def run(self, _, __):
        pass

    async def update(self, appliance):
        logging.getLogger(__name__).warning("update {}".format(appliance))

    async def save(self, appliance):
        self.saved.append(appliance.name)
        logging.getLogger(__name__).warning("save {}".format(appliance))

    async def notify(self, appliance):
        logging.getLogger(__name__).warning("notify {}".format(appliance))

    async def get_history_range(
        self, appliance, start_ts: float, end_ts: float
    ):
        forced_events = list(appliance.forced_enum)
        history = []
        for i, ts in enumerate(
            range(int(start_ts), min(int(end_ts) + 1, int(start_ts) + 100))
        ):
            a = copy.deepcopy(appliance)
            if forced_events:
                a.notify(forced_events[i % len(forced_events)])
            history.append((str(float(ts)), a))
        return history

    async def get_history(self, appliance, num_of_events):
        forced_events = list(appliance.forced_enum)
        history = list()
        for i in range(0, num_of_events):
            a = copy.deepcopy(appliance)
            if forced_events:
                a.notify(forced_events[i % len(forced_events)])
            history.append((RedisGatewayStub._timestamp, a))
            RedisGatewayStub._timestamp += 1
        return history


#: the test configuration, as resources
PROJECT = pathlib.Path(__file__).resolve().parent / "project"


@functools.lru_cache(maxsize=None)
def published():
    """The test configuration as the brain publishes it in Redis, made
    once: exploring the appliance types' contracts takes a while."""
    configuration = home.configuration.load(PROJECT)
    record = Published.of(
        configuration,
        PROJECT,
        "brain",
        datetime.datetime(2026, 12, 24, 8, tzinfo=datetime.timezone.utc),
    )
    return Published.from_json(record.to_json())


class Resources(home.builder.listener.BrainResources):
    """The web server's resources, built from the test configuration as
    the brain publishes it, with a Redis gateway that needs no Redis."""

    def __init__(self, my_node_name, other_nodes_names):
        super(Resources, self).__init__(
            PROJECT,
            home.redis.server.Server("localhost", 6379, ""),
            my_node_name,
            other_nodes_names,
            "brain",
        )
        self._published = published()
        self._myhome, self._brain_home = self._homes(self._published)
        self._redis_gateway = RedisGatewayStub()
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging.DEBUG)
        self.websockets = []
        self.kinds = ws.changes.Kinds(lambda: self.configuration)
        self.feed = ws.changes.Feed(self.kinds, ws.changes.local_day)
        # what the brain delivered, in an in-memory Redis
        client = home.redis.memory.Memory().client()
        self.records = home.redis.records.Records(client, 7 * 86400)
        # and what it has pending
        self.pending = ws.pending.Plans(client, "brain")


class MyHomeTestCase(AioHTTPTestCase):
    def get_app(self):
        app = web.Application()
        resources = Resources("ws", "brain")
        app.resources = resources
        websocket_handler = ws.handler.websocket.Handler(resources)
        app.on_shutdown.append(websocket_handler.on_shutdown)

        on_redis_msg = ws.OnRedisMsg(websocket_handler, resources)
        resources.redis_gateway.run(
            on_redis_msg.on_appliance_updated,
            on_redis_msg.on_performer_updated,
        )

        setup_session(app, SimpleCookieStorage())
        brain_policy = ws.authorization.Policy()
        setup_security(app, SessionIdentityPolicy(), brain_policy)
        app["credentials"] = brain_policy.credentials

        ws.routes.setup(app, resources, websocket_handler)
        app.add_routes(
            [
                web.static(
                    "/static",
                    os.path.join(os.path.dirname(__file__), "../static"),
                )
            ]
        )
        aiohttp_jinja2.setup(
            app,
            loader=jinja2.FileSystemLoader(
                os.path.join(os.path.dirname(__file__), "../templates")
            ),
        )
        ws.links.install(aiohttp_jinja2.get_env(app))

        return app


class AuthenticatedTestCase(MyHomeTestCase):
    """Test case that logs in as admin before each test."""

    async def asyncSetUp(self):
        await super().asyncSetUp()
        await self.client.request(
            "POST",
            "/login",
            data={"username": "admin", "password": "admin"},
        )
