import json

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from rest_framework.renderers import JSONRenderer

from .models import Notification
from .serializers import NotificationSerializer


def user_group(user_id):
    return f"notifications_{user_id}"


def notify(*, recipient, type, message, actor=None, data=None):
    notification = Notification.objects.create(
        recipient=recipient, actor=actor, type=type,
        message=message, data=data or {},
    )

    def push():
        # turns UUIDs and datetimes into plain strings for Redis
        payload = json.loads(JSONRenderer().render(
            NotificationSerializer(notification).data))
        async_to_sync(get_channel_layer().group_send)(
            user_group(recipient.pk),
            {"type": "notification.message", "payload": payload},
        )

    # push only after the DB commit; a Redis error won't break the request
    transaction.on_commit(push, robust=True)
    return notification