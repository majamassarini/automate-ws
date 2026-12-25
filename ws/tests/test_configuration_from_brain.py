# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""The web server's configuration comes from the brain, and open pages
reload when the brain publishes a new one."""

import logging
import unittest

import ws
from ws.handler.websocket import RELOAD
from ws.tests.testcase import PROJECT, Resources, published

import home


class Socket(object):
    """An open page's websocket."""

    def __init__(self, failing=False):
        self.sent = []
        self.failing = failing

    async def send_str(self, text):
        if self.failing:
            raise ConnectionResetError("Cannot write to closing transport")
        self.sent.append(text)


class TestConfigurationFromBrain(unittest.TestCase):
    def test_it_is_what_the_brain_published(self):
        resources = Resources(None, None, "ws", "brain")
        source = home.configuration.load(PROJECT)
        self.assertEqual(source.revision, resources.published.revision)
        self.assertEqual(source.revision, resources.configuration.revision)
        self.assertEqual(
            [p.name for p in source.performers],
            [p.name for p in resources.brain_performers],
            "the performers as written",
        )

    def test_the_record_is_made_once(self):
        self.assertIs(published(), published())


class TestReload(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.resources = Resources(None, None, "ws", "brain")
        self.handler = ws.handler.websocket.Handler(self.resources)

    async def test_every_open_page_is_told_to_reload(self):
        pages = [Socket(), Socket()]
        self.resources.websockets.extend((page, None) for page in pages)
        await self.handler.reload()
        self.assertEqual([[RELOAD], [RELOAD]], [p.sent for p in pages])

    async def test_a_page_closing_meanwhile(self):
        closing, open_page = Socket(failing=True), Socket()
        self.resources.websockets.extend([(closing, None), (open_page, None)])
        with self.assertLogs(level=logging.WARNING) as logs:
            await self.handler.reload()
        self.assertEqual([RELOAD], open_page.sent)
        self.assertIn("Could not tell a page to reload", logs.output[0])

    async def test_no_page_open(self):
        await self.handler.reload()
