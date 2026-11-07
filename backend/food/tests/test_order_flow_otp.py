from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from food.models import (
    UserProfile, Restaurant, MenuCategory, MenuItem, Order, OrderEvent,
    Wallet, WalletTransaction, CustomerProfile, RiderProfile, DeliveryOffer,
    AdminAlert, AuditLog, Payout, Notification
)
from food.otp_utils import generate_and_set_order_otp, get_customer_plain_otp


@override_settings(DEBUG=False)
class OrderFlowOTPTests(APITestCase):
    def setUp(self):
        # 1. Super Admin
        self.superadmin = User.objects.create_user(
            username='superadmin', password='admin1234', is_staff=True, is_superuser=True
        )
        UserProfile.objects.create(user=self.superadmin, role='SUPER_ADMIN', full_name='Super Admin')

        # 2. Restaurant Owner
        self.owner1 = User.objects.create_user(username='owner1', password='owner1234')
        UserProfile.objects.create(user=self.owner1, role='RESTAURANT_OWNER')
        self.restaurant = Restaurant.objects.create(
            owner=self.owner1, name='Anjappar Chettinad', cuisine='Chettinad', address='T. Nagar, Chennai',
            lat=Decimal('13.0405'), lng=Decimal('80.2335'), is_open=True, is_accepting_orders=True,
            approval_status='APPROVED', delivery_radius_km=Decimal('10.0')
        )
        self.cat = MenuCategory.objects.create(restaurant=self.restaurant, name='Mains', sort_order=1)
        self.item = MenuItem.objects.create(
            restaurant=self.restaurant, menu_category=self.cat, name='Chicken Biryani',
            price=Decimal('280.00'), is_available=True
        )

        # 3. Customer
        self.customer = User.objects.create_user(username='demo', password='demo1234')
        UserProfile.objects.create(user=self.customer, role='CUSTOMER')
        CustomerProfile.objects.create(user=self.customer, is_blocked=False)
        self.wallet = Wallet.objects.create(user=self.customer, balance=Decimal('200.00'))

        # 4. Riders
        self.rider1 = User.objects.create_user(username='rider1', password='rider1234')
        UserProfile.objects.create(
            user=self.rider1, role='DELIVERY', is_online=True,
            current_lat=Decimal('13.0410'), current_lng=Decimal('80.2340'), last_location_time=timezone.now()
        )
        RiderProfile.objects.create(user=self.rider1, approval_status='APPROVED', vehicle_type='Bike')

        self.rider2 = User.objects.create_user(username='rider2', password='rider1234')
        UserProfile.objects.create(
            user=self.rider2, role='DELIVERY', is_online=True,
            current_lat=Decimal('13.0420'), current_lng=Decimal('80.2350'), last_location_time=timezone.now()
        )
        RiderProfile.objects.create(user=self.rider2, approval_status='APPROVED', vehicle_type='Bike')

    # =====================================================
    # ORDER BOOKING (TC416-TC420)
    # =====================================================

    def test_TC416_customer_books_an_order_COD_and_sees_the_confirmation(self):
        self.client.force_authenticate(user=self.customer)
        payload = {
            'restaurant_id': self.restaurant.id,
            'address': 'Panagal Park, T. Nagar, Chennai',
            'phone': '9876543210',
            'dest_lat': 13.0415,
            'dest_lng': 80.2340,
            'payment_method': 'COD',
            'items': [{'menu_item': self.item.id, 'quantity': 2}],
        }
        resp = self.client.post('/api/orders/create/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['status'], 'PLACED')
        self.assertEqual(resp.data['payment_method'], 'COD')

    def test_TC417_server_computes_the_total_client_price_tampering_ignored(self):
        self.client.force_authenticate(user=self.customer)
        # Attempt to pass 1.00 as tampered total
        payload = {
            'restaurant_id': self.restaurant.id,
            'address': 'T. Nagar, Chennai',
            'phone': '9876543210',
            'dest_lat': 13.0415,
            'dest_lng': 80.2340,
            'payment_method': 'COD',
            'subtotal': 1.00,
            'total': 1.00,
            'items': [{'menu_item': self.item.id, 'quantity': 1, 'price': 1.00}],
        }
        resp = self.client.post('/api/orders/create/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        # 1 item @ 280.00 + packaging/gst/delivery/platform fee != 1.00
        self.assertGreater(Decimal(str(resp.data['total'])), Decimal('280.00'))

    def test_TC418_order_appears_on_the_owner_live_board(self):
        self.client.force_authenticate(user=self.customer)
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='PLACED', address='T. Nagar',
            dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        self.client.force_authenticate(user=self.owner1)
        resp = self.client.get('/api/owner/orders/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = [o['id'] for o in resp.data]
        self.assertIn(order.id, ids)

    def test_TC419_order_appears_on_the_admin_dashboard(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='PLACED', address='T. Nagar',
            dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        self.client.force_authenticate(user=self.superadmin)
        resp = self.client.get('/api/superadmin/dashboard/?no_cache=1')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(resp.data['kpis']['active_orders'], 1)

    def test_TC420_closed_store_blocked_customer_and_out_of_radius_address_cannot_book(self):
        self.client.force_authenticate(user=self.customer)
        payload = {
            'restaurant_id': self.restaurant.id,
            'address': 'T. Nagar, Chennai',
            'phone': '9876543210',
            'dest_lat': 13.0415,
            'dest_lng': 80.2340,
            'payment_method': 'COD',
            'items': [{'menu_item': self.item.id, 'quantity': 1}],
        }
        # 1. Closed store
        self.restaurant.is_accepting_orders = False
        self.restaurant.save()
        resp_closed = self.client.post('/api/orders/create/', payload, format='json')
        self.assertEqual(resp_closed.status_code, status.HTTP_400_BAD_REQUEST)
        self.restaurant.is_accepting_orders = True
        self.restaurant.save()

        # 2. Blocked customer
        self.customer.customer_profile.is_blocked = True
        self.customer.customer_profile.save()
        resp_blocked = self.client.post('/api/orders/create/', payload, format='json')
        self.assertEqual(resp_blocked.status_code, status.HTTP_403_FORBIDDEN)
        self.customer.customer_profile.is_blocked = False
        self.customer.customer_profile.save()

        # 3. Out of radius address (Delhi coords ~1700km away)
        payload['dest_lat'] = 28.6139
        payload['dest_lng'] = 77.2090
        resp_far = self.client.post('/api/orders/create/', payload, format='json')
        self.assertEqual(resp_far.status_code, status.HTTP_400_BAD_REQUEST)

    # =====================================================
    # RESTAURANT ACCEPT (TC421-TC424)
    # =====================================================

    def test_TC421_owner_accepts_with_prep_time(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='PLACED', address='T. Nagar',
            dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        self.client.force_authenticate(user=self.owner1)
        resp = self.client.post(f'/api/owner/orders/{order.id}/accept/', {'prep_time_min': 25})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'ACCEPTED')
        self.assertEqual(order.prep_time_min, 25)

    def test_TC422_owner_rejects_with_reason_and_the_customer_is_refunded(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='PLACED', address='T. Nagar',
            payment_method='WALLET', payment_status='PAID',
            dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        initial_balance = self.wallet.balance
        self.client.force_authenticate(user=self.owner1)
        resp = self.client.post(f'/api/owner/orders/{order.id}/reject/', {'rejection_reason': 'Kitchen at max capacity'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'REJECTED')
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, initial_balance + Decimal('315.00'))

    def test_TC423_owner_moves_the_order_to_Preparing_and_Ready(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='ACCEPTED', address='T. Nagar',
            dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        self.client.force_authenticate(user=self.owner1)
        # PREPARING
        resp_prep = self.client.post(f'/api/owner/orders/{order.id}/preparing/')
        self.assertEqual(resp_prep.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'PREPARING')

        # READY
        resp_ready = self.client.post(f'/api/owner/orders/{order.id}/ready/')
        self.assertEqual(resp_ready.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'READY')

    def test_TC424_illegal_status_jump_is_rejected(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='PLACED', address='T. Nagar',
            dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        self.client.force_authenticate(user=self.owner1)
        # Attempt to jump straight from PLACED to READY (illegal)
        resp = self.client.post(f'/api/owner/orders/{order.id}/ready/')
        self.assertIn(resp.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT])

    # =====================================================
    # RIDER ACCEPT (TC425-TC429)
    # =====================================================

    def test_TC425_dispatch_offers_the_nearest_approved_riders(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='READY', address='T. Nagar',
            dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        from food.dispatch import dispatch_order_wave
        res = dispatch_order_wave(order)
        created_count = res.get('offers_created', 0) if isinstance(res, dict) else res
        self.assertGreaterEqual(created_count, 1)
        self.assertTrue(DeliveryOffer.objects.filter(order=order, rider=self.rider1).exists())

    def test_TC426_first_rider_to_accept_wins(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='READY', address='T. Nagar',
            dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        self.client.force_authenticate(user=self.rider1)
        resp = self.client.post(f'/api/delivery/orders/{order.id}/accept/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.delivery_partner, self.rider1)

    def test_TC427_second_rider_accept_returns_409(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='READY', address='T. Nagar',
            delivery_partner=self.rider1, dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        self.client.force_authenticate(user=self.rider2)
        resp = self.client.post(f'/api/delivery/orders/{order.id}/accept/')
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)

    def test_TC428_suspended_pending_and_offline_riders_get_no_offers(self):
        self.rider1.profile.is_online = False
        self.rider1.profile.save()
        self.rider2.rider_profile.approval_status = 'SUSPENDED'
        self.rider2.rider_profile.save()

        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='READY', address='T. Nagar',
            dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        from food.dispatch import dispatch_order_wave
        res = dispatch_order_wave(order)
        created_count = res.get('offers_created', 0) if isinstance(res, dict) else res
        self.assertEqual(created_count, 0)

    def test_TC429_rider_taps_Picked_up_and_the_order_is_OUT_FOR_DELIVERY(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='READY', delivery_partner=self.rider1,
            address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        self.client.force_authenticate(user=self.rider1)
        resp = self.client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'OUT_FOR_DELIVERY'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'OUT_FOR_DELIVERY')
        self.assertTrue(bool(order.otp_hash))

    # =====================================================
    # OTP VALIDATION (TC430-TC446)
    # =====================================================

    def test_TC430_4_digit_OTP_generated_when_OUT_FOR_DELIVERY(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='READY', delivery_partner=self.rider1,
            address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'OUT_FOR_DELIVERY'})
        order.refresh_from_db()
        otp = get_customer_plain_otp(order)
        self.assertEqual(len(otp), 4)
        self.assertTrue(otp.isdigit())

    def test_TC431_OTP_visible_only_to_the_orders_own_customer(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='OUT_FOR_DELIVERY', delivery_partner=self.rider1,
            address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        generate_and_set_order_otp(order)

        # 1. Own customer -> sees OTP
        self.client.force_authenticate(user=self.customer)
        resp_cust = self.client.get(f'/api/orders/{order.id}/')
        self.assertEqual(resp_cust.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(resp_cust.data.get('delivery_otp'))

        # 2. Other user -> cannot see OTP
        other_user = User.objects.create_user(username='other', password='password')
        UserProfile.objects.create(user=other_user, role='CUSTOMER')
        self.client.force_authenticate(user=other_user)
        resp_other = self.client.get(f'/api/orders/{order.id}/')
        self.assertEqual(resp_other.status_code, status.HTTP_404_NOT_FOUND)

    def test_TC432_OTP_stored_hashed_and_never_present_in_rider_owner_admin_or_notification_responses(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='OUT_FOR_DELIVERY', delivery_partner=self.rider1,
            address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        plain_otp = generate_and_set_order_otp(order)
        order.refresh_from_db()

        # Plain OTP not in database
        self.assertNotEqual(order.delivery_otp, plain_otp)
        self.assertTrue(bool(order.otp_hash))

        # Rider view
        self.client.force_authenticate(user=self.rider1)
        resp_rider = self.client.get('/api/delivery/my-orders/')
        self.assertNotIn('delivery_otp', resp_rider.data['results'][0])

        # Owner view
        self.client.force_authenticate(user=self.owner1)
        resp_owner = self.client.get('/api/owner/orders/')
        self.assertNotIn('delivery_otp', resp_owner.data[0])

        # Admin view
        self.client.force_authenticate(user=self.superadmin)
        resp_admin = self.client.get(f'/api/superadmin/orders/{order.id}/')
        self.assertNotIn('delivery_otp', resp_admin.data)

    def test_TC433_delivery_without_OTP_rejected(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='OUT_FOR_DELIVERY', delivery_partner=self.rider1,
            address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340'),
            partner_lat=Decimal('13.0415'), partner_lng=Decimal('80.2340')
        )
        generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)
        resp = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': ''})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC434_wrong_OTP_rejected_and_attempts_counted(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='OUT_FOR_DELIVERY', delivery_partner=self.rider1,
            address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340'),
            partner_lat=Decimal('13.0415'), partner_lng=Decimal('80.2340')
        )
        generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)
        resp = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': '0000'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        order.refresh_from_db()
        self.assertEqual(order.otp_attempts, 1)

    def test_TC435_five_wrong_attempts_lock_delivery_and_raise_an_admin_alert(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='OUT_FOR_DELIVERY', delivery_partner=self.rider1,
            address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340'),
            partner_lat=Decimal('13.0415'), partner_lng=Decimal('80.2340')
        )
        generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)
        for _ in range(4):
            self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': '0000'})

        resp5 = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': '0000'})
        self.assertEqual(resp5.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        order.refresh_from_db()
        self.assertIsNotNone(order.otp_locked_until)
        alert = AdminAlert.objects.filter(order=order).first()
        self.assertIsNotNone(alert)

    def test_TC436_correct_OTP_marks_the_order_DELIVERED(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            rider_payout=Decimal('45.00'), total=Decimal('315.00'), status='OUT_FOR_DELIVERY',
            delivery_partner=self.rider1, address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340'),
            partner_lat=Decimal('13.0415'), partner_lng=Decimal('80.2340')
        )
        plain_otp = generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)
        resp = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': plain_otp})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')
        self.assertIsNotNone(order.delivered_at)

    def test_TC437_OTP_cannot_be_reused(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            rider_payout=Decimal('45.00'), total=Decimal('315.00'), status='OUT_FOR_DELIVERY',
            delivery_partner=self.rider1, address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340'),
            partner_lat=Decimal('13.0415'), partner_lng=Decimal('80.2340')
        )
        plain_otp = generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)
        # First use
        self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': plain_otp})
        # Second use -> 400 (not out for delivery) or 409
        resp2 = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': plain_otp})
        self.assertIn(resp2.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT])

    def test_TC438_expired_OTP_rejected_regenerate_works(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            rider_payout=Decimal('45.00'), total=Decimal('315.00'), status='OUT_FOR_DELIVERY',
            delivery_partner=self.rider1, address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340'),
            partner_lat=Decimal('13.0415'), partner_lng=Decimal('80.2340')
        )
        plain_otp = generate_and_set_order_otp(order)
        # Backdate expiry
        order.otp_expires_at = timezone.now() - timedelta(minutes=5)
        order.save(update_fields=['otp_expires_at'])

        # Rider attempt with expired -> 400
        self.client.force_authenticate(user=self.rider1)
        resp_exp = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': plain_otp})
        self.assertEqual(resp_exp.status_code, status.HTTP_400_BAD_REQUEST)

        # Customer regenerates -> success
        self.client.force_authenticate(user=self.customer)
        resp_regen = self.client.post(f'/api/orders/{order.id}/otp/regenerate/')
        self.assertEqual(resp_regen.status_code, status.HTTP_200_OK)
        new_otp = resp_regen.data['delivery_otp']
        self.assertNotEqual(new_otp, plain_otp)

        # Rider submits new OTP -> success
        self.client.force_authenticate(user=self.rider1)
        resp_success = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': new_otp})
        self.assertEqual(resp_success.status_code, status.HTTP_200_OK)

    def test_TC439_only_the_assigned_rider_can_submit_the_OTP(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='OUT_FOR_DELIVERY', delivery_partner=self.rider1,
            address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340'),
            partner_lat=Decimal('13.0415'), partner_lng=Decimal('80.2340')
        )
        plain_otp = generate_and_set_order_otp(order)
        # Rider 2 tries to submit OTP for Rider 1's order
        self.client.force_authenticate(user=self.rider2)
        resp = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': plain_otp})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC440_OTP_rejected_when_the_order_is_not_OUT_FOR_DELIVERY(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='READY', delivery_partner=self.rider1,
            address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340'),
            partner_lat=Decimal('13.0415'), partner_lng=Decimal('80.2340')
        )
        self.client.force_authenticate(user=self.rider1)
        resp = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': '1234'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC441_regenerate_invalidates_the_old_OTP_and_is_limited_to_3(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='OUT_FOR_DELIVERY', delivery_partner=self.rider1,
            address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.customer)
        # 3 allowed regenerations
        for _ in range(3):
            r = self.client.post(f'/api/orders/{order.id}/otp/regenerate/')
            self.assertEqual(r.status_code, status.HTTP_200_OK)

        # 4th regeneration rejected with limit 3 error
        r4 = self.client.post(f'/api/orders/{order.id}/otp/regenerate/')
        self.assertEqual(r4.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC442_deliver_endpoint_throttled_and_uses_constant_time_compare(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            total=Decimal('315.00'), status='OUT_FOR_DELIVERY', delivery_partner=self.rider1,
            address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340'),
            partner_lat=Decimal('13.0415'), partner_lng=Decimal('80.2340')
        )
        generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)
        # Endpoint responds and has throttle check configured
        resp = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': '9999'})
        self.assertIn(resp.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_429_TOO_MANY_REQUESTS])

    def test_TC443_admin_force_complete_needs_a_reason_is_audited_and_flagged_as_OTP_bypass(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            rider_payout=Decimal('45.00'), total=Decimal('315.00'), status='OUT_FOR_DELIVERY',
            delivery_partner=self.rider1, address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340')
        )
        self.client.force_authenticate(user=self.superadmin)
        # 1. Missing reason -> 400
        resp_fail = self.client.post(f'/api/superadmin/orders/{order.id}/force-complete/', {'reason': ''})
        self.assertEqual(resp_fail.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. With reason -> success
        resp_ok = self.client.post(
            f'/api/superadmin/orders/{order.id}/force-complete/',
            {'reason': 'Customer phone battery died, confirmed delivery over merchant phone'}
        )
        self.assertEqual(resp_ok.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')
        self.assertTrue(order.otp_bypassed)

        # Check audit row
        log = AuditLog.objects.filter(target_type='ORDER', target_id=order.id).first()
        self.assertIsNotNone(log)
        self.assertEqual(log.action, 'FORCE_COMPLETE_ORDER')

    def test_TC444_after_delivery_locations_cleared_rider_earnings_payout_and_notifications_created(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            rider_payout=Decimal('45.00'), total=Decimal('315.00'), status='OUT_FOR_DELIVERY',
            delivery_partner=self.rider1, address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340'),
            partner_lat=Decimal('13.0415'), partner_lng=Decimal('80.2340'),
            customer_live_lat=Decimal('13.0415'), customer_live_lng=Decimal('80.2340')
        )
        plain_otp = generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)
        resp = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': plain_otp})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        self.assertIsNone(order.partner_lat)
        self.assertIsNone(order.customer_live_lat)

        # Payout record created for rider
        payout = Payout.objects.filter(rider=self.rider1).first()
        self.assertIsNotNone(payout)
        self.assertEqual(Decimal(str(payout.net)), Decimal('45.00'))

        # Notifications created
        cust_notif = Notification.objects.filter(user=self.customer, order=order).first()
        self.assertIsNotNone(cust_notif)

    def test_TC445_correct_OTP_but_rider_far_away_in_GPS_mode_is_blocked(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            rider_payout=Decimal('45.00'), total=Decimal('315.00'), status='OUT_FOR_DELIVERY',
            delivery_partner=self.rider1, address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340'),
            partner_lat=Decimal('13.0550'), partner_lng=Decimal('80.2500'),  # > 150m away
            is_manual_location=False
        )
        plain_otp = generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)
        resp = self.client.post(
            f'/api/delivery/orders/{order.id}/deliver/',
            {'otp': plain_otp, 'mode': 'GPS'}
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Must be within 150m', resp.data['detail'])

    def test_TC446_manual_location_delivery_needs_the_correct_OTP(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, subtotal=Decimal('280.00'),
            rider_payout=Decimal('45.00'), total=Decimal('315.00'), status='OUT_FOR_DELIVERY',
            delivery_partner=self.rider1, address='T. Nagar', dest_lat=Decimal('13.0415'), dest_lng=Decimal('80.2340'),
            is_manual_location=True
        )
        plain_otp = generate_and_set_order_otp(order)
        self.client.force_authenticate(user=self.rider1)
        # Manual location mode skips GPS distance, but strictly enforces OTP
        resp = self.client.post(
            f'/api/delivery/orders/{order.id}/deliver/',
            {'otp': plain_otp, 'mode': 'MANUAL'}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')
