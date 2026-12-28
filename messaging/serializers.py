from django.contrib.auth import get_user_model
from rest_framework import serializers
from .models import Message, MessageSetting


class MessageSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = MessageSetting
        fields = ["privacy"]


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["id", "sender", "recipient", "body", "is_read", "created_at"]
        read_only_fields = fields


class SendMessageSerializer(serializers.Serializer):
    recipient = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True))
    body = serializers.CharField(max_length=2000)

    def validate_recipient(self, value):
        if value == self.context["request"].user:
            raise serializers.ValidationError("You can not message yourself")
        return value