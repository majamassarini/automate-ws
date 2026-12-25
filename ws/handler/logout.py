# SPDX-FileCopyrightText: 2021 Maja Massarini
# SPDX-License-Identifier: AGPL-3.0-only

from aiohttp import web

from aiohttp_security import forget, check_authorized
from ws.handler import Handler as Parent


class Handler(Parent):
    async def post(self, request):
        response = web.HTTPFound("/")
        await check_authorized(request)
        await forget(request, response)
        return response
