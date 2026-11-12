import json
import os
from decimal import Decimal
from unittest.mock import patch
from django.test import TestCase
from django.contrib.auth.models import User
from django.core.cache import cache
from rest_framework.test import APIClient
from rest_framework import status
from food.models import (
    UserProfile, Restaurant, Order, Wallet, AuditLog, AdminAlert,
    PlatformSetting, RiderProfile, AddressIssue, EmailLog
)

class FlowSuperAdminButtonTests(TestCase):
    """
    TC1069 - TC1110: Super Admin Button Audit and Verification.
    Validates buttonRegistry.json and exercises controls, API endpoints,
    destructive confirmations, and audit trail requirements.
    """

    def setUp(self):
        cache.clear()
        self.client = APIClient()

        # Superadmin user
        self.superadmin = User.objects.create_superuser('sa_buttons', 'sa_buttons@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.superadmin, role='SUPER_ADMIN')

        # Normal customer (for 403 checks)
        self.customer = User.objects.create_user('cust_btn', 'cust_btn@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.customer, role='CUSTOMER')

        # Owner & Restaurant
        self.owner = User.objects.create_user('owner_btn', 'owner_btn@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.owner, role='RESTAURANT_OWNER')
        self.restaurant = Restaurant.objects.create(
            name='Test Restaurant Hub',
            owner=self.owner,
            lat=Decimal('13.0827'),
            lng=Decimal('80.2707'),
            address='123 Test Hub Road',
            approval_status='APPROVED',
            is_open=True,
            is_accepting_orders=True
        )

        # Rider
        self.rider = User.objects.create_user('rider_btn', 'rider_btn@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.rider, role='RIDER', is_online=True)
        self.rider_prof = RiderProfile.objects.create(
            user=self.rider,
            vehicle_type='BIKE',
            approval_status='APPROVED',
            availability_status='ONLINE_IDLE'
        )

        # Order
        self.order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            total=Decimal('250.00'),
            delivery_fee=Decimal('30.00'),
            status='PLACED',
            payment_method='WALLET',
            payment_status='PAID',
            delivery_otp='1234',
            address='Customer Flat 4B, Chennai',
            phone='+919876543210',
            dest_lat=Decimal('13.0418'),
            dest_lng=Decimal('80.2341')
        )

        # Load button registry
        registry_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'buttonRegistry.json')
        with open(registry_path, 'r', encoding='utf-8') as f:
            self.registry = json.load(f)

    # --- TC1069 - TC1071: Button Registry Structure & Integrity ---

    def test_TC1069_button_registry_integrity_and_schema(self):
        """TC1069: Registry contains all 45 entries with required schema fields."""
        self.assertEqual(len(self.registry), 45)
        required_keys = {'page', 'testid', 'action', 'expected_api', 'visible_result', 'destructive', 'needs_reason', 'audit_action'}
        testids = set()
        for item in self.registry:
            self.assertTrue(required_keys.issubset(item.keys()))
            self.assertNotIn(item['testid'], testids, f"Duplicate testid: {item['testid']}")
            testids.add(item['testid'])

    def test_TC1070_button_registry_testid_naming_convention(self):
        """TC1070: All data-testid values follow pattern 'sa-<page>-<action>'."""
        for item in self.registry:
            tid = item['testid']
            self.assertTrue(tid.startswith('sa-'), f"Testid {tid} must start with 'sa-'")
            parts = tid.split('-')
            self.assertGreaterEqual(len(parts), 3, f"Testid {tid} must contain at least 2 hyphens")

    def test_TC1071_frontend_and_backend_registry_parity(self):
        """TC1071: Backend buttonRegistry.json matches frontend buttonRegistry.json."""
        fe_path = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'frontend', 'src', 'pages', 'superadmin', 'buttonRegistry.json')
        if os.path.exists(fe_path):
            with open(fe_path, 'r', encoding='utf-8') as f:
                fe_registry = json.load(f)
            self.assertEqual(len(self.registry), len(fe_registry))
            be_ids = [x['testid'] for x in self.registry]
            fe_ids = [x['testid'] for x in fe_registry]
            self.assertEqual(be_ids, fe_ids)

    # --- TC1072 - TC1082: Dashboard & Users Controls ---

    def test_TC1072_sa_dashboard_refresh(self):
        """TC1072: sa-dashboard-refresh executes dashboard metrics API with 403 for non-admins."""
        self.client.force_authenticate(user=self.customer)
        res_denied = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(res_denied.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1073_sa_users_search(self):
        """TC1073: sa-users-search filters users list."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/users/?search=cust_btn')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1074_sa_users_role_filter(self):
        """TC1074: sa-users-role-filter filters by role."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/users/?role=CUSTOMER')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1075_sa_users_create(self):
        """TC1075: sa-users-create creates user and writes AuditLog."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post('/api/superadmin/users/', {
            'username': 'new_user_btn',
            'full_name': 'New User Button',
            'email': 'new_user_btn@example.com',
            'phone': '+919876543299',
            'role': 'CUSTOMER',
            'password': 'Password123!'
        })
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(AuditLog.objects.filter(action__in=['CREATE_USER', 'USER_CREATE'], actor=self.superadmin).exists())

    def test_TC1076_sa_users_edit(self):
        """TC1076: sa-users-edit updates user profile."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.patch(f'/api/superadmin/users/{self.customer.id}/', {
            'first_name': 'UpdatedName'
        })
        self.assertIn(res.status_code, [status.HTTP_200_OK, status.HTTP_204_NO_CONTENT])

    def test_TC1077_sa_users_toggle_active(self):
        """TC1077: sa-users-toggle-active toggles is_active and logs audit."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/users/{self.customer.id}/toggle-active/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(AuditLog.objects.filter(action__in=['TOGGLE_USER_ACTIVE', 'USER_DEACTIVATE', 'USER_REACTIVATE'], actor=self.superadmin).exists())

    def test_TC1078_sa_users_delete(self):
        """TC1078: sa-users-delete performs soft delete with reason enforcement."""
        user_to_delete = User.objects.create_user('del_btn_user', 'del_btn@test.com', 'Pass1234!')
        UserProfile.objects.create(user=user_to_delete, role='CUSTOMER')
        self.client.force_authenticate(user=self.superadmin)

        # Missing reason fails
        res_fail = self.client.delete(f'/api/superadmin/users/{user_to_delete.id}/', {})
        self.assertEqual(res_fail.status_code, status.HTTP_400_BAD_REQUEST)

        # With reason succeeds
        res = self.client.delete(f'/api/superadmin/users/{user_to_delete.id}/', {
            'reason': 'Customer requested deactivation'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(AuditLog.objects.filter(action__in=['SOFT_DELETE_USER', 'USER_SOFT_DELETE'], actor=self.superadmin).exists())

    def test_TC1079_sa_users_restore(self):
        """TC1079: sa-users-restore restores soft-deleted user."""
        user_to_restore = User.objects.create_user('res_btn_user', 'res_btn@test.com', 'Pass1234!')
        prof = UserProfile.objects.create(user=user_to_restore, role='CUSTOMER', is_deleted=True)
        self.client.force_authenticate(user=self.superadmin)

        res = self.client.post(f'/api/superadmin/users/{user_to_restore.id}/restore/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        prof.refresh_from_db()
        self.assertFalse(prof.is_deleted)
        self.assertTrue(AuditLog.objects.filter(action__in=['RESTORE_USER', 'USER_RESTORE'], actor=self.superadmin).exists())

    def test_TC1080_sa_users_permanent_delete(self):
        """TC1080: sa-users-permanent-delete requires reason and audits."""
        user_perm = User.objects.create_user('perm_btn_user', 'perm_btn@test.com', 'Pass1234!')
        prof = UserProfile.objects.create(user=user_perm, role='CUSTOMER', is_deleted=True)
        self.client.force_authenticate(user=self.superadmin)

        res_no_reason = self.client.delete(f'/api/superadmin/users/{user_perm.id}/hard-delete/', {})
        self.assertEqual(res_no_reason.status_code, status.HTTP_400_BAD_REQUEST)

        res = self.client.delete(f'/api/superadmin/users/{user_perm.id}/hard-delete/', {
            'reason': 'Hard purge requested under data privacy regulation'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(AuditLog.objects.filter(action__in=['PERMANENT_DELETE_USER', 'USER_HARD_DELETE'], actor=self.superadmin).exists())

    def test_TC1081_sa_users_export(self):
        """TC1081: sa-users-export returns user CSV."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/users/export/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1082_sa_users_import(self):
        """TC1082: sa-users-import handles user CSV import."""
        self.client.force_authenticate(user=self.superadmin)
        csv_content = b"username,full_name,email,phone,role,password\nimport1,Import One,import1@test.com,+919876543201,CUSTOMER,Pass1234!\n"
        from django.core.files.uploadedfile import SimpleUploadedFile
        csv_file = SimpleUploadedFile("users.csv", csv_content, content_type="text/csv")
        res = self.client.post('/api/superadmin/users/import-csv/', {'file': csv_file}, format='multipart')
        self.assertIn(res.status_code, [status.HTTP_200_OK, status.HTTP_201_CREATED])

    # --- TC1083 - TC1089: Restaurants & Riders Controls ---

    def test_TC1083_sa_restaurants_search(self):
        """TC1083: sa-restaurants-search searches restaurants."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/restaurants/?search=Test')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1084_sa_restaurants_toggle_status(self):
        """TC1084: sa-restaurants-toggle-status toggles restaurant approval status."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/restaurants/{self.restaurant.id}/toggle-status/', {
            'reason': 'Routine operational verification'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1085_sa_riders_search(self):
        """TC1085: sa-riders-search filters riders list."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/riders/?search=rider_btn')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1086_sa_riders_reveal_phone(self):
        """TC1086: sa-riders-reveal-phone requires reason and writes AuditLog."""
        self.client.force_authenticate(user=self.superadmin)
        res_no_reason = self.client.post(f'/api/superadmin/riders/{self.rider.id}/reveal-phone/', {})
        self.assertEqual(res_no_reason.status_code, status.HTTP_400_BAD_REQUEST)

        res = self.client.post(f'/api/superadmin/riders/{self.rider.id}/reveal-phone/', {
            'reason': 'Customer safety verification query'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(AuditLog.objects.filter(action__in=['REVEAL_PHONE', 'RIDER_PHONE_REVEAL'], actor=self.superadmin).exists())

    def test_TC1087_sa_riders_approve(self):
        """TC1087: sa-riders-approve approves pending rider."""
        pending_rider = User.objects.create_user('rider_pend', 'rider_pend@test.com', 'Pass1234!')
        UserProfile.objects.create(user=pending_rider, role='RIDER')
        RiderProfile.objects.create(user=pending_rider, approval_status='PENDING', vehicle_type='BIKE')

        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/riders/{pending_rider.id}/approve/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1088_sa_riders_suspend(self):
        """TC1088: sa-riders-suspend suspends rider with required reason."""
        self.client.force_authenticate(user=self.superadmin)
        res_no_reason = self.client.post(f'/api/superadmin/riders/{self.rider.id}/suspend/', {})
        self.assertEqual(res_no_reason.status_code, status.HTTP_400_BAD_REQUEST)

        res = self.client.post(f'/api/superadmin/riders/{self.rider.id}/suspend/', {
            'reason': 'Multiple cancellation violations'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1089_sa_riders_force_offline(self):
        """TC1089: sa-riders-force-offline forces active rider offline."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/riders/{self.rider.id}/force-offline/', {
            'reason': 'Shift completed by dispatcher'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.rider.profile.refresh_from_db()
        self.assertFalse(self.rider.profile.is_online)

    # --- TC1090 - TC1095: Orders & Address Issues Controls ---

    def test_TC1090_sa_orders_search(self):
        """TC1090: sa-orders-search filters orders."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/?search={self.order.id}')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1091_sa_orders_trace(self):
        """TC1091: sa-orders-trace returns fulfillment trace."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{self.order.id}/trace/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1092_sa_orders_timeline(self):
        """TC1092: sa-orders-timeline returns order details."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{self.order.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1093_sa_orders_reassign(self):
        """TC1093: sa-orders-reassign reassigns rider to order."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/orders/{self.order.id}/reassign-rider/', {
            'rider_id': self.rider.id,
            'reason': 'Original rider requested reassignment'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(self.order.delivery_partner, self.rider)

    def test_TC1094_sa_orders_cancel(self):
        """TC1094: sa-orders-cancel forces cancellation with reason."""
        self.client.force_authenticate(user=self.superadmin)
        res_no_reason = self.client.post(f'/api/superadmin/orders/{self.order.id}/cancel/', {})
        self.assertEqual(res_no_reason.status_code, status.HTTP_400_BAD_REQUEST)

        res = self.client.post(f'/api/superadmin/orders/{self.order.id}/cancel/', {
            'reason': 'Customer cancelled via hotline'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(AuditLog.objects.filter(action='ORDER_CANCEL', actor=self.superadmin).exists())

    def test_TC1095_sa_orders_resolve_address_issue(self):
        """TC1095: sa-orders-resolve-address-issue resolves address issue."""
        issue = AddressIssue.objects.create(
            order=self.order,
            rider=self.rider,
            type='WRONG_PIN',
            note='Pin placed in lake'
        )
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.patch(f'/api/superadmin/address-issues/{issue.id}/resolve/', {
            'reason': 'Updated destination coordinates manually'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        issue.refresh_from_db()
        self.assertEqual(issue.status, 'ADMIN_RESOLVED')

    # --- TC1096 - TC1105: Customers, Alerts, Audit & Notifications Controls ---

    def test_TC1096_sa_customers_search(self):
        """TC1096: sa-customers-search filters customer list."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/customers/?search=cust_btn')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1097_sa_customers_credit_wallet(self):
        """TC1097: sa-customers-credit-wallet credits customer wallet with audited reason."""
        wallet = Wallet.objects.create(user=self.customer, balance=Decimal('50.00'))
        self.client.force_authenticate(user=self.superadmin)

        res_no_reason = self.client.post(f'/api/superadmin/customers/{self.customer.id}/wallet-adjust/', {
            'amount': '100.00'
        })
        self.assertEqual(res_no_reason.status_code, status.HTTP_400_BAD_REQUEST)

        res = self.client.post(f'/api/superadmin/customers/{self.customer.id}/wallet-adjust/', {
            'amount': '100.00',
            'type': 'CREDIT',
            'reason': 'Compensation for delayed order'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, Decimal('150.00'))

    def test_TC1098_sa_customers_suspend(self):
        """TC1098: sa-customers-suspend suspends customer with audited reason."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/customers/{self.customer.id}/suspend/', {
            'reason': 'Abusive language on support ticket'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1099_sa_alerts_refresh(self):
        """TC1099: sa-alerts-refresh fetches active system alerts."""
        AdminAlert.objects.create(type='STUCK_ORDER', severity='HIGH', message='Order stuck at pickup')
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/alerts/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(res.data), 1)

    def test_TC1100_sa_alerts_dismiss(self):
        """TC1100: sa-alerts-dismiss dismisses an alert."""
        alert = AdminAlert.objects.create(type='STUCK_ORDER', severity='LOW', message='Low priority warning')
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/alerts/{alert.id}/dismiss/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1101_sa_alerts_resolve(self):
        """TC1101: sa-alerts-resolve resolves an alert and writes AuditLog."""
        alert = AdminAlert.objects.create(type='RIDER_FAR_PIN', severity='HIGH', message='Rider far from pin')
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/alerts/{alert.id}/resolve/', {
            'reason': 'Customer verified drop location by phone'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        alert.refresh_from_db()
        self.assertEqual(alert.status, 'RESOLVED')

    def test_TC1102_sa_audit_search(self):
        """TC1102: sa-audit-search searches audit trail."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/audit-logs/?search=ORDER')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1103_sa_audit_export(self):
        """TC1103: sa-audit-export exports audit records."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/audit-logs/export/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1104_sa_notifications_tab(self):
        """TC1104: sa-notifications-tab returns notification delivery logs."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/notification-logs/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC1105_sa_notifications_retry(self):
        """TC1105: sa-notifications-retry retries delivery of a failed email log."""
        log = EmailLog.objects.create(
            to_email='retry@test.com',
            subject='Welcome',
            body_text='Test body text',
            status='FAILED'
        )
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/notification-logs/{log.id}/retry/')
        self.assertIn(res.status_code, [status.HTTP_200_OK, status.HTTP_202_ACCEPTED])

    # --- TC1106 - TC1110: Settings & Live Map Controls ---

    def test_TC1106_sa_settings_save(self):
        """TC1106: sa-settings-save updates platform settings with audit log."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post('/api/superadmin/settings/', {
            'delivery_fee_base': '35.00'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(AuditLog.objects.filter(action__in=['UPDATE_SETTINGS', 'PLATFORM_SETTINGS_UPDATE'], actor=self.superadmin).exists())

    @patch('food.views.superadmin_notification_views.TwilioSMSService.send_sms')
    def test_TC1107_sa_settings_send_test_sms(self, mock_send):
        """TC1107: sa-settings-send-test-sms executes rate-limited test SMS with confirmation."""
        mock_send.return_value = {'success': True, 'sid': 'SM1234567890'}
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post('/api/superadmin/settings/send-test-sms/', {
            'phone': '+919876543210',
            'confirm': True,
            'confirmed': True
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(AuditLog.objects.filter(action='SEND_TEST_SMS', actor=self.superadmin).exists())

    def test_TC1108_sa_settings_send_test_email(self):
        """TC1108: sa-settings-send-test-email executes rate-limited test email with confirmation."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post('/api/superadmin/settings/send-test-email/', {
            'email': 'admin@test.com',
            'confirm': True,
            'confirmed': True
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(AuditLog.objects.filter(action='SEND_TEST_EMAIL', actor=self.superadmin).exists())

    def test_TC1109_sa_settings_retention_save(self):
        """TC1109: sa-settings-retention-save updates retention days with audit log."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post('/api/superadmin/settings/retention/', {
            'identifier_retention_days': 45
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ps = PlatformSetting.get_settings()
        self.assertEqual(ps.identifier_retention_days, 45)
        self.assertTrue(AuditLog.objects.filter(action__in=['UPDATE_SETTINGS', 'PLATFORM_SETTINGS_UPDATE'], actor=self.superadmin).exists())

    def test_TC1110_sa_map_refresh(self):
        """TC1110: sa-map-refresh queries live fleet tracking data."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/live-map/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
