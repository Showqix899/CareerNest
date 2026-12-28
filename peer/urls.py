
from django.urls import path
from .views import SendPeerRequestView,ListPeerRequestView,AcceptingPeerRequest,RjectPeerRequest,PeerListView,PeerCancelation,CreateEndorsementView,UserEndorsementListView,DeleteEndorsementView,UserSkillEndorsementView

urlpatterns = [
    path(
        "send-request/",
        SendPeerRequestView.as_view(),
        name="send_peer_request"
    ),
    path(
        "peer-request-list",
        ListPeerRequestView.as_view(),
        name="peer-request-list"
    ),
    path(
        "accepte/<uuid:id>/",
        AcceptingPeerRequest.as_view(),
        name="accepte"
    ),
    path(
        "reject/<uuid:id>/",
        RjectPeerRequest.as_view(),
        name="reject"
    ),
    path("peer-list/",PeerListView.as_view(),name="peer-list"),
    path("cancel/<uuid:id>/",PeerCancelation.as_view(),name="cacel"),
     # Create endorsement
    path(
        "endorsements/",
        CreateEndorsementView.as_view(),
        name="create-endorsement"
    ),

    # Get endorsements of a user
    path(
        "endorsements/user/<uuid:user_id>/",
        UserEndorsementListView.as_view(),
        name="user-endorsements"
    ),

    # Delete endorsement
    path(
        "endorsements/<uuid:pk>/",
        DeleteEndorsementView.as_view(),
        name="delete-endorsement"
    ),
    path(
    "endorsements/user/<uuid:user_id>/skills/",
    UserSkillEndorsementView.as_view(),
    name="user-skill-endorsements"
),
    
]
