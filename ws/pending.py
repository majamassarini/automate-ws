"""What the brain has pending: its timers and the next runs of its time
schedules, as it publishes them in ``pending:<node>`` (homino#203,
:mod:`home.redis.pending`)."""

import json
import logging
from typing import Optional

from home.pending import Pending
from home.redis.pending import key_of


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
