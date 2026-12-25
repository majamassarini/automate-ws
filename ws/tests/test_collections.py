# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import unittest
from ws.tests.testcase import MyHomeTestCase


class CollectionsTestCase(MyHomeTestCase):
    async def test_get(self):
        request = await self.client.request("GET", "/collections")
        assert request.status == 200
        text = await request.text()
        for collection in self.app.resources.appliances:
            for appliance in self.app.resources.appliances[collection]:
                assert appliance.name.replace(" ", "-") in text


if __name__ == "__main__":
    unittest.main()
