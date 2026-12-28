from django.urls import path
from .views import (
    UserProfileCreateView,
    UserProfileDeleteView,
    UserProfileListView,
    UserProfileDetailView,
    UserProfileUpdateView,
    ProjectListCreateView,
    ProjectDetailView,
    ProjectMediaListCreateView,
    ProjectMediaDetailView,
    AddCVView,
    CVListView,
    CVDetailView,
    EmploymentHistoryListView,
    EmploymentHistoryCreateView,
)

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

    path("projects/", ProjectListCreateView.as_view(), name="project-list-create"),
    path("projects/<uuid:pk>/", ProjectDetailView.as_view(), name="project-detail"),
    path(
        "projects/<uuid:project_id>/media/",
        ProjectMediaListCreateView.as_view(),
        name="project-media-list-create",
    ),
    path("media/<uuid:pk>/", ProjectMediaDetailView.as_view(), name="project-media-detail"),
    path("cv/add/",AddCVView.as_view(),name="add-cv"),
    path("cvs/", CVListView.as_view()),
    path("cvs/<uuid:pk>/", CVDetailView.as_view()),

    # employment history
    path("employment-history/", EmploymentHistoryListView.as_view(), name="employment-history-list"),
    path("employment-history/create/", EmploymentHistoryCreateView.as_view(), name="employment-history-create"),

]