from django.core.management.base import BaseCommand
from admin_panel.models import City


CITIES = [
    "Dhaka", "Chattogram", "Khulna", "Rajshahi", "Sylhet",
    "Barishal", "Rangpur", "Mymensingh", "Cumilla", "Gazipur",
    "Narayanganj", "Noakhali", "Feni", "Bogura", "Cox's Bazar",
]


class Command(BaseCommand):
    help = "seed cities"

    def handle(self, *args, **options):
        created_count = 0

        for name in CITIES:
            #get_or_create avoids duplicates if run again
            _, created = City.objects.get_or_create(name=name)
            if created:
                created_count += 1

        self.stdout.write(self.style.SUCCESS(f"{created_count} cities added"))