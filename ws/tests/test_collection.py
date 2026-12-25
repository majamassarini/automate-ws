# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import unittest
from ws.tests.testcase import MyHomeTestCase


class CollectionTestCase(MyHomeTestCase):
    async def test_get(self):
        for collection in self.app.resources.appliances:
            request = await self.client.request(
                "GET", "/collection/{}".format(collection)
            )
            assert request.status == 200
            text = await request.text()
            for appliance in self.app.resources.appliances[collection]:
                assert appliance.name in text


if __name__ == "__main__":
    unittest.main()
