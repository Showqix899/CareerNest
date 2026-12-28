import asyncio

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

from .services import user_group


@database_sync_to_async
def get_user(token):
    auth = JWTAuthentication()
    try:
        return auth.get_user(auth.get_validated_token(token))
    except (InvalidToken, AuthenticationFailed) as e:
        print(f"WS token error: {e}", flush=True)
        return None


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.group = None
        await self.accept()
        self.timeout = asyncio.create_task(self.close_if_silent())

    async def close_if_silent(self):
        await asyncio.sleep(60)  # longer while testing
        print("WS closing: no token received", flush=True)
        await self.close(code=4001)

    async def receive_json(self, content):
        print("WS message received", flush=True)
        if self.group or not isinstance(content, dict):
            return
        user = await get_user(str(content.get("token", "")))
        if user is None:
            print("WS closing: token rejected", flush=True)
            await self.close(code=4001)
            return
        self.timeout.cancel()
        self.group = user_group(user.pk)
        await self.channel_layer.group_add(self.group, self.channel_name)
        print(f"WS authenticated: {user.pk}", flush=True)
        await self.send_json({"event": "connected"})

    async def disconnect(self, code):
        print(f"WS disconnected, code={code}", flush=True)
        self.timeout.cancel()
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def notification_message(self, event):  # handles "notification.message"
        await self.send_json({"event": "notification", "data": event["payload"]})
    
    async def chat_message(self, event):  # handles "chat.message"
        await self.send_json({"event": "message", "data": event["payload"]})