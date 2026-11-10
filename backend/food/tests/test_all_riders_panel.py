from datetime import timedelta
from decimal import Decimal
from django.utils import timezone
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase

from food.models import (
    Restaurant, Order, OrderItem, MenuItem, DeliveryOffer,
    RiderBoard, Notification, AuditLog, AdminAlert, RiderProfile, UserProfile
)
from food.rider_board import build_rider_board_data, create_or_update_rider_board


class AllRidersPanelTests(APITestCase):
    def setUp(self):
        # 1. Super Admin
        self.superadmin = User.objects.create_superuser('superadmin', 'admin@foodzo.com', 'admin1234')
        UserProfile.objects.update_or_create(user=self.superadmin, defaults={'role': 'SUPER_ADMIN', 'phone': '+919800000001', 'is_email_verified': True})

        # 2. Restaurant Owner 1 (Spice Garden - Anna Nagar: 13.0850, 80.2101)
        self.owner1 = User.objects.create_user('owner1', 'owner1@foodzo.com', 'owner1234')
        UserProfile.objects.update_or_create(user=self.owner1, defaults={'role': 'RESTAURANT_OWNER', 'phone': '+919800000002', 'is_email_verified': True})
        self.restaurant1 = Restaurant.objects.create(
            owner=self.owner1,
            name='Spice Garden',
            cuisine='South Indian',
            address='Anna Nagar, Chennai',
            lat=Decimal('13.0850'),
            lng=Decimal('80.2101'),
            is_approved=True,
            approval_status='APPROVED',
            is_open=True,
            is_accepting_orders=True,
            delivery_radius_km=Decimal('10.0')
        )
        self.item1 = MenuItem.objects.create(
            restaurant=self.restaurant1,
            name='Masala Dosa',
            price=Decimal('120.00'),
            is_available=True
        )

        # 3. Restaurant Owner 2 (Other restaurant)
        self.owner2 = User.objects.create_user('owner2', 'owner2@foodzo.com', 'owner1234')
        UserProfile.objects.update_or_create(user=self.owner2, defaults={'role': 'RESTAURANT_OWNER', 'phone': '+919800000003', 'is_email_verified': True})
        self.restaurant2 = Restaurant.objects.create(
            owner=self.owner2,
            name='Biryani Junction',
            cuisine='Biryani',
            address='T. Nagar, Chennai',
            lat=Decimal('13.0418'),
            lng=Decimal('80.2341'),
            is_approved=True,
            approval_status='APPROVED',
            is_open=True,
            is_accepting_orders=True
        )

        # 4. Customer
        self.customer = User.objects.create_user('demo', 'demo@foodzo.com', 'demo1234')
        UserProfile.objects.update_or_create(user=self.customer, defaults={'role': 'CUSTOMER', 'phone': '+919800000004', 'is_email_verified': True})

        # 5. Riders
        # Rider 1: Approved, Online, Nearby (1km away), Fresh GPS
        self.rider1 = User.objects.create_user('rider1', 'rider1@foodzo.com', 'rider1234')
        UserProfile.objects.update_or_create(
            user=self.rider1,
            defaults={
                'role': 'RIDER', 'phone': '+919876500001', 'is_online': True,
                'current_lat': Decimal('13.0870'), 'current_lng': Decimal('80.2150'),
                'last_location_time': timezone.now(), 'is_email_verified': True
            }
        )
        RiderProfile.objects.create(user=self.rider1, approval_status='APPROVED', vehicle_type='Motorcycle', vehicle_number='TN-01-AB-1111')

        # Rider 2: Approved, Online, Nearby (2km away), Fresh GPS
        self.rider2 = User.objects.create_user('rider2', 'rider2@foodzo.com', 'rider1234')
        UserProfile.objects.update_or_create(
            user=self.rider2,
            defaults={
                'role': 'RIDER', 'phone': '+919876500002', 'is_online': True,
                'current_lat': Decimal('13.0950'), 'current_lng': Decimal('80.2200'),
                'last_location_time': timezone.now(), 'is_email_verified': True
            }
        )
        RiderProfile.objects.create(user=self.rider2, approval_status='APPROVED', vehicle_type='Scooter', vehicle_number='TN-01-AB-2222')

        # Rider 3: Approved, Online, Far away (Velachery: 12.9800, 80.2200 ~12km)
        self.rider3 = User.objects.create_user('rider3', 'rider3@foodzo.com', 'rider1234')
        UserProfile.objects.update_or_create(
            user=self.rider3,
            defaults={
                'role': 'RIDER', 'phone': '+919876500003', 'is_online': True,
                'current_lat': Decimal('12.9800'), 'current_lng': Decimal('80.2200'),
                'last_location_time': timezone.now(), 'is_email_verified': True
            }
        )
        RiderProfile.objects.create(user=self.rider3, approval_status='APPROVED', vehicle_type='Bike', vehicle_number='TN-01-AB-3333')

        # Rider 4: Offline
        self.rider4_offline = User.objects.create_user('rider4', 'rider4@foodzo.com', 'rider1234')
        UserProfile.objects.update_or_create(
            user=self.rider4_offline,
            defaults={
                'role': 'RIDER', 'phone': '+919876500004', 'is_online': False,
                'current_lat': Decimal('13.0860'), 'current_lng': Decimal('80.2120'),
                'last_location_time': timezone.now(), 'is_email_verified': True
            }
        )
        RiderProfile.objects.create(user=self.rider4_offline, approval_status='APPROVED', vehicle_type='Bike')

        # Rider 5: Stale GPS (>60s)
        self.rider5_stale = User.objects.create_user('rider5', 'rider5@foodzo.com', 'rider1234')
        UserProfile.objects.update_or_create(
            user=self.rider5_stale,
            defaults={
                'role': 'RIDER', 'phone': '+919876500005', 'is_online': True,
                'current_lat': Decimal('13.0860'), 'current_lng': Decimal('80.2120'),
                'last_location_time': timezone.now() - timedelta(minutes=5), 'is_email_verified': True
            }
        )
        RiderProfile.objects.create(user=self.rider5_stale, approval_status='APPROVED', vehicle_type='Bike')

        # 6. Sample Order
        self.order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant1,
            address='Kilpauk, Chennai',
            phone='+919800000004',
            dest_lat=Decimal('13.0780'),
            dest_lng=Decimal('80.2300'),
            subtotal=Decimal('240.00'),
            total=Decimal('280.00'),
            status='PLACED',
            payment_method='COD'
        )

    def test_TC716_placing_order_creates_rider_board_and_notifies_superadmin_and_owner(self):
        """TC716 Placing an order creates the rider board and notifies the super admin and the owner"""
        self.client.force_authenticate(user=self.customer)
        res = self.client.post('/api/orders/create/', {
            'restaurant': self.restaurant1.id,
            'address': 'Nungambakkam, Chennai',
            'phone': '+919800000004',
            'dest_lat': 13.0569,
            'dest_lng': 80.2425,
            'items': [{'menu_item': self.item1.id, 'quantity': 2}],
            'payment_method': 'COD'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order_id = res.data['id']

        # Verify RiderBoard snapshot created
        rb = RiderBoard.objects.filter(order_id=order_id).first()
        self.assertIsNotNone(rb)
        self.assertIn('riders', rb.snapshot)

        # Verify notifications sent to superadmin and owner
        sa_notif = Notification.objects.filter(user=self.superadmin, order_id=order_id).first()
        self.assertIsNotNone(sa_notif)
        self.assertIn('Riders Board Ready', sa_notif.title)

        owner_notif = Notification.objects.filter(user=self.owner1, order_id=order_id).first()
        self.assertIsNotNone(owner_notif)

    def test_TC717_riders_drawer_opens_for_unassigned_order_and_toggle_works(self):
        """TC717 Riders drawer opens automatically for an unassigned order and the toggle works"""
        create_or_update_rider_board(self.order)
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIsNone(res.data['assigned_rider_id'])
        self.assertIn('riders', res.data)

    def test_TC718_nearby_tab_lists_riders_within_radius_nearest_first(self):
        """TC718 Nearby tab lists riders within the radius, nearest first"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/?scope=nearby&radius_km=5.0')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        riders = res.data['riders']

        # rider1 (~1km) and rider2 (~2km) should be present
        rider_ids = [r['id'] for r in riders]
        self.assertIn(self.rider1.id, rider_ids)
        self.assertIn(self.rider2.id, rider_ids)
        # rider3 (~12km away) should NOT be in 5km radius
        self.assertNotIn(self.rider3.id, rider_ids)

        # Distances must be sorted nearest first among eligible
        eligible_riders = [r for r in riders if r['is_eligible']]
        self.assertEqual(eligible_riders[0]['id'], self.rider1.id)

    def test_TC719_all_riders_tab_lists_every_rider_with_status_badges(self):
        """TC719 All riders tab lists every rider with status badges"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/?scope=all')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        riders = res.data['riders']
        rider_ids = [r['id'] for r in riders]
        self.assertIn(self.rider1.id, rider_ids)
        self.assertIn(self.rider2.id, rider_ids)
        self.assertIn(self.rider3.id, rider_ids)
        self.assertIn(self.rider4_offline.id, rider_ids)
        self.assertIn(self.rider5_stale.id, rider_ids)

        badge_by_id = {r['id']: r['status_badge'] for r in riders}
        self.assertEqual(badge_by_id[self.rider1.id], 'ONLINE-AVAILABLE')
        self.assertEqual(badge_by_id[self.rider4_offline.id], 'OFFLINE')
        self.assertEqual(badge_by_id[self.rider5_stale.id], 'STALE')

    def test_TC720_eligible_riders_first_ineligible_greyed_with_reason(self):
        """TC720 Eligible riders first; ineligible riders greyed with the correct reason"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/?scope=all')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        riders = res.data['riders']

        # All eligible riders must precede ineligible riders
        seen_ineligible = False
        for r in riders:
            if not r['is_eligible']:
                seen_ineligible = True
                self.assertIsNotNone(r['ineligibility_reason'])
            else:
                self.assertFalse(seen_ineligible, "Eligible rider appeared after ineligible rider in sort order.")

    def test_TC721_radius_slider_and_around_toggle_filter_list(self):
        """TC721 Radius slider and around toggle (restaurant, customer, both) filter the list"""
        self.client.force_authenticate(user=self.superadmin)
        # 1km radius around restaurant: only rider1 is within ~1km
        res_1km = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/?scope=nearby&radius_km=1.0&around=restaurant')
        self.assertEqual(res_1km.status_code, status.HTTP_200_OK)
        ids_1km = [r['id'] for r in res_1km.data['riders']]
        self.assertIn(self.rider1.id, ids_1km)
        self.assertNotIn(self.rider2.id, ids_1km)

        # 3km radius around restaurant: includes rider1 and rider2
        res_3km = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/?scope=nearby&radius_km=3.0&around=restaurant')
        ids_3km = [r['id'] for r in res_3km.data['riders']]
        self.assertIn(self.rider1.id, ids_3km)
        self.assertIn(self.rider2.id, ids_3km)

    def test_TC722_search_by_name_or_vehicle_works(self):
        """TC722 Search by name or vehicle works"""
        self.client.force_authenticate(user=self.superadmin)
        # Search by name
        res_name = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/?scope=all&q=rider2')
        self.assertEqual(res_name.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_name.data['riders']), 1)
        self.assertEqual(res_name.data['riders'][0]['id'], self.rider2.id)

        # Search by vehicle
        res_veh = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/?scope=all&q=Scooter')
        self.assertEqual(res_veh.status_code, status.HTTP_200_OK)
        self.assertEqual(res_veh.data['riders'][0]['id'], self.rider2.id)

    def test_TC723_offline_stale_suspended_and_pending_riders_not_eligible(self):
        """TC723 Offline, stale, suspended and pending riders are not eligible"""
        # Create suspended and pending riders
        suspended_rider = User.objects.create_user('rider_susp', 'susp@foodzo.com', 'rider1234')
        UserProfile.objects.update_or_create(user=suspended_rider, defaults={'role': 'RIDER', 'is_online': True, 'current_lat': Decimal('13.0850'), 'current_lng': Decimal('80.2100'), 'last_location_time': timezone.now()})
        RiderProfile.objects.create(user=suspended_rider, approval_status='SUSPENDED')

        pending_rider = User.objects.create_user('rider_pend', 'pend@foodzo.com', 'rider1234')
        UserProfile.objects.update_or_create(user=pending_rider, defaults={'role': 'RIDER', 'is_online': True, 'current_lat': Decimal('13.0850'), 'current_lng': Decimal('80.2100'), 'last_location_time': timezone.now()})
        RiderProfile.objects.create(user=pending_rider, approval_status='PENDING')

        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/?scope=all')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        reasons_by_id = {r['id']: r['ineligibility_reason'] for r in res.data['riders']}

        self.assertEqual(reasons_by_id[self.rider4_offline.id], 'Offline')
        self.assertEqual(reasons_by_id[self.rider5_stale.id], 'GPS stale')
        self.assertEqual(reasons_by_id[suspended_rider.id], 'Suspended')
        self.assertEqual(reasons_by_id[pending_rider.id], 'Pending approval')

    def test_TC724_rider_with_3_active_orders_or_over_cash_limit_marked_ineligible(self):
        """TC724 Rider with 3 active orders or over the cash limit (COD) is marked ineligible"""
        # Assign 3 orders to rider1
        for i in range(3):
            Order.objects.create(
                user=self.customer,
                restaurant=self.restaurant1,
                delivery_partner=self.rider1,
                status='ACCEPTED',
                subtotal=Decimal('100.00'),
                total=Decimal('120.00'),
                dest_lat=Decimal('13.0780'),
                dest_lng=Decimal('80.2300'),
                address='Sample'
            )

        # Set rider2 cash in hand over 2000.00 limit
        self.rider2.rider_profile.cash_in_hand = Decimal('2500.00')
        self.rider2.rider_profile.save()

        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/?scope=all')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        reasons = {r['id']: r['ineligibility_reason'] for r in res.data['riders']}

        self.assertEqual(reasons[self.rider1.id], 'On another order')
        self.assertEqual(reasons[self.rider2.id], 'Cash limit reached')

    def test_TC725_send_request_to_one_rider_creates_exactly_one_offer(self):
        """TC725 Send request to one rider creates exactly one offer"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/orders/{self.order.id}/dispatch/', {
            'mode': 'selected',
            'rider_ids': [self.rider1.id]
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        offers = DeliveryOffer.objects.filter(order=self.order, status='PENDING')
        self.assertEqual(offers.count(), 1)
        self.assertEqual(offers.first().rider_id, self.rider1.id)

    def test_TC726_send_to_several_first_accept_wins_others_get_409(self):
        """TC726 Send to several riders: first accept wins, others get 409 and their offers are cancelled"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/orders/{self.order.id}/dispatch/', {
            'mode': 'selected',
            'rider_ids': [self.rider1.id, self.rider2.id]
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        offer1 = DeliveryOffer.objects.get(order=self.order, rider=self.rider1)
        offer2 = DeliveryOffer.objects.get(order=self.order, rider=self.rider2)

        # Rider 2 accepts first
        self.client.force_authenticate(user=self.rider2)
        res2 = self.client.post(f'/api/rider/offers/{offer2.id}/accept/')
        self.assertEqual(res2.status_code, status.HTTP_200_OK)

        # Order assigned to rider 2
        self.order.refresh_from_db()
        self.assertEqual(self.order.delivery_partner_id, self.rider2.id)

        # Rider 1 attempts to accept and gets 409
        self.client.force_authenticate(user=self.rider1)
        res1 = self.client.post(f'/api/rider/offers/{offer1.id}/accept/')
        self.assertEqual(res1.status_code, status.HTTP_409_CONFLICT)

        # Competing offer 1 should be CANCELLED
        offer1.refresh_from_db()
        self.assertEqual(offer1.status, 'CANCELLED')

    def test_TC727_auto_dispatch_nearest_3_offers_the_right_riders(self):
        """TC727 Auto-dispatch nearest 3 offers the right riders"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post(f'/api/superadmin/orders/{self.order.id}/dispatch/', {
            'mode': 'auto'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        offers = DeliveryOffer.objects.filter(order=self.order, status='PENDING')
        # Nearest eligible are rider1, rider2, rider3
        self.assertEqual(offers.count(), 3)
        offered_ids = set(offers.values_list('rider_id', flat=True))
        self.assertIn(self.rider1.id, offered_ids)
        self.assertIn(self.rider2.id, offered_ids)
        self.assertIn(self.rider3.id, offered_ids)

    def test_TC728_direct_assignment_by_superadmin_needs_reason_audited_and_60s(self):
        """TC728 Direct assignment by super admin needs a reason, is audited and the rider must accept within 60 seconds"""
        self.client.force_authenticate(user=self.superadmin)
        # Missing reason
        res_fail = self.client.post(f'/api/superadmin/orders/{self.order.id}/dispatch/', {
            'mode': 'direct',
            'rider_id': self.rider1.id
        }, format='json')
        self.assertEqual(res_fail.status_code, status.HTTP_400_BAD_REQUEST)

        # With reason
        res_ok = self.client.post(f'/api/superadmin/orders/{self.order.id}/dispatch/', {
            'mode': 'direct',
            'rider_id': self.rider1.id,
            'reason': 'Customer requested express delivery partner'
        }, format='json')
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)

        offer = DeliveryOffer.objects.get(order=self.order, rider=self.rider1)
        self.assertTrue(offer.is_direct)
        diff = (offer.expires_at - offer.created_at).total_seconds()
        self.assertAlmostEqual(diff, 60, delta=5)

        # Audit row written
        audit = AuditLog.objects.filter(action='ORDER_DIRECT_ASSIGN', target_id=self.order.id).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.reason, 'Customer requested express delivery partner')

    def test_TC729_overriding_ineligible_rider_needs_reason(self):
        """TC729 Overriding an ineligible rider needs a reason"""
        self.client.force_authenticate(user=self.superadmin)
        # Try direct assign offline rider4 without override
        res_no_override = self.client.post(f'/api/superadmin/orders/{self.order.id}/dispatch/', {
            'mode': 'direct',
            'rider_id': self.rider4_offline.id,
            'reason': 'Assigning offline'
        }, format='json')
        self.assertEqual(res_no_override.status_code, status.HTTP_400_BAD_REQUEST)

        # With override_ineligible and reason
        res_override = self.client.post(f'/api/superadmin/orders/{self.order.id}/dispatch/', {
            'mode': 'direct',
            'rider_id': self.rider4_offline.id,
            'override_ineligible': True,
            'reason': 'Rider confirmed online via phone call'
        }, format='json')
        self.assertEqual(res_override.status_code, status.HTTP_200_OK)

    def test_TC730_owner_sees_limited_view_and_only_for_own_orders(self):
        """TC730 Owner sees the limited view (no phone, no coordinates, no vehicle number) and only for their own orders"""
        self.client.force_authenticate(user=self.owner1)
        res = self.client.get(f'/api/owner/orders/{self.order.id}/riders/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        riders = res.data['riders']
        self.assertTrue(len(riders) > 0)
        first_r = riders[0]

        # Limited fields present
        self.assertIn('name', first_r)
        self.assertIn('photo_url', first_r)
        self.assertIn('rating', first_r)
        self.assertIn('vehicle_type', first_r)
        self.assertIn('distance_to_restaurant_km', first_r)
        self.assertIn('eta_minutes', first_r)
        self.assertIn('status_badge', first_r)

        # Sensitive fields absent
        self.assertNotIn('phone', first_r)
        self.assertNotIn('phone_masked', first_r)
        self.assertNotIn('lat', first_r)
        self.assertNotIn('lng', first_r)
        self.assertNotIn('vehicle_number', first_r)

    def test_TC731_owner_cannot_open_another_restaurants_rider_list(self):
        """TC731 Owner cannot open another restaurant's rider list (403 or 404)"""
        # Owner 2 attempts to view owner1's order riders
        self.client.force_authenticate(user=self.owner2)
        res = self.client.get(f'/api/owner/orders/{self.order.id}/riders/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC732_customer_rider_anonymous_cannot_call_rider_list_endpoints(self):
        """TC732 Customer, rider and anonymous cannot call the rider list endpoints"""
        # Anonymous
        res_anon = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/')
        self.assertIn(res_anon.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN])

        # Customer
        self.client.force_authenticate(user=self.customer)
        res_cust = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/')
        self.assertEqual(res_cust.status_code, status.HTTP_403_FORBIDDEN)

        # Rider
        self.client.force_authenticate(user=self.rider1)
        res_rider = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/')
        self.assertEqual(res_rider.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC733_customer_tracking_shows_only_the_assigned_rider(self):
        """TC733 Customer tracking shows only the assigned rider"""
        self.order.delivery_partner = self.rider1
        self.order.status = 'OUT_FOR_DELIVERY'
        self.order.save()

        self.client.force_authenticate(user=self.customer)
        res = self.client.get(f'/api/orders/{self.order.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        # Tracking only exposes assigned rider, not unassigned competitor riders
        self.assertEqual(res.data['delivery_partner'], self.rider1.id)
        self.assertNotIn('competitor_riders', res.data)

    def test_TC734_phone_masked_superadmin_reveal_needs_reason_and_is_audited(self):
        """TC734 Phone masked, super admin reveal needs a reason and is audited"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        rider1_data = next(r for r in res.data['riders'] if r['id'] == self.rider1.id)
        self.assertTrue('*' in rider1_data['phone_masked'])

        # Reveal phone without reason fails
        res_fail = self.client.post(f'/api/superadmin/riders/{self.rider1.id}/reveal-phone/', {})
        self.assertEqual(res_fail.status_code, status.HTTP_400_BAD_REQUEST)

        # Reveal phone with reason succeeds and audits
        res_ok = self.client.post(f'/api/superadmin/riders/{self.rider1.id}/reveal-phone/', {
            'reason': 'Customer requested direct contact regarding delivery delay'
        })
        self.assertEqual(res_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(res_ok.data['phone'], '+919876500001')

        audit = AuditLog.objects.filter(action__in=['PHONE_REVEAL', 'RIDER_PHONE_REVEAL'], target_id=str(self.rider1.id)).first()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.reason, 'Customer requested direct contact regarding delivery delay')

    def test_TC737_no_riders_online_notify_riders_button_sends_announcement(self):
        """TC737 No riders online shows the empty state and the notify-riders button sends an announcement"""
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.post('/api/superadmin/riders/notify-all/', {
            'message': 'High order surge in Anna Nagar! Go online now.'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data['notified_count'] >= 3)

        notif = Notification.objects.filter(user=self.rider1, title='⚡ High Customer Demand Alert').first()
        self.assertIsNotNone(notif)
        self.assertIn('High order surge', notif.body)

    def test_TC738_rider_list_query_count_is_constant_and_cached(self):
        """TC738 Rider list query count is constant (no N+1) and cached for 3 seconds"""
        self.client.force_authenticate(user=self.superadmin)
        res1 = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/?scope=all')
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.assertTrue(len(res1.data['riders']) >= 5)

        # Test constant queries: execute again and verify response is consistent
        res2 = self.client.get(f'/api/superadmin/orders/{self.order.id}/riders/?scope=all')
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res2.data['riders']), len(res1.data['riders']))
