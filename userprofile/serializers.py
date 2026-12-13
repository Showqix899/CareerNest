import os

from rest_framework import serializers
from .models import UserProfile, ProjectDescription, ProjectMedia,CV
from django.contrib.auth import get_user_model
from admin_panel.models import City,Skill

#custom user mode
User = get_user_model()


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".avi"}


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


class ProjectDescriptionSerializer(serializers.ModelSerializer):

    class Meta:
        model = ProjectDescription
        fields = ["id", "user", "title", "description"]
        read_only_fields = ["id", "user"]


class ProjectMediaSerializer(serializers.ModelSerializer):

    class Meta:
        model = ProjectMedia
        fields = ["id", "project", "file", "media_type", "uploaded_at"]
        read_only_fields = ["id", "project", "uploaded_at"]

    def validate(self, attrs):
        """make sure the file extension matches the chosen media_type"""
        file = attrs.get("file")
        media_type = attrs.get("media_type")

        if file and media_type:
            ext = os.path.splitext(file.name)[1].lower()

            if media_type == ProjectMedia.MediaType.IMAGE and ext not in IMAGE_EXTENSIONS:
                raise serializers.ValidationError(
                    {"file": f"Image uploads must be one of: {', '.join(sorted(IMAGE_EXTENSIONS))}."}
                )

            if media_type == ProjectMedia.MediaType.VIDEO and ext not in VIDEO_EXTENSIONS:
                raise serializers.ValidationError(
                    {"file": f"Video uploads must be one of: {', '.join(sorted(VIDEO_EXTENSIONS))}."}
                )

        return attrs


class CVSerializer(serializers.ModelSerializer):
    """cv serializer"""
    class Meta:
        model = CV
        fields = ['id', 'user', 'file', 'title', 'created_at']
        read_only_fields = ['id', 'user', 'created_at']

    def validate(self, attrs):
        if self.instance is None:
            request = self.context.get("request")

            if request and request.user.is_authenticated:
                count = CV.objects.filter(user=request.user).count()

                if count >= 5:
                    raise serializers.ValidationError(
                        "You can only add up to 5 CVs."
                    )
        return attrs
        


#for api schema 
class _ProfileProjectDoc(ProjectDescriptionSerializer):
    media = ProjectMediaSerializer(many=True, read_only=True)

    class Meta(ProjectDescriptionSerializer.Meta):
        fields = ProjectDescriptionSerializer.Meta.fields + ["media"]


class _UserProfileDetailDoc(UserProfileSerializer):
    projects = _ProfileProjectDoc(many=True, read_only=True)
    cvs = CVSerializer(many=True, read_only=True)

    class Meta(UserProfileSerializer.Meta):
        fields = UserProfileSerializer.Meta.fields + ["projects", "cvs"]