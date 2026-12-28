from rest_framework import serializers
from .models import Peer,PeerRequest
from .models import User,SkillEndorsement
from django.db.models import Q


from .models import Peer, PeerRequest, User


class SendPeerRequestSerializer(serializers.Serializer):
    """input receiver id"""

    receiver = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())

    def _existing_request(self, other_user):
        me = self.context["request"].user
        return PeerRequest.objects.filter(
            Q(sender=me, receiver=other_user) | Q(sender=other_user, receiver=me)
        ).first()

    def validate_receiver(self, value):
        me = self.context["request"].user

        if value.pk == me.pk:
            raise serializers.ValidationError("You can not send a request to yourself")

        existing = self._existing_request(value)

        if existing:
            if existing.status == PeerRequest.STATUS.pending:
                raise serializers.ValidationError("A peer request already exists")
            if existing.status == PeerRequest.STATUS.accepted:
                raise serializers.ValidationError("You are already peers")
            # rejected -> allowed, handled in create()

        return value

    def create(self, validated_data):
        sender = self.context["request"].user
        receiver = validated_data["receiver"]

        existing = self._existing_request(receiver)

        # reopen a previously rejected request instead of creating a duplicate
        if existing and existing.status == PeerRequest.STATUS.reject:
            existing.sender = sender
            existing.receiver = receiver
            existing.status = PeerRequest.STATUS.pending
            existing.save()
            return existing

        return PeerRequest.objects.create(sender=sender, receiver=receiver)
    
#peer request serializer
class PeerRequestSerialzer(serializers.ModelSerializer):
    
    class Meta:
        model = PeerRequest
        fields= ["id","sender","receiver","status","created_at"]
        read_only_fields = fields
    
        
        
#peer serializer 
class PeerSerializer(serializers.ModelSerializer):
    
    class Meta:
        
        model = Peer
        fields = ["id","sender","receiver","responded_at"]
        read_only_fields = fields
        
class SkillEndorsementSerializer(serializers.ModelSerializer):

    endorser_name = serializers.CharField(
        source="endorser.full_name",
        read_only=True
    )

    recipient_name = serializers.CharField(
        source="recipient.full_name",
        read_only=True
    )

    skill_name = serializers.CharField(
        source="skill.name",
        read_only=True
    )

    class Meta:

        model = SkillEndorsement

        fields = [
            "id",
            "endorser",
            "endorser_name",
            "recipient",
            "recipient_name",
            "skill",
            "skill_name",
            "created_at"
        ]

        read_only_fields = [
            "id",
            "endorser",
            "created_at"
        ]

    def validate(self, attrs):

        request = self.context["request"]

        endorser = request.user
        recipient = attrs.get("recipient")
        skill = attrs.get("skill")

        # Prevent self endorsement
        if endorser == recipient:
            raise serializers.ValidationError(
                "You cannot endorse your own skills."
            )

        # Check accepted peer relationship
        is_peer = Peer.objects.filter(
            Q(sender=endorser, receiver=recipient) |
            Q(sender=recipient, receiver=endorser)
        ).exists()

        if not is_peer:
            raise serializers.ValidationError(
                "You can only endorse your accepted peers."
            )

        # Check whether the skill belongs to recipient
        try:
            recipient_profile = recipient.profiles
        except Exception:
            raise serializers.ValidationError(
                "Recipient profile does not exist."
            )

        if not recipient_profile.Skills.filter(
            pk=skill.pk
        ).exists():

            raise serializers.ValidationError(
                "This skill does not belong to the recipient's profile."
            )

        # Prevent duplicate endorsement
        if SkillEndorsement.objects.filter(
            endorser=endorser,
            recipient=recipient,
            skill=skill
        ).exists():

            raise serializers.ValidationError(
                "You have already endorsed this skill."
            )

        return attrs

    def create(self, validated_data):

        validated_data["endorser"] = self.context["request"].user

        return super().create(validated_data)