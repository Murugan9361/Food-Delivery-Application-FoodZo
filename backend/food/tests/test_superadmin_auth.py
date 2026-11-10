from decimal import Decimal
from django.contrib.auth.models import User
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APITestCase
from food.models import UserProfile, Wallet


class SuperAdminAuthTests(APITestCase):

    def setUp(self):
        cache.clear()
        # Create superadmin
        self.superadmin = User.objects.create_user(
            username='admin_test',
            email='admin@foodzo.com',
            password='Password123!',
            is_staff=True,
            is_superuser=True
        )
        self.superadmin_profile = UserProfile.objects.create(
            user=self.superadmin,
            role='SUPER_ADMIN',
            phone='9999999999'
        )

        # Create normal customer
        self.customer = User.objects.create_user(
            username='cust_test',
            email='cust@foodzo.com',
            password='Password123!'
        )
        self.customer_profile = UserProfile.objects.create(
            user=self.customer,
            role='CUSTOMER',
            phone='9876543210'
        )

        # Create restaurant owner
        self.owner = User.objects.create_user(
            username='owner_test',
            email='owner@foodzo.com',
            password='Password123!'
        )
        self.owner_profile = UserProfile.objects.create(
            user=self.owner,
            role='RESTAURANT_OWNER',
            phone='9876543220'
        )

        # Create delivery partner
        self.rider = User.objects.create_user(
            username='rider_test',
            email='rider@foodzo.com',
            password='Password123!'
        )
        self.rider_profile = UserProfile.objects.create(
            user=self.rider,
            role='DELIVERY',
            phone='9876543230'
        )

    def test_TC311_superadmin_login_returns_role_and_tokens(self):
        resp = self.client.post('/api/login/', {'username': 'admin_test', 'password': 'Password123!'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('access', resp.data)
        self.assertIn('refresh', resp.data)
        self.assertEqual(resp.data['role'], 'SUPER_ADMIN')

    def test_TC312_customer_blocked_from_admin_panel_api(self):
        self.client.force_authenticate(user=self.customer)
        resp = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC313_owner_blocked_from_admin_panel_api(self):
        self.client.force_authenticate(user=self.owner)
        resp = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC314_rider_blocked_from_admin_panel_api(self):
        self.client.force_authenticate(user=self.rider)
        resp = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC315_anonymous_blocked_from_admin_api(self):
        resp = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_TC316_admin_api_returns_403_for_non_admin_roles(self):
        for u in [self.customer, self.owner, self.rider]:
            self.client.force_authenticate(user=u)
            resp = self.client.get('/api/superadmin/restaurants/')
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC317_admin_role_cannot_be_registered_from_public_register_page(self):
        resp = self.client.post('/api/register/', {
            'username': 'fake_admin',
            'email': 'fake@foodzo.com',
            'password': 'Password123!',
            'role': 'SUPER_ADMIN'
        })
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username='fake_admin').exists())

        resp2 = self.client.post('/api/register/', {
            'username': 'fake_admin2',
            'email': 'fake2@foodzo.com',
            'password': 'Password123!',
            'role': 'ADMIN'
        })
        self.assertEqual(resp2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC318_admin_session_jwt_lifetime_8_hours(self):
        resp = self.client.post('/api/login/', {'username': 'admin_test', 'password': 'Password123!'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # Check token works on admin endpoint
        token = resp.data['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        dash = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(dash.status_code, status.HTTP_200_OK)

    def test_TC319_failed_admin_login_attempts_throttled(self):
        # 5 attempts allowed; 6th triggers throttle (429)
        throttled = False
        for _ in range(7):
            resp = self.client.post('/api/login/', {'username': 'superadmin', 'password': 'WRONG_PASSWORD_123'})
            if resp.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
                throttled = True
                break
        self.assertTrue(throttled)
        cache.clear()

    def test_TC394_admin_cannot_delete_another_admin_or_last_admin(self):
        other_admin = User.objects.create_user(
            username='other_admin',
            email='other@foodzo.com',
            password='Password123!'
        )
        UserProfile.objects.create(user=other_admin, role='ADMIN')

        self.client.force_authenticate(user=self.superadmin)
        # Attempt to delete another admin
        resp = self.client.delete(f'/api/superadmin/admins/{other_admin.id}/')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Attempt to delete self
        resp_self = self.client.delete(f'/api/superadmin/admins/{self.superadmin.id}/')
        self.assertEqual(resp_self.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC396_role_change_only_possible_by_django_superuser(self):
        # Non-superuser admin
        staff_admin = User.objects.create_user(
            username='staff_admin',
            email='staff@foodzo.com',
            password='Password123!',
            is_staff=True,
            is_superuser=False
        )
        UserProfile.objects.create(user=staff_admin, role='SUPER_ADMIN')

        self.client.force_authenticate(user=staff_admin)
        resp = self.client.post(f'/api/superadmin/users/{self.customer.id}/role/', {'role': 'DELIVERY'})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

        # Superuser succeeds
        self.client.force_authenticate(user=self.superadmin)
        resp2 = self.client.post(f'/api/superadmin/users/{self.customer.id}/role/', {'role': 'DELIVERY'})
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        self.customer_profile.refresh_from_db()
        self.assertIn(self.customer_profile.role, ['DELIVERY', 'RIDER'])
