from django.urls import path
from . import views

urlpatterns = [
    path("", views.JobPostListCreateView.as_view()),
    path("mine/", views.MyJobPostListView.as_view()),
    path("<uuid:id>/", views.JobPostDetailView.as_view()),
    path("<uuid:id>/applicants/", views.JobApplicantListView.as_view()),
    path("applications/", views.ApplyJobView.as_view()),
    path("applications/mine/", views.MyApplicationListView.as_view()),
    path("applications/<uuid:id>/", views.WithdrawApplicationView.as_view()),
    path("recomended/",views.RecommendedJobView.as_view()),
]