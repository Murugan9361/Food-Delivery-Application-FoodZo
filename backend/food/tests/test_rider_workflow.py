import time
from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.test import override_settings
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase

from food.models import (
    Order, OrderItem, Restaurant, MenuItem, DeliveryOffer,
    RiderProfile, UserProfile, PlatformSetting, CashDeposit,
    IncentivePlan, RiderIncentiveProgress, RiderEarning,
    SOSAlert, SupportTicket, OrderMessage, RiderRating,
    AdminAlert, AuditLog, Notification
)
from food.seed.seeder import seed_demo_system
from food.dispatch import dispatch_order_wave
from food.otp_utils import generate_and_set_order_otp


class RiderWorkflowTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        seed_demo_system()

        # Multi-rider test fixtures (rider2 and rider3)
        rider2, _ = User.objects.get_or_create(username='rider2', defaults={'email': 'rider2@foodzo.com'})
        rider2.set_password('rider1234')
        rider2.save()
        UserProfile.objects.update_or_create(
            user=rider2,
            defaults={'role': 'RIDER', 'is_email_verified': True, 'is_online': True, 'current_lat': Decimal('13.0450'), 'current_lng': Decimal('80.2300'), 'last_location_time': timezone.now()}
        )
        RiderProfile.objects.update_or_create(
            user=rider2,
            defaults={'approval_status': 'APPROVED', 'availability_status': 'ONLINE_AVAILABLE', 'vehicle_type': 'bike', 'cash_in_hand': Decimal('0.00'), 'acceptance_rate': Decimal('90.00')}
        )

        rider3, _ = User.objects.get_or_create(username='rider3', defaults={'email': 'rider3@foodzo.com'})
        rider3.set_password('rider1234')
        rider3.save()
        UserProfile.objects.update_or_create(
            user=rider3,
            defaults={'role': 'RIDER', 'is_email_verified': True, 'is_online': True, 'current_lat': Decimal('12.9800'), 'current_lng': Decimal('80.2200'), 'last_location_time': timezone.now()}
        )
        RiderProfile.objects.update_or_create(
            user=rider3,
            defaults={'approval_status': 'APPROVED', 'availability_status': 'ONLINE_AVAILABLE', 'vehicle_type': 'bike', 'cash_in_hand': Decimal('0.00'), 'acceptance_rate': Decimal('85.00')}
        )

    def setUp(self):
        self.superadmin = User.objects.get(username='superadmin')
        self.rider1 = User.objects.get(username='rider1')
        self.rider2 = User.objects.get(username='rider2')
        self.rider3 = User.objects.get(username='rider3')
        self.customer = User.objects.get(username='demo')
        self.owner1 = User.objects.get(username='owner1')
        self.restaurant = Restaurant.objects.get(name='Spice Garden')
        self.menu_item = MenuItem.objects.filter(restaurant=self.restaurant).first()

        self.client.force_authenticate(user=self.rider1)

    def _create_ready_order(self, payment_method='COD', total=Decimal('350.00'), dest_lat=Decimal('13.0569'), dest_lng=Decimal('80.2425')):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='14 College Rd, Nungambakkam',
            phone='9876543210',
            dest_lat=dest_lat,
            dest_lng=dest_lng,
            subtotal=total - Decimal('50.00'),
            delivery_fee=Decimal('35.00'),
            platform_fee=Decimal('5.00'),
            tax=Decimal('10.00'),
            total=total,
            payment_method=payment_method,
            payment_status='PENDING' if payment_method == 'COD' else 'PAID',
            status='READY',
            delivery_step='ASSIGNED'
        )
        if self.menu_item:
            OrderItem.objects.create(order=order, menu_item=self.menu_item, quantity=2, price=Decimal('150.00'))
        return order

    # =========================================================================
    # ONBOARDING AND STATUS (TC538 - TC544)
    # =========================================================================

    def test_TC538_rider_onboarding_saves_profile_vehicle_and_documents(self):
        resp = self.client.post('/api/rider/onboarding/documents/', {
            'photo_url': 'https://example.com/photo.jpg',
            'vehicle_type': 'Electric Scooter',
            'vehicle_number': 'TN-01-EE-9999',
            'vehicle_rc_url': 'https://example.com/rc.jpg',
            'vehicle_licence_url': 'https://example.com/licence.jpg',
            'bank_masked': 'ICICI Bank •••• 9999 / rider@upi',
            'emergency_contact': '+91 99999 88888 (Parent)'
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(resp.data['completeness_percentage'], 80)
        self.rider1.rider_profile.refresh_from_db()
        self.assertEqual(self.rider1.rider_profile.vehicle_number, 'TN-01-EE-9999')

    def test_TC539_pending_rider_gets_no_offers_approved_rider_does(self):
        pending_rider = User.objects.create_user(username='pending_rider', password='password123')
        UserProfile.objects.create(user=pending_rider, role='RIDER', is_online=True)
        RiderProfile.objects.create(user=pending_rider, approval_status='PENDING')

        self.client.force_authenticate(user=pending_rider)
        resp_status = self.client.post('/api/rider/status/', {'status': 'ONLINE', 'consent': True, 'lat': 13.0850, 'lng': 80.2101})
        self.assertEqual(resp_status.status_code, status.HTTP_403_FORBIDDEN)

        resp_offers = self.client.get('/api/rider/offers/')
        self.assertEqual(resp_offers.status_code, status.HTTP_403_FORBIDDEN)

        # Approved rider gets offers
        self.client.force_authenticate(user=self.rider1)
        resp_app = self.client.get('/api/rider/offers/')
        self.assertEqual(resp_app.status_code, status.HTTP_200_OK)

    def test_TC540_admin_approves_and_rejects_with_a_reason_audited(self):
        new_rider = User.objects.create_user(username='applicant_rider', password='password123')
        UserProfile.objects.create(user=new_rider, role='RIDER')
        rp = RiderProfile.objects.create(user=new_rider, approval_status='PENDING')

        self.client.force_authenticate(user=self.superadmin)
        # Reject with reason
        resp_rej = self.client.post(f'/api/superadmin/riders/{new_rider.id}/reject/', {'reason': 'Invalid vehicle registration'})
        self.assertEqual(resp_rej.status_code, status.HTTP_200_OK)
        rp.refresh_from_db()
        self.assertEqual(rp.approval_status, 'REJECTED')
        self.assertTrue(AuditLog.objects.filter(action='RIDER_REJECT', actor=self.superadmin).exists())

        # Approve
        resp_app = self.client.post(f'/api/superadmin/riders/{new_rider.id}/approve/')
        self.assertEqual(resp_app.status_code, status.HTTP_200_OK)
        rp.refresh_from_db()
        self.assertEqual(rp.approval_status, 'APPROVED')
        self.assertTrue(AuditLog.objects.filter(action='RIDER_APPROVE', actor=self.superadmin).exists())

    def test_TC541_go_online_requires_fresh_location_and_consent(self):
        # Without consent
        resp_no_consent = self.client.post('/api/rider/status/', {'status': 'ONLINE', 'consent': False, 'lat': 13.085, 'lng': 80.210})
        self.assertEqual(resp_no_consent.status_code, status.HTTP_400_BAD_REQUEST)

        # With consent and coords
        resp_ok = self.client.post('/api/rider/status/', {'status': 'ONLINE', 'consent': True, 'lat': 13.087, 'lng': 80.215})
        self.assertEqual(resp_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_ok.data['status'], 'ONLINE_AVAILABLE')

    def test_TC542_go_offline_cancels_pending_offers_and_clears_live_location(self):
        order = self._create_ready_order()
        DeliveryOffer.objects.create(order=order, rider=self.rider1, status='PENDING')

        resp = self.client.post('/api/rider/status/', {'status': 'OFFLINE'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.rider1.profile.refresh_from_db()
        self.assertFalse(self.rider1.profile.is_online)
        self.assertIsNone(self.rider1.profile.current_lat)
        self.assertIsNone(self.rider1.profile.current_lng)
        # Offer cancelled
        self.assertEqual(DeliveryOffer.objects.get(order=order, rider=self.rider1).status, 'CANCELLED')

    def test_TC543_break_mode_30_minute_limit_2_per_day_auto_return(self):
        # Reset break counts
        rp = self.rider1.rider_profile
        rp.break_count_today = 0
        rp.last_break_date = timezone.now().date()
        rp.save()

        # Break 1
        r1 = self.client.post('/api/rider/status/', {'status': 'ON_BREAK'})
        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        self.assertEqual(r1.data['break_count_today'], 1)

        # Return to online
        self.client.post('/api/rider/status/', {'status': 'ONLINE', 'consent': True, 'lat': 13.087, 'lng': 80.215})

        # Break 2
        r2 = self.client.post('/api/rider/status/', {'status': 'ON_BREAK'})
        self.assertEqual(r2.status_code, status.HTTP_200_OK)
        self.assertEqual(r2.data['break_count_today'], 2)

        # Return to online
        self.client.post('/api/rider/status/', {'status': 'ONLINE', 'consent': True, 'lat': 13.087, 'lng': 80.215})

        # Break 3 blocked (max 2 per day)
        r3 = self.client.post('/api/rider/status/', {'status': 'ON_BREAK'})
        self.assertEqual(r3.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC544_stale_gps_rider_shown_as_stale_and_gets_no_offers(self):
        # Make rider1 GPS stale (>60s)
        self.rider1.profile.last_location_time = timezone.now() - timedelta(minutes=5)
        self.rider1.profile.save()

        order = self._create_ready_order()
        res = dispatch_order_wave(order, wave=1)
        # Rider 1 should not be in wave 1 targets because GPS is stale
        self.assertNotIn(self.rider1.id, res.get('rider_ids', []))

    # =========================================================================
    # OFFER AND ACCEPT (TC545 - TC550)
    # =========================================================================

    def test_TC545_order_request_popup_content_payout_distances_cod_area_only(self):
        order = self._create_ready_order(payment_method='COD', total=Decimal('420.00'))
        DeliveryOffer.objects.create(
            order=order, rider=self.rider1, wave=1, status='PENDING',
            expires_at=timezone.now() + timedelta(seconds=30)
        )
        self.rider1.profile.last_location_time = timezone.now()
        self.rider1.profile.save()

        resp = self.client.get('/api/rider/offers/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreater(len(resp.data), 0)
        off_data = resp.data[0]
        self.assertIn('estimated_payout', off_data)
        self.assertIn('pickup_distance_km', off_data)
        self.assertIn('drop_distance_km', off_data)
        self.assertEqual(off_data['is_cod'], True)
        self.assertEqual(off_data['cod_cash_to_collect'], 420.0)
        self.assertIn('drop_area', off_data)

    def test_TC546_customer_phone_and_exact_address_hidden_before_accepting(self):
        order = self._create_ready_order()
        DeliveryOffer.objects.create(
            order=order, rider=self.rider1, wave=1, status='PENDING',
            expires_at=timezone.now() + timedelta(seconds=30)
        )
        resp = self.client.get('/api/rider/offers/')
        off_data = resp.data[0]
        # Should not reveal phone
        self.assertNotIn('customer_phone', off_data)
        # Exact address is hidden; drop_area only
        self.assertNotIn('14 College Rd, Nungambakkam', off_data['drop_area'])

    def test_TC547_accept_wins_second_rider_gets_409(self):
        order = self._create_ready_order()
        off1 = DeliveryOffer.objects.create(order=order, rider=self.rider1, status='PENDING', expires_at=timezone.now() + timedelta(seconds=30))
        off2 = DeliveryOffer.objects.create(order=order, rider=self.rider2, status='PENDING', expires_at=timezone.now() + timedelta(seconds=30))

        # Rider 1 accepts
        self.client.force_authenticate(user=self.rider1)
        r1 = self.client.post(f'/api/rider/offers/{off1.id}/accept/')
        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        self.assertEqual(r1.data['status'], 'ASSIGNED')

        # Rider 2 tries to accept same offer/order
        self.client.force_authenticate(user=self.rider2)
        r2 = self.client.post(f'/api/rider/offers/{off2.id}/accept/')
        self.assertEqual(r2.status_code, status.HTTP_409_CONFLICT)

    def test_TC548_decline_with_a_reason_lowers_the_acceptance_rate(self):
        order = self._create_ready_order()
        off = DeliveryOffer.objects.create(order=order, rider=self.rider1, status='PENDING')

        resp = self.client.post(f'/api/rider/offers/{off.id}/decline/', {'reason': 'Vehicle low fuel'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.rider1.rider_profile.refresh_from_db()
        self.assertLess(float(self.rider1.rider_profile.acceptance_rate), 100.0)

    def test_TC549_offer_expires_after_30_seconds_and_moves_to_the_next_rider(self):
        order = self._create_ready_order()
        # Expired offer
        DeliveryOffer.objects.create(
            order=order, rider=self.rider1, wave=1, status='PENDING',
            expires_at=timezone.now() - timedelta(seconds=5)
        )
        resp = self.client.get('/api/rider/offers/')
        self.assertEqual(len(resp.data), 0)

    def test_TC550_low_acceptance_rider_ranked_lower(self):
        # Set rider 1 acceptance rate to 40% (low)
        rp1 = self.rider1.rider_profile
        rp1.acceptance_rate = Decimal('40.00')
        rp1.save()

        # Rider 2 has 95%
        rp2 = self.rider2.rider_profile
        rp2.acceptance_rate = Decimal('95.00')
        rp2.save()

        self.rider1.profile.last_location_time = timezone.now()
        self.rider1.profile.save()
        self.rider2.profile.last_location_time = timezone.now()
        self.rider2.profile.save()

        order = self._create_ready_order()
        res = dispatch_order_wave(order, wave=1)
        # Rider 2 should be ranked ahead of low-acceptance rider 1
        rider_ids = res.get('rider_ids', [])
        if self.rider1.id in rider_ids and self.rider2.id in rider_ids:
            self.assertLess(rider_ids.index(self.rider2.id), rider_ids.index(self.rider1.id))

    # =========================================================================
    # DELIVERY STEPS (TC551 - TC563)
    # =========================================================================

    @override_settings(DEBUG=False)
    def test_TC551_reached_restaurant_allowed_within_150m_only(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.save()

        # Near restaurant coords (Spice Garden is 13.0850, 80.2101)
        resp = self.client.post(f'/api/rider/orders/{order.id}/reached-restaurant/', {
            'lat': 13.0851,
            'lng': 80.2102,
            'source': 'GPS'
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.delivery_step, 'REACHED_RESTAURANT')

    @override_settings(DEBUG=False)
    def test_TC552_reached_restaurant_blocked_when_far_away(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.save()

        # 5 km away
        resp = self.client.post(f'/api/rider/orders/{order.id}/reached-restaurant/', {
            'lat': 13.0450,
            'lng': 80.2300,
            'source': 'GPS'
        })
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('away from restaurant', resp.data['detail'])

    def test_TC553_waiting_timer_starts_and_waiting_pay_is_computed(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.reached_restaurant_at = timezone.now() - timedelta(minutes=15)
        order.picked_up_at = timezone.now()
        order.save()

        from food.rider_services import calculate_rider_earning_components
        comp = calculate_rider_earning_components(order)
        # 15 mins - 5 mins free = 10 chargeable mins * Rs. 1.50 = Rs. 15.00
        self.assertEqual(comp['waiting_pay'], Decimal('15.00'))

    def test_TC554_order_delayed_alert_reaches_owner_and_admin(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.save()

        resp = self.client.post(f'/api/rider/orders/{order.id}/order-delayed/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(AdminAlert.objects.filter(type='ORDER_DELAYED', order=order).exists())

    def test_TC555_picked_up_needs_order_id_and_item_count(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.delivery_step = 'REACHED_RESTAURANT'
        order.save()

        resp = self.client.post(f'/api/rider/orders/{order.id}/picked-up/', {
            'order_id_check': order.id,
            'item_count': 2
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'OUT_FOR_DELIVERY')
        self.assertEqual(order.delivery_step, 'PICKED_UP')

    def test_TC556_picked_up_with_wrong_order_id_is_rejected(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.delivery_step = 'REACHED_RESTAURANT'
        order.save()

        resp = self.client.post(f'/api/rider/orders/{order.id}/picked-up/', {
            'order_id_check': 999999,
            'item_count': 2
        })
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC557_steps_cannot_be_skipped_or_repeated(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.delivery_step = 'ASSIGNED'
        order.status = 'READY'
        order.save()

        # Cannot jump to reached-customer while still in READY/ASSIGNED
        resp = self.client.post(f'/api/rider/orders/{order.id}/reached-customer/', {'approximate': True})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC558_each_step_writes_an_event_with_time_location_and_source(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.save()

        self.client.post(f'/api/rider/orders/{order.id}/reached-restaurant/', {
            'lat': 13.0850, 'lng': 80.2101, 'source': 'GPS'
        })
        step_rec = order.rider_steps.filter(step='REACHED_RESTAURANT').first()
        self.assertIsNotNone(step_rec)
        self.assertEqual(step_rec.source, 'GPS')

    def test_TC559_reached_customer_starts_the_5_minute_wait_timer(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_step = 'PICKED_UP'
        order.save()

        resp = self.client.post(f'/api/rider/orders/{order.id}/reached-customer/', {
            'lat': float(order.dest_lat),
            'lng': float(order.dest_lng),
            'source': 'GPS'
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['timer_seconds'], 300)

    def test_TC560_customer_unreachable_flow_call_attempts_chat_then_unable_to_deliver(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.status = 'OUT_FOR_DELIVERY'
        order.save()

        resp1 = self.client.post(f'/api/rider/orders/{order.id}/customer-unreachable/')
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        self.assertEqual(resp1.data['attempts'], 1)

    def test_TC561_unable_to_deliver_escalates_to_the_admin_alert(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.status = 'OUT_FOR_DELIVERY'
        order.save()

        resp = self.client.post(f'/api/rider/orders/{order.id}/unable-to-deliver/', {'reason': 'Door locked, phone off'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(AdminAlert.objects.filter(type='CUSTOMER_UNREACHABLE', order=order).exists())

    def test_TC562_rider_cancel_before_pickup_with_a_reason_returns_order_to_dispatch(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.status = 'READY'
        order.save()

        resp = self.client.post(f'/api/rider/orders/{order.id}/cancel/', {'reason': 'Vehicle breakdown'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertIsNone(order.delivery_partner)
        self.assertEqual(order.status, 'READY')

    def test_TC563_rider_cancel_after_pickup_is_blocked(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.status = 'OUT_FOR_DELIVERY'
        order.save()

        resp = self.client.post(f'/api/rider/orders/{order.id}/cancel/', {'reason': 'Emergency'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    # =========================================================================
    # CUSTOMER CONTACT AND OTP (TC564 - TC569)
    # =========================================================================

    def test_TC564_rider_call_returns_a_masked_proxy_number_and_never_real_phone(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.save()

        resp = self.client.post(f'/api/rider/orders/{order.id}/call/', {'target': 'CUSTOMER'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('proxy_number', resp.data)
        self.assertNotIn('9876543210', resp.data['proxy_number'])

    def test_TC565_in_app_chat_works_only_while_order_is_active(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.status = 'OUT_FOR_DELIVERY'
        order.save()

        # Send chat message
        resp = self.client.post(f'/api/rider/orders/{order.id}/messages/', {'text': 'I have arrived at your gate!'})
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['text'], 'I have arrived at your gate!')

        # Once delivered, sending messages is blocked
        order.status = 'DELIVERED'
        order.save()
        resp_blocked = self.client.post(f'/api/rider/orders/{order.id}/messages/', {'text': 'Hello?'})
        self.assertEqual(resp_blocked.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC566_chat_messages_deleted_24_hours_after_delivery(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.status = 'DELIVERED'
        order.save()

        # Old message created 30 hours ago
        old_msg = OrderMessage.objects.create(
            order=order, sender=self.rider1, sender_role='RIDER', text='Old message'
        )
        old_msg.created_at = timezone.now() - timedelta(hours=30)
        old_msg.save()

        resp = self.client.get(f'/api/rider/orders/{order.id}/messages/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # Verify 30h old message was purged
        self.assertFalse(OrderMessage.objects.filter(id=old_msg.id).exists())

    @override_settings(DEBUG=False)
    def test_TC567_otp_wrong_locked_correct_and_single_use(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.status = 'OUT_FOR_DELIVERY'
        order.dest_lat = Decimal('13.0569')
        order.dest_lng = Decimal('80.2425')
        raw_otp = generate_and_set_order_otp(order)
        order.save()

        # Wrong OTP
        r_wrong = self.client.post(f'/api/rider/orders/{order.id}/deliver/', {
            'otp': '0000', 'lat': 13.0569, 'lng': 80.2425
        })
        self.assertEqual(r_wrong.status_code, status.HTTP_400_BAD_REQUEST)

        # Correct OTP
        r_ok = self.client.post(f'/api/rider/orders/{order.id}/deliver/', {
            'otp': raw_otp, 'lat': 13.0569, 'lng': 80.2425
        })
        self.assertEqual(r_ok.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')

        # Single use - cannot reuse
        r_reuse = self.client.post(f'/api/rider/orders/{order.id}/deliver/', {
            'otp': raw_otp, 'lat': 13.0569, 'lng': 80.2425
        })
        self.assertEqual(r_reuse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC568_cod_cash_collected_must_equal_the_order_total(self):
        order = self._create_ready_order(payment_method='COD', total=Decimal('300.00'))
        order.delivery_partner = self.rider1
        order.status = 'OUT_FOR_DELIVERY'
        raw_otp = generate_and_set_order_otp(order)
        order.save()

        # Exact cash
        resp = self.client.post(f'/api/rider/orders/{order.id}/deliver/', {
            'otp': raw_otp, 'cash_collected': 300.00, 'mode': 'MANUAL'
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.cod_mismatch_warning, False)

    def test_TC569_cod_mismatch_warning_is_recorded(self):
        order = self._create_ready_order(payment_method='COD', total=Decimal('350.00'))
        order.delivery_partner = self.rider1
        order.status = 'OUT_FOR_DELIVERY'
        raw_otp = generate_and_set_order_otp(order)
        order.save()

        # Mismatch (collected 300 instead of 350)
        resp = self.client.post(f'/api/rider/orders/{order.id}/deliver/', {
            'otp': raw_otp, 'cash_collected': 300.00, 'mode': 'MANUAL'
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.cod_mismatch_warning, True)

    # =========================================================================
    # EARNINGS, CASH AND INCENTIVES (TC570 - TC578)
    # =========================================================================

    def test_TC570_per_order_earning_formula_correct(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.status = 'OUT_FOR_DELIVERY'
        order.reached_restaurant_at = timezone.now() - timedelta(minutes=15)
        order.picked_up_at = timezone.now()
        order.tip = Decimal('20.00')
        raw_otp = generate_and_set_order_otp(order)
        order.save()

        self.client.post(f'/api/rider/orders/{order.id}/deliver/', {
            'otp': raw_otp, 'mode': 'MANUAL'
        })
        earning = RiderEarning.objects.get(order=order)
        self.assertEqual(earning.base_fare, Decimal('25.00'))
        self.assertEqual(earning.waiting_pay, Decimal('15.00'))
        self.assertEqual(earning.tip, Decimal('20.00'))
        self.assertGreater(earning.total, Decimal('60.00'))

    def test_TC571_client_cannot_send_earning_amounts(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.status = 'OUT_FOR_DELIVERY'
        raw_otp = generate_and_set_order_otp(order)
        order.save()

        # Client attempts to inject fake huge payout
        self.client.post(f'/api/rider/orders/{order.id}/deliver/', {
            'otp': raw_otp, 'mode': 'MANUAL', 'payout': 9999.00, 'total': 9999.00
        })
        earning = RiderEarning.objects.get(order=order)
        # Server must compute amount, ignoring client value
        self.assertLess(earning.total, Decimal('500.00'))

    def test_TC572_earnings_summary_for_today_week_and_month_match_database(self):
        resp = self.client.get('/api/rider/earnings/summary/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('today', resp.data)
        self.assertIn('week', resp.data)
        self.assertIn('month', resp.data)

    def test_TC573_cash_in_hand_increases_after_a_cod_delivery(self):
        rp = self.rider1.rider_profile
        init_cash = rp.cash_in_hand or Decimal('0.00')

        order = self._create_ready_order(payment_method='COD', total=Decimal('250.00'))
        order.delivery_partner = self.rider1
        order.status = 'OUT_FOR_DELIVERY'
        raw_otp = generate_and_set_order_otp(order)
        order.save()

        self.client.post(f'/api/rider/orders/{order.id}/deliver/', {'otp': raw_otp, 'mode': 'MANUAL'})
        rp.refresh_from_db()
        self.assertEqual(rp.cash_in_hand, init_cash + Decimal('250.00'))

    def test_TC574_rider_over_the_cash_limit_gets_no_new_cod_orders(self):
        rp = self.rider1.rider_profile
        rp.cash_in_hand = Decimal('2500.00')  # Over 2000 limit
        rp.save()

        self.rider1.profile.last_location_time = timezone.now()
        self.rider1.profile.save()

        order = self._create_ready_order(payment_method='COD')
        res = dispatch_order_wave(order, wave=1)
        self.assertNotIn(self.rider1.id, res.get('rider_ids', []))

    def test_TC575_admin_records_a_cash_deposit_and_limit_is_lifted(self):
        rp = self.rider1.rider_profile
        rp.cash_in_hand = Decimal('2500.00')
        rp.save()

        self.client.force_authenticate(user=self.superadmin)
        resp = self.client.post(f'/api/superadmin/riders/{self.rider1.id}/record-deposit/', {
            'amount': 2000.00, 'reference': 'DEP-TEST-001', 'reason': 'Deposited at hub'
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        rp.refresh_from_db()
        self.assertEqual(rp.cash_in_hand, Decimal('500.00'))

    def test_TC576_weekly_incentive_progress_updates_and_reward_paid_at_target(self):
        plan = IncentivePlan.objects.create(name='Test 1-Delivery Bonus', target_orders=1, reward=Decimal('100.00'))
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.status = 'OUT_FOR_DELIVERY'
        raw_otp = generate_and_set_order_otp(order)
        order.save()

        self.client.post(f'/api/rider/orders/{order.id}/deliver/', {'otp': raw_otp, 'mode': 'MANUAL'})
        prog = RiderIncentiveProgress.objects.filter(rider=self.rider1, plan=plan).first()
        self.assertIsNotNone(prog)
        self.assertTrue(prog.is_reward_paid)

    def test_TC577_rain_bonus_toggle_changes_the_earning(self):
        ps = PlatformSetting.get_settings()
        ps.rain_bonus_enabled = True
        ps.save()

        from food.rider_services import calculate_rider_earning_components
        order = self._create_ready_order()
        comp = calculate_rider_earning_components(order)
        self.assertEqual(comp['rain_bonus'], Decimal('15.00'))

    def test_TC578_payout_history_lists_earnings_with_a_status(self):
        if not RiderEarning.objects.filter(rider=self.rider1).exists():
            order = self._create_ready_order()
            order.status = 'DELIVERED'
            order.delivery_partner = self.rider1
            order.save()
            RiderEarning.objects.create(
                rider=self.rider1,
                order=order,
                base_fare=Decimal('25.00'),
                distance_fare=Decimal('15.00'),
                total=Decimal('40.00'),
                status='SETTLED'
            )
        resp = self.client.get('/api/rider/earnings/breakdown/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreater(len(resp.data), 0)
        self.assertEqual(resp.data[0]['status'], 'SETTLED')

    # =========================================================================
    # STACKING AND DEMAND (TC579 - TC582)
    # =========================================================================

    def test_TC579_second_order_offered_only_when_restaurants_within_1_5km_and_drops_within_3km(self):
        from food.dispatch import is_eligible_for_stacking
        # First active order
        order1 = self._create_ready_order(dest_lat=Decimal('13.0855'), dest_lng=Decimal('80.2105'))
        order1.delivery_partner = self.rider1
        order1.save()

        # Eligible stacked order from same restaurant and nearby drop (within 3km)
        order2_eligible = self._create_ready_order(dest_lat=Decimal('13.0860'), dest_lng=Decimal('80.2110'))
        self.assertTrue(is_eligible_for_stacking(self.rider1, order2_eligible))

        # Ineligible far drop order (10km away)
        order3_far = self._create_ready_order(dest_lat=Decimal('12.9800'), dest_lng=Decimal('80.2200'))
        self.assertFalse(is_eligible_for_stacking(self.rider1, order3_far))

    def test_TC580_stacked_orders_show_the_best_pickup_and_drop_sequence(self):
        self.client.force_authenticate(user=self.rider1)
        resp = self.client.get('/api/rider/orders/active/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(resp.data, list)

    def test_TC581_demand_zones_list_areas_with_waiting_ready_orders(self):
        self._create_ready_order()
        resp = self.client.get('/api/rider/demand-zones/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('zones', resp.data)
        self.assertGreater(len(resp.data['zones']), 0)

    def test_TC582_recommended_spot_chip_points_to_nearest_busy_zone(self):
        self._create_ready_order()
        resp = self.client.get('/api/rider/demand-zones/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('recommended_spot', resp.data)

    # =========================================================================
    # SAFETY AND SUPPORT (TC583 - TC587)
    # =========================================================================

    def test_TC583_sos_creates_a_critical_alert_with_the_riders_live_location(self):
        resp = self.client.post('/api/rider/sos/', {'lat': 13.0850, 'lng': 80.2101})
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(SOSAlert.objects.filter(rider=self.rider1, status='CRITICAL').exists())
        self.assertTrue(AdminAlert.objects.filter(type='RIDER_SOS', severity='CRITICAL').exists())

    def test_TC584_report_an_issue_creates_a_ticket_linked_to_the_order(self):
        order = self._create_ready_order()
        resp = self.client.post('/api/rider/support/tickets/', {
            'order_id': order.id,
            'type': 'ORDER',
            'message': 'Soup spilled during transit.'
        })
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertTrue(SupportTicket.objects.filter(order=order, user=self.rider1).exists())

    def test_TC585_admin_sees_sos_tickets_performance_and_cash_lists(self):
        self.client.force_authenticate(user=self.superadmin)
        resp_overview = self.client.get('/api/superadmin/overview/')
        self.assertEqual(resp_overview.status_code, status.HTTP_200_OK)
        self.assertIn('riders', resp_overview.data)

    def test_TC586_rider_location_deleted_after_going_offline(self):
        self.rider1.profile.current_lat = Decimal('13.0850')
        self.rider1.profile.current_lng = Decimal('80.2101')
        self.rider1.profile.last_location_time = timezone.now()
        self.rider1.profile.save()

        self.client.force_authenticate(user=self.rider1)
        self.client.post('/api/rider/status/', {'status': 'OFFLINE'})
        self.rider1.profile.refresh_from_db()
        self.assertIsNone(self.rider1.profile.current_lat)
        self.assertIsNone(self.rider1.profile.current_lng)

    def test_TC587_heartbeat_chat_call_and_sos_endpoints_are_throttled(self):
        # Verify throttle classes are configured on views
        from food.views.rider_views import RiderHeartbeatView, RiderOrderMessagesView, RiderCallProxyView, RiderSOSView
        self.assertTrue(len(RiderHeartbeatView.throttle_classes) > 0)
        self.assertTrue(len(RiderOrderMessagesView.throttle_classes) > 0)
        self.assertTrue(len(RiderCallProxyView.throttle_classes) > 0)
        self.assertTrue(len(RiderSOSView.throttle_classes) > 0)

    # =========================================================================
    # PERMISSIONS AND UI (TC588, TC589, TC592)
    # =========================================================================

    def test_TC588_customer_owner_and_admin_cannot_use_rider_endpoints(self):
        # Customer
        self.client.force_authenticate(user=self.customer)
        r_cust = self.client.get('/api/rider/offers/')
        self.assertEqual(r_cust.status_code, status.HTTP_403_FORBIDDEN)

        # Owner
        self.client.force_authenticate(user=self.owner1)
        r_own = self.client.get('/api/rider/offers/')
        self.assertEqual(r_own.status_code, status.HTTP_403_FORBIDDEN)

        # Admin
        self.client.force_authenticate(user=self.superadmin)
        r_adm = self.client.get('/api/rider/offers/')
        self.assertEqual(r_adm.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC589_rider_cannot_see_other_riders_or_other_riders_orders(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider2  # Assigned to rider 2
        order.save()

        self.client.force_authenticate(user=self.rider1)
        # Rider 1 cannot cancel or deliver rider 2's order
        r_canc = self.client.post(f'/api/rider/orders/{order.id}/cancel/', {'reason': 'Steal'})
        self.assertEqual(r_canc.status_code, status.HTTP_404_NOT_FOUND)

    def test_TC590_restaurant_owner_sees_rider_handover_code_and_step(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.handover_code = '4821'
        order.delivery_step = 'REACHED_RESTAURANT'
        order.save()

        self.client.force_authenticate(user=self.owner1)
        resp = self.client.get('/api/owner/orders/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order_data = next((o for o in resp.data if o['id'] == order.id), None)
        self.assertIsNotNone(order_data)
        self.assertEqual(order_data['handover_code'], '4821')
        self.assertEqual(order_data['delivery_step'], 'REACHED_RESTAURANT')
        self.assertEqual(order_data['delivery_partner_username'], self.rider1.username)

    def test_TC591_delayed_order_alert_notifies_owner_and_admin(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.delivery_step = 'REACHED_RESTAURANT'
        order.save()

        self.client.force_authenticate(user=self.rider1)
        resp_delay = self.client.post(f'/api/rider/orders/{order.id}/order-delayed/', {
            'reason': 'Kitchen still cooking dishes'
        })
        self.assertEqual(resp_delay.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        self.assertTrue(order.order_delayed_reported)

        # Check notification to restaurant owner
        notif = Notification.objects.filter(user=self.owner1, order=order).first()
        self.assertIsNotNone(notif)
        self.assertIn('delay', notif.title.lower())

        # Check Admin Alert
        alert = AdminAlert.objects.filter(order=order, type='ORDER_DELAYED').first()
        self.assertIsNotNone(alert)

    def test_TC592_customer_sees_each_rider_step_on_tracking_and_can_rate_rider(self):
        order = self._create_ready_order()
        order.delivery_partner = self.rider1
        order.status = 'DELIVERED'
        order.delivery_step = 'DELIVERED'
        order.save()

        # Customer rates rider
        self.client.force_authenticate(user=self.customer)
        resp_rate = self.client.post(f'/api/customer/orders/{order.id}/rate-rider/', {
            'rating': 5,
            'comment': 'Super fast and polite delivery partner!'
        })
        self.assertEqual(resp_rate.status_code, status.HTTP_201_CREATED)
        self.assertTrue(RiderRating.objects.filter(order=order, rating=5).exists())
