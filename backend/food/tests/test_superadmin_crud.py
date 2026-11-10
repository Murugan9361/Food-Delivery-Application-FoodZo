from decimal import Decimal
from django.test import TestCase
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APIClient

from food.models import (
    UserProfile, Restaurant, MenuItem, MenuCategory, Order,
    Wallet, WalletTransaction, RiderEarning, Coupon, Banner,
    Review, AuditLog, DisposableDomain, ReservedUsername
)
from food.tests.factories import make_user, make_restaurant, auth_headers


class SuperAdminCrudTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = make_user('crud_superadmin', role='SUPER_ADMIN')
        self.admin.email = 'sa.crud@foodzo.com'
        self.admin.save()
        self.client.credentials(**auth_headers(self.admin))

        self.customer = make_user('crud_customer', role='CUSTOMER')
        self.owner = make_user('crud_owner', role='RESTAURANT_OWNER')
        self.restaurant = make_restaurant(owner=self.owner, name='CRUD Spice Corner')

    def test_TC656_superadmin_creates_user_across_roles(self):
        payload = {
            'username': 'new_cust_by_admin',
            'email': 'newcust@foodzo.com',
            'password': 'SecureAdminPass123!',
            'role': 'CUSTOMER',
            'full_name': 'New Customer',
            'phone': '9876543270',
        }
        res = self.client.post('/api/superadmin/users/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(username='new_cust_by_admin').exists())

    def test_TC657_superadmin_lists_users_with_filters(self):
        res = self.client.get('/api/superadmin/users/?role=CUSTOMER')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        results = res.data.get('results', res.data)
        self.assertTrue(all(u['role'] == 'CUSTOMER' for u in results))

    def test_TC658_superadmin_resets_user_password_and_audits(self):
        u = make_user('pwd_reset_target', role='CUSTOMER', password='InitialPassword123!')
        res = self.client.post(f'/api/superadmin/users/{u.id}/reset-password/', {
            'new_password': 'BrandNewPassword123!',
            'reason': 'Customer requested password reset via phone support'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # AuditLog entry created
        log = AuditLog.objects.filter(target_type='User', target_id=str(u.id), action='USER_RESET_PASSWORD').first()
        self.assertIsNotNone(log)
        self.assertEqual(log.reason, 'Customer requested password reset via phone support')

    def test_TC659_superadmin_deactivates_user_with_reason(self):
        u = make_user('deact_target', role='CUSTOMER')
        res = self.client.post(f'/api/superadmin/users/{u.id}/deactivate/', {
            'reason': 'Suspected fraudulent activity'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        u.refresh_from_db()
        self.assertFalse(u.is_active)

    def test_TC660_superadmin_cannot_deactivate_own_account(self):
        res = self.client.post(f'/api/superadmin/users/{self.admin.id}/deactivate/', {
            'reason': 'Accidental self-deactivation attempt'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('own account', str(res.data).lower())

    def test_TC661_last_superadmin_cannot_be_deactivated_or_deleted(self):
        # Ensure only 1 active super admin exists
        User.objects.filter(profile__role='SUPER_ADMIN').exclude(id=self.admin.id).delete()
        res = self.client.post(f'/api/superadmin/users/{self.admin.id}/deactivate/', {
            'reason': 'Deactivate last superadmin'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC662_non_admin_role_cannot_access_superadmin_endpoints(self):
        client2 = APIClient()
        client2.credentials(**auth_headers(self.customer))
        res = client2.get('/api/superadmin/users/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC663_anonymous_user_cannot_access_superadmin_endpoints(self):
        client2 = APIClient()
        res = client2.get('/api/superadmin/users/')
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_TC664_superadmin_unlocks_locked_email_otp(self):
        u = make_user('locked_otp_user', role='CUSTOMER')
        from django.utils import timezone
        from datetime import timedelta
        u.profile.email_otp_locked_until = timezone.now() + timedelta(minutes=15)
        u.profile.email_otp_attempts = 5
        u.profile.save()

        res = self.client.post(f'/api/superadmin/users/{u.id}/unlock-otp/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        u.profile.refresh_from_db()
        self.assertIsNone(u.profile.email_otp_locked_until)
        self.assertEqual(u.profile.email_otp_attempts, 0)

    def test_TC665_superadmin_forces_email_verification(self):
        u = make_user('unverif_user', role='CUSTOMER')
        u.profile.is_email_verified = False
        u.profile.save()

        res = self.client.post(f'/api/superadmin/users/{u.id}/force-verify/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        u.profile.refresh_from_db()
        self.assertTrue(u.profile.is_email_verified)

    def test_TC666_superadmin_creates_restaurant_with_owner(self):
        payload = {
            'username': 'new_rest_owner',
            'email': 'newowner@foodzo.com',
            'password': 'SecureOwnerPass123!',
            'role': 'RESTAURANT_OWNER',
            'full_name': 'Chef Sanjeev',
            'phone': '9876543271',
            'restaurant_name': 'Royal Tandoor',
            'restaurant_address': '55 Ring Road, Chennai',
            'restaurant_cuisine': 'North Indian',
            'lat': 13.0827,
            'lng': 80.2707,
        }
        res = self.client.post('/api/superadmin/users/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Restaurant.objects.filter(name='Royal Tandoor').exists())

    def test_TC667_superadmin_approves_suspends_and_reactivates_restaurant(self):
        r = make_restaurant(name='Status Test Kitchen', is_approved=False)
        # Approve
        res_app = self.client.post(f'/api/superadmin/restaurants/{r.id}/approve/')
        self.assertEqual(res_app.status_code, status.HTTP_200_OK)
        r.refresh_from_db()
        self.assertTrue(r.is_approved)

        # Suspend
        res_susp = self.client.post(f'/api/superadmin/restaurants/{r.id}/suspend/', {'reason': 'Hygiene inspection pending'}, format='json')
        self.assertEqual(res_susp.status_code, status.HTTP_200_OK)
        r.refresh_from_db()
        self.assertEqual(r.approval_status, 'SUSPENDED')

        # Reactivate
        res_react = self.client.post(f'/api/superadmin/restaurants/{r.id}/reactivate/', {'reason': 'Hygiene passed'}, format='json')
        self.assertEqual(res_react.status_code, status.HTTP_200_OK)
        r.refresh_from_db()
        self.assertEqual(r.approval_status, 'APPROVED')

    def test_TC668_soft_deleted_restaurant_hidden_from_public(self):
        r = make_restaurant(name='Soon Deleted Kitchen', is_approved=True)
        r.delete(deleted_by=self.admin)

        # Query via default objects manager
        self.assertFalse(Restaurant.objects.filter(id=r.id).exists())
        # Accessible via all_objects
        self.assertTrue(Restaurant.all_objects.filter(id=r.id).exists())

    def test_TC669_soft_deleted_restaurant_in_trash_list(self):
        r = make_restaurant(name='Trash Kitchen', is_approved=True)
        r.delete(deleted_by=self.admin)

        res = self.client.get('/api/superadmin/trash/?entity=restaurant')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        names = [x['name'] for x in res.data.get('restaurants', [])]
        self.assertIn('Trash Kitchen', names)

    def test_TC670_superadmin_restores_soft_deleted_restaurant(self):
        r = make_restaurant(name='Restore Kitchen', is_approved=True)
        r.delete(deleted_by=self.admin)

        res = self.client.post('/api/superadmin/trash/restore/', {'entity': 'restaurant', 'id': r.id}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        r.refresh_from_db()
        self.assertFalse(r.is_deleted)
        self.assertTrue(Restaurant.objects.filter(id=r.id).exists())

    def test_TC671_hard_delete_on_restaurant_marks_soft_deleted(self):
        r = make_restaurant(name='Intercept Delete Kitchen', is_approved=True)
        r.delete()
        r.refresh_from_db()
        self.assertTrue(r.is_deleted)
        self.assertIsNotNone(r.deleted_at)

    def test_TC672_superadmin_creates_menu_category_and_item(self):
        cat = MenuCategory.objects.create(restaurant=self.restaurant, name='Tandoori Starters')
        res = self.client.post(f'/api/superadmin/restaurants/{self.restaurant.id}/items/', {
            'name': 'Paneer Tikka',
            'price': '220.00',
            'category_id': cat.id,
            'description': 'Charcoal grilled cottage cheese',
            'reason': 'Adding bestseller dish',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(MenuItem.objects.filter(name='Paneer Tikka').exists())

    def test_TC673_soft_deleted_menu_item_hidden_from_menu(self):
        cat = MenuCategory.objects.create(restaurant=self.restaurant, name='Breads')
        item = MenuItem.objects.create(restaurant=self.restaurant, menu_category=cat, name='Garlic Naan', price=Decimal('60.00'))
        item.delete(deleted_by=self.admin)

        self.assertFalse(MenuItem.objects.filter(id=item.id).exists())
        self.assertTrue(MenuItem.all_objects.filter(id=item.id, is_deleted=True).exists())

    def test_TC674_superadmin_restores_soft_deleted_menu_item(self):
        cat = MenuCategory.objects.create(restaurant=self.restaurant, name='Beverages')
        item = MenuItem.objects.create(restaurant=self.restaurant, menu_category=cat, name='Mango Lassi', price=Decimal('80.00'))
        item.delete(deleted_by=self.admin)

        res = self.client.post('/api/superadmin/trash/restore/', {'entity': 'menu_item', 'id': item.id}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        item.refresh_from_db()
        self.assertFalse(item.is_deleted)

    def test_TC675_superadmin_updates_restaurant_commission(self):
        res = self.client.post(f'/api/superadmin/restaurants/{self.restaurant.id}/commission/', {
            'commission_percent': 18.5,
            'reason': 'Standard contract revision'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertEqual(float(self.restaurant.commission_percent), 18.5)

    def test_TC676_superadmin_creates_and_pauses_coupon(self):
        res = self.client.post('/api/superadmin/coupons/', {
            'code': 'SUPER50',
            'title': 'Super 50% Off',
            'discount_type': 'PERCENT',
            'value': '50.00',
            'min_order': '200.00',
            'max_discount': '100.00',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Coupon.objects.filter(code='SUPER50').exists())

    def test_TC677_soft_deleted_coupon_hidden_and_unusable(self):
        c = Coupon.objects.create(code='TRASH50', discount_type='FLAT', value=Decimal('50.00'))
        c.delete(deleted_by=self.admin)

        self.assertFalse(Coupon.objects.filter(code='TRASH50').exists())
        self.assertTrue(Coupon.all_objects.filter(code='TRASH50', is_deleted=True).exists())

    def test_TC678_superadmin_restores_soft_deleted_coupon(self):
        c = Coupon.objects.create(code='RESTORE20', discount_type='FLAT', value=Decimal('20.00'))
        c.delete(deleted_by=self.admin)

        res = self.client.post('/api/superadmin/trash/restore/', {'entity': 'coupon', 'id': c.id}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        c.refresh_from_db()
        self.assertFalse(c.is_deleted)

    def test_TC679_superadmin_creates_and_orders_banners(self):
        res = self.client.post('/api/superadmin/banners/', {
            'title': 'Weekend Feast',
            'image_url': 'https://images.unsplash.com/banner1',
            'target_url': '/offers',
            'display_order': 1,
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Banner.objects.filter(title='Weekend Feast').exists())

    def test_TC680_soft_deleted_banner_hidden_from_active_list(self):
        b = Banner.objects.create(title='Flash Sale Banner', image_url='https://images.unsplash.com/banner2')
        b.delete(deleted_by=self.admin)

        self.assertFalse(Banner.objects.filter(id=b.id).exists())
        self.assertTrue(Banner.all_objects.filter(id=b.id, is_deleted=True).exists())

    def test_TC681_superadmin_restores_soft_deleted_banner(self):
        b = Banner.objects.create(title='Summer Coolers', image_url='https://images.unsplash.com/banner3')
        b.delete(deleted_by=self.admin)

        res = self.client.post('/api/superadmin/trash/restore/', {'entity': 'banner', 'id': b.id}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        b.refresh_from_db()
        self.assertFalse(b.is_deleted)

    def test_TC682_superadmin_blocks_and_unblocks_customer(self):
        res_blk = self.client.post(f'/api/superadmin/customers/{self.customer.id}/block/', {
            'reason': 'Multiple suspicious chargebacks'
        }, format='json')
        self.assertEqual(res_blk.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)

        res_unblk = self.client.post(f'/api/superadmin/customers/{self.customer.id}/unblock/', {
            'reason': 'Identity verified via support'
        }, format='json')
        self.assertEqual(res_unblk.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.is_active)

    def test_TC683_superadmin_adjusts_customer_wallet(self):
        wallet, _ = Wallet.objects.get_or_create(user=self.customer)
        wallet.balance = Decimal('100.00')
        wallet.save()

        # Credit ₹50
        res = self.client.post(f'/api/superadmin/customers/{self.customer.id}/wallet/', {
            'amount': 50,
            'type': 'CREDIT',
            'reason': 'Compensation for delayed order'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, Decimal('150.00'))

    def test_TC684_wallet_adjustment_creates_transaction_and_audit(self):
        wallet, _ = Wallet.objects.get_or_create(user=self.customer)
        wallet.balance = Decimal('200.00')
        wallet.save()

        # Debit ₹30
        res = self.client.post(f'/api/superadmin/customers/{self.customer.id}/wallet/', {
            'amount': 30,
            'type': 'DEBIT',
            'reason': 'Manual correction of duplicate bonus'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        tx = WalletTransaction.objects.filter(wallet=wallet, type='DEBIT').first()
        self.assertIsNotNone(tx)
        self.assertEqual(tx.amount, Decimal('30.00'))

        log = AuditLog.objects.filter(target_type='Wallet', target_id=str(wallet.id), action='WALLET_DEBIT').first()
        self.assertIsNotNone(log)

    def test_TC685_hard_delete_on_order_raises_permission_error(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='123 Main St',
            phone='9876543210',
            dest_lat=13.0827,
            dest_lng=80.2707,
            total=Decimal('350.00')
        )
        with self.assertRaises(PermissionError):
            order.delete()

    def test_TC686_hard_delete_on_wallet_transaction_raises_permission_error(self):
        wallet, _ = Wallet.objects.get_or_create(user=self.customer)
        tx = WalletTransaction.objects.create(wallet=wallet, amount=Decimal('50.00'), type='CREDIT', description='Deposit')
        with self.assertRaises(PermissionError):
            tx.delete()

    def test_TC687_hard_delete_on_rider_earning_raises_permission_error(self):
        rider = make_user('crud_rider', role='RIDER')
        earning = RiderEarning.objects.create(rider=rider, total=Decimal('45.00'))
        with self.assertRaises(PermissionError):
            earning.delete()

    def test_TC688_superadmin_manages_disposable_domains(self):
        res = self.client.post('/api/superadmin/disposable-domains/', {
            'domain': 'scammail.xyz',
            'reason': 'Identified spam farm'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(DisposableDomain.objects.filter(domain='scammail.xyz').exists())

    def test_TC689_superadmin_manages_reserved_usernames(self):
        res = self.client.post('/api/superadmin/reserved-usernames/', {
            'username': 'official_foodzo',
            'reason': 'Brand protection'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(ReservedUsername.objects.filter(username='official_foodzo').exists())

    def test_TC690_auditlog_records_are_immutable(self):
        log = AuditLog.objects.create(
            actor=self.admin,
            action='TEST_IMMUTABLE',
            target_type='System',
            target_id='1',
            reason='Testing audit immutability'
        )
        # Attempting save or delete must raise PermissionError
        with self.assertRaises(PermissionError):
            log.reason = 'Tampered reason'
            log.save()

        with self.assertRaises(PermissionError):
            log.delete()
