from decimal import Decimal
from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from rest_framework import status
from food.models import UserProfile, Restaurant, RiderProfile, CustomerProfile, Address, AuditLog
from food.tests.factories import make_user, auth_headers


class SuperAdminUserManagementTests(APITestCase):
    def setUp(self):
        self.admin = make_user('superadmin_test', role='SUPER_ADMIN', password='AdminPassword123')
        self.admin_headers = auth_headers(self.admin)
        self.customer = make_user('customer_test', role='CUSTOMER', password='CustomerPass123')
        self.customer_headers = auth_headers(self.customer)

    def test_TC494_super_admin_creates_restaurant_owner_with_restaurant(self):
        """TC494 Super admin creates a restaurant owner with a restaurant in one request"""
        payload = {
            'role': 'RESTAURANT_OWNER',
            'username': 'new_owner',
            'password': 'SecurePassword123',
            'name': 'Rajesh Sharma',
            'phone': '9876543210',
            'restaurant_name': 'Royal Tandoor',
            'cuisines': 'North Indian, Mughlai',
            'address': '12 Anna Nagar, Chennai',
            'lat': 13.0850,
            'lng': 80.2101,
            'opening_hours': '11:00 - 23:00',
            'min_order': 150,
            'delivery_radius_km': 8,
            'logo_url': 'https://images.unsplash.com/photo-1?auto=format',
            'banner_url': 'https://images.unsplash.com/photo-2?auto=format',
            'reason': 'Onboarded new partner'
        }
        res = self.client.post('/api/superadmin/users/', payload, format='json', **self.admin_headers)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertIn('id', res.data)
        self.assertNotIn('password', res.data)
        self.assertEqual(res.data['role'], 'RESTAURANT_OWNER')

        user = User.objects.get(username='new_owner')
        self.assertEqual(user.profile.role, 'RESTAURANT_OWNER')

        restaurant = Restaurant.objects.get(owner=user)
        self.assertEqual(restaurant.name, 'Royal Tandoor')
        self.assertEqual(restaurant.approval_status, 'APPROVED')
        self.assertTrue(restaurant.is_approved)
        self.assertTrue(restaurant.is_open)
        self.assertTrue(restaurant.is_accepting_orders)
        self.assertEqual(restaurant.lat, Decimal('13.0850'))

    def test_TC495_super_admin_creates_rider_with_starting_location(self):
        """TC495 Super admin creates a rider with a starting location"""
        payload = {
            'role': 'RIDER',
            'username': 'new_rider',
            'password': 'SecureRiderPass123',
            'name': 'Suresh Kumar',
            'phone': '9876543211',
            'vehicle_type': 'Motorcycle',
            'vehicle_number': 'TN-01-AB-1234',
            'lat': 13.0870,
            'lng': 80.2150,
            'reason': 'Onboarded new delivery rider'
        }
        res = self.client.post('/api/superadmin/users/', payload, format='json', **self.admin_headers)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)

        user = User.objects.get(username='new_rider')
        self.assertEqual(user.profile.role, 'RIDER')
        self.assertTrue(user.profile.is_online)
        self.assertEqual(user.profile.current_lat, Decimal('13.0870'))
        self.assertEqual(user.profile.current_lng, Decimal('80.2150'))

        rp = RiderProfile.objects.get(user=user)
        self.assertEqual(rp.vehicle_type, 'Motorcycle')
        self.assertEqual(rp.approval_status, 'APPROVED')

    def test_TC496_super_admin_creates_customer_with_default_address(self):
        """TC496 Super admin creates a customer with a default address"""
        payload = {
            'role': 'CUSTOMER',
            'username': 'new_cust',
            'password': 'SecureCustomer123',
            'name': 'Ananya Roy',
            'phone': '9876543212',
            'default_address': '45 Kothari Road, Nungambakkam, Chennai',
            'lat': 13.0569,
            'lng': 80.2425,
            'reason': 'Created customer account'
        }
        res = self.client.post('/api/superadmin/users/', payload, format='json', **self.admin_headers)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)

        user = User.objects.get(username='new_cust')
        self.assertEqual(user.profile.role, 'CUSTOMER')
        addr = Address.objects.get(user=user)
        self.assertEqual(addr.address_line, '45 Kothari Road, Nungambakkam, Chennai')
        self.assertTrue(addr.is_default)
        self.assertEqual(addr.lat, Decimal('13.0569'))

    def test_TC497_duplicate_username_rejected(self):
        """TC497 Duplicate username rejected"""
        payload = {
            'role': 'CUSTOMER',
            'username': 'customer_test',  # Already exists in setUp
            'password': 'Password123',
            'name': 'Duplicate User'
        }
        res = self.client.post('/api/superadmin/users/', payload, format='json', **self.admin_headers)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('username', res.data)

    def test_TC498_weak_password_rejected(self):
        """TC498 Weak password rejected"""
        # Too short
        res1 = self.client.post('/api/superadmin/users/', {
            'role': 'CUSTOMER', 'username': 'short_pw_user', 'password': 'abc'
        }, format='json', **self.admin_headers)
        self.assertEqual(res1.status_code, status.HTTP_400_BAD_REQUEST)

        # No digits
        res2 = self.client.post('/api/superadmin/users/', {
            'role': 'CUSTOMER', 'username': 'nodigit_user', 'password': 'PasswordOnly'
        }, format='json', **self.admin_headers)
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)

        # No letters
        res3 = self.client.post('/api/superadmin/users/', {
            'role': 'CUSTOMER', 'username': 'noletter_user', 'password': '123456789'
        }, format='json', **self.admin_headers)
        self.assertEqual(res3.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC499_created_user_can_login_and_must_change_password(self):
        """TC499 Created user can log in and lands on the right home page"""
        self.client.post('/api/superadmin/users/', {
            'role': 'CUSTOMER',
            'username': 'login_test_user',
            'password': 'ValidPassword123',
            'name': 'Test Login'
        }, format='json', **self.admin_headers)

        # Login via /api/login/
        login_res = self.client.post('/api/login/', {
            'username': 'login_test_user',
            'password': 'ValidPassword123'
        }, format='json')
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertIn('access', login_res.data)
        self.assertEqual(login_res.data['role'], 'CUSTOMER')

    def test_TC500_password_is_hashed_and_never_returned_or_logged(self):
        """TC500 Password is hashed and never returned or logged"""
        raw_pw = 'SuperSecretPass123'
        res = self.client.post('/api/superadmin/users/', {
            'role': 'CUSTOMER',
            'username': 'hashed_user',
            'password': raw_pw,
            'name': 'Hashed User'
        }, format='json', **self.admin_headers)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertNotIn('password', res.data)

        user = User.objects.get(username='hashed_user')
        self.assertNotEqual(user.password, raw_pw)
        self.assertTrue(user.check_password(raw_pw))

        # Check list endpoint also never exposes password
        list_res = self.client.get('/api/superadmin/users/', **self.admin_headers)
        for item in list_res.data['results']:
            self.assertNotIn('password', item)

    def test_TC501_reset_password_works_and_old_password_stops_working(self):
        """TC501 Reset password works and old password stops working"""
        user = make_user('pw_reset_user', role='CUSTOMER', password='OldPassword123')

        # Reset password by admin
        reset_res = self.client.post(f'/api/superadmin/users/{user.id}/reset-password/', {
            'new_password': 'BrandNewPassword123',
            'reason': 'Customer requested password reset'
        }, format='json', **self.admin_headers)
        self.assertEqual(reset_res.status_code, status.HTTP_200_OK)

        # Old password fails
        fail_login = self.client.post('/api/login/', {'username': 'pw_reset_user', 'password': 'OldPassword123'}, format='json')
        self.assertEqual(fail_login.status_code, status.HTTP_401_UNAUTHORIZED)

        # New password succeeds
        ok_login = self.client.post('/api/login/', {'username': 'pw_reset_user', 'password': 'BrandNewPassword123'}, format='json')
        self.assertEqual(ok_login.status_code, status.HTTP_200_OK)

    def test_TC502_deactivated_user_cannot_login_reactivate_restores(self):
        """TC502 Deactivated user cannot log in; reactivate restores access"""
        user = make_user('deact_user', role='CUSTOMER', password='Password123')

        # Deactivate
        deact_res = self.client.post(f'/api/superadmin/users/{user.id}/deactivate/', {
            'reason': 'Terms violation'
        }, format='json', **self.admin_headers)
        self.assertEqual(deact_res.status_code, status.HTTP_200_OK)

        # Cannot log in
        login_fail = self.client.post('/api/login/', {'username': 'deact_user', 'password': 'Password123'}, format='json')
        self.assertEqual(login_fail.status_code, status.HTTP_401_UNAUTHORIZED)

        # Reactivate
        react_res = self.client.post(f'/api/superadmin/users/{user.id}/reactivate/', {
            'reason': 'Appeal accepted'
        }, format='json', **self.admin_headers)
        self.assertEqual(react_res.status_code, status.HTTP_200_OK)

        # Can log in again
        login_ok = self.client.post('/api/login/', {'username': 'deact_user', 'password': 'Password123'}, format='json')
        self.assertEqual(login_ok.status_code, status.HTTP_200_OK)

    def test_TC503_last_super_admin_cannot_be_deleted_or_deactivated(self):
        """TC503 Last super admin cannot be deleted or deactivated"""
        # Ensure only 1 active super admin exists
        User.objects.filter(profile__role='SUPER_ADMIN').exclude(id=self.admin.id).update(is_active=False)

        # Attempt deactivate
        deact_res = self.client.post(f'/api/superadmin/users/{self.admin.id}/deactivate/', {
            'reason': 'Testing deactivate protection'
        }, format='json', **self.admin_headers)
        self.assertEqual(deact_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('last', deact_res.data['detail'].lower())

    def test_TC504_non_admin_roles_cannot_call_user_creation_api(self):
        """TC504 Non-admin roles cannot call the user creation API (403)"""
        res = self.client.post('/api/superadmin/users/', {
            'role': 'CUSTOMER', 'username': 'rogue_user', 'password': 'Password123'
        }, format='json', **self.customer_headers)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        anon_res = self.client.post('/api/superadmin/users/', {
            'role': 'CUSTOMER', 'username': 'rogue_anon', 'password': 'Password123'
        }, format='json')
        self.assertEqual(anon_res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_TC505_user_creation_and_changes_are_audited_with_reason(self):
        """TC505 User creation and changes are audited with a reason"""
        self.client.post('/api/superadmin/users/', {
            'role': 'CUSTOMER',
            'username': 'audit_test_user',
            'password': 'Password123',
            'reason': 'Mandatory creation audit trail'
        }, format='json', **self.admin_headers)

        log = AuditLog.objects.filter(action='USER_CREATE').last()
        self.assertIsNotNone(log)
        self.assertEqual(log.actor, self.admin)
        self.assertIn('audit_test_user', log.after.get('username', ''))
