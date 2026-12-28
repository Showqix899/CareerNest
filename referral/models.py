import uuid

from django.conf import settings
from django.db import models
from django.core.exceptions import ValidationError

from job_posting.models import JobPost


class JobReferral(models.Model):
    """Model for tracking job referral requests between peers."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        SUBMITTED = "submitted", "Submitted"
        WITHDRAWN = "withdrawn", "Withdrawn"
        HIRED = "hired", "Hired"
        NOT_SELECTED = "not_selected", "Not Selected"

    # Allowed status transitions (enforced in clean() and views)
    TRANSITIONS = {
        Status.PENDING: {Status.ACCEPTED, Status.DECLINED, Status.WITHDRAWN},
        Status.ACCEPTED: {Status.SUBMITTED, Status.WITHDRAWN},
        Status.SUBMITTED: {Status.HIRED, Status.NOT_SELECTED},
        Status.DECLINED: set(),
        Status.WITHDRAWN: set(),
        Status.HIRED: set(),
        Status.NOT_SELECTED: set(),
    }

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="referral_requests_sent",
    )
    referrer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="referral_requests_received",
    )
    job = models.ForeignKey(
        JobPost,
        on_delete=models.CASCADE,
        related_name="referrals",
    )
    request_message = models.TextField(
        blank=True,
        help_text="Optional personalized message from the requester.",
    )
    recommendation_message = models.TextField(
        blank=True,
        null=True,
        help_text="Optional recommendation message from the referrer.",
    )
    cv_shared = models.BooleanField(default=False)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            # requester and referrer cannot be the same user
            models.CheckConstraint(
                condition=~models.Q(requester=models.F("referrer")),
                name="cannot_self_referral",
            ),
            # Prevent duplicate active requests between same requester, referrer, and job
            models.UniqueConstraint(
                fields=["requester", "referrer", "job"],
                condition=models.Q(status__in=["pending", "accepted"]),
                name="unique_active_referral",
            ),
        ]
        indexes = [
            models.Index(fields=["requester"], name="referral_requester_idx"),
            models.Index(fields=["referrer"], name="referral_referrer_idx"),
            models.Index(fields=["job"], name="referral_job_idx"),
            models.Index(fields=["status"], name="referral_status_idx"),
            models.Index(fields=["requester", "status"], name="referral_requester_status_idx"),
            models.Index(fields=["referrer", "status"], name="referral_referrer_status_idx"),
        ]
        ordering = ["-created_at"]

    def clean(self):
        # Validate status transitions
        if self.pk:
            old = JobReferral.objects.get(pk=self.pk)
            self._validate_transition(old.status, self.status)
        else:
            if self.status != Status.PENDING:
                raise ValidationError("New referrals must start as PENDING.")

    def _validate_transition(self, from_status, to_status):
        if from_status == to_status:
            return
        if to_status not in self.TRANSITIONS.get(from_status, set()):
            raise ValidationError(
                f"Invalid status transition from {from_status} to {to_status}."
            )

    def __str__(self):
        return (
            f"{self.requester.email} → {self.referrer.email}: "
            f"{self.job.title} ({self.status})"
        )


class ReferralStatusHistory(models.Model):
    """Track status changes and timestamps for job referrals."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        SUBMITTED = "submitted", "Submitted"
        WITHDRAWN = "withdrawn", "Withdrawn"
        HIRED = "hired", "Hired"
        NOT_SELECTED = "not_selected", "Not Selected"

    job_referral = models.ForeignKey(
        JobReferral,
        on_delete=models.CASCADE,
        related_name="status_history",
    )
    from_status = models.CharField(max_length=20, choices=Status.choices)
    to_status = models.CharField(max_length=20, choices=Status.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="status_history_actions",
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["job_referral"], name="status_history_job_ref"),
            models.Index(fields=["from_status"], name="status_history_from"),
            models.Index(fields=["to_status"], name="status_history_to"),
        ]
        ordering = ["-changed_at"]

    def __str__(self):
        return (
            f"{self.job_referral.id}: {self.from_status} → {self.to_status} "
            f"by {self.changed_by.email} at {self.changed_at}"
        )