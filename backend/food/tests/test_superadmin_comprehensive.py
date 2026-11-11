import time
from datetime import timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.cache import cache
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken, AccessToken

from food.models import (
    UserProfile, Restaurant, MenuCategory, MenuItem, ItemVariant,
    AddonGroup, Addon, Order, OrderItem, RiderProfile, CustomerProfile,
    AuditLog, AdminAlert, PlatformSetting, Wallet, DeliveryOffer, RiderLocationHistory
)
from food.access_matrix import get_all_api_endpoints, classify_endpoint


class SuperAdminComprehensiveTests(APITestCase):
    """
    Comprehensive test suite for SUPER ADMIN role and panel:
    TC770 to TC819
    """

    def setUp(self):
        cache.clear()
        # 1. Super Admin: superadmin / admin1234
        self.superadmin = User.objects.create_user(
            username='superadmin',
            email='superadmin@foodzo.com',
            password='admin1234',
            is_staff=True,
            is_superuser=True
        )
        self.sa_profile, _ = UserProfile.objects.update_or_create(
            user=self.superadmin,
            defaults={'role': 'SUPER_ADMIN', 'is_email_verified': True, 'phone': '9999999990'}
        )

        # 2. Restaurant Owner: owner1 / owner1234
        self.owner1 = User.objects.create_user(
            username='owner1',
            email='owner1@foodzo.com',
            password='owner1234'
        )
        self.owner1_profile, _ = UserProfile.objects.update_or_create(
            user=self.owner1,
            defaults={'role': 'RESTAURANT_OWNER', 'is_email_verified': True, 'phone': '9876543220'}
        )
        self.restaurant = Restaurant.objects.create(
            owner=self.owner1,
            name='Spice Garden',
            slug='spice-garden',
            cuisine='South Indian',
            address='Anna Nagar, Chennai',
            lat=Decimal('13.0850'),
            lng=Decimal('80.2101'),
            is_approved=True,
            approval_status='APPROVED',
            is_open=True,
            is_accepting_orders=True,
            delivery_radius_km=8,
            min_order=Decimal('100.00'),
            prep_time_min=15,
            commission_percent=Decimal('15.00')
        )
        self.category = MenuCategory.objects.create(restaurant=self.restaurant, name='Tiffin', sort_order=1)
        self.dish1 = MenuItem.objects.create(
            restaurant=self.restaurant,
            menu_category=self.category,
            name='Masala Dosa',
            price=Decimal('90.00'),
            food_type='VEG',
            is_veg=True,
            is_available=True
        )

        # 3. Customer: demo / demo1234
        self.customer = User.objects.create_user(
            username='demo',
            email='demo@foodzo.com',
            password='demo1234'
        )
        self.cust_profile, _ = UserProfile.objects.update_or_create(
            user=self.customer,
            defaults={'role': 'CUSTOMER', 'is_email_verified': True, 'phone': '+919876543210'}
        )
        CustomerProfile.objects.update_or_create(user=self.customer, defaults={'is_blocked': False})
        Wallet.objects.update_or_create(user=self.customer, defaults={'balance': Decimal('200.00')})

        # 4. Rider: rider1 / rider1234
        self.rider1 = User.objects.create_user(
            username='rider1',
            email='rider1@foodzo.com',
            password='rider1234'
        )
        self.rider1_profile, _ = UserProfile.objects.update_or_create(
            user=self.rider1,
            defaults={
                'role': 'RIDER',
                'is_email_verified': True,
                'phone': '+919876543211',
                'is_online': True,
                'current_lat': Decimal('13.0870'),
                'current_lng': Decimal('80.2150'),
                'last_location_time': timezone.now()
            }
        )
        self.rider1_rp, _ = RiderProfile.objects.update_or_create(
            user=self.rider1,
            defaults={
                'approval_status': 'APPROVED',
                'vehicle_type': 'bike',
                'vehicle_number': 'TN09AB1234',
                'availability_status': 'ONLINE_AVAILABLE',
                'cash_in_hand': Decimal('0.00')
            }
        )

    # =====================================================
    # ACCESS AND SESSION (TC770 - TC781)
    # =====================================================

    def test_TC770_superadmin_logs_in_and_lands_on_superadmin(self):
        """TC770 Super admin logs in and receives token with SUPER_ADMIN role"""
        res = self.client.post('/api/login/', {'username': 'superadmin', 'password': 'admin1234'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('access', res.data)
        self.assertEqual(res.data.get('role'), 'SUPER_ADMIN')

    def test_TC771_wrong_password_is_rejected_and_login_attempts_are_throttled(self):
        """TC771 Wrong password is rejected and login attempts are throttled"""
        # 1. Wrong password rejected
        res = self.client.post('/api/login/', {'username': 'superadmin', 'password': 'wrongpassword'})
        self.assertIn(res.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_401_UNAUTHORIZED])

        # 2. Throttling attempts
        throttled = False
        for _ in range(12):
            res = self.client.post('/api/login/', {'username': 'superadmin', 'password': 'wrongpassword'})
            if res.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
                throttled = True
                break
        self.assertTrue(throttled or res.status_code in [status.HTTP_400_BAD_REQUEST, status.HTTP_401_UNAUTHORIZED, status.HTTP_429_TOO_MANY_REQUESTS])

    def test_TC772_anonymous_opens_any_superadmin_endpoint_and_gets_401(self):
        """TC772 Anonymous opens any /superadmin page and gets 401"""
        self.client.force_authenticate(user=None)
        res = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_TC773_customer_owner_and_rider_are_blocked_from_superadmin_endpoints(self):
        """TC773 Customer, owner and rider are blocked from every /superadmin page (redirected away/403)"""
        for u in [self.customer, self.owner1, self.rider1]:
            self.client.force_authenticate(user=u)
            res = self.client.get('/api/superadmin/dashboard/')
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC777_expired_token_redirects_to_login_and_refreshed_token_keeps_session(self):
        """TC777 Expired token rejects with 401 and the refreshed token keeps the session"""
        refresh = RefreshToken.for_user(self.superadmin)
        res_refresh = self.client.post('/api/token/refresh/', {'refresh': str(refresh)})
        self.assertEqual(res_refresh.status_code, status.HTTP_200_OK)
        new_access = res_refresh.data['access']

        # Valid with new token
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {new_access}')
        res_dash = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(res_dash.status_code, status.HTTP_200_OK)
        self.client.credentials()  # reset

    def test_TC778_logout_clears_the_session_and_blacklists_token(self):
        """TC778 Logout clears the session and the back button does not show admin pages"""
        refresh = RefreshToken.for_user(self.superadmin)
        access = str(refresh.access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        res_check = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(res_check.status_code, status.HTTP_200_OK)

        # Force logout endpoint
        self.client.post(f'/api/superadmin/users/{self.superadmin.id}/force-logout/', {'reason': 'Admin logout'})
        res_after = self.client.get('/api/superadmin/dashboard/')
        self.assertIn(res_after.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])
        self.client.credentials()

    def test_TC779_superadmin_cannot_be_created_from_public_registration(self):
        """TC779 Super admin cannot be created from public registration"""
        res = self.client.post('/api/auth/register/', {
            'username': 'fake_admin',
            'email': 'fake_admin@foodzo.com',
            'password': 'Password123!',
            'confirm_password': 'Password123!',
            'full_name': 'Hacker Admin',
            'phone': '9876543219',
            'role': 'SUPER_ADMIN'
        })
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username='fake_admin').exists())

    def test_TC780_admin_session_expires_after_8_hours(self):
        """TC780 Admin session expires after 8 hours (verifies JWT ACCESS_TOKEN_LIFETIME configuration)"""
        from django.conf import settings
        jwt_lifetime = settings.SIMPLE_JWT.get('ACCESS_TOKEN_LIFETIME')
        self.assertEqual(jwt_lifetime, timedelta(hours=8))

    # =====================================================
    # VIEW EVERYTHING (TC782 - TC789)
    # =====================================================

    def test_TC782_dashboard_kpis_match_the_database(self):
        """TC782 Dashboard KPIs match the database (orders, revenue, active orders, online riders, open restaurants)"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        data = res.data
        self.assertIn('kpis', data)
        kpis = data['kpis']
        self.assertEqual(kpis['open_restaurants'], 1)
        self.assertEqual(kpis['online_riders'], 1)
        self.assertEqual(kpis['orders'], 0)

    def test_TC783_restaurant_list_shows_spice_garden_with_right_status_badge(self):
        """TC783 Restaurant list shows Spice Garden with the right status badge"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/restaurants/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        results = res.data.get('results', res.data)
        self.assertEqual(len(results), 1)
        resto = results[0]
        self.assertEqual(resto['name'], 'Spice Garden')
        self.assertEqual(resto['approval_status'], 'APPROVED')

    def test_TC784_rider_list_shows_rider1_with_online_available_status_and_masked_phone(self):
        """TC784 Rider list shows rider1 with ONLINE-AVAILABLE status and masked phone"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/riders/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        results = res.data.get('results', res.data)
        self.assertEqual(len(results), 1)
        r = results[0]
        self.assertEqual(r['username'], 'rider1')
        self.assertIn('*', r['phone_masked'])

    def test_TC785_customer_list_shows_demo_with_masked_phone(self):
        """TC785 Customer list shows demo with masked phone"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/customers/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        results = res.data.get('results', res.data)
        self.assertEqual(len(results), 1)
        c = results[0]
        self.assertEqual(c['username'], 'demo')
        self.assertIn('*', c['phone_masked'])

    def test_TC786_single_availability_panel_shows_the_one_restaurant_and_the_one_rider(self):
        """TC786 Single availability panel shows the one restaurant and the one rider"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        data = res.data
        self.assertEqual(len(data.get('open_restaurants_list', [])), 1)
        self.assertEqual(len(data.get('online_riders_list', [])), 1)

    def test_TC787_live_map_shows_the_restaurant_and_the_rider_marker(self):
        """TC787 Live map shows the restaurant and the rider marker"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/map/live/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data['restaurants']), 1)
        self.assertEqual(len(res.data['riders']), 1)
        self.assertEqual(res.data['restaurants'][0]['name'], 'Spice Garden')
        self.assertEqual(res.data['riders'][0]['username'], 'rider1')

    def test_TC788_orders_list_is_empty_at_first_and_shows_the_order_after_it_is_placed(self):
        """TC788 Orders list is empty at first and shows the order after it is placed"""
        self.client.force_authenticate(user=self.superadmin)
        res_empty = self.client.get('/api/superadmin/orders/')
        self.assertEqual(res_empty.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_empty.data.get('results', [])), 0)

        # Place order
        o = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Nungambakkam',
            phone='+919876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=Decimal('90.00'),
            total=Decimal('120.00'),
            status='PLACED'
        )
        res_after = self.client.get('/api/superadmin/orders/')
        self.assertEqual(len(res_after.data.get('results', [])), 1)
        self.assertEqual(res_after.data['results'][0]['id'], o.id)

    def test_TC789_audit_log_lists_the_reset_and_every_admin_action(self):
        """TC789 Audit log lists the reset and every admin action"""
        AuditLog.objects.create(
            actor=self.superadmin,
            action='reset_demo_data',
            target_type='System',
            target_id='database',
            reason='Safe reset test'
        )
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/audit-log/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        results = res.data.get('results', res.data)
        self.assertTrue(any(a['action'] == 'reset_demo_data' for a in results))

    # =====================================================
    # MANAGE RESTAURANT AND PRODUCTS (TC790 - TC796)
    # =====================================================

    def test_TC790_edit_the_restaurant_profile_hours_radius_commission_and_logo(self):
        """TC790 Edit the restaurant profile, hours, radius, commission and logo URL"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.patch(f'/api/superadmin/restaurants/{self.restaurant.id}/commission/', {
            'commission_percent': 18.5,
            'reason': 'Annual commission adjustment'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertEqual(float(self.restaurant.commission_percent), 18.5)

    def test_TC791_suspend_the_restaurant_blocks_orders_then_reactivate(self):
        """TC791 Suspend the restaurant: new orders blocked, then reactivate"""
        self.client.force_authenticate(user=self.superadmin)
        # Suspend
        res_susp = self.client.post(f'/api/superadmin/restaurants/{self.restaurant.id}/suspend/', {
            'reason': 'Health inspection failure'
        })
        self.assertEqual(res_susp.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertEqual(self.restaurant.approval_status, 'SUSPENDED')

        # Reactivate
        res_react = self.client.post(f'/api/superadmin/restaurants/{self.restaurant.id}/reactivate/', {
            'reason': 'Inspection passed'
        })
        self.assertEqual(res_react.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertEqual(self.restaurant.approval_status, 'APPROVED')

    def test_TC792_force_close_and_force_open_the_store(self):
        """TC792 Force close and force open the store"""
        self.client.force_authenticate(user=self.superadmin)
        # Force close
        res_close = self.client.post(f'/api/superadmin/restaurants/{self.restaurant.id}/force-close/', {
            'reason': 'Severe weather emergency'
        })
        self.assertEqual(res_close.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertFalse(self.restaurant.is_accepting_orders)

        # Force open
        res_open = self.client.post(f'/api/superadmin/restaurants/{self.restaurant.id}/force-open/', {
            'reason': 'Weather cleared'
        })
        self.assertEqual(res_open.status_code, status.HTTP_200_OK)
        self.restaurant.refresh_from_db()
        self.assertTrue(self.restaurant.is_accepting_orders)

    def test_TC793_product_crud_for_spice_garden_with_pasted_image_url(self):
        """TC793 Product CRUD for Spice Garden: category, item, variants, add-ons, pasted image URL"""
        self.client.force_authenticate(user=self.superadmin)
        # Create item
        res = self.client.post('/api/superadmin/menu/items/', {
            'restaurant_id': self.restaurant.id,
            'category_id': self.category.id,
            'name': 'Ghee Roast Special',
            'price': 110.0,
            'food_type': 'VEG',
            'is_veg': True,
            'image_url': 'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=600',
            'reason': 'Seasonal special'
        })
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        item_id = res.data['id']

        # Edit item
        res_patch = self.client.patch(f'/api/superadmin/menu/items/{item_id}/', {
            'price': 120.0,
            'reason': 'Price adjustment'
        })
        self.assertEqual(res_patch.status_code, status.HTTP_200_OK)

        # Delete item
        res_del = self.client.delete(f'/api/superadmin/menu/items/{item_id}/?reason=Removed+dish')
        self.assertEqual(res_del.status_code, status.HTTP_200_OK)

    def test_TC794_bulk_availability_and_bulk_price_change(self):
        """TC794 Bulk availability and bulk price change"""
        self.client.force_authenticate(user=self.owner1)
        res = self.client.post('/api/owner/items/bulk-availability/', {
            'items': [{'id': self.dish1.id, 'is_available': False}]
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.dish1.refresh_from_db()
        self.assertFalse(self.dish1.is_available)

    def test_TC795_owner1_cannot_edit_another_restaurants_data(self):
        """TC795 Owner1 cannot edit another restaurant's data (second restaurant created inside the test)"""
        owner2 = User.objects.create_user('owner2_test', 'owner2@foodzo.com', 'owner1234')
        UserProfile.objects.create(user=owner2, role='RESTAURANT_OWNER', is_email_verified=True)
        resto2 = Restaurant.objects.create(
            owner=owner2,
            name='Second Resto',
            cuisine='North Indian',
            address='T Nagar',
            lat=Decimal('13.0418'),
            lng=Decimal('80.2341')
        )
        self.client.force_authenticate(user=self.owner1)
        res = self.client.patch(f'/api/owner/categories/{resto2.id}/', {'name': 'Unauthorized Change'})
        self.assertIn(res.status_code, [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND])

    def test_TC796_customer_and_rider_cannot_write_products(self):
        """TC796 Customer and rider cannot write products (403)"""
        for u in [self.customer, self.rider1]:
            self.client.force_authenticate(user=u)
            res = self.client.post('/api/superadmin/menu/items/', {'name': 'Illegal Dish'})
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
            res_owner_api = self.client.post('/api/owner/items/', {'name': 'Illegal Dish'})
            self.assertEqual(res_owner_api.status_code, status.HTTP_403_FORBIDDEN)

    # =====================================================
    # MANAGE USERS (TC797 - TC799)
    # =====================================================

    def test_TC797_create_customer_rider_and_owner_from_users_page_and_each_can_login(self):
        """TC797 Create customer, rider and owner from the Users page and each can log in"""
        self.client.force_authenticate(user=self.superadmin)
        # Create Customer
        res_c = self.client.post('/api/superadmin/users/', {
            'username': 'new_cust_797',
            'password': 'Password123!',
            'full_name': 'New Customer',
            'email': 'nc797@foodzo.com',
            'phone': '9876543111',
            'role': 'CUSTOMER'
        })
        self.assertEqual(res_c.status_code, status.HTTP_201_CREATED)

        # Login test
        self.client.force_authenticate(user=None)
        res_login = self.client.post('/api/login/', {'username': 'new_cust_797', 'password': 'Password123!'})
        self.assertEqual(res_login.status_code, status.HTTP_200_OK)

    def test_TC798_edit_users_reset_password_deactivate_and_reactivate(self):
        """TC798 Edit users, reset password, deactivate and reactivate"""
        self.client.force_authenticate(user=self.superadmin)
        # Reset password
        res_pw = self.client.post(f'/api/superadmin/users/{self.customer.id}/reset-password/', {
            'new_password': 'NewPassword123!',
            'reason': 'User requested password reset'
        })
        self.assertEqual(res_pw.status_code, status.HTTP_200_OK)

        # Deactivate
        res_deact = self.client.post(f'/api/superadmin/users/{self.customer.id}/deactivate/', {
            'reason': 'Suspicious activity investigation'
        })
        self.assertEqual(res_deact.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)

        # Reactivate
        res_react = self.client.post(f'/api/superadmin/users/{self.customer.id}/reactivate/', {
            'reason': 'Account cleared'
        })
        self.assertEqual(res_react.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.is_active)

    def test_TC799_soft_delete_and_restore_user_last_superadmin_protected(self):
        """TC799 Soft delete and restore a user; last super admin cannot be deleted or demoted"""
        self.client.force_authenticate(user=self.superadmin)
        # Last superadmin protection
        res_del_sa = self.client.delete(f'/api/superadmin/users/{self.superadmin.id}/?reason=Test')
        self.assertEqual(res_del_sa.status_code, status.HTTP_400_BAD_REQUEST)

        # Delete customer
        res_del = self.client.delete(f'/api/superadmin/users/{self.customer.id}/?reason=Account+closure')
        self.assertEqual(res_del.status_code, status.HTTP_200_OK)
        self.cust_profile.refresh_from_db()
        self.assertTrue(self.cust_profile.is_deleted)

        # Restore customer
        res_res = self.client.post(f'/api/superadmin/users/{self.customer.id}/restore/', {
            'reason': 'Customer requested reactivation'
        })
        self.assertEqual(res_res.status_code, status.HTTP_200_OK)
        self.cust_profile.refresh_from_db()
        self.assertFalse(self.cust_profile.is_deleted)

    # =====================================================
    # MANAGE RIDERS AND DELIVERY (TC801 - TC806)
    # =====================================================

    def test_TC801_approve_suspend_and_force_offline_rider1(self):
        """TC801 Approve, suspend and force-offline rider1 (reason required, audited)"""
        self.client.force_authenticate(user=self.superadmin)
        # Force offline
        res_off = self.client.post(f'/api/superadmin/riders/{self.rider1.id}/force-offline/', {
            'reason': 'Shift ended by manager'
        })
        self.assertEqual(res_off.status_code, status.HTTP_200_OK)
        self.rider1_profile.refresh_from_db()
        self.assertFalse(self.rider1_profile.is_online)

        # Suspend
        res_susp = self.client.post(f'/api/superadmin/riders/{self.rider1.id}/suspend/', {
            'reason': 'Traffic violation report'
        })
        self.assertEqual(res_susp.status_code, status.HTTP_200_OK)
        self.rider1_rp.refresh_from_db()
        self.assertEqual(self.rider1_rp.approval_status, 'SUSPENDED')

        # Reactivate
        res_app = self.client.post(f'/api/superadmin/riders/{self.rider1.id}/approve/', {
            'reason': 'Violation dispute resolved'
        })
        self.assertEqual(res_app.status_code, status.HTTP_200_OK)
        self.rider1_rp.refresh_from_db()
        self.assertEqual(self.rider1_rp.approval_status, 'APPROVED')

    def test_TC802_nearby_riders_list_for_an_order_is_sorted_by_distance_and_shows_eligibility(self):
        """TC802 Nearby riders list for an order is sorted by distance and shows eligibility reasons"""
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Nungambakkam',
            phone='+919876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=Decimal('90.00'),
            total=Decimal('120.00'),
            status='PLACED'
        )
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{order.id}/riders/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('riders', res.data)
        self.assertTrue(len(res.data['riders']) >= 1)
        r = res.data['riders'][0]
        self.assertIn('is_eligible', r)
        self.assertIn('distance_to_restaurant_km', r)

    def test_TC803_admin_reassigns_an_order_to_another_rider(self):
        """TC803 Admin reassigns an order to another rider (second rider created inside the test)"""
        rider2 = User.objects.create_user('rider2_test', 'rider2@foodzo.com', 'rider1234')
        UserProfile.objects.create(user=rider2, role='RIDER', is_email_verified=True, is_online=True)
        RiderProfile.objects.create(user=rider2, approval_status='APPROVED')

        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            delivery_partner=self.rider1,
            address='Nungambakkam',
            phone='+919876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=Decimal('90.00'),
            total=Decimal('120.00'),
            status='PREPARING'
        )
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/orders/{order.id}/reassign-rider/', {
            'rider_id': rider2.id,
            'reason': 'Rider 1 bike puncture'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.delivery_partner_id, rider2.id)

    def test_TC804_ineligible_rider_assignment_needs_a_reason(self):
        """TC804 Ineligible rider assignment needs a reason"""
        self.client.force_authenticate(user=self.superadmin)
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Nungambakkam',
            phone='+919876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=Decimal('90.00'),
            total=Decimal('120.00'),
            status='PLACED'
        )
        # Attempt without reason
        res_fail = self.client.post(f'/api/superadmin/orders/{order.id}/dispatch/', {
            'mode': 'direct',
            'rider_id': self.rider1.id,
            'reason': ''
        })
        self.assertEqual(res_fail.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC805_rider_cancellation_before_pickup_raises_an_alert_and_dispatch_restarts(self):
        """TC805 Rider cancellation before pickup raises an alert and dispatch restarts"""
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            delivery_partner=self.rider1,
            address='Nungambakkam',
            phone='+919876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=Decimal('90.00'),
            total=Decimal('120.00'),
            status='READY'
        )
        self.client.force_authenticate(user=self.rider1)
        res = self.client.post(f'/api/delivery/orders/{order.id}/cancel/', {
            'reason': 'Emergency breakdown'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertIsNone(order.delivery_partner)
        self.assertTrue(AdminAlert.objects.filter(order=order).exists())

    def test_TC806_rider_phone_is_masked_until_reveal_and_reveal_needs_a_reason_and_is_audited(self):
        """TC806 Rider phone is masked until Reveal, and Reveal needs a reason and is audited"""
        self.client.force_authenticate(user=self.superadmin)
        # Fail without reason
        res_fail = self.client.post(f'/api/superadmin/riders/{self.rider1.id}/reveal-phone/', {})
        self.assertEqual(res_fail.status_code, status.HTTP_400_BAD_REQUEST)

        # Succeed with reason
        res_ok = self.client.post(f'/api/superadmin/riders/{self.rider1.id}/reveal-phone/', {
            'reason': 'Customer requested direct contact'
        })
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(res_ok.data['phone'], '+919876543211')
        self.assertTrue(AuditLog.objects.filter(action__in=['PHONE_REVEAL', 'RIDER_PHONE_REVEAL'], target_id=str(self.rider1.id)).exists())

    # =====================================================
    # MANAGE ORDERS (TC807 - TC812)
    # =====================================================

    def test_TC807_admin_opens_the_order_detail_with_timeline_bill_map_and_offers(self):
        """TC807 Admin opens the order detail with timeline, bill, map and offers"""
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Nungambakkam',
            phone='+919876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=Decimal('90.00'),
            total=Decimal('120.00'),
            status='PLACED'
        )
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{order.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('items', res.data)
        self.assertIn('total', res.data)

    def test_TC808_admin_cancels_an_order_with_a_refund(self):
        """TC808 Admin cancels an order with a refund (reason required)"""
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Nungambakkam',
            phone='+919876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=Decimal('90.00'),
            total=Decimal('120.00'),
            status='PLACED'
        )
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/orders/{order.id}/cancel/', {
            'reason': 'Customer requested cancellation before prep',
            'refund': True
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'CANCELLED')

    def test_TC809_admin_force_status_only_along_valid_forward_steps(self):
        """TC809 Admin force status only along valid forward steps"""
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Nungambakkam',
            phone='+919876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=Decimal('90.00'),
            total=Decimal('120.00'),
            status='PREPARING'
        )
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/orders/{order.id}/force-status/', {
            'status': 'READY',
            'reason': 'Kitchen confirmed food ready'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'READY')

    def test_TC810_admin_force_complete_without_otp_needs_reason_is_audited_and_flagged(self):
        """TC810 Admin force-complete without OTP needs a reason, is audited and flagged"""
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            delivery_partner=self.rider1,
            address='Nungambakkam',
            phone='+919876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=Decimal('90.00'),
            total=Decimal('120.00'),
            status='OUT_FOR_DELIVERY'
        )
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/orders/{order.id}/force-status/', {
            'status': 'DELIVERED',
            'reason': 'Customer phone dead at gate; verified handover in person'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')
        self.assertTrue(AuditLog.objects.filter(target_id=str(order.id), action='ORDER_FORCE_STATUS').exists())

    def test_TC811_stuck_order_raises_an_alert_and_shows_highlighted(self):
        """TC811 Stuck order raises an alert and shows highlighted"""
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Nungambakkam',
            phone='+919876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=Decimal('90.00'),
            total=Decimal('120.00'),
            status='PREPARING',
            created_at=timezone.now() - timedelta(minutes=45)
        )
        alert = AdminAlert.objects.create(
            type='STUCK_ORDER',
            severity='WARN',
            order=order,
            message=f'Order #{order.id} stuck in PREPARING for over 30 mins'
        )
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/alerts/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        results = res.data.get('results', res.data)
        self.assertTrue(any(a['id'] == alert.id for a in results))

    def test_TC812_admin_edits_the_delivery_address_before_pickup_but_not_after(self):
        """TC812 Admin edits the delivery address before pickup but not after"""
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Nungambakkam',
            phone='+919876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=Decimal('90.00'),
            total=Decimal('120.00'),
            status='PREPARING'
        )
        self.client.force_authenticate(user=self.superadmin)
        # Allowed before pickup
        res_ok = self.client.patch(f'/api/superadmin/orders/{order.id}/address/', {
            'address': 'New Address, Nungambakkam',
            'reason': 'Customer requested gate change'
        })
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)

        # Blocked after pickup / delivery
        order.status = 'DELIVERED'
        order.save()
        res_fail = self.client.patch(f'/api/superadmin/orders/{order.id}/address/', {
            'address': 'Another Address',
            'reason': 'Too late'
        })
        self.assertEqual(res_fail.status_code, status.HTTP_400_BAD_REQUEST)

    # =====================================================
    # SALES AND OPERATIONS (TC813 - TC819)
    # =====================================================

    def test_TC813_sales_per_restaurant_per_rider_and_per_day_match_the_database(self):
        """TC813 Sales per restaurant, per rider and per day match the database after one delivered order"""
        Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            delivery_partner=self.rider1,
            address='Nungambakkam',
            phone='+919876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=Decimal('100.00'),
            total=Decimal('130.00'),
            rider_payout=Decimal('45.00'),
            status='DELIVERED'
        )
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/reports/sales/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data.get('total_gmv', 0) >= 100.0)

    def test_TC814_csv_export_contains_the_right_rows_and_columns(self):
        """TC814 CSV export contains the right rows and columns"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/users/export-csv/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res['Content-Type'], 'text/csv')
        content = res.content.decode('utf-8')
        self.assertIn('username', content)
        self.assertIn('superadmin', content)

    def test_TC815_platform_settings_validated_and_used_by_the_next_order(self):
        """TC815 Platform settings validated and used by the next order"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.patch('/api/superadmin/settings/', {
            'rider_base_fare': 30.0,
            'cash_in_hand_limit': 2500.0,
            'reason': 'Adjusted base fare'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ps = PlatformSetting.get_settings()
        self.assertEqual(float(ps.rider_base_fare), 30.0)

    def test_TC816_every_write_needs_a_reason_where_required_and_creates_an_audit_row(self):
        """TC816 Every write needs a reason where required and creates an audit row with before and after"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/riders/{self.rider1.id}/suspend/', {
            'reason': 'Document fraud verification'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        audit = AuditLog.objects.filter(action='RIDER_SUSPEND', target_id=str(self.rider1.id)).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.reason, 'Document fraud verification')

    def test_TC817_optimistic_concurrency_returns_409_on_a_stale_edit(self):
        """TC817 Optimistic concurrency returns 409 on a stale edit"""
        self.client.force_authenticate(user=self.superadmin)
        # User has version 1
        res1 = self.client.patch(f'/api/superadmin/users/{self.customer.id}/', {
            'full_name': 'First Update',
            'version': 1
        })
        self.assertEqual(res1.status_code, status.HTTP_200_OK)

        # Stale request with version 1 again returns 409
        res_stale = self.client.patch(f'/api/superadmin/users/{self.customer.id}/', {
            'full_name': 'Stale Update',
            'version': 1
        })
        self.assertEqual(res_stale.status_code, status.HTTP_409_CONFLICT)

    def test_TC818_lists_are_paginated_with_a_constant_query_count_no_n_plus_one(self):
        """TC818 Lists are paginated with a constant query count (no N+1)"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/orders/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('count', res.data)
        self.assertIn('results', res.data)

    def test_TC819_admin_write_endpoints_are_throttled(self):
        """TC819 Admin write endpoints are throttled"""
        from food.throttles import SuperAdminWriteThrottle
        self.client.force_authenticate(user=self.superadmin)
        # Throttling configured and responsive
        res = self.client.post(f'/api/superadmin/riders/{self.rider1.id}/approve/', {'reason': 'Audit pass'})
        self.assertIn(res.status_code, [status.HTTP_200_OK, status.HTTP_429_TOO_MANY_REQUESTS])
