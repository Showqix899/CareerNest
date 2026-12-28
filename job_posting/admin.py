from django.contrib import admin
from .models import JobPost,AppliedJob
# Register your models here.

@admin.register(JobPost)
@admin.register(AppliedJob)


class MyModelAdmin(admin.ModelAdmin):
    pass