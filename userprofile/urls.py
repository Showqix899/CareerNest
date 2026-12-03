from django.urls import path, include
from .views import UserProfileCreateView,UserProfileDeleteView,UserProfileListView,UserProfileDetailView,UserProfileUpdateView

urlpatterns = [
    
    path(
        "create/",
        UserProfileCreateView.as_view(),
        name="profile-create"),

    path(
        "list/",
        UserProfileListView.as_view(),
        name="profile-list"
    ),

    path(
        "<uuid:pk>/",
        UserProfileDetailView.as_view(),
        name="profile-detail"
    ),

    path(
        "<uuid:pk>/update/",
        UserProfileUpdateView.as_view(),
        name="profile-update"
    ),

    path(
        "<uuid:pk>/delete/",
        UserProfileDeleteView.as_view(),
        name="profile-delete"
    ),

]