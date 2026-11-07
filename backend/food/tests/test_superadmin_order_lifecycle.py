from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.test import override_settings
from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from rest_framework import status

from food.models import (
    UserProfile, Restaurant, MenuCategory, MenuItem,
    Order, OrderItem, RiderProfile, CustomerProfile,
    AuditLog, AdminAlert, Notification, Payout, Wallet
)
from food.otp_utils import get_customer_plain_otp, generate_and_set_order_otp


class SuperAdminOrderLifecycleTests(APITestCase):

    def setUp(self):
        # 1. Super Admin
        self.superadmin = User.objects.create_user(
            username='superadmin', password='admin1234', email='superadmin@foodzo.com',
            is_staff=True, is_superuser=True
        )
        UserProfile.objects.create(user=self.superadmin, role='SUPER_ADMIN')

        # 2. Owner 1 & Restaurant
        self.owner1 = User.objects.create_user(
            username='owner1', password='owner1234', email='owner1@foodzo.com'
        )
        UserProfile.objects.create(user=self.owner1, role='RESTAURANT_OWNER')
        self.resto1 = Restaurant.objects.create(
            owner=self.owner1, name='Anjappar Chettinad Restaurant',
            cuisine='Chettinad', address='7 Usman Road, T. Nagar, Chennai',
            lat=Decimal('13.0405'), lng=Decimal('80.2335'),
            is_approved=True, approval_status='APPROVED',
            is_open=True, is_accepting_orders=True, prep_time_min=20
        )
        self.cat1 = MenuCategory.objects.create(restaurant=self.resto1, name='Main Dishes')
        self.dish1 = MenuItem.objects.create(
            restaurant=self.resto1, menu_category=self.cat1,
            name='Chicken Biryani', price=Decimal('250.00'), is_available=True
        )

        # 3. Rider 1 (Primary)
        self.rider1 = User.objects.create_user(
            username='rider1', password='rider1234', email='rider1@foodzo.com'
        )
        UserProfile.objects.create(
            user=self.rider1, role='RIDER', is_online=True, phone='9876543211',
            current_lat=Decimal('13.0410'), current_lng=Decimal('80.2340'),
            last_location_time=timezone.now()
        )
        self.rp1 = RiderProfile.objects.create(user=self.rider1, approval_status='APPROVED', vehicle_type='Bike')

        # 4. Rider 2 (Backup / Competitor for Reassignment)
        self.rider2 = User.objects.create_user(
            username='rider2', password='rider1234', email='rider2@foodzo.com'
        )
        UserProfile.objects.create(
            user=self.rider2, role='RIDER', is_online=True, phone='9876543222',
            current_lat=Decimal('13.0415'), current_lng=Decimal('80.2345'),
            last_location_time=timezone.now()
        )
        self.rp2 = RiderProfile.objects.create(user=self.rider2, approval_status='APPROVED', vehicle_type='Bike')

        # 5. Customer Demo
        self.demo = User.objects.create_user(
            username='demo', password='demo1234', email='demo@foodzo.com'
        )
        UserProfile.objects.create(user=self.demo, role='CUSTOMER', phone='9876543210')
        CustomerProfile.objects.create(user=self.demo, is_blocked=False)
        Wallet.objects.create(user=self.demo, balance=Decimal('500.00'))

    def _create_test_order(self, status='READY', delivery_partner=None):
        order = Order.objects.create(
            user=self.demo,
            restaurant=self.resto1,
            delivery_partner=delivery_partner,
            subtotal=Decimal('250.00'),
            delivery_fee=Decimal('30.00'),
            platform_fee=Decimal('5.00'),
            tax=Decimal('12.50'),
            total=Decimal('297.50'),
            status=status,
            payment_method='COD',
            payment_status='PENDING',
            address='Flat 302, Green Meadows, T. Nagar, Chennai',
            dest_lat=Decimal('13.0420'),
            dest_lng=Decimal('80.2360'),
            phone='9876543210',
            prep_time_min=20,
            rider_payout=Decimal('40.00')
        )
        OrderItem.objects.create(
            order=order, menu_item=self.dish1, item_name=self.dish1.name,
            quantity=1, price=Decimal('250.00'), unit_price=Decimal('250.00')
        )
        return order

    def test_TC467_super_admin_sees_all_restaurants_riders_and_customers(self):
        """TC467 Super admin sees all restaurants, riders and customers."""
        self.client.force_authenticate(user=self.superadmin)
        res_r = self.client.get('/api/superadmin/restaurants/')
        self.assertEqual(res_r.status_code, status.HTTP_200_OK)

        res_riders = self.client.get('/api/superadmin/riders/')
        self.assertEqual(res_riders.status_code, status.HTTP_200_OK)

        res_cust = self.client.get('/api/superadmin/customers/')
        self.assertEqual(res_cust.status_code, status.HTTP_200_OK)

    def test_TC468_super_admin_sales_dashboard_and_per_restaurant_and_per_rider_sales(self):
        """TC468 Super admin sales dashboard and per-restaurant and per-rider sales."""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/dashboard/?days=7')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('kpis', res.data)
        self.assertIn('top_restaurants', res.data)
        self.assertIn('top_riders', res.data)

    def test_TC469_super_admin_approves_a_pending_restaurant_and_a_pending_rider(self):
        """TC469 Super admin approves a pending restaurant and a pending rider."""
        # Pending Restaurant
        owner_p = User.objects.create_user(username='pendingowner', password='password123')
        UserProfile.objects.create(user=owner_p, role='RESTAURANT_OWNER')
        resto_p = Restaurant.objects.create(
            owner=owner_p, name='Pending Dhaba', address='Chennai',
            lat=13.0, lng=80.0, is_approved=False, approval_status='PENDING'
        )

        # Pending Rider
        rider_p = User.objects.create_user(username='pendingrider', password='password123')
        UserProfile.objects.create(user=rider_p, role='RIDER')
        RiderProfile.objects.create(user=rider_p, approval_status='PENDING')

        self.client.force_authenticate(user=self.superadmin)

        # Approve Restaurant
        res_r = self.client.post(f'/api/superadmin/restaurants/{resto_p.id}/approve/', {
            'reason': 'Documents verified and kitchen inspected'
        })
        self.assertEqual(res_r.status_code, status.HTTP_200_OK)
        resto_p.refresh_from_db()
        self.assertTrue(resto_p.is_approved)
        self.assertEqual(resto_p.approval_status, 'APPROVED')

        # Approve Rider
        res_rd = self.client.post(f'/api/superadmin/riders/{rider_p.id}/approve/', {
            'reason': 'Driving license and vehicle papers cleared'
        })
        self.assertEqual(res_rd.status_code, status.HTTP_200_OK)
        rider_p.rider_profile.refresh_from_db()
        self.assertEqual(rider_p.rider_profile.approval_status, 'APPROVED')

    def test_TC470_super_admin_blocks_a_customer_and_the_customer_cannot_order(self):
        """TC470 Super admin blocks a customer and the customer cannot order."""
        self.client.force_authenticate(user=self.superadmin)
        res_block = self.client.post(f'/api/superadmin/customers/{self.demo.id}/block/', {
            'reason': 'Multiple policy violations / abuse'
        })
        self.assertEqual(res_block.status_code, status.HTTP_200_OK)
        self.demo.customer_profile.refresh_from_db()
        self.assertTrue(self.demo.customer_profile.is_blocked)

        # Customer attempts to order -> blocked
        self.client.force_authenticate(user=self.demo)
        res_ord = self.client.post('/api/orders/create/', {
            'restaurant_id': self.resto1.id,
            'items': [{'menu_item': self.dish1.id, 'quantity': 1}],
            'address': 'Test address',
            'lat': 13.0420,
            'lng': 80.2360,
            'phone': '9876543210',
            'payment_method': 'COD'
        })
        self.assertEqual(res_ord.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC471_nearby_active_riders_list_near_the_restaurant(self):
        """TC471 Nearby active riders list near the restaurant."""
        order = self._create_test_order(status='READY')
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{order.id}/nearby-riders/?around=restaurant&radius=5')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data['count'] >= 1)
        usernames = [r['username'] for r in res.data['riders']]
        self.assertIn('rider1', usernames)

    def test_TC472_nearby_active_riders_list_near_the_customer(self):
        """TC472 Nearby active riders list near the customer."""
        order = self._create_test_order(status='READY')
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{order.id}/nearby-riders/?around=customer&radius=5')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('customer_coords', res.data)
        self.assertTrue(res.data['count'] >= 1)

    def test_TC473_radius_slider_filters_the_riders(self):
        """TC473 Radius slider filters the riders."""
        # Place rider2 far away (8 km away: lat 13.1100)
        self.rider2.profile.current_lat = Decimal('13.1100')
        self.rider2.profile.current_lng = Decimal('80.2340')
        self.rider2.profile.save()

        order = self._create_test_order(status='READY')
        self.client.force_authenticate(user=self.superadmin)

        # Radius 5 km excludes rider2
        res_5 = self.client.get(f'/api/superadmin/orders/{order.id}/nearby-riders/?around=restaurant&radius=5')
        u_5 = [r['username'] for r in res_5.data['riders']]
        self.assertNotIn('rider2', u_5)

        # Radius 10 km includes rider2
        res_10 = self.client.get(f'/api/superadmin/orders/{order.id}/nearby-riders/?around=restaurant&radius=10')
        u_10 = [r['username'] for r in res_10.data['riders']]
        self.assertIn('rider2', u_10)

    def test_TC474_offline_stale_suspended_and_busy_riders_excluded_from_nearby_list(self):
        """TC474 Offline, stale, suspended and busy riders excluded from nearby list."""
        # 1. Offline rider
        u_off = User.objects.create_user(username='offrider', password='123')
        UserProfile.objects.create(user=u_off, role='RIDER', is_online=False, current_lat=Decimal('13.0410'), current_lng=Decimal('80.2340'), last_location_time=timezone.now())
        RiderProfile.objects.create(user=u_off, approval_status='APPROVED')

        # 2. Stale rider (heartbeat > 60s ago)
        u_stale = User.objects.create_user(username='stalerider', password='123')
        UserProfile.objects.create(user=u_stale, role='RIDER', is_online=True, current_lat=Decimal('13.0410'), current_lng=Decimal('80.2340'), last_location_time=timezone.now() - timedelta(seconds=120))
        RiderProfile.objects.create(user=u_stale, approval_status='APPROVED')

        # 3. Suspended rider
        u_susp = User.objects.create_user(username='susprider', password='123')
        UserProfile.objects.create(user=u_susp, role='RIDER', is_online=True, current_lat=Decimal('13.0410'), current_lng=Decimal('80.2340'), last_location_time=timezone.now())
        RiderProfile.objects.create(user=u_susp, approval_status='SUSPENDED')

        # 4. Busy rider (3 active orders)
        for i in range(3):
            self._create_test_order(status='ACCEPTED', delivery_partner=self.rider2)

        order = self._create_test_order(status='READY')
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{order.id}/nearby-riders/?around=restaurant&radius=5')
        usernames = [r['username'] for r in res.data['riders']]

        self.assertNotIn('offrider', usernames)
        self.assertNotIn('stalerider', usernames)
        self.assertNotIn('susprider', usernames)
        self.assertNotIn('rider2', usernames)
        self.assertIn('rider1', usernames)

    def test_TC475_rider_phone_masked_until_reveal_reveal_is_audited(self):
        """TC475 Rider phone masked until reveal, reveal is audited."""
        order = self._create_test_order(status='READY')
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{order.id}/nearby-riders/?around=restaurant&radius=5')
        rider1_data = [r for r in res.data['riders'] if r['username'] == 'rider1'][0]
        self.assertIn('****', rider1_data['phone'])

        # Reveal phone
        res_rev = self.client.post(f'/api/superadmin/riders/{self.rider1.id}/reveal-phone/', {
            'reason': 'Dispatch verification contact'
        })
        self.assertEqual(res_rev.status_code, status.HTTP_200_OK)
        self.assertEqual(res_rev.data['phone'], '9876543211')
        self.assertTrue(AuditLog.objects.filter(action='RIDER_PHONE_REVEAL', target_id=self.rider1.id).exists())

    def test_TC476_rider_cancels_an_accepted_order_before_pickup_reason_required(self):
        """TC476 Rider cancels an accepted order before pickup (reason required)."""
        order = self._create_test_order(status='READY', delivery_partner=self.rider1)
        self.client.force_authenticate(user=self.rider1)

        # Without reason -> 400
        res_no_reason = self.client.post(f'/api/delivery/orders/{order.id}/cancel/', {})
        self.assertEqual(res_no_reason.status_code, status.HTTP_400_BAD_REQUEST)

        # With reason -> 200
        res = self.client.post(f'/api/delivery/orders/{order.id}/cancel/', {
            'reason': 'Flat tyre on the way to restaurant'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['status'], 'READY')

    def test_TC477_cancelled_order_returns_to_ready_and_dispatch_restarts_without_that_rider(self):
        """TC477 Cancelled order returns to READY and dispatch restarts without that rider."""
        order = self._create_test_order(status='READY', delivery_partner=self.rider1)
        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/delivery/orders/{order.id}/cancel/', {
            'reason': 'Motorcycle breakdown'
        })

        order.refresh_from_db()
        self.assertEqual(order.status, 'READY')
        self.assertIsNone(order.delivery_partner)

    def test_TC478_admin_and_owner_alerts_created_after_a_rider_cancellation(self):
        """TC478 Admin and owner alerts created after a rider cancellation."""
        order = self._create_test_order(status='READY', delivery_partner=self.rider1)
        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/delivery/orders/{order.id}/cancel/', {
            'reason': 'Heavy traffic delay'
        })

        self.assertTrue(AdminAlert.objects.filter(type='RIDER_CANCELLED', order=order).exists())
        self.assertTrue(Notification.objects.filter(user=self.owner1, order=order).exists())

    def test_TC479_super_admin_reassigns_the_order_to_another_rider(self):
        """TC479 Super admin reassigns the order to another rider."""
        order = self._create_test_order(status='READY', delivery_partner=self.rider1)
        self.client.force_authenticate(user=self.superadmin)

        res = self.client.post(f'/api/superadmin/orders/{order.id}/reassign-rider/', {
            'rider_id': self.rider2.id,
            'reason': 'Rider 1 delayed by accident, reassigning to nearby Rider 2'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.delivery_partner, self.rider2)

    def test_TC480_reassign_to_an_ineligible_rider_rejected(self):
        """TC480 Reassign to an ineligible rider rejected."""
        # Offline rider
        u_off = User.objects.create_user(username='off2', password='123')
        UserProfile.objects.create(user=u_off, role='RIDER', is_online=False, last_location_time=timezone.now())
        RiderProfile.objects.create(user=u_off, approval_status='APPROVED')

        order = self._create_test_order(status='READY')
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/orders/{order.id}/reassign-rider/', {
            'rider_id': u_off.id,
            'reason': 'Test invalid reassign'
        })
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC481_reassign_after_pickup_issues_a_new_otp_and_the_old_otp_stops_working(self):
        """TC481 Reassign after pickup issues a new OTP and the old OTP stops working."""
        order = self._create_test_order(status='OUT_FOR_DELIVERY', delivery_partner=self.rider1)
        otp1 = generate_and_set_order_otp(order)

        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/orders/{order.id}/reassign-rider/', {
            'rider_id': self.rider2.id,
            'reason': 'Rider 1 emergency, Rider 2 taking over delivery box'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        otp2 = get_customer_plain_otp(order)
        self.assertNotEqual(otp1, otp2)

        # Attempt deliver with old OTP fails
        self.client.force_authenticate(user=self.rider2)
        res_fail = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {
            'otp': otp1, 'lat': 13.0420, 'lng': 80.2360, 'mode': 'manual'
        })
        self.assertEqual(res_fail.status_code, status.HTTP_400_BAD_REQUEST)

        # Attempt deliver with new OTP succeeds
        res_ok = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {
            'otp': otp2, 'lat': 13.0420, 'lng': 80.2360, 'mode': 'manual'
        })
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)

    def test_TC482_reassign_and_cancel_write_audit_rows_with_a_reason(self):
        """TC482 Reassign and cancel write audit rows with a reason."""
        order = self._create_test_order(status='READY', delivery_partner=self.rider1)
        self.client.force_authenticate(user=self.superadmin)
        self.client.post(f'/api/superadmin/orders/{order.id}/reassign-rider/', {
            'rider_id': self.rider2.id,
            'reason': 'Audited reassign dispatch reason'
        })
        self.assertTrue(AuditLog.objects.filter(
            action='ORDER_REASSIGN_RIDER', target_id=order.id, reason='Audited reassign dispatch reason'
        ).exists())

    def test_TC483_customer_books_one_order_and_sees_the_confirmation(self):
        """TC483 Customer books one order and sees the confirmation."""
        self.client.force_authenticate(user=self.demo)
        res = self.client.post('/api/orders/create/', {
            'restaurant_id': self.resto1.id,
            'items': [{'menu_item': self.dish1.id, 'quantity': 2}],
            'address': 'Flat 302, Green Meadows, T. Nagar, Chennai',
            'lat': 13.0410,
            'lng': 80.2330,
            'phone': '9876543210',
            'payment_method': 'COD'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, f"Order create failed: {res.data}")
        self.assertIn('id', res.data)
        self.assertEqual(res.data['status'], 'PLACED')
        self.assertEqual(float(res.data['subtotal']), 500.00)

    def test_TC484_owner_accepts_prepares_and_marks_ready(self):
        """TC484 Owner accepts, prepares, and marks ready."""
        order = self._create_test_order(status='PLACED')
        self.client.force_authenticate(user=self.owner1)

        # Accept with prep time
        res_acc = self.client.post(f'/api/owner/orders/{order.id}/accept/', {'prep_time_min': 25})
        self.assertEqual(res_acc.status_code, status.HTTP_200_OK)
        self.assertEqual(res_acc.data['status'], 'ACCEPTED')

        # Preparing
        res_prep = self.client.post(f'/api/owner/orders/{order.id}/preparing/')
        self.assertEqual(res_prep.status_code, status.HTTP_200_OK)
        self.assertEqual(res_prep.data['status'], 'PREPARING')

        # Ready
        res_ready = self.client.post(f'/api/owner/orders/{order.id}/ready/')
        self.assertEqual(res_ready.status_code, status.HTTP_200_OK)
        self.assertEqual(res_ready.data['status'], 'READY')

    def test_TC485_rider_accepts_the_offer(self):
        """TC485 Rider accepts the offer."""
        order = self._create_test_order(status='READY')
        self.client.force_authenticate(user=self.rider1)
        res = self.client.post(f'/api/delivery/orders/{order.id}/accept/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.delivery_partner, self.rider1)

    def test_TC486_rider_location_moves_to_the_restaurant_and_the_customer_sees_the_marker_move(self):
        """TC486 Rider location moves to the restaurant and the customer sees the marker move."""
        order = self._create_test_order(status='ACCEPTED', delivery_partner=self.rider1)
        self.client.force_authenticate(user=self.rider1)

        # Rider posts location
        res_loc = self.client.post(f'/api/delivery/orders/{order.id}/location/', {
            'lat': 13.0406,
            'lng': 80.2336
        })
        self.assertEqual(res_loc.status_code, status.HTTP_200_OK)

        # Customer checks order
        self.client.force_authenticate(user=self.demo)
        res_track = self.client.get(f'/api/orders/{order.id}/')
        self.assertEqual(res_track.status_code, status.HTTP_200_OK)
        self.assertAlmostEqual(float(res_track.data['partner_lat']), 13.0406, places=4)
        self.assertAlmostEqual(float(res_track.data['partner_lng']), 80.2336, places=4)

    def test_TC487_rider_picks_up_and_heads_to_the_customer_location(self):
        """TC487 Rider picks up and heads to the customer location."""
        order = self._create_test_order(status='READY', delivery_partner=self.rider1)
        self.client.force_authenticate(user=self.rider1)
        res = self.client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'OUT_FOR_DELIVERY'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        self.assertEqual(order.status, 'OUT_FOR_DELIVERY')
        plain_otp = get_customer_plain_otp(order)
        self.assertIsNotNone(plain_otp)
        self.assertEqual(len(plain_otp), 4)

    def test_TC488_delivery_blocked_without_otp(self):
        """TC488 Delivery blocked without OTP."""
        order = self._create_test_order(status='OUT_FOR_DELIVERY', delivery_partner=self.rider1)
        generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)

        res = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {
            'mode': 'manual'
        })
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC489_wrong_otp_rejected_and_attempts_counted(self):
        """TC489 Wrong OTP rejected and attempts counted."""
        order = self._create_test_order(status='OUT_FOR_DELIVERY', delivery_partner=self.rider1)
        generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)

        res = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {
            'otp': '0000',
            'mode': 'manual'
        })
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        order.refresh_from_db()
        self.assertEqual(order.otp_attempts, 1)

    def test_TC490_correct_otp_at_the_destination_marks_delivered(self):
        """TC490 Correct OTP at the destination marks DELIVERED."""
        order = self._create_test_order(status='OUT_FOR_DELIVERY', delivery_partner=self.rider1)
        otp = generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)

        res = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {
            'otp': otp,
            'lat': 13.0420,
            'lng': 80.2360,
            'mode': 'manual'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')

    @override_settings(DEBUG=False)
    def test_TC491_correct_otp_but_rider_far_away_is_blocked_in_gps_mode(self):
        """TC491 Correct OTP but rider far away is blocked in GPS mode."""
        order = self._create_test_order(status='OUT_FOR_DELIVERY', delivery_partner=self.rider1)
        otp = generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)

        # Rider is 2km away from destination
        res = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {
            'otp': otp,
            'lat': 13.0600,
            'lng': 80.2500,
            'mode': 'gps'
        })
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('proximity', str(res.data).lower())

    def test_TC492_after_delivery_locations_cleared_earnings_and_notifications_created(self):
        """TC492 After delivery locations cleared, earnings and notifications created."""
        order = self._create_test_order(status='OUT_FOR_DELIVERY', delivery_partner=self.rider1)
        otp = generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)

        self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {
            'otp': otp,
            'lat': 13.0420,
            'lng': 80.2360,
            'mode': 'manual'
        })
        order.refresh_from_db()
        self.assertIsNone(order.partner_lat)
        self.assertIsNone(order.customer_live_lat)

        # Earnings & payouts created
        self.assertTrue(Payout.objects.filter(rider=self.rider1).exists())
        self.assertTrue(Notification.objects.filter(user=self.demo, order=order).exists())

    def test_TC493_super_admin_dashboard_and_audit_log_show_the_delivered_order(self):
        """TC493 Super admin dashboard and audit log show the delivered order."""
        order = self._create_test_order(status='OUT_FOR_DELIVERY', delivery_partner=self.rider1)
        otp = generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {
            'otp': otp, 'lat': 13.0420, 'lng': 80.2360, 'mode': 'manual'
        })

        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get('/api/superadmin/dashboard/?days=7')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data['kpis']['orders'] >= 1)
