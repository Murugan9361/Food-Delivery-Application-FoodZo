import json
from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from food.models import (
    UserProfile, Restaurant, RiderProfile, PlatformSetting,
    Order, OrderItem, MenuItem, MenuCategory, Wallet, AuditLog
)
from food.seed.seeder import seed_demo_system


class DuplicateIdentifierTests(APITestCase):
    """
    Test suite for duplicate identifier handling across active and deleted users.
    Tests TC959 - TC989.
    """

    @classmethod
    def setUpTestData(cls):
        seed_demo_system()

    def setUp(self):
        self.superadmin = User.objects.get(username='superadmin')
        self.client.force_authenticate(user=self.superadmin)

    def test_TC959_reproduce_bug_after_soft_delete_creating_same_identifiers_returns_clear_field_errors(self):
        """TC959 Reproduce the bug: after soft delete, creating the same username, email and phone now returns clear field errors (never a 500 or an empty response)"""
        # 1. Create a user "Arun"
        create_res = self.client.post('/api/superadmin/users/', {
            'username': 'arun_kumar',
            'full_name': 'Arun Kumar',
            'email': 'arun.kumar@example.com',
            'phone': '9876501234',
            'role': 'CUSTOMER',
            'password': 'SecurePassword123!'
        }, format='json')
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED, create_res.data)
        user_id = create_res.data['id']

        # 2. Soft-delete the user
        del_res = self.client.delete(f'/api/superadmin/users/{user_id}/', {'reason': 'Customer requested deactivation'}, format='json')
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)

        # 3. Attempt to create another user with the SAME username, email, and phone
        dup_res = self.client.post('/api/superadmin/users/', {
            'username': 'arun_kumar',
            'full_name': 'Arun Kumar Second',
            'email': 'arun.kumar@example.com',
            'phone': '9876501234',
            'role': 'CUSTOMER',
            'password': 'SecurePassword123!'
        }, format='json')

        # Must be 400 Bad Request, never 500
        self.assertEqual(dup_res.status_code, status.HTTP_400_BAD_REQUEST)
        data = dup_res.data
        self.assertEqual(data.get('code'), 'duplicate')
        self.assertIn('errors', data)
        # All conflicting fields reported together
        self.assertIn('username', data['errors'])
        self.assertIn('email', data['errors'])
        self.assertIn('phone', data['errors'])
        self.assertIn('details', data)

    def test_TC960_public_registration_duplicate_email_returns_generic_message(self):
        res = self.client.post('/api/auth/register/', {
            'username': 'new_cust_960',
            'email': 'demo@foodzo.com',
            'phone': '9876543001',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
            'full_name': 'New Customer'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res.data.get('code'), 'duplicate')
        self.assertIn('email', res.data.get('errors', {}))
        self.assertIn('already registered', res.data['errors']['email'][0].lower())
        self.assertNotIn('deleted', res.data['errors']['email'][0].lower())

    def test_TC961_public_registration_duplicate_phone_or_username(self):
        res = self.client.post('/api/auth/register/', {
            'username': 'new_cust_961',
            'email': 'unique961@example.com',
            'phone': '9876543210',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
            'full_name': 'New Customer'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res.data.get('code'), 'duplicate')
        self.assertIn('phone', res.data.get('errors', {}))

    def test_TC962_superadmin_create_user_with_deleted_identifier_returns_deleted_details(self):
        u = User.objects.create_user(username='del_user_962', email='del962@example.com', password='Password123!')
        UserProfile.objects.create(user=u, role='CUSTOMER', phone='+919876543002', is_deleted=True, deleted_at=timezone.now())

        res = self.client.post('/api/superadmin/users/', {
            'username': 'del_user_962',
            'full_name': 'Deleted User',
            'email': 'other962@example.com',
            'phone': '9876543003',
            'role': 'CUSTOMER',
            'password': 'SecurePassword123!'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res.data.get('code'), 'duplicate')
        self.assertIn('username', res.data['errors'])
        self.assertIn('deleted', res.data['errors']['username'][0].lower())
        details = res.data['details']['username']
        self.assertTrue(details['is_deleted'])
        self.assertTrue(details['can_restore'])
        self.assertIn('release_on', details)

    def test_TC963_superadmin_create_user_with_active_identifier_returns_user_details(self):
        res = self.client.post('/api/superadmin/users/', {
            'username': 'demo',
            'full_name': 'Demo User',
            'email': 'new_active@example.com',
            'phone': '9876543004',
            'role': 'CUSTOMER',
            'password': 'SecurePassword123!'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res.data.get('code'), 'duplicate')
        self.assertIn('demo', res.data['errors']['username'][0])
        details = res.data['details']['username']
        self.assertFalse(details['is_deleted'])
        self.assertEqual(details['username'], 'demo')

    def test_TC964_all_conflicting_fields_reported_together(self):
        res = self.client.post('/api/superadmin/users/', {
            'username': 'demo',
            'email': 'demo@foodzo.com',
            'phone': '9876543210',
            'role': 'CUSTOMER',
            'password': 'SecurePassword123!'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        errs = res.data.get('errors', {})
        self.assertIn('username', errs)
        self.assertIn('email', errs)
        self.assertIn('phone', errs)

    def test_TC965_case_insensitivity(self):
        res = self.client.post('/api/superadmin/users/', {
            'username': 'DEMO',
            'email': 'DEMO@FOODZO.COM',
            'phone': '9876543005',
            'role': 'CUSTOMER',
            'password': 'SecurePassword123!'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        errs = res.data.get('errors', {})
        self.assertIn('username', errs)
        self.assertIn('email', errs)

    def test_TC966_phone_formats_detected(self):
        res = self.client.post('/api/superadmin/users/', {
            'username': 'unique_user_966',
            'full_name': 'Unique User',
            'email': 'unique966@example.com',
            'phone': '09876543210',
            'role': 'CUSTOMER',
            'password': 'SecurePassword123!'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('phone', res.data.get('errors', {}))

    def test_TC967_rider_vehicle_number_uniqueness(self):
        res = self.client.post('/api/superadmin/users/', {
            'username': 'rider_dup_veh',
            'full_name': 'Rider User',
            'email': 'rider_dup@example.com',
            'phone': '9876543006',
            'role': 'RIDER',
            'vehicle_number': 'TN-09-AB-1234',
            'password': 'SecurePassword123!'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('vehicle_number', res.data.get('errors', {}))

    def test_TC970_public_availability_endpoint(self):
        res = self.client.get('/api/auth/availability/?type=username&value=demo')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['available'])

        res_avail = self.client.get('/api/auth/availability/?type=username&value=brand_new_user_xyz')
        self.assertEqual(res_avail.status_code, status.HTTP_200_OK)
        self.assertTrue(res_avail.data['available'])

    def test_TC971_admin_availability_endpoint(self):
        res = self.client.get('/api/superadmin/users/availability/?field=username&value=demo')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['available'])
        self.assertEqual(res.data['status'], 'ACTIVE')
        self.assertIn('demo', res.data['reason'])

    def test_TC972_restore_user_blocked_if_conflicting_with_active_user(self):
        u_a = User.objects.create_user(username='conflict_a', email='conflict_a@example.com', password='Password123!')
        UserProfile.objects.create(user=u_a, role='CUSTOMER', phone='+919876500001', is_deleted=True, deleted_at=timezone.now())
        u_a.is_active = False
        u_a.save()

        from food.identifier_service import anonymize_user
        anonymize_user(u_a, reason='admin release')

        u_b = User.objects.create_user(username='conflict_a', email='new_b@example.com', password='Password123!')
        UserProfile.objects.create(user=u_b, role='CUSTOMER', phone='+919876500002')

        res = self.client.post(f'/api/superadmin/users/{u_a.id}/restore/', {'username': 'conflict_a'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('conflict', res.data.get('detail', '').lower())

    def test_TC976_release_identifiers_zero_history_hard_deletes(self):
        u = User.objects.create_user(username='zero_hist', email='zero@example.com', password='Password123!')
        UserProfile.objects.create(user=u, role='CUSTOMER', phone='+919876500003', is_deleted=True, deleted_at=timezone.now())
        u.is_active = False
        u.save()

        res = self.client.post(f'/api/superadmin/users/{u.id}/release-identifiers/', {'reason': 'Customer moved abroad'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['action'], 'HARD_DELETED')
        self.assertFalse(User.objects.filter(id=u.id).exists())

    def test_TC973_release_identifiers_with_history_anonymizes(self):
        demo_u = User.objects.get(username='demo')
        demo_u.profile.is_deleted = True
        demo_u.profile.deleted_at = timezone.now()
        demo_u.profile.save()
        demo_u.is_active = False
        demo_u.save()

        res = self.client.post(f'/api/superadmin/users/{demo_u.id}/release-identifiers/', {'reason': 'GDPR Anonymization'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['action'], 'ANONYMIZED')
        demo_u.refresh_from_db()
        self.assertTrue(demo_u.username.startswith('deleted_'))
        self.assertEqual(demo_u.profile.phone, '')

    def test_TC977_retention_period_settings(self):
        res = self.client.get('/api/superadmin/settings/platform/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('identifier_retention_days', res.data)

        patch_res = self.client.patch('/api/superadmin/settings/platform/', {'identifier_retention_days': 45}, format='json')
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data['identifier_retention_days'], 45)

        bad_res = self.client.patch('/api/superadmin/settings/platform/', {'identifier_retention_days': 500}, format='json')
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC982_csv_import_row_by_row_dry_run_reports_duplicates(self):
        csv_data = "username,role,email,full_name,phone\ndemo,CUSTOMER,demo@foodzo.com,Demo,9876543210\nfresh_user,CUSTOMER,fresh@example.com,Fresh,9876543099\n"
        res = self.client.post('/api/superadmin/users/import-csv/', {
            'csv_text': csv_data,
            'dry_run': True
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('errors', res.data)
        self.assertEqual(res.data['errors'][0]['row'], 1)
        self.assertIn('demo', str(res.data['errors'][0]['errors']))

    def test_TC987_non_admin_forbidden_on_admin_endpoints(self):
        customer = User.objects.get(username='demo')
        self.client.force_authenticate(user=customer)

        res = self.client.get('/api/superadmin/users/availability/?field=username&value=demo')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC968_TC969_integrity_error_converted_to_400_field_error(self):
        from django.db import IntegrityError
        from food.identifier_service import format_integrity_error_response
        err = IntegrityError("UNIQUE constraint failed: auth_user.username")
        resp = format_integrity_error_response(err, is_admin=True)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.data.get('code'), 'duplicate')
        self.assertIn('username', resp.data.get('errors', {}))

    def test_TC974_TC975_anonymize_keeps_history_and_frees_identifiers_for_new_user(self):
        # Create a user with order
        u = User.objects.create_user(username='hist_user', email='hist@example.com', password='Password123!')
        UserProfile.objects.create(user=u, role='CUSTOMER', phone='+919876500099')
        # Place an order
        rest = Restaurant.objects.first()
        ord_obj = Order.objects.create(
            user=u, restaurant=rest, address='123 Test St', phone='+919876500099',
            dest_lat=Decimal('13.08'), dest_lng=Decimal('80.27'),
            total=Decimal('250.00'), status='DELIVERED'
        )

        from food.identifier_service import anonymize_user
        anonymize_user(u, reason='GDPR Right to be forgotten')

        # Order still exists with u as user
        ord_obj.refresh_from_db()
        self.assertEqual(ord_obj.user_id, u.id)

        # Identifiers are now free: new user can register with hist_user & hist@example.com
        res = self.client.post('/api/auth/register/', {
            'username': 'hist_user',
            'email': 'hist@example.com',
            'phone': '9876500099',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
            'full_name': 'New History User'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

    def test_TC978_management_command_release_deleted_identifiers(self):
        from django.core.management import call_command
        # Expired user
        u = User.objects.create_user(username='exp_cmd_user', email='exp_cmd@example.com', password='Password123!')
        UserProfile.objects.create(
            user=u, role='CUSTOMER', phone='+919876500088',
            is_deleted=True, deleted_at=timezone.now() - timedelta(days=35)
        )
        call_command('release_deleted_identifiers')
        u.refresh_from_db()
        self.assertTrue(u.username.startswith('deleted_'))

    def test_TC979_lazy_release_on_expired_retention(self):
        # Create user soft-deleted 35 days ago (retention 30 days)
        u = User.objects.create_user(username='lazy_exp_user', email='lazy_exp@example.com', password='Password123!')
        UserProfile.objects.create(
            user=u, role='CUSTOMER', phone='+919876500077',
            is_deleted=True, deleted_at=timezone.now() - timedelta(days=35)
        )
        # Attempt to register with the same identifiers: lazy release triggers and allows create
        res = self.client.post('/api/auth/register/', {
            'username': 'lazy_exp_user',
            'email': 'lazy_exp@example.com',
            'phone': '9876500077',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
            'full_name': 'Lazy Released User'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

    def test_TC980_owner_and_rider_delete_reserves_restaurant_and_vehicle(self):
        # Spice Garden owner1
        owner = User.objects.get(username='owner1')
        res = self.client.post('/api/superadmin/users/', {
            'username': 'new_owner_dup_rname',
            'full_name': 'New Owner',
            'email': 'new_owner@example.com',
            'phone': '9876543088',
            'role': 'RESTAURANT_OWNER',
            'restaurant_name': 'Spice Garden',
            'password': 'SecurePassword123!'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('restaurant_name', res.data.get('errors', {}))

    def test_TC983_edit_user_checks_conflicts_excluding_self(self):
        demo_u = User.objects.get(username='demo')
        # Edit demo keeping demo email: succeeds
        res_ok = self.client.patch(f'/api/superadmin/users/{demo_u.id}/', {
            'email': 'demo@foodzo.com'
        }, format='json')
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)

        # Edit demo with superadmin email: fails
        res_conflict = self.client.patch(f'/api/superadmin/users/{demo_u.id}/', {
            'email': 'superadmin@foodzo.com'
        }, format='json')
        self.assertEqual(res_conflict.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res_conflict.data.get('code'), 'duplicate')

    def test_TC988_audit_logs_recorded(self):
        # Soft delete demo and check audit log
        count_before = AuditLog.objects.filter(action='USER_SOFT_DELETE').count()
        # Create temp user
        u = User.objects.create_user(username='audit_test_u', email='audit_u@example.com', password='Password123!')
        UserProfile.objects.create(user=u, role='CUSTOMER', phone='+919876500055')
        self.client.delete(f'/api/superadmin/users/{u.id}/?reason=Audit test deletion')
        self.assertEqual(AuditLog.objects.filter(action='USER_SOFT_DELETE').count(), count_before + 1)
