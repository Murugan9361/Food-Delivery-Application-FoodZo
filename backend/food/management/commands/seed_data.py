from django.core.management.base import BaseCommand
from food.seed.seeder import seed_demo_system


class Command(BaseCommand):
    help = 'Seed database with FoodZo canonical 4-role demo data and realistic product catalog'

    def handle(self, *args, **options):
        seed_demo_system(stdout=self.stdout, style=self.style)
        self.stdout.write(self.style.SUCCESS('Successfully seeded canonical FoodZo demo data!'))
