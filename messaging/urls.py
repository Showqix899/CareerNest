from django.urls import path
from .views import ConversationView, MessageSettingView, SendMessageView

urlpatterns = [
    path("settings/", MessageSettingView.as_view()),
    path("send/", SendMessageView.as_view()),
    path("<uuid:user_id>/", ConversationView.as_view()),
]