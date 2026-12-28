from django.core.management.base import BaseCommand
from admin_panel.models import Skill


SKILLS = [
    #cse / it
    "Python", "Django", "Django REST Framework", "JavaScript", "TypeScript",
    "React", "Node.js", "Express.js", "PostgreSQL", "MySQL",
    "MongoDB", "Redis", "Docker", "Git", "Linux",
    "HTML", "CSS", "Tailwind CSS", "Figma", "Software Testing",

    #business and management
    "Accounting", "Bookkeeping", "Financial Analysis", "Human Resource Management",
    "Project Management", "Business Development", "Supply Chain Management",

    #marketing and sales
    "Digital Marketing", "SEO", "Social Media Marketing", "Sales", "Customer Service",

    #creative and media
    "Graphic Design", "Video Editing", "Photography", "Content Writing", "Translation",

    #office and communication
    "Microsoft Excel", "Data Entry", "Communication", "English Speaking",

    #education and health
    "Teaching", "Nursing", "Pharmacy",

    #engineering and technical
    "AutoCAD", "Civil Engineering", "Electrical Maintenance", "Mechanical Maintenance",

    #service and others
    "Cooking", "Driving", "Tailoring", "Event Management",
]


class Command(BaseCommand):
    help = "seed skills"

    def handle(self, *args, **options):
        created_count = 0

        for name in SKILLS:
            _, created = Skill.objects.get_or_create(name=name)
            if created:
                created_count += 1

        self.stdout.write(self.style.SUCCESS(f"{created_count} skills added"))