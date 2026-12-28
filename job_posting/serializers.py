from rest_framework import serializers
from .models import JobPost,AppliedJob
from django.db import transaction

#job posting serializer
class JobPostSerializer(serializers.ModelSerializer):
    
    class Meta:
        model = JobPost
        fields = "__all__"
        read_only_fields = ["owner","created_at","updated_at"]
        extra_kwargs = {
            "salary": {"min_value": 0},
            "salary_min": {"min_value": 0},
            "salary_max": {"min_value": 0},
            "max_applicant":{"min_value":1},
        }
        
    def validate(self,attrs):
        
        has_salary = attrs.get("salary") is not None
        has_range = attrs.get("salary_min") is not None or attrs.get("salary_max") is not None
        
        #both can not be given together
        if has_salary and has_range:
            raise serializers.ValidationError(
                {"salary": "Give either salary or salary range, not both."}
            )
        
        #on update, the new type replaces the old one
        if has_salary:
            attrs["salary_min"] = None
            attrs["salary_max"] = None
        elif has_range:
            attrs["salary"] = None
        
        #use old value if a field is not sent (PATCH)
        salary_min = attrs.get("salary_min",getattr(self.instance,"salary_min",None))
        salary_max = attrs.get("salary_max",getattr(self.instance,"salary_max",None))
        
        if (salary_min is None) != (salary_max is None):
            raise serializers.ValidationError(
                {"salary_range": "Both salary_min and salary_max are required."}
            )
        
        if salary_min is not None and salary_min > salary_max:
            raise serializers.ValidationError(
                {"salary_range": "salary_min can not be greater than salary_max."}
            )
        
        return attrs


#applied job serializer
class AppliedJobSerializer(serializers.ModelSerializer):
    
    cv_file = serializers.FileField(source="cv.file",read_only=True)
    
    
    class Meta:
        model = AppliedJob
        fields = "__all__"
        read_only_fields = ["applicant","status","applied_at"]
        extra_kwargs = {"cv": {"required": True, "allow_null": False}}
        validators = [] #duplicate check is done in validate_job
        
    def validate_job(self,job):
        
        user = self.context["request"].user
        
        if not job.status:
            raise serializers.ValidationError("This job is closed.")
        
        if job.owner == user:
            raise serializers.ValidationError("You can not apply to your own job.")
        
        if AppliedJob.objects.filter(applicant=user,job=job).exists():
            raise serializers.ValidationError("You already applied to this job.")
        
        return job
    
    def validate_cv(self, cv):
        if cv.user != self.context["request"].user:
            raise serializers.ValidationError("CV not found.")
        return cv

    @transaction.atomic
    def create(self, validated_data):
        # lock the job so two people can't take the last slot
        job = JobPost.objects.select_for_update().get(pk=validated_data["job"].pk)

        if job.applications.filter(applicant=validated_data["applicant"]).exists():
            raise serializers.ValidationError({"job": ["You already applied to this job."]})

        if job.max_applicant is not None and job.applications.count() >= job.max_applicants:
            raise serializers.ValidationError({"job": ["Application limit reached."]})

        return super().create(validated_data)