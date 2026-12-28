from django.urls import path
from .views import MarkReadView, NotificationListView

urlpatterns = [
    path("", NotificationListView.as_view()),
    path("read-all/", MarkReadView.as_view()),
    path("<uuid:id>/read/", MarkReadView.as_view()),
]