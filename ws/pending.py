# SPDX-FileCopyrightText: 2026 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

"""What the brain has pending: its timers and the next runs of its time
schedules, as it publishes them in ``pending:<node>`` (homino#203,
:mod:`home.redis.pending`)."""

import asyncio
import json
import logging
from typing import Awaitable, Callable, Optional

from home.pending import Pending
from home.redis.pending import key_of


#: what to do when the brain publishes what it has pending
OnChange = Callable[[], Awaitable[None]]


class Plans(object):
    """Reads what a brain node has pending, through a Redis client."""

    def __init__(self, client, node: str):
        self._client = client
        self._key = key_of(node)
        self._logger = logging.getLogger(__name__)

    async def latest(self) -> Optional[Pending]:
        """What the brain last published, or None when it published
        nothing or Redis can't say."""
        try:
            found = await self._client.get(self._key)
        except Exception as error:
            self._logger.warning("can't read %s: %s", self._key, error)
            return None
        if found is None:
            return None
        return Pending.from_dict(json.loads(found))

    #: how long to wait before listening again, in seconds
    RETRY = 5.0

    async def follow(self, on_change: OnChange) -> None:
        """Call on_change each time the brain publishes, for ever."""
        while True:
            try:
                pubsub = self._client.pubsub()
                await pubsub.subscribe(self._key)
                async for message in pubsub.listen():
                    if message.get("type") == "message":
                        await on_change()
            except asyncio.CancelledError:
                raise
            except Exception as error:
                self._logger.warning("can't follow %s: %s", self._key, error)
            await asyncio.sleep(self.RETRY)
