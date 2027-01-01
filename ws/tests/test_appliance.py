# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import unittest

import home
from ws.tests.testcase import AuthenticatedTestCase, MyHomeTestCase

forced = home.appliance.light.event.forced.Event


class ApplianceGetTestCase(MyHomeTestCase):
    async def test_get(self):
        for collection in self.app.resources.appliances:
            for appliance in self.app.resources.appliances[collection]:
                request = await self.client.request(
                    "GET",
                    "/appliance/{}".format(appliance.name.replace(" ", "%20")),
                )
                assert request.status == 200
                text = await request.text()
                assert appliance.name in text


class AppliancePostTestCase(AuthenticatedTestCase):
    async def test_post(self):
        request = await self.client.request(
            "POST",
            "/appliance/simple%20light",
            data={
                "module": "home.appliance.light.event.forced",
                "klass": "Event",
                "value": "Off",
            },
        )
        assert request.status == 200
        text = await request.text()
        assert "simple light" in text
        assert "Off" in text

    async def test_post_asks_the_brain_for_the_event(self):
        await self.client.request(
            "POST",
            "/appliance/simple%20light",
            data={
                "module": "home.appliance.light.event.forced",
                "klass": "Event",
                "value": "On",
            },
        )
        gateway = self.app.resources.redis_gateway
        self.assertEqual(
            [("simple light", [["notify", forced.On]])], gateway.asked
        )
        self.assertEqual([], gateway.saved)

    async def test_post_without_value_returns_400(self):
        # a disabled <select> is not submitted with its form
        request = await self.client.request(
            "POST",
            "/appliance/simple%20light",
            data={
                "module": "home.appliance.light.event.forced",
                "klass": "Event",
            },
        )
        assert request.status == 400

    async def test_each_event_form_posts_only_its_own_changes(self):
        # "change from:input" would make every form of the page post when
        # any input changes, each with the value it displays
        request = await self.client.request("GET", "/appliance/simple%20light")
        text = await request.text()
        assert 'hx-trigger="change"' in text
        assert "from:input" not in text

    async def test_post_unknown_event_returns_400(self):
        request = await self.client.request(
            "POST",
            "/appliance/simple%20light",
            data={
                "module": "os",
                "klass": "system",
                "value": "x",
            },
        )
        assert request.status == 400


if __name__ == "__main__":
    unittest.main()
