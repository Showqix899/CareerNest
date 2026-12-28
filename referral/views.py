from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import JobReferral, ReferralStatusHistory
from .serializers import (
    JobReferralSerializer,
    JobReferralCreateSerializer,
    JobReferralListSerializer,
    JobReferralDetailSerializer,
)
from peer.models import Peer, PeerRequest
from userprofile.models import CV
from notifications.services import notify


class CreateReferralRequestView(APIView):
    """Create a new job referral request to an accepted peer."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = JobReferralCreateSerializer(
            data=request.data, context={"request": request}
        )

        if serializer.is_valid():
            with transaction.atomic():
                referral = serializer.save()
                notify(
                    recipient=referral.referrer,
                    actor=request.user,
                    type="job_referral_sent",
                    message=f"{request.user.full_name} requested a job referral from you",
                    data={"referral_id": str(referral.id)},
                )
                return Response(
                    JobReferralSerializer(referral).data,
                    status=status.HTTP_201_CREATED,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ListIncomingReferralRequestsView(APIView):
    """List incoming referral requests for the authenticated user."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user_id = request.user.id
        referrals = (
            JobReferral.objects.filter(referrer_id=user_id)
            .select_related("requester", "job")
            .order_by("-created_at")
        )
        serializer = JobReferralListSerializer(referrals, many=True)
        return Response(serializer.data)


