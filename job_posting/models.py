from django.db import models
import uuid

# Create your models here.
#import models 
from accounts.models import User
from admin_panel.models import Skill,City,Company
from userprofile.models import CV

from django.contrib.postgres.indexes import GinIndex, OpClass
from django.db.models.functions import Upper


#job posting 
class JobPost(models.Model):
    
    class Meta:
        indexes = [
            models.Index(fields=["status", "-created_at"], name="job_status_date"),
            models.Index(fields=["city", "status", "-created_at"], name="job_city_date"),
        ]
    
    class JobType(models.TextChoices):
        
        intern = "intern", "Intern"
        fresher = "fresher", "Fresher"
        junior = "junior", "Junior"
        mid = "mid", "Mid"
        senior = "senior", "Senior"
    
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    owner = models.ForeignKey(User,on_delete=models.CASCADE,related_name="job_posts")
    title = models.CharField(max_length=220)
    description = models.TextField()
    job_type = models.CharField(max_length=20,choices=JobType.choices,default=JobType.fresher)
    experience_years = models.PositiveSmallIntegerField(default=0)
    skill = models.ManyToManyField(Skill,related_name="job_posts")
    city = models.ForeignKey(City,on_delete=models.PROTECT,related_name="job_posts")
    address = models.CharField(max_length=200,null=True,blank=True)
    status = models.BooleanField(default=True)
    salary = models.DecimalField(max_digits=10,decimal_places=2,null=True,blank=True)
    salary_min = models.DecimalField(max_digits=10,decimal_places=2,null=True,blank=True)
    salary_max = models.DecimalField(max_digits=10,decimal_places=2,null=True,blank=True)
    vacancy = models.PositiveIntegerField(null=True,blank=True)
    mail= models.EmailField(null=True,blank=True)
    contact_number = models.CharField(max_length=20,null=True,blank=True)
    apply_link = models.URLField(null=True,blank=True)
    company = models.ForeignKey(Company,on_delete=models.CASCADE,related_name="job_posts",null=True,blank=True)
    max_applicant = models.PositiveBigIntegerField(null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__ (self):
        return f"{self.title}"


#applied candidate 
class AppliedJob(models.Model):
    
    class ApplicantStatus(models.TextChoices):
        
        applied = "applied", "Applied"
        not_applied = "not_applied", "Not_applied"
        
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    applicant = models.ForeignKey(User,on_delete=models.CASCADE,related_name="applications")
    cv = models.ForeignKey(
        CV,  # use "app_name.CV" if CV is in another app
        on_delete=models.SET_NULL,
        related_name="applications",
        null=True,
        blank=True,
    )
    job = models.ForeignKey(JobPost,on_delete=models.CASCADE,related_name="applications")
    applied_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20,choices=ApplicantStatus.choices,default=ApplicantStatus.applied)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["applicant","job"],name="unique_job_application")
        ]
    
    def __str__(self):
        return f"{self.job.title}"