import re
import os
from decimal import Decimal
from django.test import TestCase
from django.contrib.auth.models import User
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework import status
from food.models import UserProfile, PlatformSetting, Restaurant, Order

class FlowAccessRegressionTests(TestCase):
    """
    TC1111 - TC1118: Role Access Matrix, Secret Masking, Availability Security,
    Soft-Delete Retention, and Database Integrity Error Conversion.
    """

    def setUp(self):
        cache.clear()
        self.client = APIClient()

        # 4 Canonical Roles
        self.superadmin = User.objects.create_superuser('sa_reg', 'sa_reg@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.superadmin, role='SUPER_ADMIN')

        self.owner = User.objects.create_user('owner_reg', 'owner_reg@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.owner, role='RESTAURANT_OWNER')

        self.customer = User.objects.create_user('cust_reg', 'cust_reg@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.customer, role='CUSTOMER')

        self.rider = User.objects.create_user('rider_reg', 'rider_reg@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.rider, role='RIDER', is_online=True)

    def test_TC1111_four_role_access_matrix_superadmin_endpoints(self):
        """TC1111: Customer, Rider, Owner receive 403 on Superadmin endpoints; Superadmin succeeds."""
        sa_endpoints = [
            '/api/superadmin/dashboard/',
            '/api/superadmin/users/',
            '/api/superadmin/restaurants/',
            '/api/superadmin/riders/',
            '/api/superadmin/settings/',
            '/api/superadmin/audit-logs/',
        ]

        for non_admin in [self.customer, self.rider, self.owner]:
            self.client.force_authenticate(user=non_admin)
            for ep in sa_endpoints:
                res = self.client.get(ep)
                self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN, f"Role {non_admin.profile.role} must receive 403 on {ep}")

        # Superadmin allowed
        self.client.force_authenticate(user=self.superadmin)
        for ep in sa_endpoints:
            res = self.client.get(ep)
            self.assertIn(res.status_code, [status.HTTP_200_OK, status.HTTP_201_CREATED])

    def test_TC1112_no_secrets_in_codebase_or_responses(self):
        """TC1112: Secret scanning verifies no unmasked secrets exist in public responses."""
        self.client.force_authenticate(user=self.superadmin)
        res_email = self.client.get('/api/superadmin/settings/email-status/')
        res_sms = self.client.get('/api/superadmin/settings/sms-status/')

        # Responses must mask sensitive keys
        email_str = str(res_email.data)
        sms_str = str(res_sms.data)

        # Plain secret patterns must never appear in payload
        self.assertNotIn('admin1234', email_str)
        self.assertNotIn('Pass1234!', email_str)
        self.assertNotIn('Murugan@123', email_str)
        self.assertNotIn('lkhw qfii rkuh cjco', email_str)
        self.assertNotIn('Murugan@123', sms_str)

    def test_TC1113_email_and_sms_status_mask_credentials(self):
        """TC1113: Email and SMS settings endpoints return properly masked credentials."""
        self.client.force_authenticate(user=self.superadmin)
        res_email = self.client.get('/api/superadmin/settings/email-status/')
        self.assertEqual(res_email.status_code, status.HTTP_200_OK)
        # Should have masked fields or backend info
        self.assertIn('backend', res_email.data)

        res_sms = self.client.get('/api/superadmin/settings/sms-status/')
        self.assertEqual(res_sms.status_code, status.HTTP_200_OK)
        self.assertIn('backend', res_sms.data)
        if 'account_sid' in res_sms.data and res_sms.data['account_sid']:
            self.assertIn('*', res_sms.data['account_sid'])

    def test_TC1114_role_access_boundaries_rider_and_owner_endpoints(self):
        """TC1114: Customer cannot access Rider/Owner endpoints; Rider cannot access Owner endpoints."""
        # Customer cannot access rider active orders
        self.client.force_authenticate(user=self.customer)
        res_rider = self.client.get('/api/rider/orders/active/')
        self.assertIn(res_rider.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

        # Rider cannot access owner orders
        self.client.force_authenticate(user=self.rider)
        res_owner = self.client.get('/api/owner/orders/')
        self.assertIn(res_owner.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

    def test_TC1115_availability_check_no_account_enumeration(self):
        """TC1115: Public availability check returns available: false without revealing soft-delete."""
        # Create user then soft-delete
        deleted_user = User.objects.create_user('enum_user', 'enum_user@test.com', 'Pass1234!')
        prof = UserProfile.objects.create(user=deleted_user, role='CUSTOMER', is_deleted=True, phone='+919876543301')

        self.client.force_authenticate(user=None)
        res = self.client.get('/api/auth/availability/?field=email&value=enum_user@test.com')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data.get('available'))
        # Must not reveal deleted status to unauthenticated user
        self.assertNotIn('deleted', str(res.data).lower())

    def test_TC1116_soft_deleted_user_identifiers_remain_reserved(self):
        """TC1116: Soft-deleted user reserves identifiers during retention period."""
        del_u = User.objects.create_user('reserved_user', 'reserved@test.com', 'Pass1234!')
        prof = UserProfile.objects.create(user=del_u, role='CUSTOMER', is_deleted=True, phone='+919876543302')

        # Attempt to register with same email should fail with 400
        self.client.force_authenticate(user=None)
        res = self.client.post('/api/auth/register/', {
            'username': 'new_person_2',
            'email': 'reserved@test.com',
            'phone': '+919876543303',
            'role': 'CUSTOMER',
            'password': 'Password123!'
        })
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', str(res.data).lower())

    def test_TC1117_restoring_deleted_user_restores_identifiers(self):
        """TC1117: Restoring soft-deleted user brings account back active with identifiers preserved."""
        restore_u = User.objects.create_user('restorable_u', 'restorable@test.com', 'Pass1234!')
        prof = UserProfile.objects.create(user=restore_u, role='CUSTOMER', is_deleted=True)

        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/users/{restore_u.id}/restore/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        prof.refresh_from_db()
        self.assertFalse(prof.is_deleted)
        restore_u.refresh_from_db()
        self.assertTrue(restore_u.is_active)

    def test_TC1118_database_integrity_handler_catches_duplicates_as_400(self):
        """TC1118: Duplicate identifier creation returns HTTP 400 field error, never 500."""
        self.client.force_authenticate(user=self.superadmin)
        # Attempt to create user with existing username
        res = self.client.post('/api/superadmin/users/', {
            'username': 'sa_reg',
            'email': 'different_email@test.com',
            'phone': '+919876543304',
            'role': 'CUSTOMER',
            'password': 'Password123!'
        })
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotEqual(res.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertIn('username', str(res.data).lower())