class ListOutgoingReferralRequestsView(APIView):
    """List outgoing referral requests sent by the authenticated user."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user_id = request.user.id
        referrals = (
            JobReferral.objects.filter(requester_id=user_id)
            .select_related("referrer", "job")
            .order_by("-created_at")
        )
        serializer = JobReferralListSerializer(referrals, many=True)
        return Response(serializer.data)


class RetrieveReferralView(APIView):
    """Retrieve details of a specific referral."""

    permission_classes = [IsAuthenticated]

    def get(self, request, id):
        referral = get_object_or_404(
            JobReferral.objects.select_related("requester", "referrer", "job"),
            id=id,
        )

        if referral.requester != request.user and referral.referrer != request.user:
            return Response(
                {"message": "You are not authorized to view this referral."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = JobReferralDetailSerializer(referral)
        return Response(serializer.data)


class ReferralStatusHistoryView(APIView):
    """Get the status history of a specific referral."""

    permission_classes = [IsAuthenticated]

    def get(self, request, id):
        referral = get_object_or_404(JobReferral, id=id)

        if referral.requester != request.user and referral.referrer != request.user:
            return Response(
                {"message": "You are not authorized to view this referral."},
                status=status.HTTP_403_FORBIDDEN,
            )

        history = (
            ReferralStatusHistory.objects.filter(job_referral=referral)
            .select_related("changed_by")
            .order_by("-changed_at")
        )

        data = [
            {
                "from_status": h.from_status,
                "to_status": h.to_status,
                "changed_by": str(h.changed_by_id),
                "changed_at": h.changed_at.isoformat() if h.changed_at else None,
            }
            for h in history
        ]

        return Response({"id": str(referral.id), "status": referral.status, "history": data})


class WithdrawReferralView(APIView):
    """Withdraw a referral request (requester only)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        referral = get_object_or_404(JobReferral, id=id)

        if referral.requester != request.user:
            return Response(
                {"message": "Only the requester can withdraw their referral request."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if referral.status not in ["pending", "accepted"]:
            return Response(
                {
                    "message": f"Cannot withdraw referral in '{referral.status}' state."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            previous_status = referral.status
            referral.status = "withdrawn"
            ReferralStatusHistory.objects.create(
                job_referral=referral,
                from_status=previous_status,
                to_status="withdrawn",
                changed_by=request.user,
            )
            referral.save()

        notify(
            recipient=referral.referrer,
            actor=request.user,
            type="job_referral_withdrawn",
            message=f"{request.user.full_name} withdrew their referral request",
            data={"referral_id": str(referral.id)},
        )

        return Response(JobReferralSerializer(referral).data)


class AcceptReferralView(APIView):
    """Accept a referral request."""

    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        referral = get_object_or_404(JobReferral, id=id)

        if referral.referrer != request.user:
            return Response(
                {"message": "Only the referrer can accept this referral request."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if referral.status != "pending":
            return Response(
                {"message": f"Cannot accept referral in '{referral.status}' state."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            referral.status = "accepted"
            referral.responded_at = timezone.now()
            referral.save()
            ReferralStatusHistory.objects.create(
                job_referral=referral,
                from_status="pending",
                to_status="accepted",
                changed_by=request.user,
            )

        notify(
            recipient=referral.requester,
            actor=request.user,
            type="job_referral_accepted",
            message=f"{request.user.full_name} accepted your referral request",
            data={"referral_id": str(referral.id)},
        )

        return Response(JobReferralSerializer(referral).data)


class DeclineReferralView(APIView):
    """Decline a referral request."""

    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        referral = get_object_or_404(JobReferral, id=id)

        if referral.referrer != request.user:
            return Response(
                {"message": "Only the referrer can decline this referral request."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if referral.status != "pending":
            return Response(
                {"message": f"Cannot decline referral in '{referral.status}' state."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            referral.status = "declined"
            referral.responded_at = timezone.now()
            referral.save()
            ReferralStatusHistory.objects.create(
                job_referral=referral,
                from_status="pending",
                to_status="declined",
                changed_by=request.user,
            )

        notify(
            recipient=referral.requester,
            actor=request.user,
            type="job_referral_declined",
            message=f"{request.user.full_name} declined your referral request",
            data={"referral_id": str(referral.id)},
        )

        return Response(JobReferralSerializer(referral).data)


class SubmitReferralView(APIView):
    """Submit a referral after accepting the request."""

    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        referral = get_object_or_404(JobReferral, id=id)

        if referral.referrer != request.user:
            return Response(
                {"message": "Only the referrer can submit the referral."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if referral.status != "accepted":
            return Response(
                {
                    "message": f"Cannot submit referral. Current state is '{referral.status}'. "
                    "Referrer must first accept the request."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        recommendation_message = request.data.get("recommendation_message", "")
        with transaction.atomic():
            referral.status = "submitted"
            referral.recommendation_message = recommendation_message
            referral.submitted_at = timezone.now()
            referral.save()
            ReferralStatusHistory.objects.create(
                job_referral=referral,
                from_status="accepted",
                to_status="submitted",
                changed_by=request.user,
            )

        notify(
            recipient=referral.requester,
            actor=request.user,
            type="job_referral_submitted",
            message=f"{request.user.full_name} submitted a referral for you",
            data={"referral_id": str(referral.id)},
        )

        return Response(JobReferralSerializer(referral).data)


class ShareCvWithReferrerView(APIView):
    """Share the requester's CV with the referrer of a referral."""

    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        referral = get_object_or_404(JobReferral, id=id)

        if referral.requester != request.user:
            return Response(
                {"message": "Only the requester can share their CV."},
                status=status.HTTP_403_FORBIDDEN,
            )

        cv_id = request.data.get("cv_id")
        if not cv_id:
            return Response(
                {"message": "cv_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        cv = get_object_or_404(CV, pk=cv_id, user=request.user)
        referral.cv_shared = True
        referral.save(update_fields=["cv_shared"])

        return Response(
            {"message": "CV shared with the referrer.", "cv_id": str(cv.id)},
            status=status.HTTP_200_OK,
        )


class ReferralCvView(APIView):
    """Referrer views the candidate's CVs, only when the candidate has shared them."""

    permission_classes = [IsAuthenticated]

    def get(self, request, id):
        referral = get_object_or_404(JobReferral, id=id)

        if referral.referrer != request.user:
            return Response(
                {"message": "Only the referrer can view the candidate's CV."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not referral.cv_shared:
            return Response(
                {"message": "The candidate has not shared their CV."},
                status=status.HTTP_403_FORBIDDEN,
            )

        cvs = CV.objects.filter(user=referral.requester).order_by("-created_at")
        data = [
            {
                "id": str(cv.id),
                "title": cv.title,
                "file": cv.file.url if cv.file else None,
                "created_at": cv.created_at.isoformat() if cv.created_at else None,
            }
            for cv in cvs
        ]
        return Response({"referral_id": str(referral.id), "cvs": data})


class JobPostReferrersView(APIView):
    """Available referrers for a particular job: accepted peers working at its company."""

    permission_classes = [IsAuthenticated]

    def get(self, request, job_id):
        from job_posting.models import JobPost

        job = get_object_or_404(JobPost.objects.select_related("company"), id=job_id)

        user = request.user

        # No company on the job -> nobody can be matched as a referrer
        if job.company is None:
            return Response(
                {
                    "job": job.title,
                    "company": None,
                    "referrers": [],
                }
            )

        # Collect the authenticated user's accepted peer IDs
        peer_ids = set()
        peers = Peer.objects.filter(Q(sender=user) | Q(receiver=user)).values_list(
            "sender_id", "receiver_id"
        )
        for sender_id, receiver_id in peers:
            other = receiver_id if sender_id == user.id else sender_id
            peer_ids.add(other)

        if not peer_ids:
            return Response(
                {
                    "job": job.title,
                    "company": job.company.name if job.company else None,
                    "referrers": [],
                }
            )

        from userprofile.models import EmploymentHistory
        from accounts.models import User

        peers = (
            User.objects.filter(
                id__in=peer_ids,
                employment_history__company=job.company,
                employment_history__is_current=True,
            )
            .distinct()
            .values("id", "email", "full_name")
        )

        return Response(
            {
                "job": job.title,
                "company": job.company.name if job.company else None,
                "referrers": list(peers),
            }
        )