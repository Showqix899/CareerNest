from rest_framework import serializers
from django.db.models import Q

from .models import JobReferral
from peer.models import Peer


class JobReferralSerializer(serializers.ModelSerializer):
    """Serializer for creating and viewing job referrals."""

    requester_email = serializers.CharField(source="requester.email", read_only=True)
    referrer_email = serializers.CharField(source="referrer.email", read_only=True)
    job_title = serializers.CharField(source="job.title", read_only=True)
    company_name = serializers.CharField(
        source="job.company.name", read_only=True, allow_null=True
    )
    requester_full_name = serializers.CharField(source="requester.full_name", read_only=True)
    referrer_full_name = serializers.CharField(source="referrer.full_name", read_only=True)

    class Meta:
        model = JobReferral
        fields = [
            "id",
            "requester",
            "requester_email",
            "requester_full_name",
            "referrer",
            "referrer_email",
            "referrer_full_name",
            "job",
            "job_title",
            "company_name",
            "request_message",
            "recommendation_message",
            "status",
            "created_at",
            "updated_at",
            "responded_at",
            "submitted_at",
            "cv_shared",
        ]
        read_only_fields = [
            "id",
            "requester",
            "requester_email",
            "requester_full_name",
            "referrer_email",
            "referrer_full_name",
            "job_title",
            "company_name",
            "created_at",
            "updated_at",
            "responded_at",
            "submitted_at",
        ]


class JobReferralCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating a new referral request.

    The `referrer` field is required: the peer being asked for a referral.
    """

    class Meta:
        model = JobReferral
        fields = ["referrer", "job", "request_message"]

    def validate_referrer(self, value):
        request = self.context["request"]
        requester = request.user

        if value.pk == requester.pk:
            raise serializers.ValidationError("You cannot request a referral from yourself.")

        return value

    def validate(self, data):
        request = self.context["request"]
        requester = request.user
        referrer = data["referrer"]
        job = data["job"]

        # Requester and referrer must be accepted peers
        is_peer = Peer.objects.filter(
            Q(sender=requester, receiver=referrer) | Q(sender=referrer, receiver=requester)
        ).exists()

        if not is_peer:
            raise serializers.ValidationError(
                {"referrer": "Only accepted peers can request referrals."}
            )

        # Prevent duplicate active requests between same requester, referrer, and job
        active = JobReferral.objects.filter(
            requester=requester,
            referrer=referrer,
            job=job,
            status__in=["pending", "accepted"],
        ).exists()

        if active:
            raise serializers.ValidationError(
                {"referrer": "An active referral request already exists for this peer and job."}
            )

        return data


class JobReferralListSerializer(serializers.ModelSerializer):
    """List serializer for referral listings (compact)."""

    referrer_email = serializers.CharField(source="referrer.email", read_only=True)
    referrer_full_name = serializers.CharField(source="referrer.full_name", read_only=True)
    job_title = serializers.CharField(source="job.title", read_only=True)
    company_name = serializers.CharField(
        source="job.company.name", read_only=True, allow_null=True
    )

    class Meta:
        model = JobReferral
        fields = [
            "id",
            "requester_email",
            "referrer_email",
            "referrer_full_name",
            "job_title",
            "company_name",
            "status",
            "created_at",
            "responded_at",
            "submitted_at",
        ]


class JobReferralDetailSerializer(serializers.ModelSerializer):
    """Full detail serializer including candidate profile data and CV sharing status."""

    requester_email = serializers.CharField(source="requester.email", read_only=True)
    referrer_email = serializers.CharField(source="referrer.email", read_only=True)
    job_title = serializers.CharField(source="job.title", read_only=True)
    company_name = serializers.CharField(
        source="job.company.name", read_only=True, allow_null=True
    )

    class Meta:
        model = JobReferral
        fields = [
            "id",
            "requester",
            "requester_email",
            "referrer",
            "referrer_email",
            "job",
            "job_title",
            "company_name",
            "request_message",
            "recommendation_message",
            "status",
            "created_at",
            "updated_at",
            "responded_at",
            "submitted_at",
            "cv_shared",
        ]
        read_only_fields = [
            "id",
            "requester",
            "requester_email",
            "referrer_email",
            "job_title",
            "company_name",
            "created_at",
            "updated_at",
            "responded_at",
            "submitted_at",
        ]


class AcceptReferralSerializer(serializers.Serializer):
    """Serializer for accepting a referral request."""

    recommendation_message = serializers.CharField(
        required=False, allow_blank=True
    )


class SubmitReferralSerializer(serializers.Serializer):
    """Serializer for submitting a referral with a recommendation message."""

    recommendation_message = serializers.CharField(
        required=False, allow_blank=True
    )