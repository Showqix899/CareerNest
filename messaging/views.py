from django.db.models import Q
from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Message, MessageSetting
from .serializers import (MessageSerializer, MessageSettingSerializer,
                          SendMessageSerializer)
from .services import can_message, send_message


class MessagePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 50


class MessageSettingView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = MessageSettingSerializer

    def get_object(self):
        obj, _ = MessageSetting.objects.get_or_create(user=self.request.user)
        return obj


class SendMessageView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SendMessageSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        recipient = serializer.validated_data["recipient"]

        if not can_message(request.user, recipient):
            return Response({"message": "This user only accepts messages from peers"},
                            status=status.HTTP_403_FORBIDDEN)

        message = send_message(request.user, recipient,
                               serializer.validated_data["body"])
        return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)


class ConversationView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = MessageSerializer
    pagination_class = MessagePagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Message.objects.none()
        me, other = self.request.user, self.kwargs["user_id"]
        return Message.objects.filter(
            Q(sender=me, recipient_id=other) | Q(sender_id=other, recipient=me))

    def list(self, request, *args, **kwargs):
        Message.objects.filter(sender_id=kwargs["user_id"], recipient=request.user,
                               is_read=False).update(is_read=True)
        return super().list(request, *args, **kwargs)