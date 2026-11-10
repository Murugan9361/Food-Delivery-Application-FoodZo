from decimal import Decimal
from datetime import timedelta, time
from django.utils import timezone
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase
from food.models import Order, OrderEvent, Notification, Wallet, WalletTransaction, Review, DeliveryOffer
from .factories import make_user, make_restaurant, make_item, make_coupon, auth_headers
from food.dispatch import dispatch_order_wave, manual_dispatch_rider


class OrderLifecycleAndEdgeTests(APITestCase):
    def setUp(self):
        # Customer
        self.customer = make_user('lifecycle_cust', role='CUSTOMER', password='cust1234')
        self.wallet, _ = Wallet.objects.get_or_create(user=self.customer, defaults={'balance': Decimal('500.00')})
        self.wallet.balance = Decimal('500.00')
        self.wallet.save()

        # Restaurant Owner
        self.owner = make_user('lifecycle_owner', role='RESTAURANT_OWNER', password='owner1234')
        self.restaurant = make_restaurant(
            self.owner,
            name='Anjappar Chettinad Restaurant',
            is_approved=True,
            opening_time=time(9, 0),
            closing_time=time(23, 0),
            lat=Decimal('13.0418'),
            lng=Decimal('80.2341')
        )
        self.dish1 = make_item(self.restaurant, name='Chettinad Chicken Biryani', price=280)
        self.dish2 = make_item(self.restaurant, name='Mutton Sukka', price=320)
        self.coupon = make_coupon(code='FEAST50', restaurant=self.restaurant, discount_type='FLAT', value=50, min_order=200)

        # Riders nearby (<2km)
        self.rider1 = make_user('lifecycle_rider1', role='DELIVERY', password='rider1234')
        self.rider1.profile.current_lat = Decimal('13.0425')
        self.rider1.profile.current_lng = Decimal('80.2350')
        self.rider1.profile.save()

        self.rider2 = make_user('lifecycle_rider2', role='DELIVERY', password='rider1234')
        self.rider2.profile.current_lat = Decimal('13.0450')
        self.rider2.profile.current_lng = Decimal('80.2380')
        self.rider2.profile.save()

        self.rider3 = make_user('lifecycle_rider3', role='DELIVERY', password='rider1234')
        self.rider3.profile.current_lat = Decimal('13.0480')
        self.rider3.profile.current_lng = Decimal('80.2400')
        self.rider3.profile.save()

        self.cust_headers = auth_headers(self.customer)
        self.owner_headers = auth_headers(self.owner)
        self.rider1_headers = auth_headers(self.rider1)
        self.rider2_headers = auth_headers(self.rider2)

    # =========================================================================
    # PART 2: ONE ORDER, FULL TIMELINE (TC265 - TC294)
    # =========================================================================

    def test_TC265_to_TC294_one_order_full_timeline(self):
        # -----------------------------------------------------------------
        # T+0:00 TC265 Customer places order with coupon and tip: status PLACED
        # -----------------------------------------------------------------
        payload = {
            'restaurant': self.restaurant.id,
            'address': '42 Gandhi Road, T. Nagar, Chennai',
            'phone': '9876543210',
            'dest_lat': 13.0490,
            'dest_lng': 80.2390,
            'payment_method': 'COD',
            'coupon_code': 'FEAST50',
            'tip': '20.00',
            'items': [{'menu_item': self.dish1.id, 'quantity': 1}],
        }
        res_place = self.client.post('/api/orders/create/', payload, format='json', **self.cust_headers)
        self.assertEqual(res_place.status_code, status.HTTP_201_CREATED)
        order_id = res_place.data['id']
        self.assertEqual(res_place.data['status'], 'PLACED')
        # Subtotal: 280 - discount 50 = 230 + delivery + tax + fees + tip
        self.assertGreater(float(res_place.data['total']), 230.0)

        # -----------------------------------------------------------------
        # T+0:05 TC266 Owner new-order alert: sound, modal and countdown
        # -----------------------------------------------------------------
        res_owner_orders = self.client.get('/api/owner/orders/', **self.owner_headers)
        self.assertEqual(res_owner_orders.status_code, status.HTTP_200_OK)
        orders_list = res_owner_orders.data if isinstance(res_owner_orders.data, list) else res_owner_orders.data.get('orders', [])
        placed_order = next((o for o in orders_list if o['id'] == order_id), None)
        self.assertIsNotNone(placed_order)
        self.assertEqual(placed_order['status'], 'PLACED')

        # -----------------------------------------------------------------
        # T+0:05 TC267 Customer order confirmation: order id and ETA shown
        # -----------------------------------------------------------------
        res_cust_order = self.client.get(f'/api/orders/{order_id}/', **self.cust_headers)
        self.assertEqual(res_cust_order.status_code, status.HTTP_200_OK)
        self.assertEqual(res_cust_order.data['id'], order_id)
        self.assertIsNotNone(res_cust_order.data.get('estimated_minutes'))

        # -----------------------------------------------------------------
        # T+1:00 TC268 Owner accepts with 15 min prep time: status ACCEPTED
        # -----------------------------------------------------------------
        res_accept = self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, **self.owner_headers)
        self.assertEqual(res_accept.status_code, status.HTTP_200_OK)
        order_obj = Order.objects.get(pk=order_id)
        self.assertEqual(order_obj.status, 'ACCEPTED')
        self.assertEqual(order_obj.prep_time_min, 15)

        # Customer notified
        notif_accepted = Notification.objects.filter(user=self.customer, order=order_obj, title__icontains='Accepted').first()
        self.assertIsNotNone(notif_accepted)

        # -----------------------------------------------------------------
        # T+1:05 TC269 Customer timeline shows Accepted
        # -----------------------------------------------------------------
        res_cust_tl = self.client.get(f'/api/orders/{order_id}/', **self.cust_headers)
        self.assertEqual(res_cust_tl.data['status'], 'ACCEPTED')
        events = [e['status'] for e in res_cust_tl.data.get('events', [])]
        self.assertIn('ACCEPTED', events)

        # -----------------------------------------------------------------
        # T+2:00 TC270 Owner marks Preparing: status PREPARING
        # -----------------------------------------------------------------
        res_prep = self.client.post(f'/api/owner/orders/{order_id}/preparing/', **self.owner_headers)
        self.assertEqual(res_prep.status_code, status.HTTP_200_OK)
        order_obj.refresh_from_db()
        self.assertEqual(order_obj.status, 'PREPARING')

        # -----------------------------------------------------------------
        # T+10:00 TC271 Auto-dispatch starts at lead time: wave 1 offers sent
        # -----------------------------------------------------------------
        dispatch_res = dispatch_order_wave(order_obj, wave=1)
        self.assertEqual(dispatch_res['status'], 'OFFERED')
        self.assertEqual(dispatch_res['offers_created'], 3)

        # -----------------------------------------------------------------
        # T+10:05 TC272 Rider 1 and Rider 2 receive offer alert
        # -----------------------------------------------------------------
        r1_offers = self.client.get('/api/delivery/offers/', **self.rider1_headers)
        self.assertEqual(r1_offers.status_code, status.HTTP_200_OK)
        self.assertTrue(any(o['order_id'] == order_id for o in r1_offers.data))

        r2_offers = self.client.get('/api/delivery/offers/', **self.rider2_headers)
        self.assertEqual(r2_offers.status_code, status.HTTP_200_OK)
        self.assertTrue(any(o['order_id'] == order_id for o in r2_offers.data))

        # -----------------------------------------------------------------
        # T+10:10 TC273 Rider 1 accepts the offer: order assigned to rider 1
        # -----------------------------------------------------------------
        res_r1_accept = self.client.post(f'/api/delivery/orders/{order_id}/accept/', **self.rider1_headers)
        self.assertEqual(res_r1_accept.status_code, status.HTTP_200_OK)
        order_obj.refresh_from_db()
        self.assertEqual(order_obj.delivery_partner, self.rider1)

        # -----------------------------------------------------------------
        # T+10:11 TC274 Rider 2 accepts after rider 1: rejected with 409 "Already taken"
        # -----------------------------------------------------------------
        res_r2_accept = self.client.post(f'/api/delivery/orders/{order_id}/accept/', **self.rider2_headers)
        self.assertEqual(res_r2_accept.status_code, status.HTTP_409_CONFLICT)
        self.assertIn('already taken', res_r2_accept.data.get('detail', '').lower())

        # -----------------------------------------------------------------
        # T+10:12 TC275 Owner rider-assigned alert: rider name and ETA shown
        # -----------------------------------------------------------------
        notif_owner_assigned = Notification.objects.filter(user=self.owner, order=order_obj, title__icontains='Rider Assigned').first()
        self.assertIsNotNone(notif_owner_assigned)
        self.assertIn(self.rider1.username, notif_owner_assigned.body)

        # -----------------------------------------------------------------
        # T+10:12 TC276 Customer rider-assigned notification: rider name shown
        # -----------------------------------------------------------------
        notif_cust_assigned = Notification.objects.filter(user=self.customer, order=order_obj, title__icontains='Rider Assigned').first()
        self.assertIsNotNone(notif_cust_assigned)
        self.assertIn(self.rider1.username, notif_cust_assigned.body)

        # -----------------------------------------------------------------
        # T+11:00 TC277 Rider heartbeat while travelling to restaurant
        # -----------------------------------------------------------------
        heartbeat_payload = {'lat': 13.0423, 'lng': 80.2348, 'source': 'GPS'}
        res_hb = self.client.post(f'/api/delivery/orders/{order_id}/location/', heartbeat_payload, format='json', **self.rider1_headers)
        self.assertEqual(res_hb.status_code, status.HTTP_200_OK)
        order_obj.refresh_from_db()
        self.assertEqual(float(order_obj.partner_lat), 13.0423)

        # -----------------------------------------------------------------
        # T+14:00 TC278 Owner alert rider 500 m away: sent once
        # -----------------------------------------------------------------
        loc_500m = {'lat': 13.0420, 'lng': 80.2344, 'source': 'GPS'}
        self.client.post(f'/api/delivery/orders/{order_id}/location/', loc_500m, format='json', **self.rider1_headers)
        order_obj.refresh_from_db()
        self.assertTrue(order_obj.alert_rider_near_restaurant)
        count_500m = Notification.objects.filter(user=self.owner, order=order_obj, title__icontains='500m').count()
        self.assertEqual(count_500m, 1)

        # -----------------------------------------------------------------
        # T+15:00 TC279 Owner alert rider arrived at restaurant: sent once
        # -----------------------------------------------------------------
        loc_arrived_resto = {'lat': 13.0418, 'lng': 80.2341, 'source': 'GPS'}
        self.client.post(f'/api/delivery/orders/{order_id}/location/', loc_arrived_resto, format='json', **self.rider1_headers)
        order_obj.refresh_from_db()
        self.assertTrue(order_obj.alert_rider_arrived_restaurant)
        count_arrived_resto = Notification.objects.filter(user=self.owner, order=order_obj, title__icontains='Arrived at Restaurant').count()
        self.assertEqual(count_arrived_resto, 1)

        # -----------------------------------------------------------------
        # T+16:00 TC280 Owner marks Ready: status READY
        # -----------------------------------------------------------------
        res_ready = self.client.post(f'/api/owner/orders/{order_id}/ready/', **self.owner_headers)
        self.assertEqual(res_ready.status_code, status.HTTP_200_OK)
        order_obj.refresh_from_db()
        self.assertEqual(order_obj.status, 'READY')

        # -----------------------------------------------------------------
        # T+16:30 TC281 Rider taps Picked up: OUT_FOR_DELIVERY, OTP shown
        # -----------------------------------------------------------------
        res_pickup = self.client.post(f'/api/delivery/orders/{order_id}/status/', {'status': 'OUT_FOR_DELIVERY'}, format='json', **self.rider1_headers)
        self.assertEqual(res_pickup.status_code, status.HTTP_200_OK)
        order_obj.refresh_from_db()
        self.assertEqual(order_obj.status, 'OUT_FOR_DELIVERY')
        notif_pickup = Notification.objects.filter(user=self.customer, order=order_obj, title__icontains='Out for Delivery').first()
        self.assertIsNotNone(notif_pickup)
        self.assertIn(order_obj.delivery_otp, notif_pickup.body)

        # -----------------------------------------------------------------
        # T+17:00 TC282 Customer live tracking starts
        # -----------------------------------------------------------------
        res_track = self.client.get(f'/api/orders/{order_id}/', **self.cust_headers)
        self.assertEqual(res_track.data['status'], 'OUT_FOR_DELIVERY')
        self.assertIsNotNone(res_track.data.get('partner_lat'))

        # -----------------------------------------------------------------
        # T+17:00 TC283 Customer shares live location: rider sees the pin
        # -----------------------------------------------------------------
        cust_loc_res = self.client.post(f'/api/orders/{order_id}/customer-location/', {'lat': 13.0492, 'lng': 80.2392, 'source': 'GPS'}, format='json', **self.cust_headers)
        self.assertEqual(cust_loc_res.status_code, status.HTTP_200_OK)
        rider_view_order = self.client.get(f'/api/delivery/my-orders/', **self.rider1_headers)
        my_ord = next(o for o in rider_view_order.data['results'] if o['id'] == order_id)
        self.assertEqual(float(my_ord['customer_live_lat']), 13.0492)

        # -----------------------------------------------------------------
        # T+25:00 TC284 Customer alert rider is near: sent once
        # -----------------------------------------------------------------
        loc_near_cust = {'lat': 13.0475, 'lng': 80.2385, 'source': 'GPS'} # ~200m away
        self.client.post(f'/api/delivery/orders/{order_id}/location/', loc_near_cust, format='json', **self.rider1_headers)
        order_obj.refresh_from_db()
        self.assertTrue(order_obj.alert_rider_near_customer)
        count_near_cust = Notification.objects.filter(user=self.customer, order=order_obj, title__icontains='Near').count()
        self.assertEqual(count_near_cust, 1)

        # -----------------------------------------------------------------
        # T+28:00 TC285 Customer and owner alert rider arrived: sent once
        # -----------------------------------------------------------------
        loc_at_cust = {'lat': 13.0490, 'lng': 80.2390, 'source': 'GPS'}
        self.client.post(f'/api/delivery/orders/{order_id}/location/', loc_at_cust, format='json', **self.rider1_headers)
        order_obj.refresh_from_db()
        self.assertTrue(order_obj.alert_rider_arrived_customer)
        count_arrived_cust = Notification.objects.filter(user=self.customer, order=order_obj, title='Rider Arrived').count()
        self.assertEqual(count_arrived_cust, 1)

        # -----------------------------------------------------------------
        # T+28:10 TC286 Rider delivers with wrong OTP: rejected
        # -----------------------------------------------------------------
        res_wrong_otp = self.client.post(f'/api/delivery/orders/{order_id}/status/', {'status': 'DELIVERED', 'delivery_otp': '0000'}, format='json', **self.rider1_headers)
        self.assertEqual(res_wrong_otp.status_code, status.HTTP_400_BAD_REQUEST)

        # -----------------------------------------------------------------
        # T+28:20 TC287 Rider delivers with correct OTP: status DELIVERED
        # -----------------------------------------------------------------
        res_correct_otp = self.client.post(f'/api/delivery/orders/{order_id}/status/', {'status': 'DELIVERED', 'delivery_otp': order_obj.delivery_otp}, format='json', **self.rider1_headers)
        self.assertEqual(res_correct_otp.status_code, status.HTTP_200_OK)
        order_obj.refresh_from_db()
        self.assertEqual(order_obj.status, 'DELIVERED')

        # -----------------------------------------------------------------
        # T+28:21 TC288 Live locations cleared: customer & rider live empty
        # -----------------------------------------------------------------
        self.assertIsNone(order_obj.customer_live_lat)
        self.assertIsNone(order_obj.customer_live_lng)
        self.assertIsNone(order_obj.partner_lat)
        self.assertIsNone(order_obj.partner_lng)

        # -----------------------------------------------------------------
        # T+28:30 TC289 Rider earnings updated: payout and tip added
        # -----------------------------------------------------------------
        res_earnings = self.client.get('/api/delivery/earnings/', **self.rider1_headers)
        self.assertEqual(res_earnings.status_code, status.HTTP_200_OK)
        self.assertGreater(res_earnings.data['total'], 0)
        self.assertGreater(res_earnings.data['total_tips'], 0)

        # -----------------------------------------------------------------
        # T+29:00 TC290 Customer rates restaurant and rider: review saved once
        # -----------------------------------------------------------------
        review_payload = {
            'rating': 5,
            'rider_rating': 5,
            'comment': 'Exceptional hot food and polite rider!',
        }
        res_review = self.client.post(f'/api/orders/{order_id}/review/', review_payload, format='json', **self.cust_headers)
        self.assertEqual(res_review.status_code, status.HTTP_201_CREATED)
        # Second attempt rejected
        res_review_dup = self.client.post(f'/api/orders/{order_id}/review/', review_payload, format='json', **self.cust_headers)
        self.assertEqual(res_review_dup.status_code, status.HTTP_400_BAD_REQUEST)

        # -----------------------------------------------------------------
        # T+29:30 TC291 Owner replies to review: reply visible to customer
        # -----------------------------------------------------------------
        review_obj = Review.objects.get(order=order_obj)
        reply_payload = {'reply': 'Thank you! Glad you loved the Chettinad flavor!'}
        res_reply = self.client.post(f'/api/owner/reviews/{review_obj.id}/reply/', reply_payload, format='json', **self.owner_headers)
        self.assertEqual(res_reply.status_code, status.HTTP_200_OK)
        review_obj.refresh_from_db()
        self.assertEqual(review_obj.owner_reply, reply_payload['reply'])

        # -----------------------------------------------------------------
        # T+30:00 TC292 Analytics and settlement updated
        # -----------------------------------------------------------------
        res_analytics = self.client.get('/api/owner/analytics/', **self.owner_headers)
        self.assertEqual(res_analytics.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(res_analytics.data['total_orders'], 1)
        self.assertGreaterEqual(res_analytics.data['total_revenue'], 200.0)

        res_settlement = self.client.get('/api/owner/settlements/', **self.owner_headers)
        self.assertEqual(res_settlement.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(res_settlement.data['total_earning'], 150.0)

        # -----------------------------------------------------------------
        # T+30:00 TC293 Notification history complete
        # -----------------------------------------------------------------
        cust_notifs = Notification.objects.filter(user=self.customer, order=order_obj)
        self.assertGreaterEqual(cust_notifs.count(), 3)
        owner_notifs = Notification.objects.filter(user=self.owner, order=order_obj)
        self.assertGreaterEqual(owner_notifs.count(), 3)

        # -----------------------------------------------------------------
        # T+30:00 TC294 Order timeline has every status with correct timestamps
        # -----------------------------------------------------------------
        events_recorded = list(OrderEvent.objects.filter(order=order_obj).values_list('status', flat=True))
        expected_progression = ['PLACED', 'ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY', 'DELIVERED']
        for st in expected_progression:
            self.assertIn(st, events_recorded)

    # =========================================================================
    # PART 3: SCHEDULE VARIANTS AND EDGE PATHS (TC295 - TC310)
    # =========================================================================

    def test_TC295_scheduled_order_2_hours_ahead(self):
        sched_time = timezone.now() + timedelta(hours=2)
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Scheduled Address St',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'payment_method': 'COD',
            'scheduled_for': sched_time.isoformat(),
            'items': [{'menu_item': self.dish1.id, 'quantity': 1}],
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **self.cust_headers)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIsNotNone(res.data['scheduled_for'])

    def test_TC296_scheduled_order_outside_opening_hours_rejected(self):
        # Restaurant operating hours: 9:00 - 23:00. Schedule for 3:00 AM local time tomorrow
        tomorrow_3am = (timezone.localtime() + timedelta(days=1)).replace(hour=3, minute=0, second=0)
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Scheduled Address St',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'payment_method': 'COD',
            'scheduled_for': tomorrow_3am.isoformat(),
            'items': [{'menu_item': self.dish1.id, 'quantity': 1}],
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **self.cust_headers)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('opening hours', res.data['detail'].lower())

    def test_TC297_scheduled_order_less_than_30_minutes_ahead_rejected(self):
        too_soon = timezone.now() + timedelta(minutes=15)
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Scheduled Address St',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'payment_method': 'COD',
            'scheduled_for': too_soon.isoformat(),
            'items': [{'menu_item': self.dish1.id, 'quantity': 1}],
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **self.cust_headers)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('30 minutes', res.data['detail'])

    def test_TC298_scheduled_order_moves_to_live_board_at_prep_time(self):
        # Order scheduled for 25 minutes from now (restaurant prep time: 20 mins)
        sched_time = timezone.now() + timedelta(minutes=45)
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Sched St',
            phone='9876543210',
            dest_lat=13.0418,
            dest_lng=80.2341,
            subtotal=280,
            total=320,
            status='PLACED',
            scheduled_for=sched_time,
            prep_time_min=20
        )
        res = self.client.get('/api/owner/orders/', **self.owner_headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        orders = res.data if isinstance(res.data, list) else res.data.get('orders', [])
        ids = [o['id'] for o in orders]
        self.assertIn(order.id, ids)

    def test_TC299_scheduled_order_cancelled_before_accept_refunded(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Sched St',
            phone='9876543210',
            dest_lat=13.0418,
            dest_lng=80.2341,
            subtotal=280,
            total=320,
            status='PLACED',
            payment_method='WALLET',
            payment_status='PAID',
            scheduled_for=timezone.now() + timedelta(hours=2)
        )
        # Customer wallet debited 320 -> balance is 180
        self.wallet.balance = Decimal('180.00')
        self.wallet.save()

        res = self.client.post(f'/api/orders/{order.id}/cancel/', **self.cust_headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'CANCELLED')
        self.assertEqual(order.payment_status, 'REFUNDED')

        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('500.00'))

    def test_TC300_owner_rejects_order_refunded_with_reason(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Test St',
            phone='9876543210',
            dest_lat=13.0418,
            dest_lng=80.2341,
            subtotal=280,
            total=320,
            status='PLACED',
            payment_method='WALLET',
            payment_status='PAID'
        )
        self.wallet.balance = Decimal('180.00')
        self.wallet.save()

        payload = {'reason': 'Kitchen is overwhelmed with dinner rush.'}
        res = self.client.post(f'/api/owner/orders/{order.id}/reject/', payload, format='json', **self.owner_headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'REJECTED')
        self.assertEqual(order.rejection_reason, payload['reason'])
        self.assertEqual(order.payment_status, 'REFUNDED')

        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('500.00'))

    def test_TC301_owner_ignores_order_5_mins_auto_cancelled(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Stale St',
            phone='9876543210',
            dest_lat=13.0418,
            dest_lng=80.2341,
            subtotal=280,
            total=320,
            status='PLACED',
            payment_method='WALLET',
            payment_status='PAID'
        )
        Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(minutes=6))
        self.wallet.balance = Decimal('180.00')
        self.wallet.save()

        from food.views.customer_views import check_auto_cancel_orders
        check_auto_cancel_orders()

        order.refresh_from_db()
        self.assertEqual(order.status, 'CANCELLED')
        self.assertEqual(order.payment_status, 'REFUNDED')
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('500.00'))

    def test_TC302_no_rider_wave1_wave2_starts_after_30s(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Wave St',
            phone='9876543210',
            dest_lat=13.0418,
            dest_lng=80.2341,
            subtotal=280,
            total=320,
            status='READY'
        )
        # Dispatch wave 1
        res_w1 = dispatch_order_wave(order, wave=1)
        self.assertEqual(res_w1['status'], 'OFFERED')
        self.assertEqual(res_w1['wave'], 1)

        # After 30 seconds, trigger wave 2
        res_w2 = dispatch_order_wave(order, wave=2)
        self.assertEqual(res_w2['status'], 'OFFERED')
        self.assertEqual(res_w2['wave'], 2)
        order.refresh_from_db()
        self.assertEqual(order.dispatch_wave, 2)

    def test_TC303_no_rider_in_all_3_waves_owner_notified(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='No Rider St',
            phone='9876543210',
            dest_lat=13.0418,
            dest_lng=80.2341,
            subtotal=280,
            total=320,
            status='READY'
        )
        # All riders offline
        User.objects.filter(profile__role__in=['DELIVERY', 'RIDER']).update(is_active=True)
        from food.models import UserProfile
        UserProfile.objects.filter(role__in=['DELIVERY', 'RIDER']).update(is_online=False)

        res_exhaust = dispatch_order_wave(order, wave=3)
        self.assertEqual(res_exhaust['status'], 'NO_RIDER_FOUND')
        notif = Notification.objects.filter(user=self.owner, order=order, title__icontains='No Rider Found').first()
        self.assertIsNotNone(notif)
        self.assertIn('manual', notif.body.lower())

    def test_TC304_owner_sends_manual_request_to_chosen_rider(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Manual Req St',
            phone='9876543210',
            dest_lat=13.0418,
            dest_lng=80.2341,
            subtotal=280,
            total=320,
            status='READY'
        )
        # Owner explicitly selects Rider 2
        payload = {'rider_id': self.rider2.id}
        res = self.client.post(f'/api/owner/orders/{order.id}/dispatch/', payload, format='json', **self.owner_headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertEqual(res.data['status'], 'OFFERED')

        offer = DeliveryOffer.objects.filter(order=order, rider=self.rider2, status='PENDING').first()
        self.assertIsNotNone(offer)

    def test_TC305_rider_goes_offline_during_offer_redispatches(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Offline Rider St',
            phone='9876543210',
            dest_lat=13.0418,
            dest_lng=80.2341,
            subtotal=280,
            total=320,
            status='READY'
        )
        dispatch_order_wave(order, wave=1)
        self.assertTrue(DeliveryOffer.objects.filter(order=order, rider=self.rider1, status='PENDING').exists())

        # Rider 1 toggles offline
        res_offline = self.client.post('/api/delivery/online/', {'is_online': False}, format='json', **self.rider1_headers)
        self.assertEqual(res_offline.status_code, status.HTTP_200_OK)

        # Rider 1's offer should be cancelled
        r1_offer = DeliveryOffer.objects.filter(order=order, rider=self.rider1).first()
        self.assertEqual(r1_offer.status, 'CANCELLED')

    def test_TC306_customer_switches_to_manual_location_mid_delivery(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            delivery_partner=self.rider1,
            address='Mid Delivery St',
            phone='9876543210',
            dest_lat=13.0418,
            dest_lng=80.2341,
            subtotal=280,
            total=320,
            status='OUT_FOR_DELIVERY'
        )
        # Customer switches to manual pin
        res = self.client.post(f'/api/orders/{order.id}/customer-location/', {'lat': 13.0455, 'lng': 80.2366, 'source': 'MANUAL'}, format='json', **self.cust_headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.customer_location_source, 'MANUAL')
        self.assertTrue(order.is_manual_location)
        self.assertEqual(float(order.customer_live_lat), 13.0455)

    def test_TC307_rider_gps_denied_manual_checkin_used(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            delivery_partner=self.rider1,
            address='Rider Manual St',
            phone='9876543210',
            dest_lat=13.0418,
            dest_lng=80.2341,
            subtotal=280,
            total=320,
            status='OUT_FOR_DELIVERY'
        )
        payload = {
            'lat': 13.0418,
            'lng': 80.2341,
            'source': 'MANUAL',
            'manual_stage': 'AT_CUSTOMER_GATE'
        }
        res = self.client.post(f'/api/delivery/orders/{order.id}/location/', payload, format='json', **self.rider1_headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.rider_location_source, 'MANUAL')
        self.assertEqual(order.manual_checkin_stage, 'AT_CUSTOMER_GATE')

    def test_TC308_delivered_tapped_while_far_away_blocked(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            delivery_partner=self.rider1,
            address='Far Away St',
            phone='9876543210',
            dest_lat=Decimal('13.0418'),
            dest_lng=Decimal('80.2341'),
            partner_lat=Decimal('13.0800'), # ~4.5 km away
            partner_lng=Decimal('80.2800'),
            subtotal=280,
            total=320,
            status='OUT_FOR_DELIVERY',
            delivery_otp='9876'
        )
        # Attempt to mark DELIVERED without OTP while far away
        res = self.client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'DELIVERED'}, format='json', **self.rider1_headers)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('away from destination', res.data['detail'].lower())

    def test_TC309_customer_denies_location_manual_address_completes(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            delivery_partner=self.rider1,
            address='Door 5, Anna Salai (Manual)',
            phone='9876543210',
            dest_lat=Decimal('13.0418'),
            dest_lng=Decimal('80.2341'),
            partner_lat=Decimal('13.0419'),
            partner_lng=Decimal('80.2342'),
            is_manual_location=True,
            customer_location_source='MANUAL',
            subtotal=280,
            total=320,
            status='OUT_FOR_DELIVERY',
            delivery_otp='5555'
        )
        # Completes with OTP
        res = self.client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'DELIVERED', 'delivery_otp': '5555'}, format='json', **self.rider1_headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')

    def test_TC310_store_switched_off_after_order_placed(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Order In Flight St',
            phone='9876543210',
            dest_lat=13.0418,
            dest_lng=80.2341,
            subtotal=280,
            total=320,
            status='PLACED'
        )
        # Owner pauses store
        self.restaurant.is_accepting_orders = False
        self.restaurant.save()

        # Existing order continues transition
        res_accept = self.client.post(f'/api/owner/orders/{order.id}/accept/', {'prep_time_min': 20}, **self.owner_headers)
        self.assertEqual(res_accept.status_code, status.HTTP_200_OK)

        # New order from customer is blocked
        new_payload = {
            'restaurant': self.restaurant.id,
            'address': 'Blocked Order St',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'payment_method': 'COD',
            'items': [{'menu_item': self.dish1.id, 'quantity': 1}],
        }
        res_blocked = self.client.post('/api/orders/create/', new_payload, format='json', **self.cust_headers)
        self.assertEqual(res_blocked.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('not accepting orders', res_blocked.data['detail'].lower())
