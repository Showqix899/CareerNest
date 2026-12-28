from django.contrib import admin
from .models import CV,ProjectDescription,ProjectMedia,UserProfile,CareerProfile

@admin.register(UserProfile)
@admin.register(ProjectDescription)
@admin.register(ProjectMedia)
@admin.register(CV)
@admin.register(CareerProfile)


class MyModelAdmin(admin.ModelAdmin):
    pass