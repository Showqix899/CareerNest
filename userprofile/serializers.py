from rest_framework import serializers
from .models import UserProfile
from django.contrib.auth import get_user_model
from admin_panel.models import City,Skill

#custom user mode 
User = get_user_model()




class UserProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = UserProfile

        fields = [
            "id",
            "user",
            "profile_pic",
            "address",
            "city",
            "Skills",
            "experiance",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "user",
            "created_at",
            "updated_at",
        ]