from accounts.models import User
from django.db import models
import uuid
from django.db.models import Q
from django.conf import settings

from admin_panel.models import Skill

#peer request 
class PeerRequest(models.Model):
    
    class STATUS(models.TextChoices):
        
        pending = "pending", "Pending"
        accepted = "accepted", "Accepted"
        reject = "reject", "Reject"
        
        
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_peer_requests")
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_peer_requests")
    status = models.CharField(
        max_length=20,
        choices=STATUS.choices,
        default=STATUS.pending,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    #seting up constraints and indexes
    class Meta:
        
        constraints = [
            models.UniqueConstraint(
                fields = ["sender","receiver"],
                name="unique_sender_receiver"
            )
        ]

        indexes = [
            models.Index(fields=["receiver","status"]),
            models.Index(fields=["sender","status"])
        ]
    
    def __str__(self):
        return f"{self.sender.full_name} sent peer request to {self.receiver.full_name}"
    
    
    
#peers 
class Peer(models.Model):
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="peers_as_sender")
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name="peers_as_receiver")
    responded_at = models.DateTimeField(auto_now_add=True)

    
    def __str__(self):
        return f"{self.sender.full_name} is connected to {self.receiver.full_name}"



class SkillEndorsement(models.Model):

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    endorser = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="given_endorsements"
    )

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_endorsements"
    )

    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name="endorsements"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:

        constraints = [
            models.UniqueConstraint(
                fields=["endorser", "recipient", "skill"],
                name="unique_skill_endorsement"
            ),
            models.CheckConstraint(
                condition=~Q(endorser=models.F("recipient")),
                name="cannot_endorse_self"
            )
        ]

        indexes = [
            models.Index(fields=["recipient", "skill"]),
            models.Index(fields=["endorser"])
        ]

        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"{self.endorser.full_name} endorsed "
            f"{self.recipient.full_name} for {self.skill}"
        )