import uuid
from django.conf import settings
from django.db import models


class MessageSetting(models.Model):
    class Privacy(models.TextChoices):
        OPEN = "open", "Open"
        PEERS = "peers", "Peers only"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                primary_key=True, related_name="message_setting")
    privacy = models.CharField(max_length=10, choices=Privacy.choices,
                               default=Privacy.PEERS)


class Message(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name="sent_messages")
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                  related_name="received_messages")
    body = models.TextField(max_length=2000)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["sender", "recipient", "created_at"])]