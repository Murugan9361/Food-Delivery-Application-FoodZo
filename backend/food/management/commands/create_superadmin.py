from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from food.models import UserProfile, Wallet


class Command(BaseCommand):
    help = 'Create or update a Super Admin user (role=SUPER_ADMIN, is_staff=True, is_superuser=True)'

    def add_arguments(self, parser):
        parser.add_argument('--username', type=str, default='superadmin', help='Super admin username')
        parser.add_argument('--password', type=str, default='admin1234', help='Super admin password')
        parser.add_argument('--email', type=str, default='superadmin@foodzo.com', help='Super admin email')

    def handle(self, *args, **options):
        username = options['username']
        password = options['password']
        email = options['email']

        user, created = User.objects.get_or_create(
            username=username,
            defaults={'email': email, 'is_staff': True, 'is_superuser': True}
        )
        user.email = email
        user.is_staff = True
        user.is_superuser = True
        user.set_password(password)
        user.save()

        profile, p_created = UserProfile.objects.get_or_create(
            user=user,
            defaults={'role': 'SUPER_ADMIN', 'full_name': 'Platform Super Admin', 'phone': '9999999990'}
        )
        profile.role = 'SUPER_ADMIN'
        profile.full_name = 'Platform Super Admin'
        profile.save()

        Wallet.objects.get_or_create(user=user)

        action = "Created" if created else "Updated"
        self.stdout.write(self.style.SUCCESS(f"{action} Super Admin '{username}' successfully (role=SUPER_ADMIN)."))
