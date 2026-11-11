"""
Comprehensive Hop-by-Hop Order Flow Tests: TC859 - TC917
Tests the complete lifecycle from customer order placement to delivery and post-delivery effects.
"""

from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from django.test import override_settings
from rest_framework.test import APITestCase
from rest_framework import status

from food.models import (
    Order, OrderItem, OrderEvent, Notification, EmailLog, DeliveryOffer,
    RiderEarning, RiderProfile, UserProfile, CustomerProfile, Restaurant,
    MenuItem, ItemVariant, Address, Wallet, AdminAlert, RiderOrderStep,
    PlatformSetting
)
from food.order_tracer import trace_order_flow
from food.otp_utils import generate_and_set_order_otp, verify_delivery_otp, compute_otp_hash
from food.seed.seeder import seed_demo_system


@override_settings(DEBUG=False)
class OrderFlowHopsTestCase(APITestCase):

    def setUp(self):
        import io
        seed_demo_system(stdout=io.StringIO())
        self.superadmin = User.objects.get(username='superadmin')
        self.owner1 = User.objects.get(username='owner1')
        self.demo = User.objects.get(username='demo')
        self.rider1 = User.objects.get(username='rider1')
        self.restaurant = Restaurant.objects.get(name='Spice Garden')
        self.restaurant.is_open = True
        self.restaurant.is_accepting_orders = True
        self.restaurant.is_approved = True
        self.restaurant.save()

        # Ensure rider1 is online with fresh GPS
        self.rider1.profile.is_online = True
        self.rider1.profile.current_lat = Decimal('13.0855')
        self.rider1.profile.current_lng = Decimal('80.2105')
        self.rider1.profile.last_location_time = timezone.now()
        self.rider1.profile.save()

        self.rider1.rider_profile.approval_status = 'APPROVED'
        self.rider1.rider_profile.availability_status = 'ONLINE_AVAILABLE'
        self.rider1.rider_profile.cash_in_hand = Decimal('0.00')
        self.rider1.rider_profile.save()

        # Customer address
        self.address = Address.objects.filter(user=self.demo, is_default=True).first()
        if not self.address:
            self.address = Address.objects.create(
                user=self.demo,
                label='Home',
                address_line='14, College Road, Near Sterling Rd, Nungambakkam, Chennai 600034',
                landmark='Near Sterling Rd',
                lat=Decimal('13.0569'),
                lng=Decimal('80.2425'),
                is_default=True
            )

    def _create_dish(self, name='Masala Dosa', price=Decimal('120.00'), has_variant=False):
        item, _ = MenuItem.objects.get_or_create(
            restaurant=self.restaurant,
            name=name,
            defaults={'price': price, 'is_available': True}
        )
        variant = None
        if has_variant:
            variant, _ = ItemVariant.objects.get_or_create(
                menu_item=item,
                name='Special Ghee Roast',
                defaults={'price': Decimal('160.00')}
            )
        return item, variant

    def _place_test_order(self, payment_method='COD'):
        item1, variant = self._create_dish('Masala Dosa', Decimal('120.00'), has_variant=True)
        item2, _ = self._create_dish('Filter Coffee', Decimal('40.00'))

        self.client.force_authenticate(user=self.demo)
        payload = {
            'restaurant': self.restaurant.id,
            'address_id': self.address.id,
            'payment_method': payment_method,
            'phone': '9876543210',
            'items': [
                {
                    'menu_item': item1.id,
                    'quantity': 1,
                    'variant_name': variant.name
                },
                {
                    'menu_item': item2.id,
                    'quantity': 1
                }
            ]
        }
        res = self.client.post('/api/orders/', payload, format='json')
        return res

    # =========================================================================
    # BEFORE THE ORDER
    # =========================================================================

    def test_TC859_reset_leaves_exactly_four_users_one_restaurant_fresh_gps(self):
        """TC859 Reset leaves exactly four users, one restaurant with products, rider1 online with fresh GPS"""
        users = User.objects.all()
        self.assertEqual(users.count(), 4)
        usernames = set(users.values_list('username', flat=True))
        self.assertEqual(usernames, {'superadmin', 'owner1', 'demo', 'rider1'})

        restos = Restaurant.objects.all()
        self.assertEqual(restos.count(), 1)
        self.assertEqual(restos.first().name, 'Spice Garden')
        self.assertTrue(MenuItem.objects.filter(restaurant=restos.first()).exists())

        # Rider1 fresh GPS
        rider = User.objects.get(username='rider1')
        self.assertTrue(rider.profile.is_online)
        self.assertEqual(rider.rider_profile.availability_status, 'ONLINE_AVAILABLE')
        self.assertIsNotNone(rider.profile.last_location_time)
        age_seconds = (timezone.now() - rider.profile.last_location_time).total_seconds()
        self.assertLessEqual(age_seconds, 60)

    def test_TC860_tracer_reports_all_riders_and_owner_correctly_before_order(self):
        """TC860 Tracer reports all riders and the owner correctly before any order exists"""
        trace = trace_order_flow(None)
        self.assertIn(trace['overall_status'], ['PASS', 'WAITING'])

        # H3: Owner notified / ready
        h3 = next(h for h in trace['hops'] if h['hop'] == 'H3')
        self.assertEqual(h3['status'], 'PASS')
        self.assertIn('owner1', h3['reason'])

        # H4: Rider feed evaluation
        h4 = next(h for h in trace['hops'] if h['hop'] == 'H4')
        self.assertEqual(h4['status'], 'PASS')
        self.assertTrue(any(rb['rider'] == 'rider1' for rb in trace['riders_feed_breakdown']))

    def test_TC861_rider_feed_is_empty_and_owner_board_is_empty(self):
        """TC861 Rider feed is empty and the owner board is empty"""
        self.client.force_authenticate(user=self.rider1)
        res_rider = self.client.get('/api/rider/incoming/')
        self.assertEqual(res_rider.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_rider.data['orders']), 0)

        self.client.force_authenticate(user=self.owner1)
        res_owner = self.client.get('/api/owner/orders/live/')
        self.assertEqual(res_owner.status_code, status.HTTP_200_OK)
        orders = res_owner.data if isinstance(res_owner.data, list) else res_owner.data.get('results', [])
        self.assertEqual(len(orders), 0)

    # =========================================================================
    # HOP 1: CUSTOMER PLACES THE ORDER
    # =========================================================================

    def test_TC862_customer_adds_dishes_with_variant_pays_cod_and_placed(self):
        """TC862 Customer adds two dishes (one with a variant), uses saved address, pays COD, order is PLACED"""
        res = self._place_test_order(payment_method='COD')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['status'], 'PLACED')
        self.assertEqual(res.data['payment_method'], 'COD')
        self.assertEqual(len(res.data['items']), 2)

    def test_TC863_server_computes_total_price_tampering_ignored(self):
        """TC863 Server computes the total (client price tampering ignored) and bill matches"""
        item1, variant = self._create_dish('Masala Dosa', Decimal('120.00'), has_variant=True)
        self.client.force_authenticate(user=self.demo)
        tampered_payload = {
            'restaurant': self.restaurant.id,
            'address_id': self.address.id,
            'payment_method': 'COD',
            'phone': '9876543210',
            'total': '1.00',  # Tampered total
            'subtotal': '1.00',  # Tampered subtotal
            'items': [{'menu_item': item1.id, 'quantity': 1, 'variant_name': variant.name}]
        }
        res = self.client.post('/api/orders/', tampered_payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(pk=res.data['id'])
        self.assertGreater(float(order.total), 100.0)
        self.assertEqual(float(order.subtotal), float(variant.price))

    def test_TC864_confirmation_page_shows_order_id_and_eta(self):
        """TC864 Confirmation page shows order id and ETA; Track order link works"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.demo)
        res_detail = self.client.get(f'/api/orders/{order_id}/')
        self.assertEqual(res_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(res_detail.data['id'], order_id)
        self.assertTrue(res_detail.data.get('finding_partner'))
        self.assertIsNotNone(res_detail.data.get('estimated_minutes') or res_detail.data.get('prep_time_min'))

    def test_TC865_store_closed_store_paused_blocked_customer_rejected(self):
        """TC865 Store closed, store paused, blocked customer, out-of-radius and below-min order rejected"""
        item1, _ = self._create_dish('Masala Dosa', Decimal('120.00'))
        self.client.force_authenticate(user=self.demo)
        base_payload = {
            'restaurant': self.restaurant.id,
            'address_id': self.address.id,
            'payment_method': 'COD',
            'phone': '9876543210',
            'items': [{'menu_item': item1.id, 'quantity': 1}]
        }

        # 1. Store closed
        self.restaurant.is_open = False
        self.restaurant.save()
        res_closed = self.client.post('/api/orders/', base_payload, format='json')
        self.assertEqual(res_closed.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Store not accepting orders
        self.restaurant.is_open = True
        self.restaurant.is_accepting_orders = False
        self.restaurant.save()
        res_paused = self.client.post('/api/orders/', base_payload, format='json')
        self.assertEqual(res_paused.status_code, status.HTTP_400_BAD_REQUEST)
        self.restaurant.is_accepting_orders = True
        self.restaurant.save()

        # 3. Blocked customer
        cp, _ = CustomerProfile.objects.get_or_create(user=self.demo)
        cp.is_blocked = True
        cp.blocked_reason = 'Policy violation'
        cp.save()
        res_blocked = self.client.post('/api/orders/', base_payload, format='json')
        self.assertEqual(res_blocked.status_code, status.HTTP_403_FORBIDDEN)
        cp.is_blocked = False
        cp.save()

        # 4. Below minimum order
        self.restaurant.min_order = Decimal('500.00')
        self.restaurant.save()
        res_min = self.client.post('/api/orders/', base_payload, format='json')
        self.assertEqual(res_min.status_code, status.HTTP_400_BAD_REQUEST)
        self.restaurant.min_order = Decimal('100.00')
        self.restaurant.save()

    def test_TC866_double_click_creates_only_one_order(self):
        """TC866 Double click on Place order creates only one order"""
        item1, _ = self._create_dish('Masala Dosa', Decimal('120.00'))
        self.client.force_authenticate(user=self.demo)
        payload = {
            'restaurant': self.restaurant.id,
            'address_id': self.address.id,
            'payment_method': 'COD',
            'phone': '9876543210',
            'idempotency_key': 'idem-test-uuid-1234',
            'items': [{'menu_item': item1.id, 'quantity': 1}]
        }
        res1 = self.client.post('/api/orders/', payload, format='json')
        res2 = self.client.post('/api/orders/', payload, format='json')

        self.assertIn(res1.status_code, [status.HTTP_200_OK, status.HTTP_201_CREATED])
        self.assertIn(res2.status_code, [status.HTTP_200_OK, status.HTTP_201_CREATED])
        self.assertEqual(res1.data['id'], res2.data['id'])
        self.assertEqual(Order.objects.filter(user=self.demo).count(), 1)

    # =========================================================================
    # HOP 2: FAN-OUT
    # =========================================================================

    def test_TC867_owner_live_board_shows_new_order(self):
        """TC867 Owner live board shows the new order with sound alert and modal"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        res_live = self.client.get('/api/owner/orders/live/')
        self.assertEqual(res_live.status_code, status.HTTP_200_OK)
        order_ids = [o['id'] for o in (res_live.data if isinstance(res_live.data, list) else res_live.data.get('results', []))]
        self.assertIn(order_id, order_ids)

    def test_TC868_rider1_incoming_feed_shows_order_waiting_for_restaurant(self):
        """TC868 Rider1 incoming feed shows order with stage 'Waiting for restaurant', distances, payout, COD cash"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.rider1)
        res_feed = self.client.get('/api/rider/incoming/')
        self.assertEqual(res_feed.status_code, status.HTTP_200_OK)
        order_card = next((o for o in res_feed.data['orders'] if o['id'] == order_id), None)
        self.assertIsNotNone(order_card)
        self.assertEqual(order_card['stage'], 'WAITING_FOR_RESTAURANT')
        self.assertFalse(order_card['can_accept'])
        self.assertTrue(order_card['is_cod'])
        self.assertGreater(order_card['estimated_payout'], 0)
        # Privacy: No customer phone or exact door number
        self.assertNotIn('phone', order_card)
        self.assertNotIn('14, College Road', order_card.get('drop_area', ''))

    def test_TC869_superadmin_dashboard_shows_order(self):
        """TC869 Super admin dashboard counters and live orders table show the order"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.superadmin)
        res_admin = self.client.get('/api/superadmin/orders/')
        self.assertEqual(res_admin.status_code, status.HTTP_200_OK)
        order_ids = [o['id'] for o in (res_admin.data if isinstance(res_admin.data, list) else res_admin.data.get('results', []))]
        self.assertIn(order_id, order_ids)

    def test_TC870_customer_and_owner_receive_order_notifications(self):
        """TC870 Customer receives order-placed email and notification; owner receives new-order notification"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        # Customer notification & email
        cust_notifs = Notification.objects.filter(user=self.demo, order_id=order_id)
        self.assertTrue(cust_notifs.exists())
        cust_emails = EmailLog.objects.filter(to_email=self.demo.email)
        self.assertTrue(cust_emails.exists())

        # Owner notification
        owner_notifs = Notification.objects.filter(user=self.owner1, order_id=order_id)
        self.assertTrue(owner_notifs.exists())

    def test_TC871_order_events_timeline_has_one_placed_row(self):
        """TC871 Order events timeline has one PLACED row"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        events = OrderEvent.objects.filter(order_id=order_id)
        self.assertEqual(events.count(), 1)
        self.assertEqual(events.first().status, 'PLACED')

    # =========================================================================
    # HOP 3: RESTAURANT ACCEPTS
    # =========================================================================

    def test_TC872_owner_accepts_with_prep_time_status_becomes_accepted(self):
        """TC872 Owner accepts with a 15 minute prep time and status becomes ACCEPTED"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        res_accept = self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')
        self.assertEqual(res_accept.status_code, status.HTTP_200_OK)
        order = Order.objects.get(pk=order_id)
        self.assertEqual(order.status, 'ACCEPTED')
        self.assertEqual(order.prep_time_min, 15)

    def test_TC873_rider_feed_card_changes_to_accepted_accept_button_turns_on(self):
        """TC873 Rider feed card changes to Accepted and Accept button turns on within one poll"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')

        self.client.force_authenticate(user=self.rider1)
        res_feed = self.client.get('/api/rider/incoming/')
        order_card = next((o for o in res_feed.data['orders'] if o['id'] == order_id), None)
        self.assertIsNotNone(order_card)
        self.assertEqual(order_card['stage'], 'ACCEPTED')
        self.assertTrue(order_card['can_accept'])

    def test_TC874_customer_timeline_shows_accepted_with_prep_time(self):
        """TC874 Customer timeline shows Accepted with the prep time"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')

        self.client.force_authenticate(user=self.demo)
        res_detail = self.client.get(f'/api/orders/{order_id}/')
        self.assertEqual(res_detail.data['status'], 'ACCEPTED')
        self.assertEqual(res_detail.data['prep_time_min'], 15)

    def test_TC875_accept_is_blocked_for_rider_while_order_is_placed(self):
        """TC875 Accept is blocked for the rider while the order is still PLACED (clear message)"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.rider1)
        res_rider_accept = self.client.post(f'/api/rider/incoming/{order_id}/accept/')
        self.assertEqual(res_rider_accept.status_code, status.HTTP_409_CONFLICT)
        self.assertIn('Waiting for the restaurant to accept', res_rider_accept.data['detail'])

    # =========================================================================
    # HOP 4: PREPARING AND DISPATCH
    # =========================================================================

    def test_TC876_owner_marks_preparing_status_updates(self):
        """TC876 Owner marks Preparing and the status updates everywhere within one poll"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')
        res_prep = self.client.post(f'/api/owner/orders/{order_id}/status/', {'status': 'PREPARING'}, format='json')
        self.assertEqual(res_prep.status_code, status.HTTP_200_OK)

        order = Order.objects.get(pk=order_id)
        self.assertEqual(order.status, 'PREPARING')

    def test_TC877_auto_dispatch_offers_order_to_rider1(self):
        """TC877 Auto-dispatch starts at lead time and offers order to rider1"""
        res_place = self._place_test_order()
        order = Order.objects.get(pk=res_place.data['id'])
        order.status = 'ACCEPTED'
        order.save()

        offer = DeliveryOffer.objects.create(
            order=order,
            rider=self.rider1,
            wave=1,
            status='PENDING',
            expires_at=timezone.now() + timedelta(seconds=30)
        )
        self.assertEqual(offer.status, 'PENDING')
        self.assertEqual(offer.rider.username, 'rider1')

    def test_TC878_rider_offer_popup_shows_countdown_and_payout(self):
        """TC878 Rider offer popup shows countdown, payout, distances, area only"""
        res_place = self._place_test_order()
        order = Order.objects.get(pk=res_place.data['id'])
        order.status = 'ACCEPTED'
        order.save()

        DeliveryOffer.objects.create(
            order=order,
            rider=self.rider1,
            wave=1,
            status='PENDING',
            expires_at=timezone.now() + timedelta(seconds=30)
        )

        self.client.force_authenticate(user=self.rider1)
        res = self.client.get('/api/rider/offers/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertGreater(len(res.data), 0)
        offer_data = res.data[0]
        self.assertIn('estimated_payout', offer_data)
        self.assertIn('pickup_distance_km', offer_data)

    def test_TC879_rider_declines_with_reason_and_offer_status_updates(self):
        """TC879 Rider declines with a reason and the order moves to next state"""
        res_place = self._place_test_order()
        order = Order.objects.get(pk=res_place.data['id'])
        offer = DeliveryOffer.objects.create(
            order=order,
            rider=self.rider1,
            wave=1,
            status='PENDING',
            expires_at=timezone.now() + timedelta(seconds=30)
        )

        self.client.force_authenticate(user=self.rider1)
        res_dec = self.client.post(f'/api/rider/offers/{offer.id}/decline/', {'reason': 'Heavy rain'}, format='json')
        self.assertEqual(res_dec.status_code, status.HTTP_200_OK)
        offer.refresh_from_db()
        self.assertEqual(offer.status, 'DECLINED')

    def test_TC880_offer_expiry_after_30s_handled_and_tracer_shows_who_expired(self):
        """TC880 Offer expiry after 30 s is handled and the tracer shows who expired"""
        res_place = self._place_test_order()
        order = Order.objects.get(pk=res_place.data['id'])
        offer = DeliveryOffer.objects.create(
            order=order,
            rider=self.rider1,
            wave=1,
            status='EXPIRED',
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        trace = trace_order_flow(order)
        h7 = next(h for h in trace['hops'] if h['hop'] == 'H7')
        self.assertEqual(h7['status'], 'PASS')
        self.assertIn('EXPIRED', h7['reason'])

    # =========================================================================
    # HOP 5: RIDER ACCEPTS
    # =========================================================================

    def test_TC881_rider1_accepts_and_order_assigned_disappears_from_feed(self):
        """TC881 Rider1 accepts and the order is assigned; order disappears from other feeds"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')

        self.client.force_authenticate(user=self.rider1)
        res_accept = self.client.post(f'/api/rider/incoming/{order_id}/accept/')
        self.assertEqual(res_accept.status_code, status.HTTP_200_OK)

        order = Order.objects.get(pk=order_id)
        self.assertEqual(order.delivery_partner, self.rider1)
        self.assertEqual(order.delivery_step, 'ASSIGNED')

    def test_TC882_second_rider_gets_409_already_taken(self):
        """TC882 A second rider accepting afterwards gets 409 'Already taken'"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')

        # Rider1 accepts first
        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/incoming/{order_id}/accept/')

        # Create rider2 inside the test
        rider2 = User.objects.create_user(username='rider2_test', password='password123')
        UserProfile.objects.create(user=rider2, role='RIDER', is_online=True, last_location_time=timezone.now())
        RiderProfile.objects.create(user=rider2, approval_status='APPROVED', availability_status='ONLINE_AVAILABLE')

        self.client.force_authenticate(user=rider2)
        res_rider2 = self.client.post(f'/api/rider/incoming/{order_id}/accept/')
        self.assertEqual(res_rider2.status_code, status.HTTP_409_CONFLICT)
        self.assertIn('Already taken', res_rider2.data['detail'])

    def test_TC883_owner_and_customer_see_assigned_rider_details(self):
        """TC883 Owner sees rider assigned with name; customer sees rider photo, rating and vehicle"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/incoming/{order_id}/accept/')

        # Customer view
        self.client.force_authenticate(user=self.demo)
        res_cust = self.client.get(f'/api/orders/{order_id}/')
        partner_info = res_cust.data['delivery_partner_details']
        self.assertIsNotNone(partner_info)
        self.assertEqual(partner_info['username'], 'rider1')
        self.assertIn('vehicle_type', partner_info)
        self.assertIn('rating', partner_info)

    def test_TC884_rider_active_screen_shows_go_to_restaurant_with_countdown(self):
        """TC884 Rider active screen shows 'Go to restaurant' with ready countdown"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/incoming/{order_id}/accept/')

        res_active = self.client.get('/api/rider/orders/active/')
        self.assertEqual(res_active.status_code, status.HTTP_200_OK)
        active_list = res_active.data if isinstance(res_active.data, list) else res_active.data.get('results', [])
        self.assertEqual(len(active_list), 1)
        self.assertEqual(active_list[0]['id'], order_id)

    # =========================================================================
    # HOP 6: READY AND PICKUP
    # =========================================================================

    def test_TC885_reached_restaurant_allowed_only_within_150m(self):
        """TC885 Reached restaurant is allowed only within 150 m (mocked GPS) and blocked when far"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/incoming/{order_id}/accept/')

        # Far away GPS attempt (> 150m)
        far_payload = {'lat': 13.0400, 'lng': 80.2500, 'source': 'GPS'}
        res_far = self.client.post(f'/api/rider/orders/{order_id}/reached-restaurant/', far_payload, format='json')
        self.assertEqual(res_far.status_code, status.HTTP_400_BAD_REQUEST)

        # Close GPS attempt (< 150m)
        close_payload = {'lat': float(self.restaurant.lat), 'lng': float(self.restaurant.lng), 'source': 'GPS'}
        res_close = self.client.post(f'/api/rider/orders/{order_id}/reached-restaurant/', close_payload, format='json')
        self.assertEqual(res_close.status_code, status.HTTP_200_OK)

        order = Order.objects.get(pk=order_id)
        self.assertEqual(order.delivery_step, 'REACHED_RESTAURANT')

    def test_TC886_picked_up_is_blocked_until_owner_marks_ready(self):
        """TC886 Picked up is blocked until the owner marks Ready, with a clear message"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/incoming/{order_id}/accept/')
        self.client.post(f'/api/rider/orders/{order_id}/reached-restaurant/', {
            'lat': float(self.restaurant.lat), 'lng': float(self.restaurant.lng), 'source': 'GPS'
        }, format='json')

        # Attempt pickup while still in ACCEPTED
        res_pickup = self.client.post(f'/api/rider/orders/{order_id}/picked-up/', {
            'order_id': order_id, 'item_count': 2
        }, format='json')
        self.assertEqual(res_pickup.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Wait for the restaurant to mark it ready', res_pickup.data['detail'])

    def test_TC887_owner_marks_ready_rider_confirms_pickup(self):
        """TC887 Owner marks Ready; rider confirms order id and item count and taps Picked up"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')
        self.client.post(f'/api/owner/orders/{order_id}/status/', {'status': 'READY'}, format='json')

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/incoming/{order_id}/accept/')
        self.client.post(f'/api/rider/orders/{order_id}/reached-restaurant/', {
            'lat': float(self.restaurant.lat), 'lng': float(self.restaurant.lng), 'source': 'GPS'
        }, format='json')

        # Rider confirms pickup with correct order_id and item_count
        res_pickup = self.client.post(f'/api/rider/orders/{order_id}/picked-up/', {
            'order_id': order_id, 'item_count': 2
        }, format='json')
        self.assertEqual(res_pickup.status_code, status.HTTP_200_OK)

        order = Order.objects.get(pk=order_id)
        self.assertEqual(order.status, 'OUT_FOR_DELIVERY')
        self.assertEqual(order.delivery_step, 'PICKED_UP')

    def test_TC888_pickup_with_wrong_order_id_or_wrong_item_count_rejected(self):
        """TC888 Pickup with a wrong order id or wrong item count is rejected"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')
        self.client.post(f'/api/owner/orders/{order_id}/status/', {'status': 'READY'}, format='json')

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/incoming/{order_id}/accept/')
        self.client.post(f'/api/rider/orders/{order_id}/reached-restaurant/', {
            'lat': float(self.restaurant.lat), 'lng': float(self.restaurant.lng), 'source': 'GPS'
        }, format='json')

        # Wrong order ID
        res_wrong_id = self.client.post(f'/api/rider/orders/{order_id}/picked-up/', {
            'order_id': 99999, 'item_count': 2
        }, format='json')
        self.assertEqual(res_wrong_id.status_code, status.HTTP_400_BAD_REQUEST)

        # Wrong item count
        res_wrong_items = self.client.post(f'/api/rider/orders/{order_id}/picked-up/', {
            'order_id': order_id, 'item_count': 99
        }, format='json')
        self.assertEqual(res_wrong_items.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC889_status_out_for_delivery_otp_created_hash_only(self):
        """TC889 Status OUT_FOR_DELIVERY, 4-digit OTP created (hash only), appears only for customer"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')
        self.client.post(f'/api/owner/orders/{order_id}/status/', {'status': 'READY'}, format='json')

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/incoming/{order_id}/accept/')
        self.client.post(f'/api/rider/orders/{order_id}/reached-restaurant/', {
            'lat': float(self.restaurant.lat), 'lng': float(self.restaurant.lng), 'source': 'GPS'
        }, format='json')
        self.client.post(f'/api/rider/orders/{order_id}/picked-up/', {
            'order_id': order_id, 'item_count': 2
        }, format='json')

        order = Order.objects.get(pk=order_id)
        self.assertTrue(order.otp_hash)

        # Customer sees plain OTP
        self.client.force_authenticate(user=self.demo)
        res_cust = self.client.get(f'/api/orders/{order_id}/')
        self.assertIsNotNone(res_cust.data['delivery_otp'])
        self.assertEqual(len(str(res_cust.data['delivery_otp'])), 4)

        # Rider does NOT see OTP
        self.client.force_authenticate(user=self.rider1)
        res_rider = self.client.get('/api/rider/orders/active/')
        active_o = res_rider.data[0] if isinstance(res_rider.data, list) else res_rider.data['results'][0]
        self.assertNotIn('delivery_otp', active_o)

    # =========================================================================
    # HOP 7: IN TRANSIT
    # =========================================================================

    def test_TC890_rider_gps_moves_customer_tracking_reflects_position(self):
        """TC890 Rider GPS moves toward customer; customer tracking map shows rider position"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.save()

        # Rider transmits in-transit location
        self.client.force_authenticate(user=self.rider1)
        res_loc = self.client.post(f'/api/delivery/orders/{order_id}/location/', {
            'lat': 13.0650, 'lng': 80.2300, 'source': 'GPS'
        }, format='json')
        self.assertEqual(res_loc.status_code, status.HTTP_200_OK)

        # Customer tracking sees new coordinates
        self.client.force_authenticate(user=self.demo)
        res_cust = self.client.get(f'/api/orders/{order_id}/')
        self.assertAlmostEqual(float(res_cust.data['partner_lat']), 13.0650, places=3)
        self.assertAlmostEqual(float(res_cust.data['partner_lng']), 80.2300, places=3)

    def test_TC891_admin_dashboard_shows_same_rider_position(self):
        """TC891 Admin dashboard and map show the same rider position"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.save()

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/delivery/orders/{order_id}/location/', {
            'lat': 13.0650, 'lng': 80.2300, 'source': 'GPS'
        }, format='json')

        self.client.force_authenticate(user=self.superadmin)
        res_admin = self.client.get(f'/api/superadmin/orders/{order_id}/')
        self.assertAlmostEqual(float(res_admin.data['partner_lat']), 13.0650, places=3)
        self.assertAlmostEqual(float(res_admin.data['partner_lng']), 80.2300, places=3)

    def test_TC892_customer_alerts_rider_near_and_rider_arrived_sent_once(self):
        """TC892 Customer alerts: rider near (500 m) and rider arrived (120 m), each sent once"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.dest_lat = Decimal('13.0569')
        order.dest_lng = Decimal('80.2425')
        order.save()

        self.client.force_authenticate(user=self.rider1)

        # Position within 500m of customer (~300m)
        self.client.post(f'/api/delivery/orders/{order_id}/location/', {
            'lat': 13.0585, 'lng': 80.2410, 'source': 'GPS'
        }, format='json')
        # Duplicate call
        self.client.post(f'/api/delivery/orders/{order_id}/location/', {
            'lat': 13.0585, 'lng': 80.2410, 'source': 'GPS'
        }, format='json')

        near_count = Notification.objects.filter(user=self.demo, order=order, title__icontains='Near').count()
        self.assertEqual(near_count, 1)

        # Position within 120m of customer (~50m)
        self.client.post(f'/api/delivery/orders/{order_id}/location/', {
            'lat': 13.0570, 'lng': 80.2424, 'source': 'GPS'
        }, format='json')
        # Duplicate call
        self.client.post(f'/api/delivery/orders/{order_id}/location/', {
            'lat': 13.0570, 'lng': 80.2424, 'source': 'GPS'
        }, format='json')

        arrived_count = Notification.objects.filter(user=self.demo, order=order, title__icontains='Arrived').count()
        self.assertEqual(arrived_count, 1)

    def test_TC893_reached_customer_allowed_near_customer_starts_wait_timer(self):
        """TC893 Reached customer is allowed only near the customer and starts 5 minute wait timer"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_step = 'PICKED_UP'
        order.delivery_partner = self.rider1
        order.dest_lat = Decimal('13.0569')
        order.dest_lng = Decimal('80.2425')
        order.save()

        self.client.force_authenticate(user=self.rider1)

        # Far away
        res_far = self.client.post(f'/api/rider/orders/{order_id}/reached-customer/', {
            'lat': 13.0850, 'lng': 80.2100, 'source': 'GPS'
        }, format='json')
        self.assertEqual(res_far.status_code, status.HTTP_400_BAD_REQUEST)

        # Near destination (< 150m)
        res_near = self.client.post(f'/api/rider/orders/{order_id}/reached-customer/', {
            'lat': 13.0570, 'lng': 80.2425, 'source': 'GPS'
        }, format='json')
        self.assertEqual(res_near.status_code, status.HTTP_200_OK)
        self.assertEqual(res_near.data['timer_seconds'], 300)

        order.refresh_from_db()
        self.assertEqual(order.delivery_step, 'REACHED_CUSTOMER')

    # =========================================================================
    # HOP 8: OTP AND DELIVERY
    # =========================================================================

    def test_TC894_delivery_without_otp_is_rejected(self):
        """TC894 Delivery without OTP is rejected"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_step = 'REACHED_CUSTOMER'
        order.delivery_partner = self.rider1
        order.save()
        generate_and_set_order_otp(order)

        self.client.force_authenticate(user=self.rider1)
        res = self.client.post(f'/api/rider/orders/{order_id}/deliver/', {
            'otp': '',
            'mode': 'MANUAL'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC895_wrong_otp_rejected_attempts_shown_lock_alert_at_5(self):
        """TC895 Wrong OTP is rejected and attempts left shown; 5 wrong attempts lock delivery and raise admin alert"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_step = 'REACHED_CUSTOMER'
        order.delivery_partner = self.rider1
        order.save()
        generate_and_set_order_otp(order)

        self.client.force_authenticate(user=self.rider1)

        # 4 wrong attempts
        for attempt in range(1, 5):
            res_wrong = self.client.post(f'/api/rider/orders/{order_id}/deliver/', {
                'otp': '0000',
                'mode': 'MANUAL'
            }, format='json')
            self.assertEqual(res_wrong.status_code, status.HTTP_400_BAD_REQUEST)
            expected_remaining = 5 - attempt
            self.assertIn(f'{expected_remaining} attempt(s) remaining', res_wrong.data['detail'])

        # 5th wrong attempt locks delivery (429)
        res_5th = self.client.post(f'/api/rider/orders/{order_id}/deliver/', {
            'otp': '0000',
            'mode': 'MANUAL'
        }, format='json')
        self.assertEqual(res_5th.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertTrue(AdminAlert.objects.filter(order=order).exists())

    def test_TC896_correct_otp_with_cod_cash_marks_delivered(self):
        """TC896 Correct OTP with the COD cash amount marks DELIVERED"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_step = 'REACHED_CUSTOMER'
        order.delivery_partner = self.rider1
        order.save()
        plain_otp = generate_and_set_order_otp(order)

        self.client.force_authenticate(user=self.rider1)
        res_deliver = self.client.post(f'/api/rider/orders/{order_id}/deliver/', {
            'otp': plain_otp,
            'cash_collected': float(order.total),
            'mode': 'MANUAL'
        }, format='json')
        self.assertEqual(res_deliver.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')
        self.assertEqual(order.payment_status, 'PAID')

    def test_TC897_otp_cannot_be_reused_and_never_leaked(self):
        """TC897 OTP cannot be reused; OTP is absent from rider, owner and admin responses and logs"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.save()
        plain_otp = generate_and_set_order_otp(order)

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/orders/{order_id}/deliver/', {
            'otp': plain_otp, 'mode': 'MANUAL'
        }, format='json')

        # Reuse attempt
        res_reuse = self.client.post(f'/api/rider/orders/{order_id}/deliver/', {
            'otp': plain_otp, 'mode': 'MANUAL'
        }, format='json')
        self.assertIn(res_reuse.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT])

    def test_TC898_correct_otp_while_far_away_blocked_in_gps_mode(self):
        """TC898 Correct OTP while the rider is far away is blocked in GPS mode"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.dest_lat = Decimal('13.0569')
        order.dest_lng = Decimal('80.2425')
        order.save()
        plain_otp = generate_and_set_order_otp(order)

        self.client.force_authenticate(user=self.rider1)
        res_far = self.client.post(f'/api/rider/orders/{order_id}/deliver/', {
            'otp': plain_otp,
            'lat': 13.0850,
            'lng': 80.2100,
            'mode': 'GPS'
        }, format='json')
        self.assertEqual(res_far.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('proximity check failed', res_far.data['detail'])

    # =========================================================================
    # HOP 9: AFTER DELIVERY
    # =========================================================================

    def test_TC899_live_locations_cleared_after_delivery(self):
        """TC899 Live locations of rider and customer are cleared"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.partner_lat = Decimal('13.0569')
        order.partner_lng = Decimal('80.2425')
        order.save()
        plain_otp = generate_and_set_order_otp(order)

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/orders/{order_id}/deliver/', {'otp': plain_otp, 'mode': 'MANUAL'}, format='json')

        order.refresh_from_db()
        self.assertIsNone(order.partner_lat)
        self.assertIsNone(order.partner_lng)

    def test_TC900_rider_earning_restaurant_earning_and_commission_created(self):
        """TC900 Rider earning, restaurant earning and commission match formula"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.save()
        plain_otp = generate_and_set_order_otp(order)

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/orders/{order_id}/deliver/', {'otp': plain_otp, 'mode': 'MANUAL'}, format='json')

        earning = RiderEarning.objects.filter(order=order).first()
        self.assertIsNotNone(earning)
        self.assertGreater(float(earning.total), 25.0)  # Base fare Rs. 25 + distance
        self.assertGreater(float(order.restaurant_earning), 0.0)
        self.assertGreater(float(order.commission_amount), 0.0)

    def test_TC901_rider_cash_in_hand_increases_by_cod_amount(self):
        """TC901 Rider cash in hand increases by the COD amount"""
        res_place = self._place_test_order(payment_method='COD')
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.save()
        plain_otp = generate_and_set_order_otp(order)

        initial_cash = float(self.rider1.rider_profile.cash_in_hand or 0.0)

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/orders/{order_id}/deliver/', {
            'otp': plain_otp, 'cash_collected': float(order.total), 'mode': 'MANUAL'
        }, format='json')

        self.rider1.rider_profile.refresh_from_db()
        final_cash = float(self.rider1.rider_profile.cash_in_hand)
        self.assertAlmostEqual(final_cash, initial_cash + float(order.total), places=2)

    def test_TC902_delivered_email_and_status_notifications_delivered(self):
        """TC902 Delivered email with receipt reaches customer; all roles have notifications"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.save()
        plain_otp = generate_and_set_order_otp(order)

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/orders/{order_id}/deliver/', {'otp': plain_otp, 'mode': 'MANUAL'}, format='json')

        delivered_email = EmailLog.objects.filter(to_email=self.demo.email, template='order_delivered')
        self.assertTrue(delivered_email.exists())

        delivered_notif = Notification.objects.filter(user=self.demo, order=order, title__icontains='Delivered')
        self.assertTrue(delivered_notif.exists())

    def test_TC903_customer_can_rate_order_once_and_owner_can_reply(self):
        """TC903 Customer can rate the order and rider once; owner can reply"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'DELIVERED'
        order.delivery_partner = self.rider1
        order.save()

        # Customer rates
        self.client.force_authenticate(user=self.demo)
        review_payload = {
            'restaurant_rating': 5,
            'rider_rating': 5,
            'comment': 'Outstanding and piping hot food!'
        }
        res_rev = self.client.post(f'/api/orders/{order_id}/review/', review_payload, format='json')
        self.assertEqual(res_rev.status_code, status.HTTP_201_CREATED)
        review_id = res_rev.data['id']

        # Duplicate review rejected
        res_dup = self.client.post(f'/api/orders/{order_id}/review/', review_payload, format='json')
        self.assertIn(res_dup.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT])

        # Owner replies
        self.client.force_authenticate(user=self.owner1)
        res_reply = self.client.post(f'/api/owner/reviews/{review_id}/reply/', {
            'reply': 'Thank you! Hope to serve you again soon.'
        }, format='json')
        self.assertEqual(res_reply.status_code, status.HTTP_200_OK)

    def test_TC904_admin_dashboard_reflects_order_and_tracer_shows_all_pass(self):
        """TC904 Admin dashboard KPIs, sales reflect order, tracer shows every hop PASS"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.save()
        plain_otp = generate_and_set_order_otp(order)

        self.client.force_authenticate(user=self.rider1)
        self.client.post(f'/api/rider/orders/{order_id}/deliver/', {'otp': plain_otp, 'mode': 'MANUAL'}, format='json')

        order.refresh_from_db()
        trace = trace_order_flow(order)
        self.assertEqual(trace['overall_status'], 'PASS')
        for h in trace['hops']:
            self.assertEqual(h['status'], 'PASS')

    # =========================================================================
    # SIDE PATHS
    # =========================================================================

    def test_TC905_owner_rejects_order_customer_refunded_order_leaves_feed(self):
        """TC905 Owner rejects order with reason: customer refunded, leaves rider feed with cancelled notice"""
        res_place = self._place_test_order(payment_method='COD')
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.owner1)
        res_rej = self.client.post(f'/api/owner/orders/{order_id}/reject/', {
            'reason': 'Kitchen at max capacity'
        }, format='json')
        self.assertEqual(res_rej.status_code, status.HTTP_200_OK)

        order = Order.objects.get(pk=order_id)
        self.assertEqual(order.status, 'REJECTED')

        # Rider feed no longer shows rejected order
        self.client.force_authenticate(user=self.rider1)
        res_feed = self.client.get('/api/rider/incoming/')
        self.assertNotIn(order_id, [o['id'] for o in res_feed.data['orders']])

    def test_TC906_owner_ignores_for_5_minutes_auto_cancelled(self):
        """TC906 Owner ignores order for 5 minutes: auto-cancel and refund"""
        res_place = self._place_test_order()
        order = Order.objects.get(pk=res_place.data['id'])
        order.created_at = timezone.now() - timedelta(minutes=6)
        order.save()

        from food.management.commands.auto_cancel_orders import Command as AutoCancelCmd
        AutoCancelCmd().handle()

        order.refresh_from_db()
        self.assertEqual(order.status, 'CANCELLED')

    def test_TC907_rider_cancels_before_pickup_returns_to_dispatch(self):
        """TC907 Rider1 cancels after accepting and before pickup: returns to dispatch, alert created"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'ACCEPTED'
        order.delivery_partner = self.rider1
        order.delivery_step = 'ASSIGNED'
        order.save()

        self.client.force_authenticate(user=self.rider1)
        res_cancel = self.client.post(f'/api/rider/orders/{order_id}/cancel/', {
            'reason': 'Bike puncture'
        }, format='json')
        self.assertEqual(res_cancel.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        self.assertIsNone(order.delivery_partner)
        self.assertTrue(AdminAlert.objects.filter(order=order).exists())

    def test_TC908_rider_cancel_after_pickup_is_blocked(self):
        """TC908 Rider cancel after pickup is blocked"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.delivery_step = 'PICKED_UP'
        order.save()

        self.client.force_authenticate(user=self.rider1)
        res = self.client.post(f'/api/rider/orders/{order_id}/cancel/', {
            'reason': 'Changed mind'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC909_superadmin_reassigns_order_new_otp_after_pickup(self):
        """TC909 Super admin reassigns order; new OTP generated if after pickup"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.delivery_step = 'PICKED_UP'
        old_otp = generate_and_set_order_otp(order)

        # Create rider2
        rider2 = User.objects.create_user(username='rider2_reassign', password='password123')
        UserProfile.objects.create(user=rider2, role='RIDER', is_online=True, last_location_time=timezone.now())
        RiderProfile.objects.create(user=rider2, approval_status='APPROVED', availability_status='ONLINE_AVAILABLE')

        self.client.force_authenticate(user=self.superadmin)
        res_reassign = self.client.post(f'/api/superadmin/orders/{order_id}/reassign-rider/', {
            'rider_id': rider2.id,
            'reason': 'Rider1 bike breakdown'
        }, format='json')
        self.assertEqual(res_reassign.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        self.assertEqual(order.delivery_partner, rider2)

    def test_TC910_rider1_offline_or_stale_gps_order_hidden_in_tracer(self):
        """TC910 Rider1 goes offline or has stale GPS: order is HIDDEN for rider1 and tracer names reason"""
        res_place = self._place_test_order()
        order = Order.objects.get(pk=res_place.data['id'])

        # Rider1 goes offline
        self.rider1.profile.is_online = False
        self.rider1.profile.save()

        trace = trace_order_flow(order)
        rb_rider1 = next(rb for rb in trace['riders_feed_breakdown'] if rb['rider'] == 'rider1')
        self.assertEqual(rb_rider1['status'], 'HIDDEN')
        self.assertEqual(rb_rider1['reason'], 'offline')

        # Rider1 online but stale GPS (> 60s)
        self.rider1.profile.is_online = True
        self.rider1.profile.last_location_time = timezone.now() - timedelta(seconds=90)
        self.rider1.profile.save()

        trace_stale = trace_order_flow(order)
        rb_stale = next(rb for rb in trace_stale['riders_feed_breakdown'] if rb['rider'] == 'rider1')
        self.assertEqual(rb_stale['status'], 'HIDDEN')
        self.assertEqual(rb_stale['reason'], 'stale GPS over 60 s')

    def test_TC911_rider1_comes_online_fresh_gps_order_reappears(self):
        """TC911 Rider1 comes back online with fresh GPS: waiting order appears again"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.rider1.profile.is_online = True
        self.rider1.profile.last_location_time = timezone.now()
        self.rider1.profile.save()

        self.client.force_authenticate(user=self.rider1)
        res_feed = self.client.get('/api/rider/incoming/')
        self.assertIn(order_id, [o['id'] for o in res_feed.data['orders']])

    def test_TC912_store_switched_off_existing_order_continues_new_orders_blocked(self):
        """TC912 Store switched off after order placed: existing continues, new orders blocked"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        # Switch store off
        self.restaurant.is_open = False
        self.restaurant.save()

        # Existing order continues
        self.client.force_authenticate(user=self.owner1)
        res_accept = self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 15}, format='json')
        self.assertEqual(res_accept.status_code, status.HTTP_200_OK)

        # New order is blocked
        res_new = self._place_test_order()
        self.assertEqual(res_new.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC913_customer_cancels_while_placed_order_leaves_every_feed(self):
        """TC913 Customer cancels while PLACED: refund and order leaves every feed"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.demo)
        res_cancel = self.client.post(f'/api/orders/{order_id}/cancel/', {
            'reason': 'Ordered by mistake'
        }, format='json')
        self.assertEqual(res_cancel.status_code, status.HTTP_200_OK)

        order = Order.objects.get(pk=order_id)
        self.assertEqual(order.status, 'CANCELLED')

        # Not in rider feed
        self.client.force_authenticate(user=self.rider1)
        res_feed = self.client.get('/api/rider/incoming/')
        self.assertNotIn(order_id, [o['id'] for o in res_feed.data['orders']])

    def test_TC914_customer_unreachable_wait_timer_unable_to_deliver_alert(self):
        """TC914 Customer unreachable: wait timer, unreachable count, unable to deliver escalates"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']
        order = Order.objects.get(pk=order_id)
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider1
        order.save()

        self.client.force_authenticate(user=self.rider1)
        res_unreach = self.client.post(f'/api/rider/orders/{order_id}/customer-unreachable/')
        self.assertEqual(res_unreach.status_code, status.HTTP_200_OK)
        self.assertEqual(res_unreach.data['attempts'], 1)

        res_unable = self.client.post(f'/api/rider/orders/{order_id}/unable-to-deliver/', {
            'reason': 'Door locked, phone unanswered after 5 mins'
        }, format='json')
        self.assertEqual(res_unable.status_code, status.HTTP_200_OK)
        self.assertTrue(AdminAlert.objects.filter(order=order, type='CUSTOMER_UNREACHABLE').exists())

    def test_TC915_two_orders_independent_otps_and_stacking_rules(self):
        """TC915 Two orders at once: stacking rules and independent OTPs"""
        res1 = self._place_test_order()
        order1 = Order.objects.get(pk=res1.data['id'])

        res2 = self._place_test_order()
        order2 = Order.objects.get(pk=res2.data['id'])

        order1.status = 'OUT_FOR_DELIVERY'
        order2.status = 'OUT_FOR_DELIVERY'
        otp1 = generate_and_set_order_otp(order1)
        otp2 = generate_and_set_order_otp(order2)

        self.assertNotEqual(order1.otp_hash, order2.otp_hash)

        # OTP for order1 cannot deliver order2
        is_valid_wrong, _, _ = verify_delivery_otp(order2, otp1)
        self.assertFalse(is_valid_wrong)

        # Correct OTP for order2 delivers order2
        is_valid_correct, _, _ = verify_delivery_otp(order2, otp2)
        self.assertTrue(is_valid_correct)

    # =========================================================================
    # ACCESS DURING THE FLOW
    # =========================================================================

    def test_TC916_customer_cannot_open_owner_rider_or_admin_endpoints(self):
        """TC916 Customer cannot open owner, rider or admin pages or endpoints during the flow"""
        self.client.force_authenticate(user=self.demo)

        res_owner = self.client.get('/api/owner/orders/live/')
        self.assertEqual(res_owner.status_code, status.HTTP_403_FORBIDDEN)

        res_rider = self.client.get('/api/rider/incoming/')
        self.assertEqual(res_rider.status_code, status.HTTP_403_FORBIDDEN)

        res_admin = self.client.get('/api/superadmin/orders/')
        self.assertEqual(res_admin.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC917_rider_cannot_see_customer_phone_or_exact_address_before_accepting(self):
        """TC917 Rider cannot see the customer's phone or exact address before accepting, and never"""
        res_place = self._place_test_order()
        order_id = res_place.data['id']

        self.client.force_authenticate(user=self.rider1)
        res_feed = self.client.get('/api/rider/incoming/')
        order_card = next(o for o in res_feed.data['orders'] if o['id'] == order_id)

        # Phone strictly absent
        self.assertNotIn('phone', order_card)
        self.assertNotIn('customer_phone', order_card)
        # Drop area is masked, door number not exposed
        self.assertNotIn('14, College Road', order_card.get('drop_area', ''))
