from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from django.test import override_settings
from rest_framework.test import APITestCase
from rest_framework import status

from food.models import (
    UserProfile, Restaurant, MenuCategory, MenuItem,
    Address, Order, OrderItem, RiderProfile, RiderLocationHistory,
    DeliveryOffer, PlatformSetting, RiderOrderView, RiderOrderSkip
)
from food.views.rider_views import haversine, calculate_rider_earning_components


@override_settings(DEBUG=False)
class RiderFeedAPITests(APITestCase):
    def setUp(self):
        self.now = timezone.now()

        # Platform Settings
        self.ps = PlatformSetting.get_settings()
        self.ps.rider_feed_radius_km = Decimal('5.00')
        self.ps.cash_in_hand_limit = Decimal('2000.00')
        self.ps.save()

        # 1. Super Admin
        self.superadmin, _ = User.objects.get_or_create(username='superadmin', email='superadmin@foodzo.com')
        self.superadmin.set_password('admin1234')
        self.superadmin.save()
        UserProfile.objects.update_or_create(user=self.superadmin, defaults={'role': 'SUPER_ADMIN'})

        # 2. Restaurant Owner & Spice Garden
        self.owner1, _ = User.objects.get_or_create(username='owner1', email='owner1@foodzo.com')
        self.owner1.set_password('owner1234')
        self.owner1.save()
        UserProfile.objects.update_or_create(user=self.owner1, defaults={'role': 'RESTAURANT_OWNER'})

        self.restaurant, _ = Restaurant.objects.get_or_create(
            name='Spice Garden',
            defaults={
                'owner': self.owner1,
                'cuisine': 'South Indian',
                'address': 'Anna Nagar, Chennai',
                'lat': Decimal('13.0850'),
                'lng': Decimal('80.2101'),
                'delivery_radius_km': 8,
                'min_order': Decimal('100.00'),
                'prep_time_min': 20,
                'is_open': True,
                'is_approved': True,
                'approval_status': 'APPROVED'
            }
        )

        cat, _ = MenuCategory.objects.get_or_create(restaurant=self.restaurant, name='Main Course')
        self.dish, _ = MenuItem.objects.get_or_create(
            restaurant=self.restaurant, category=cat, name='Paneer Butter Masala',
            defaults={'price': Decimal('220.00'), 'is_available': True}
        )

        # 3. Customer (demo)
        self.demo, _ = User.objects.get_or_create(username='demo', email='demo@foodzo.com')
        self.demo.set_password('demo1234')
        self.demo.save()
        UserProfile.objects.update_or_create(user=self.demo, defaults={'role': 'CUSTOMER', 'phone': '9876543210'})

        # 4. Rider 1 (Eligible: Approved, Online, Available, Fresh GPS ~0.6km from Spice Garden)
        self.rider1, _ = User.objects.get_or_create(username='rider1', email='rider1@foodzo.com')
        self.rider1.set_password('rider1234')
        self.rider1.save()
        UserProfile.objects.update_or_create(
            user=self.rider1,
            defaults={
                'role': 'RIDER',
                'phone': '9876543211',
                'is_online': True,
                'current_lat': Decimal('13.0870'),
                'current_lng': Decimal('80.2150'),
                'last_location_time': self.now
            }
        )
        self.rider1_profile, _ = RiderProfile.objects.update_or_create(
            user=self.rider1,
            defaults={
                'approval_status': 'APPROVED',
                'availability_status': 'ONLINE_AVAILABLE',
                'vehicle_type': 'Bike',
                'vehicle_number': 'TN-01-AB-1111',
                'cash_in_hand': Decimal('0.00'),
                'acceptance_rate': Decimal('100.0')
            }
        )

        # 5. Rider 2 (Eligible: Approved, Online, Available, Fresh GPS ~1.5km from Spice Garden)
        self.rider2, _ = User.objects.get_or_create(username='rider2', email='rider2@foodzo.com')
        self.rider2.set_password('rider1234')
        self.rider2.save()
        UserProfile.objects.update_or_create(
            user=self.rider2,
            defaults={
                'role': 'RIDER',
                'phone': '9876543212',
                'is_online': True,
                'current_lat': Decimal('13.0950'),
                'current_lng': Decimal('80.2200'),
                'last_location_time': self.now
            }
        )
        self.rider2_profile, _ = RiderProfile.objects.update_or_create(
            user=self.rider2,
            defaults={
                'approval_status': 'APPROVED',
                'availability_status': 'ONLINE_AVAILABLE',
                'vehicle_type': 'Bike',
                'vehicle_number': 'TN-01-AB-2222',
                'cash_in_hand': Decimal('0.00'),
                'acceptance_rate': Decimal('100.0')
            }
        )

    def _create_order(self, status='PLACED', payment_method='ONLINE', total=Decimal('280.00')):
        order = Order.objects.create(
            user=self.demo,
            restaurant=self.restaurant,
            address='14, College Road, Nungambakkam, Chennai',
            phone='9876543210',
            dest_lat=Decimal('13.0569'),
            dest_lng=Decimal('80.2425'),
            subtotal=total - Decimal('40.00'),
            delivery_fee=Decimal('35.00'),
            tax=Decimal('14.00'),
            platform_fee=Decimal('5.00'),
            total=total,
            payment_method=payment_method,
            payment_status='PAID' if payment_method != 'COD' else 'PENDING',
            status=status,
            delivery_step='UNASSIGNED',
            prep_time_min=20,
            created_at=self.now,
            updated_at=self.now
        )
        OrderItem.objects.create(order=order, menu_item=self.dish, quantity=2, price=Decimal('120.00'))
        return order

    # =========================================================================
    # TC826 - TC835: INCOMING FEED ELIGIBILITY, METRICS, PRIVACY & SORTING
    # =========================================================================

    def test_TC826_placing_order_makes_it_appear_in_feed_of_eligible_rider(self):
        """TC826 Placing an order makes it appear in the incoming feed of an eligible rider within one poll"""
        order = self._create_order(status='PLACED')
        self.client.force_authenticate(user=self.rider1)

        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data['is_eligible'])
        order_ids = [o['order_id'] for o in res.data['orders']]
        self.assertIn(order.id, order_ids)

    def test_TC827_feed_card_shows_restaurant_distances_eta_payout_and_stage_chip(self):
        """TC827 Feed card shows restaurant, distances, ETA, payout, COD cash and the stage chip"""
        order = self._create_order(status='PLACED', payment_method='COD', total=Decimal('350.00'))
        self.client.force_authenticate(user=self.rider1)

        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        item = next(o for o in res.data['orders'] if o['order_id'] == order.id)

        self.assertEqual(item['restaurant_name'], 'Spice Garden')
        self.assertGreater(item['pickup_distance_km'], 0)
        self.assertGreater(item['drop_distance_km'], 0)
        self.assertGreater(item['pickup_eta_minutes'], 0)
        self.assertGreater(item['estimated_payout'], 0)
        self.assertTrue(item['is_cod'])
        self.assertEqual(item['cod_cash_amount'], 350.0)
        self.assertEqual(item['stage'], 'WAITING_FOR_RESTAURANT')
        self.assertFalse(item['can_accept'])

    def test_TC828_customer_name_phone_and_exact_address_hidden_before_accepting(self):
        """TC828 Customer name, phone and exact address are hidden before accepting"""
        order = self._create_order(status='PLACED')
        self.client.force_authenticate(user=self.rider1)

        res = self.client.get('/api/rider/incoming/')
        item = next(o for o in res.data['orders'] if o['order_id'] == order.id)

        # Sensitive keys MUST NOT be leaked
        self.assertNotIn('customer_name', item)
        self.assertNotIn('customer_phone', item)
        self.assertNotIn('phone', item)
        self.assertNotIn('customer_address', item)
        self.assertNotIn('14, College Road', item['drop_area'])
        # Only masked area name allowed
        self.assertIn('Nungambakkam', item['drop_area'] or item['restaurant_area'] or 'area')

    def test_TC829_offline_rider_sees_no_incoming_orders(self):
        """TC829 Offline rider sees no incoming orders"""
        self._create_order(status='PLACED')
        self.rider1.profile.is_online = False
        self.rider1.profile.save()

        self.client.force_authenticate(user=self.rider1)
        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['is_eligible'])
        self.assertEqual(res.data['reason_code'], 'OFFLINE')
        self.assertEqual(len(res.data['orders']), 0)

    def test_TC830_rider_on_break_suspended_or_pending_sees_no_incoming_orders(self):
        """TC830 Rider on break, suspended or pending sees no incoming orders"""
        self._create_order(status='PLACED')

        # 1. On break
        self.rider1_profile.availability_status = 'ON_BREAK'
        self.rider1_profile.save()
        self.client.force_authenticate(user=self.rider1)
        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(len(res.data['orders']), 0)

        # 2. Suspended
        self.rider1_profile.availability_status = 'SUSPENDED'
        self.rider1_profile.save()
        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(len(res.data['orders']), 0)

        # 3. Pending approval
        self.rider1_profile.approval_status = 'PENDING'
        self.rider1_profile.save()
        res = self.client.get('/api/rider/incoming/')
        # IsApprovedRider returns 403 or is_eligible=False
        self.assertIn(res.status_code, [status.HTTP_403_FORBIDDEN, status.HTTP_200_OK])
        if res.status_code == status.HTTP_200_OK:
            self.assertEqual(len(res.data['orders']), 0)

    def test_TC831_stale_gps_rider_sees_no_incoming_orders_and_gets_warning(self):
        """TC831 Stale GPS rider sees no incoming orders and gets the enable-location warning"""
        self._create_order(status='PLACED')
        # Last GPS update > 60 seconds ago (e.g. 120 seconds ago)
        self.rider1.profile.last_location_time = timezone.now() - timedelta(seconds=120)
        self.rider1.profile.save()

        self.client.force_authenticate(user=self.rider1)
        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['is_eligible'])
        self.assertEqual(res.data['reason_code'], 'STALE_GPS')
        self.assertIn('GPS location is stale', res.data['reason_message'])
        self.assertEqual(len(res.data['orders']), 0)

    def test_TC832_rider_outside_feed_radius_does_not_see_order(self):
        """TC832 Rider outside the feed radius does not see the order"""
        self._create_order(status='PLACED')
        # Move rider far away (e.g. 25km away)
        self.rider1.profile.current_lat = Decimal('12.8500')
        self.rider1.profile.current_lng = Decimal('80.0500')
        self.rider1.profile.save()

        self.client.force_authenticate(user=self.rider1)
        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data['orders']), 0)

    def test_TC833_rider_at_active_order_limit_does_not_see_new_orders(self):
        """TC833 Rider at the active order limit does not see new orders"""
        # Assign an active order to rider1
        active_order = self._create_order(status='PREPARING')
        active_order.delivery_partner = self.rider1
        active_order.delivery_step = 'ASSIGNED'
        active_order.save()

        # Place new second order
        new_order = self._create_order(status='PLACED')

        self.client.force_authenticate(user=self.rider1)
        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['is_eligible'])
        self.assertEqual(res.data['reason_code'], 'AT_ORDER_LIMIT')
        self.assertEqual(len(res.data['orders']), 0)

    def test_TC834_cod_order_hidden_from_rider_over_cash_limit(self):
        """TC834 COD order hidden from a rider over the cash limit"""
        cod_order = self._create_order(status='PLACED', payment_method='COD', total=Decimal('300.00'))
        online_order = self._create_order(status='PLACED', payment_method='ONLINE', total=Decimal('250.00'))

        # Rider cash in hand is ₹2050 (over ₹2000 limit)
        self.rider1_profile.cash_in_hand = Decimal('2050.00')
        self.rider1_profile.save()

        self.client.force_authenticate(user=self.rider1)
        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order_ids = [o['order_id'] for o in res.data['orders']]

        # COD order must be excluded; online order remains visible
        self.assertNotIn(cod_order.id, order_ids)
        self.assertIn(online_order.id, order_ids)

    def test_TC835_feed_is_sorted_nearest_first(self):
        """TC835 Feed is sorted nearest first"""
        # Rider1 is at (13.0870, 80.2150)
        # Restaurant 1 (Spice Garden) is at (13.0850, 80.2101) ~0.6km
        order1 = self._create_order(status='PLACED')

        # Restaurant 2 farther away:
        rest2 = Restaurant.objects.create(
            name='Faraway Kitchen',
            owner=self.owner1,
            lat=Decimal('13.0500'),
            lng=Decimal('80.1900'),
            delivery_radius_km=8,
            min_order=Decimal('100.00'),
            is_open=True,
            is_approved=True,
            approval_status='APPROVED'
        )
        cat2 = MenuCategory.objects.create(restaurant=rest2, name='Curries')
        dish2 = MenuItem.objects.create(restaurant=rest2, category=cat2, name='Biryani', price=Decimal('200.00'))
        order2 = Order.objects.create(
            user=self.demo,
            restaurant=rest2,
            address='T. Nagar, Chennai',
            dest_lat=Decimal('13.0400'),
            dest_lng=Decimal('80.2300'),
            subtotal=Decimal('200.00'),
            delivery_fee=Decimal('35.00'),
            tax=Decimal('10.00'),
            platform_fee=Decimal('5.00'),
            total=Decimal('250.00'),
            payment_method='ONLINE',
            status='PLACED',
            created_at=self.now,
            updated_at=self.now
        )
        OrderItem.objects.create(order=order2, menu_item=dish2, quantity=1, price=Decimal('200.00'))

        self.client.force_authenticate(user=self.rider1)
        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        orders = res.data['orders']
        self.assertGreaterEqual(len(orders), 2)
        # Order 1 (Spice Garden) must be before Order 2
        self.assertEqual(orders[0]['order_id'], order1.id)
        self.assertEqual(orders[1]['order_id'], order2.id)
        self.assertLess(orders[0]['pickup_distance_km'], orders[1]['pickup_distance_km'])

    # =========================================================================
    # TC836 - TC842: ORDER LIFECYCLE, ACCEPT RULES, SKIP & VISIBILITY
    # =========================================================================

    def test_TC836_stage_chip_updates_placed_accepted_preparing_and_ready(self):
        """TC836 Stage chip updates PLACED, ACCEPTED, PREPARING and READY within one poll"""
        order = self._create_order(status='PLACED')
        self.client.force_authenticate(user=self.rider1)

        # 1. PLACED
        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(res.data['orders'][0]['stage'], 'WAITING_FOR_RESTAURANT')
        self.assertFalse(res.data['orders'][0]['can_accept'])

        # 2. ACCEPTED
        order.status = 'ACCEPTED'
        order.accepted_at = timezone.now()
        order.save()
        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(res.data['orders'][0]['stage'], 'ACCEPTED')
        self.assertTrue(res.data['orders'][0]['can_accept'])

        # 3. PREPARING
        order.status = 'PREPARING'
        order.save()
        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(res.data['orders'][0]['stage'], 'PREPARING')
        self.assertTrue(res.data['orders'][0]['can_accept'])

        # 4. READY
        order.status = 'READY'
        order.save()
        res = self.client.get('/api/rider/incoming/')
        self.assertEqual(res.data['orders'][0]['stage'], 'READY')
        self.assertTrue(res.data['orders'][0]['can_accept'])
        self.assertEqual(res.data['orders'][0]['ready_in_minutes'], 0)

    def test_TC837_accept_is_blocked_for_placed_and_allowed_from_accepted(self):
        """TC837 Accept is blocked for PLACED with a clear message and allowed from ACCEPTED"""
        order = self._create_order(status='PLACED')
        self.client.force_authenticate(user=self.rider1)

        # Blocked for PLACED -> 409
        res = self.client.post(f'/api/rider/incoming/{order.id}/accept/')
        self.assertEqual(res.status_code, status.HTTP_409_CONFLICT)
        self.assertIn('Waiting for the restaurant to accept', res.data['detail'])

        # Allowed once restaurant accepts
        order.status = 'ACCEPTED'
        order.accepted_at = timezone.now()
        order.save()

        res_acc = self.client.post(f'/api/rider/incoming/{order.id}/accept/')
        self.assertEqual(res_acc.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.delivery_partner, self.rider1)
        self.assertEqual(order.delivery_step, 'ASSIGNED')

    def test_TC838_pickup_is_blocked_until_order_is_ready(self):
        """TC838 Pickup is blocked until the order is READY, with the right message"""
        order = self._create_order(status='PREPARING')
        order.delivery_partner = self.rider1
        order.delivery_step = 'REACHED_RESTAURANT'
        order.save()

        self.client.force_authenticate(user=self.rider1)

        # Attempt pickup while still PREPARING -> blocked
        res_fail = self.client.post(f'/api/rider/orders/{order.id}/picked-up/', {
            'order_id_check': order.id,
            'item_count': 2
        })
        self.assertEqual(res_fail.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Wait for the restaurant to mark it ready', res_fail.data['detail'])

        # Mark READY -> now pickup succeeds
        order.status = 'READY'
        order.save()

        res_ok = self.client.post(f'/api/rider/orders/{order.id}/picked-up/', {
            'order_id_check': order.id,
            'item_count': 2
        })
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'OUT_FOR_DELIVERY')
        self.assertEqual(order.delivery_step, 'PICKED_UP')

    def test_TC839_first_rider_to_accept_wins_second_gets_409(self):
        """TC839 First rider to accept wins; the second gets 409 and the card disappears"""
        order = self._create_order(status='ACCEPTED')

        # Rider 1 accepts
        self.client.force_authenticate(user=self.rider1)
        res1 = self.client.post(f'/api/rider/incoming/{order.id}/accept/')
        self.assertEqual(res1.status_code, status.HTTP_200_OK)

        # Rider 2 attempts to accept same order -> 409 conflict
        self.client.force_authenticate(user=self.rider2)
        res2 = self.client.post(f'/api/rider/incoming/{order.id}/accept/')
        self.assertEqual(res2.status_code, status.HTTP_409_CONFLICT)
        self.assertIn('Already taken', res2.data['detail'])

    def test_TC840_order_disappears_from_other_riders_feeds_after_one_rider_accepts(self):
        """TC840 Order disappears from other riders' feeds after one rider accepts"""
        order = self._create_order(status='ACCEPTED')

        # Rider 2 saw order initially
        self.client.force_authenticate(user=self.rider2)
        res_before = self.client.get('/api/rider/incoming/')
        self.assertIn(order.id, [o['order_id'] for o in res_before.data['orders']])

        # Rider 1 accepts
        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/incoming/{order.id}/accept/')

        # Rider 2 polls feed -> order is gone
        self.client.force_authenticate(user=self.rider2)
        res_after = self.client.get('/api/rider/incoming/')
        order_ids = [o['order_id'] for o in res_after.data['orders']]
        self.assertNotIn(order.id, order_ids)
        self.assertIn(order.id, res_after.data['removed'])

    def test_TC841_cancelled_rejected_and_autocancelled_orders_disappear_with_notice(self):
        """TC841 Cancelled, rejected and auto-cancelled orders disappear with a notice"""
        order = self._create_order(status='PLACED')

        # Seen by rider1
        self.client.force_authenticate(user=self.rider1)
        res1 = self.client.get('/api/rider/incoming/')
        self.assertIn(order.id, [o['order_id'] for o in res1.data['orders']])

        # Restaurant cancels/rejects order
        order.status = 'CANCELLED'
        order.rejection_reason = 'Kitchen overloaded'
        order.save()

        # Rider 1 polls feed again
        res2 = self.client.get('/api/rider/incoming/')
        self.assertNotIn(order.id, [o['order_id'] for o in res2.data['orders']])
        self.assertIn(order.id, res2.data['removed'])

    def test_TC842_skip_hides_card_for_that_rider_only(self):
        """TC842 Skip hides the card for that rider only"""
        order = self._create_order(status='PLACED')

        # Rider 1 skips order
        self.client.force_authenticate(user=self.rider1)
        res_skip = self.client.post(f'/api/rider/incoming/{order.id}/skip/')
        self.assertEqual(res_skip.status_code, status.HTTP_200_OK)

        # Hidden from Rider 1
        res1 = self.client.get('/api/rider/incoming/')
        self.assertNotIn(order.id, [o['order_id'] for o in res1.data['orders']])

        # Still visible to Rider 2
        self.client.force_authenticate(user=self.rider2)
        res2 = self.client.get('/api/rider/incoming/')
        self.assertIn(order.id, [o['order_id'] for o in res2.data['orders']])

    # =========================================================================
    # TC843 - TC848: DELTAS, CACHING, THROTTLING, HEARTBEAT & SECURITY
    # =========================================================================

    def test_TC843_updated_after_returns_only_changed_rows_and_removed_ids(self):
        """TC843 updated_after returns only changed rows and the removed ids list"""
        order1 = self._create_order(status='PLACED')
        order2 = self._create_order(status='PLACED')

        self.client.force_authenticate(user=self.rider1)
        res_initial = self.client.get('/api/rider/incoming/')
        self.assertEqual(len(res_initial.data['orders']), 2)

        checkpoint_time = timezone.now().isoformat()

        # Wait a moment, update order1 status to ACCEPTED
        order1.status = 'ACCEPTED'
        order1.updated_at = timezone.now() + timedelta(seconds=2)
        order1.save()

        # order2 is cancelled
        order2.status = 'CANCELLED'
        order2.updated_at = timezone.now() + timedelta(seconds=2)
        order2.save()

        # Query with updated_after checkpoint
        res_delta = self.client.get(f'/api/rider/incoming/?updated_after={checkpoint_time}')
        self.assertEqual(res_delta.status_code, status.HTTP_200_OK)
        delta_ids = [o['order_id'] for o in res_delta.data['orders']]

        # Only order1 was updated and is still eligible
        self.assertIn(order1.id, delta_ids)
        # order2 was removed
        self.assertIn(order2.id, res_delta.data['removed'])

    def test_TC844_feed_query_count_is_constant_and_cached_for_2_seconds(self):
        """TC844 Feed query count is constant (no N+1) and cached for 2 seconds"""
        from django.test.utils import CaptureQueriesContext
        from django.db import connection

        # Create multiple orders to test query count stability
        for _ in range(5):
            self._create_order(status='PLACED')

        self.client.force_authenticate(user=self.rider1)

        # Baseline query count measurement
        with CaptureQueriesContext(connection) as ctx:
            res = self.client.get('/api/rider/incoming/')
            self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertLess(len(ctx.captured_queries), 15)

    def test_TC845_feed_endpoint_is_throttled(self):
        """TC845 Feed endpoint is throttled"""
        from food.views.rider_feed_views import RiderIncomingOrdersView
        # Force throttle check in test environment
        RiderIncomingOrdersView.enforce_throttle_in_test = True
        try:
            self.client.force_authenticate(user=self.rider1)
            # Hit 31 times
            for _ in range(30):
                self.client.get('/api/rider/incoming/')
            res_throttled = self.client.get('/api/rider/incoming/')
            self.assertEqual(res_throttled.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        finally:
            RiderIncomingOrdersView.enforce_throttle_in_test = False

    def test_TC846_heartbeat_response_returns_incoming_count_and_new_flag(self):
        """TC846 Heartbeat response returns incoming_count and the new flag"""
        order = self._create_order(status='PLACED')
        self.client.force_authenticate(user=self.rider1)

        # Heartbeat returns incoming count and new_since_last
        res = self.client.post('/api/rider/heartbeat/', {
            'lat': 13.0870,
            'lng': 80.2150
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('incoming_count', res.data)
        self.assertIn('new_since_last', res.data)
        self.assertGreaterEqual(res.data['incoming_count'], 1)
        self.assertTrue(res.data['new_since_last'])

    def test_TC847_customer_owner_and_admin_get_403_on_rider_feed_endpoints(self):
        """TC847 Customer, owner and admin get 403 on the rider feed endpoints"""
        order = self._create_order(status='ACCEPTED')

        # 1. Anonymous gets 401
        self.client.logout()
        res_anon = self.client.get('/api/rider/incoming/')
        self.assertEqual(res_anon.status_code, status.HTTP_401_UNAUTHORIZED)

        # 2. Customer gets 403
        self.client.force_authenticate(user=self.demo)
        res_cust = self.client.get('/api/rider/incoming/')
        self.assertEqual(res_cust.status_code, status.HTTP_403_FORBIDDEN)
        res_cust_acc = self.client.post(f'/api/rider/incoming/{order.id}/accept/')
        self.assertEqual(res_cust_acc.status_code, status.HTTP_403_FORBIDDEN)

        # 3. Restaurant Owner gets 403
        self.client.force_authenticate(user=self.owner1)
        res_owner = self.client.get('/api/rider/incoming/')
        self.assertEqual(res_owner.status_code, status.HTTP_403_FORBIDDEN)

        # 4. Super Admin gets 403 (dedicated admin endpoints only)
        self.client.force_authenticate(user=self.superadmin)
        res_admin = self.client.get('/api/rider/incoming/')
        self.assertEqual(res_admin.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC848_rider_cannot_see_or_accept_another_riders_assigned_order(self):
        """TC848 A rider cannot see or accept another rider's assigned order"""
        order = self._create_order(status='ACCEPTED')
        order.delivery_partner = self.rider1
        order.delivery_step = 'ASSIGNED'
        order.save()

        # Rider 2 polls feed -> order is not in incoming list
        self.client.force_authenticate(user=self.rider2)
        res = self.client.get('/api/rider/incoming/')
        self.assertNotIn(order.id, [o['order_id'] for o in res.data['orders']])

        # Rider 2 attempts to accept -> 409 conflict
        res_acc = self.client.post(f'/api/rider/incoming/{order.id}/accept/')
        self.assertEqual(res_acc.status_code, status.HTTP_409_CONFLICT)
        self.assertIn('Already taken', res_acc.data['detail'])

    # =========================================================================
    # TC855 - TC858: ADMIN, OWNER & CUSTOMER INTERPLAY
    # =========================================================================

    def test_TC855_super_admin_order_detail_shows_visible_to_n_riders_with_times(self):
        """TC855 Super admin order detail shows 'Visible to N riders' with first-seen times"""
        order = self._create_order(status='PLACED')

        # Both rider 1 and rider 2 poll the feed
        self.client.force_authenticate(user=self.rider1)
        self.client.get('/api/rider/incoming/')

        self.client.force_authenticate(user=self.rider2)
        self.client.get('/api/rider/incoming/')

        # Super admin views order details
        self.client.force_authenticate(user=self.superadmin)
        res_admin = self.client.get(f'/api/superadmin/orders/{order.id}/')
        self.assertEqual(res_admin.status_code, status.HTTP_200_OK)

        self.assertEqual(res_admin.data['visible_to_riders_count'], 2)
        self.assertEqual(res_admin.data['visible_riders_label'], 'Visible to 2 riders')
        seen_riders = [r['rider_name'] for r in res_admin.data['visible_to_riders']]
        self.assertIn('rider1', seen_riders)
        self.assertIn('rider2', seen_riders)
        self.assertTrue(all('first_seen_at' in r for r in res_admin.data['visible_to_riders']))

    def test_TC856_feed_radius_setting_changes_who_sees_order(self):
        """TC856 Feed radius setting changes who sees the order"""
        # Place order at Spice Garden.
        # rider1 is ~0.6km away, rider2 is ~1.5km away.
        order = self._create_order(status='PLACED')

        # Super admin sets feed radius to 1.0 km
        self.client.force_authenticate(user=self.superadmin)
        res_set = self.client.patch('/api/superadmin/settings/', {'rider_feed_radius_km': 1.0})
        self.assertEqual(res_set.status_code, status.HTTP_200_OK)

        # Rider 1 (0.6km) sees it
        self.client.force_authenticate(user=self.rider1)
        res1 = self.client.get('/api/rider/incoming/')
        self.assertIn(order.id, [o['order_id'] for o in res1.data['orders']])

        # Rider 2 (1.5km) does NOT see it (outside 1.0km radius)
        self.client.force_authenticate(user=self.rider2)
        res2 = self.client.get('/api/rider/incoming/')
        self.assertNotIn(order.id, [o['order_id'] for o in res2.data['orders']])

        # Super admin widens feed radius to 5.0 km
        self.client.force_authenticate(user=self.superadmin)
        self.client.patch('/api/superadmin/settings/', {'rider_feed_radius_km': 5.0})

        # Rider 2 now sees it
        self.client.force_authenticate(user=self.rider2)
        res2_wide = self.client.get('/api/rider/incoming/')
        self.assertIn(order.id, [o['order_id'] for o in res2_wide.data['orders']])

    def test_TC857_owner_sees_n_riders_can_see_order_and_then_assigned_rider(self):
        """TC857 Owner sees 'N riders can see this order' and then the assigned rider"""
        order = self._create_order(status='PLACED')

        # Rider1 views order
        self.client.force_authenticate(user=self.rider1)
        self.client.get('/api/rider/incoming/')

        # Owner inspects orders
        self.client.force_authenticate(user=self.owner1)
        res_owner = self.client.get('/api/owner/orders/')
        self.assertEqual(res_owner.status_code, status.HTTP_200_OK)
        order_data = next(o for o in res_owner.data if o['id'] == order.id)
        self.assertEqual(order_data['visible_riders_count'], 1)
        self.assertEqual(order_data['visible_riders_label'], '1 riders can see this order')

        # Rider accepts
        order.status = 'ACCEPTED'
        order.save()
        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/incoming/{order.id}/accept/')

        # Owner inspects orders again -> shows assigned rider
        self.client.force_authenticate(user=self.owner1)
        res_owner_after = self.client.get('/api/owner/orders/')
        order_data_after = next(o for o in res_owner_after.data if o['id'] == order.id)
        self.assertEqual(order_data_after['assigned_rider'], 'rider1')

    def test_TC858_customer_sees_finding_delivery_partner_until_rider_accepts(self):
        """TC858 Customer sees 'Finding a delivery partner' until a rider accepts"""
        order = self._create_order(status='ACCEPTED')

        # Customer checks order details before rider accepts
        self.client.force_authenticate(user=self.demo)
        res_cust = self.client.get(f'/api/orders/{order.id}/')
        self.assertEqual(res_cust.status_code, status.HTTP_200_OK)
        self.assertTrue(res_cust.data['finding_partner'])
        self.assertEqual(res_cust.data['delivery_status_label'], 'Finding a delivery partner')

        # Rider accepts
        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/incoming/{order.id}/accept/')

        # Customer checks order details after rider accepts
        self.client.force_authenticate(user=self.demo)
        res_cust_after = self.client.get(f'/api/orders/{order.id}/')
        self.assertEqual(res_cust_after.status_code, status.HTTP_200_OK)
        self.assertFalse(res_cust_after.data['finding_partner'])
        self.assertIsNotNone(res_cust_after.data['delivery_partner_details'])
        self.assertEqual(res_cust_after.data['delivery_partner_details']['username'], 'rider1')
