import random

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from admin_panel.models import Skill, City
from job_posting.models import JobPost
from config.cache_set import bump_version


OWNER_ID = "d6e87955-61c4-4b8f-9f03-14884c0ef920"

#title : skills
JOBS = {
    "Backend Developer": ["Python", "Django", "PostgreSQL"],
    "Django Developer": ["Django", "Django REST Framework", "Redis"],
    "Frontend Developer": ["JavaScript", "React", "Tailwind CSS"],
    "Node.js Developer": ["Node.js", "Express.js", "MongoDB"],
    "DevOps Engineer": ["Docker", "Linux", "Git"],
    "QA Engineer": ["Software Testing", "Git"],
    "UI/UX Designer": ["Figma", "HTML", "CSS"],
    "Accountant": ["Accounting", "Bookkeeping", "Microsoft Excel"],
    "Financial Analyst": ["Financial Analysis", "Microsoft Excel"],
    "HR Executive": ["Human Resource Management", "Communication"],
    "Project Coordinator": ["Project Management", "Communication"],
    "Business Development Executive": ["Business Development", "Sales"],
    "Digital Marketer": ["Digital Marketing", "SEO", "Social Media Marketing"],
    "Sales Executive": ["Sales", "Communication"],
    "Customer Support Agent": ["Customer Service", "English Speaking"],
    "Graphic Designer": ["Graphic Design", "Figma"],
    "Video Editor": ["Video Editing", "Photography"],
    "Content Writer": ["Content Writing", "SEO"],
    "Translator": ["Translation", "English Speaking"],
    "Data Entry Operator": ["Data Entry", "Microsoft Excel"],
    "English Teacher": ["Teaching", "English Speaking"],
    "Staff Nurse": ["Nursing", "Communication"],
    "Pharmacist": ["Pharmacy", "Customer Service"],
    "Civil Engineer": ["Civil Engineering", "AutoCAD"],
    "Electrician": ["Electrical Maintenance"],
    "Mechanical Technician": ["Mechanical Maintenance"],
    "Chef": ["Cooking"],
    "Driver": ["Driving"],
    "Tailor": ["Tailoring"],
    "Event Coordinator": ["Event Management", "Communication"],
}

#job type : (experience years, base salary)
LEVELS = {
    "intern": ([0], 8000),
    "fresher": ([0], 18000),
    "junior": ([1, 2], 25000),
    "mid": ([3, 4], 45000),
    "senior": ([5, 6, 8], 70000),
}


class Command(BaseCommand):
    help = "seed job posts"

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=60)
        parser.add_argument("--owner", default=OWNER_ID)
        parser.add_argument("--clear", action="store_true", help="delete the owner's jobs first")

    @transaction.atomic
    def handle(self, *args, **options):
        owner = User.objects.filter(id=options["owner"]).first()
        if owner is None:
            raise CommandError("user not found")

        cities = list(City.objects.all())
        if not cities or not Skill.objects.exists():
            raise CommandError("run city_seed and skills first")

        if options["clear"]:
            JobPost.objects.filter(owner=owner).delete()

        titles = list(JOBS)

        for i in range(options["count"]):
            title = titles[i % len(titles)]
            job_type = random.choice(list(LEVELS))
            years, base = LEVELS[job_type]

            #either fixed salary or salary range, never both
            salary = salary_min = salary_max = None

            if random.choice([True, False]):
                salary = base
            else:
                salary_min = base
                salary_max = base + 10000

            job = JobPost.objects.create(
                owner=owner,
                title=title,
                description=f"We are looking for a {title} to join our team.",
                job_type=job_type,
                experience_years=random.choice(years),
                city=random.choice(cities),
                address="Main Road",
                salary=salary,
                salary_min=salary_min,
                salary_max=salary_max,
                vacancy=random.randint(1, 5),
                mail="hr@example.com",
                contact_number="+8801700000000",
            )
            job.skill.set(Skill.objects.filter(name__in=JOBS[title]))

        transaction.on_commit(lambda: bump_version("all", "job_post"))
        self.stdout.write(self.style.SUCCESS(f"{options['count']} jobs seeded"))