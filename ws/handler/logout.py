from aiohttp import web

from aiohttp_security import forget, check_authorized
from ws.handler import Handler as Parent


class Handler(Parent):
    async def post(self, request):
        response = web.HTTPFound("/")
        await check_authorized(request)
        await forget(request, response)
        return response
