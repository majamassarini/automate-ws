# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

import unittest
from ws.tests.testcase import AuthenticatedTestCase


class DetailsTestCase(AuthenticatedTestCase):
    async def test_get(self):
        for collection in self.app.resources.appliances:
            for appliance in self.app.resources.appliances[collection]:
                url = "/appliance/{}/details".format(
                    appliance.name.replace(" ", "%20")
                )
                request = await self.client.request("GET", url)
                assert request.status == 200
                text = await request.text()
                assert appliance.name in text

    async def test_protocol_trigger_shows_performer_name(self):
        """A schedule started by a protocol trigger names its performer
        among the inputs."""
        request = await self.client.request(
            "GET", "/appliance/zone%20light/details"
        )
        text = await request.text()
        inputs = text[text.index('id="inputs"') : text.index('id="outputs"')]
        assert "Triggered by performer" in inputs
        assert "zone light triggers" in inputs


if __name__ == "__main__":
    unittest.main()
