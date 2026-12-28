import uuid
from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Type(models.TextChoices):
        PEER_REQUEST_SENT = "peer_request_sent", "Peer request sent"
        PEER_REQUEST_ACCEPTED = "peer_request_accepted", "Peer request accepted"
        # Job referral notifications
        JOB_REFERRAL_SENT = "job_referral_sent", "Job referral request sent"
        JOB_REFERRAL_ACCEPTED = "job_referral_accepted", "Job referral request accepted"
        JOB_REFERRAL_DECLINED = "job_referral_declined", "Job referral request declined"
        JOB_REFERRAL_SUBMITTED = "job_referral_submitted", "Referral submitted"
        JOB_REFERRAL_WITHDRAWN = "job_referral_withdrawn", "Referral withdrawn"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                  related_name="notifications")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              null=True, blank=True, related_name="+")
    type = models.CharField(max_length=50, choices=Type.choices)
    message = models.CharField(max_length=255)
    data = models.JSONField(default=dict, blank=True)  # ids the frontend needs
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["recipient", "is_read"])]