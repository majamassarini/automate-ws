#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only


import json
import logging.config
import os
import pathlib
import sys
import time
from typing import List
from urllib.parse import quote

from aiohttp import web
from aiohttp_session import setup as setup_session, get_session
from aiohttp_session.redis_storage import RedisStorage
from aiohttp_security import setup as setup_security
from aiohttp_security import SessionIdentityPolicy
import aiohttp_jinja2
import jinja2
import asyncio

import redis.asyncio as aioredis

import home
import home.redis.records
import ws
import ws.changes
import ws.events
import ws.links
import ws.pending

sys.path.append("..")


async def handler(request: web.Request) -> web.Response:
    session = await get_session(request)
    last_visit = session["last_visit"] if "last_visit" in session else None
    session["last_visit"] = time.time()
    text = "Last visited: {}".format(last_visit)
    return web.Response(text=text)


class Resources(home.builder.listener.BrainResources):
    """The brain's configuration, as it publishes it in Redis, and the
    open pages' websockets."""

    def __init__(
        self,
        secrets,
        redis_host,
        redis_port,
        my_node_name,
        other_nodes_names,
        brain_node,
    ):
        super(Resources, self).__init__(
            secrets,
            redis_host,
            redis_port,
            my_node_name,
            other_nodes_names,
            brain_node,
        )
        self.websockets = []
        # the Changes page's rows, from the brain's records (homino#205)
        self.kinds = ws.changes.Kinds(lambda: self.configuration)
        self.feed = ws.changes.Feed(self.kinds, ws.changes.local_day)


def make_loki_url(base_url, name_filter=None, datasource_uid=None):
    if not base_url:
        return ""
    datasource = datasource_uid or "loki"
    query = {
        "refId": "A",
        "expr": '{job=~".+"}',
        "queryType": "range",
        "datasource": (
            {"type": "loki", "uid": datasource} if datasource_uid else "loki"
        ),
        "direction": "backward",
    }
    panes = json.dumps(
        {
            "a": {
                "datasource": datasource,
                "queries": [query],
                "range": {"from": "now-1h", "to": "now"},
            }
        },
        separators=(",", ":"),
    )
    return f"{base_url.rstrip('/')}/explore?schemaVersion=1&panes={quote(panes)}&orgId=1"


if __name__ == "__main__":
    parser = home.options.parser()
    parser.add_option(
        "--webserver-loki-base-url",
        dest="webserver_loki_base_url",
        default=None,
        metavar="LOKI BASE URL",
        help="Grafana base URL (e.g. http://host:3000) for the Logs navbar link",
    )
    parser.add_option(
        "--webserver-loki-datasource-uid",
        dest="webserver_loki_datasource_uid",
        default=None,
        metavar="LOKI DATASOURCE UID",
        help="Grafana Loki datasource UID (find it in Grafana → Connections → Data sources → Loki)",
    )
    (options, _) = parser.parse_args()
    if options.configuration_file:
        options = home.configs.parse(vars(options), options.configuration_file)

    if options.knx_usbhid or options.knxnet_ip:
        import knx_plugin
    if options.lifx:
        import lifx_plugin
    if options.sonos:
        import soco_plugin
    if options.somfy_sdn:
        import somfy_sdn_plugin
    if options.home_assistant:
        import home_assistant_plugin

    configuration = ws.conf.default_logging_configuration(
        options.logging_dir, logging_level=options.webserver_logging_level
    )
    logging.config.dictConfig(configuration)

    async def main() -> web.Application:
        app = web.Application()

        # session setup
        redis_client = aioredis.Redis(
            host=options.redis_host,
            port=int(options.redis_port),
        )
        storage = RedisStorage(redis_client)
        setup_session(app, storage)

        async def dispose_redis(application: web.Application) -> None:
            await redis_client.close()

        app.on_cleanup.append(dispose_redis)

        # security setup
        policy = SessionIdentityPolicy()
        admin_password = os.environ.get("WS_ADMIN_PASSWORD")
        user_password = os.environ.get("WS_USER_PASSWORD")
        credentials = (
            {
                "admin": admin_password,
                "user": user_password or admin_password,
                "anonymous": "",
            }
            if admin_password
            else None
        )
        brain_policy = ws.authorization.Policy(credentials=credentials)
        setup_security(app, policy, brain_policy)
        app["credentials"] = brain_policy.credentials

        # The configuration comes from the brain, through Redis; only the
        # secrets are read here, from project_dir/secrets.yaml.
        resources = Resources(
            pathlib.Path(options.project_dir),
            options.redis_host,
            options.redis_port,
            options.webserver_node_name,
            options.webserver_other_nodes_names,
            options.my_node_name,
        )
        websocket_handler = ws.handler.websocket.Handler(resources)
        on_redis_msg = ws.OnRedisMsg(websocket_handler, resources)

        # what the brain delivered, and why: the Changes page's rows
        client = aioredis.Redis(
            host=options.redis_host,
            port=int(options.redis_port),
            decode_responses=True,
        )
        records = home.redis.records.Records(
            client, float(options.records_days) * 86400
        )
        # its timers and next runs (homino#203)
        resources.pending = ws.pending.Plans(client, options.my_node_name)
        follower = ws.changes.Follower(
            records,
            resources.feed,
            float(options.records_days) * 86400,
            86400.0,
            websocket_handler.on_change,
        )
        resources.records = records
        live = ws.events.Live(records, websocket_handler.on_burst)
        following: List[asyncio.Task] = []

        async def on_loaded(loaded: Resources) -> None:
            loaded.redis_gateway.create_tasks(
                asyncio.get_running_loop(),
                on_redis_msg.on_appliance_updated,
                on_redis_msg.on_performer_updated,
            )
            await websocket_handler.reload()
            # once: the feed follows the records whatever the revision
            if not following:
                loop = asyncio.get_running_loop()
                following.append(
                    loop.create_task(follower.run(time.time()), name="changes")
                )
                following.append(
                    loop.create_task(live.run(time.time()), name="events")
                )
                following.append(
                    loop.create_task(
                        resources.pending.follow(websocket_handler.on_pending),
                        name="pending",
                    )
                )

        await resources.start(on_loaded)

        async def stop_resources(application: web.Application) -> None:
            await resources.stop()

        app.on_shutdown.append(websocket_handler.on_shutdown)
        app.on_cleanup.append(stop_resources)

        ws.routes.setup(app, resources, websocket_handler)
        app.add_routes(
            [
                web.static(
                    "/static",
                    os.path.join(options.webserver_dir, "static"),
                )
            ]
        )
        aiohttp_jinja2.setup(
            app,
            loader=jinja2.FileSystemLoader(
                os.path.join(options.webserver_dir, "templates")
            ),
        )
        loki_base = options.webserver_loki_base_url or ""
        loki_uid = options.webserver_loki_datasource_uid or ""
        aiohttp_jinja2.get_env(app).globals["loki_base_url"] = loki_base
        aiohttp_jinja2.get_env(app).globals["loki_datasource_uid"] = loki_uid
        aiohttp_jinja2.get_env(app).globals["make_loki_url"] = make_loki_url
        ws.links.install(aiohttp_jinja2.get_env(app))

        return app

    web.run_app(main(), host="0.0.0.0", port=int(options.webserver_port))
