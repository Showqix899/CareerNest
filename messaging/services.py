import json

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.db.models import Q
from rest_framework.renderers import JSONRenderer

from notifications.services import user_group
from peer.models import Peer
from .models import Message, MessageSetting
from .serializers import MessageSerializer


def can_message(sender, recipient):
    if MessageSetting.objects.filter(
            user=recipient, privacy=MessageSetting.Privacy.OPEN).exists():
        return True
    return Peer.objects.filter(
        Q(sender=sender, receiver=recipient) | Q(sender=recipient, receiver=sender)
    ).exists()


def send_message(sender, recipient, body):
    message = Message.objects.create(sender=sender, recipient=recipient, body=body)

    def push():
        payload = json.loads(JSONRenderer().render(MessageSerializer(message).data))
        async_to_sync(get_channel_layer().group_send)(
            user_group(recipient.pk), {"type": "chat.message", "payload": payload})

    transaction.on_commit(push, robust=True)
    return message