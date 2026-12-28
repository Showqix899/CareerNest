from django.db import models
import uuid
from accounts.models import User
from django.core.exceptions import ValidationError
from admin_panel.models import Skill,City,Company


#user profile 
class UserProfile(models.Model):
    
    id = models.UUIDField(unique=True,primary_key=True,default=uuid.uuid4,editable=False)
    user = models.OneToOneField(User,on_delete=models.CASCADE,related_name="profiles")
    profile_pic = models.FileField(upload_to='static/profile_pic',null=True,blank=True)
    address=models.TextField(null=True,blank=True)
    city = models.ForeignKey(City,on_delete=models.CASCADE,related_name='cities')
    Skills=models.ManyToManyField(Skill,related_name="skills")
    experiance=models.TextField(null=True,blank=True)
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    
    
    def __str__(self):
        return f"{self.user.email}'s profile"
    
#project description 
class ProjectDescription(models.Model):
    
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    user = models.ForeignKey(User,on_delete=models.CASCADE)
    title = models.CharField(max_length=100,null=True,blank=True)
    description = models.TextField(null=True,blank=True)
        
    def __str__(self):
        return self.title
    
#prject media
class ProjectMedia(models.Model):
    
    class MediaType(models.TextChoices):
        IMAGE='image','Image'
        VIDEO='video','Video'
        
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(ProjectDescription, on_delete=models.CASCADE, related_name='proj_des')
    file = models.FileField(upload_to='static/project_media/')
    media_type = models.CharField(max_length=10, choices=MediaType.choices)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.media_type} for {self.project.title}"



#user's cv
class CV(models.Model):

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )
    
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='cvs'
    )

    file = models.FileField(upload_to='static/cvs')

    title = models.CharField(max_length=150)

    created_at = models.DateTimeField(auto_now_add=True)
    
    
    
class CareerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="career_profile")
    skills = models.JSONField(default=list, blank=True)
    job_titles = models.JSONField(default=list, blank=True)
    experience_years = models.PositiveSmallIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)


# EMPLOYMENT HISTORY - for identifying peers who work at a hiring company
class EmploymentHistory(models.Model):
    class Status(models.TextChoices):
        current = "current", "Currently working here"
        past = "past", "Past employment"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="employment_history",
    )
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="employees",
    )
    title = models.CharField(max_length=200)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["user"], name="employment_user_idx"),
            models.Index(fields=["company"], name="employment_company_idx"),
            models.Index(
                fields=["company", "is_current"],
                name="employment_company_current_idx",
            ),
            models.Index(
                fields=["user", "company"],
                name="employment_user_company_idx",
            ),
        ]
        ordering = ["-start_date"]

    def clean(self):
        if self.is_current and self.end_date:
            raise ValidationError("Current employment must not have an end date.")
        if not self.is_current and not self.end_date:
            raise ValidationError("Non-current employment must have an end date.")
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError("Start date must not be after end date.")

    def save(self, *args, **kwargs):
        self.full_clean()
        # ensure only one current role per company per user
        if self.is_current:
            EmploymentHistory.objects.filter(
                user=self.user, company=self.company, is_current=True
            ).exclude(pk=self.pk).update(is_current=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.email} at {self.company.name}"
    