from django.urls import path
from . import views

urlpatterns = [
    # Create a referral request
    path("", views.CreateReferralRequestView.as_view(), name="create_referral"),

    # List incoming referral requests (for the authenticated user)
    path("incoming/", views.ListIncomingReferralRequestsView.as_view(), name="incoming_referrals"),

    # List outgoing referral requests (sent by the authenticated user)
    path("outgoing/", views.ListOutgoingReferralRequestsView.as_view(), name="outgoing_referrals"),

    # Retrieve a single referral
    path("<uuid:id>/", views.RetrieveReferralView.as_view(), name="retrieve_referral"),

    # Withdraw a referral request (requester only)
    path("<uuid:id>/withdraw/", views.WithdrawReferralView.as_view(), name="withdraw_referral"),

    # Accept a referral request (referrer only)
    path("<uuid:id>/accept/", views.AcceptReferralView.as_view(), name="accept_referral"),

    # Decline a referral request (referrer only)
    path("<uuid:id>/decline/", views.DeclineReferralView.as_view(), name="decline_referral"),

    # Submit a referral (referrer only, with recommendation message)
    path("<uuid:id>/submit/", views.SubmitReferralView.as_view(), name="submit_referral"),

    # Share the requester's CV with the referrer of a referral
    path("<uuid:id>/cv-share/", views.ShareCvWithReferrerView.as_view(), name="share_cv"),

    # Referrer view candidate's CVs (only if candidate has shared them)
    path("<uuid:id>/cvs/", views.ReferralCvView.as_view(), name="referral_cvs"),

    # Available referrers for a particular job: accepted peers working at its company
    path("job/<uuid:job_id>/referrers/", views.JobPostReferrersView.as_view(), name="job_referrers"),

    # Referral status history
    path("<uuid:id>/history/", views.ReferralStatusHistoryView.as_view(), name="referral_status_history"),
]