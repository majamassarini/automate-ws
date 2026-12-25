# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The What's next page (homino#210): the timers armed and the next runs,
live as they're armed, fired and cancelled."""

import asyncio
import datetime
import json
import unittest

from aiohttp.test_utils import make_mocked_request

from home.pending import Delivery, Event, Pending, Run, Timer
from home.redis.memory import Memory
from home.redis.pending import key_of

from ws import pending as plans
from ws.handler.websocket import Handler as WebSocketHandler
from ws.tests.testcase import AuthenticatedTestCase

FORCED = "home.appliance.light.event.forced.Event."
NOW = datetime.datetime.now().timestamp()


def on(value):
    return [Delivery([Event(FORCED + value, None)], "notify", "fires")]


def timer(due):
    return Timer(
        "auto off after 30 min",
        "state.entering.delay",
        "zone light commands",
        "zone light",
        due,
        on("Off"),
        "exiting",
        "1798200000000-0",
    )


def run(at):
    return Run(
        "morning alarm",
        "cron",
        "simple light commands",
        "simple light",
        at,
        on("On"),
    )


def published(timers, runs):
    return json.dumps(Pending("brain", NOW, timers, runs).to_dict())


class TestFollow(unittest.IsolatedAsyncioTestCase):
    async def test_each_time_the_brain_publishes(self):
        client = Memory().client()
        heard = asyncio.Event()

        async def on_change():
            heard.set()

        following = asyncio.create_task(
            plans.Plans(client, "brain").follow(on_change)
        )
        try:
            for _ in range(10):
                await asyncio.sleep(0)
            await client.publish(key_of("brain"), str(NOW))
            await asyncio.wait_for(heard.wait(), 2)
        finally:
            following.cancel()

    async def test_nothing_published(self):
        self.assertIsNone(
            await plans.Plans(Memory().client(), "brain").latest()
        )


class TestPage(AuthenticatedTestCase):
    async def publish(self, timers, runs):
        client = self.app.resources.records._client
        await client.set(key_of("brain"), published(timers, runs))

    async def page(self):
        response = await self.client.request("GET", "/next")
        self.assertEqual(200, response.status)
        return await response.text()

    async def test_the_soonest_first(self):
        await self.publish(
            [timer(NOW + 1200)], [run(NOW + 600), run(NOW + 7200)]
        )
        text = await self.page()
        found = [
            text.index(word, text.index('id="next-list"'))
            for word in ("morning alarm", "auto off after 30 min")
        ]
        self.assertLess(found[0], found[1])
        self.assertEqual(3, text.count('class="box mb-2 next-entry"'))

    async def test_a_timer(self):
        await self.publish([timer(NOW + 1200)], [])
        text = await self.page()
        self.assertIn('href="/schedule/auto%20off%20after%2030%20min"', text)
        self.assertIn('href="/appliance/zone%20light"', text)
        self.assertIn('href="/performer/zone%20light%20commands"', text)
        self.assertIn('data-collection="Lights"', text)
        self.assertIn("cancelled when exiting", text)
        self.assertIn('href="/why/1798200000000-0"', text)
        self.assertIn(">forced.Off<", text)

    async def test_a_run(self):
        await self.publish([], [run(NOW + 600)])
        text = await self.page()
        self.assertIn('href="/schedule/morning%20alarm"', text)
        self.assertIn('href="/event/' + FORCED + 'On"', text)
        self.assertIn('href="/events?range=today&amp;source=schedule"', text)

    async def test_nothing_published_yet(self):
        text = await self.page()
        self.assertIn(
            "The brain hasn&#39;t published what it has pending", text
        )

    async def test_nothing_pending(self):
        await self.publish([], [])
        self.assertIn("Nothing pending", await self.page())

    async def test_live_as_timers_are_armed_and_fired(self):
        sent = {"/next": [], "/": []}

        class Page:
            def __init__(self, path):
                self.path = path

            async def send_str(self, text):
                sent[self.path].append(text)

        resources = self.app.resources
        for path in sent:
            request = make_mocked_request(
                "GET",
                "/ws",
                headers={"Referer": "http://h" + path},
                app=self.app,
            )
            resources.websockets.append((Page(path), request))
        try:
            handler = WebSocketHandler(resources)
            await self.publish([timer(NOW + 1200)], [])
            await handler.on_pending()
            # it fired, or it was cancelled: gone
            await self.publish([], [run(NOW + 600)])
            await handler.on_pending()
        finally:
            resources.websockets.clear()
        self.assertEqual([], sent["/"])
        armed, gone = sent["/next"]
        self.assertIn('id="next-list" hx-swap-oob="outerHTML"', armed)
        self.assertIn("auto off after 30 min", armed)
        self.assertNotIn("auto off after 30 min", gone)
        self.assertIn("morning alarm", gone)


class TestEventsAsked(AuthenticatedTestCase):
    async def test_the_events_page_shows_the_filters_its_url_asks_for(self):
        response = await self.client.request(
            "GET", "/events?range=today&source=schedule"
        )
        text = await response.text()
        self.assertIn('<option value="today" selected>', text)
        self.assertIn('<option value="schedule" selected>', text)


if __name__ == "__main__":
    unittest.main()
