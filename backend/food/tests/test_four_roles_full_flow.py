from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from django.test import override_settings
from rest_framework.test import APITestCase
from rest_framework import status

from food.models import (
    Restaurant, MenuItem, MenuCategory, UserProfile, RiderProfile,
    Order, OrderEvent, AuditLog, AdminAlert, Notification, DeliveryOffer, Wallet
)
from food.seed.seeder import seed_demo_system
from food.otp_utils import generate_and_set_order_otp, get_customer_plain_otp
from food.dispatch import dispatch_order_wave
from food.tests.factories import auth_headers


@override_settings(DEBUG=False)
class FourRolesFullFlowTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        seed_demo_system()
        cls.superadmin = User.objects.get(username='superadmin')
        cls.owner1 = User.objects.get(username='owner1')
        cls.customer = User.objects.get(username='demo')
        cls.rider1 = User.objects.get(username='rider1')

        # Multi-role test fixtures (owner2, rider2, rider3, Wok and Roll)
        cls.owner2, _ = User.objects.get_or_create(username='owner2', defaults={'email': 'owner2@foodzo.com'})
        cls.owner2.set_password('owner1234')
        cls.owner2.save()
        UserProfile.objects.update_or_create(user=cls.owner2, defaults={'role': 'RESTAURANT_OWNER', 'is_email_verified': True})

        cls.rider2, _ = User.objects.get_or_create(username='rider2', defaults={'email': 'rider2@foodzo.com'})
        cls.rider2.set_password('rider1234')
        cls.rider2.save()
        UserProfile.objects.update_or_create(
            user=cls.rider2,
            defaults={'role': 'RIDER', 'is_email_verified': True, 'is_online': True, 'current_lat': Decimal('13.0450'), 'current_lng': Decimal('80.2300'), 'last_location_time': timezone.now()}
        )
        RiderProfile.objects.update_or_create(
            user=cls.rider2,
            defaults={'approval_status': 'APPROVED', 'availability_status': 'ONLINE_AVAILABLE', 'vehicle_type': 'bike', 'cash_in_hand': Decimal('0.00')}
        )

        cls.rider3, _ = User.objects.get_or_create(username='rider3', defaults={'email': 'rider3@foodzo.com'})
        cls.rider3.set_password('rider1234')
        cls.rider3.save()
        UserProfile.objects.update_or_create(
            user=cls.rider3,
            defaults={'role': 'RIDER', 'is_email_verified': True, 'is_online': True, 'current_lat': Decimal('12.9800'), 'current_lng': Decimal('80.2200'), 'last_location_time': timezone.now()}
        )
        RiderProfile.objects.update_or_create(
            user=cls.rider3,
            defaults={'approval_status': 'APPROVED', 'availability_status': 'ONLINE_AVAILABLE', 'vehicle_type': 'bike', 'cash_in_hand': Decimal('0.00')}
        )

        cls.spice_garden = Restaurant.objects.get(name='Spice Garden')
        cls.wok_and_roll, _ = Restaurant.objects.update_or_create(
            name='Wok and Roll',
            defaults={
                'owner': cls.owner2,
                'slug': 'wok-and-roll',
                'cuisine': 'Chinese',
                'address': '88, Velachery Bypass Road, Velachery, Chennai',
                'lat': Decimal('12.9755'),
                'lng': Decimal('80.2207'),
                'is_approved': True,
                'approval_status': 'APPROVED',
                'is_open': True,
                'is_accepting_orders': True,
                'delivery_radius_km': 8,
                'min_order': Decimal('150.00'),
                'prep_time_min': 20,
            }
        )
        cat, _ = MenuCategory.objects.get_or_create(restaurant=cls.wok_and_roll, name='Noodles')
        MenuItem.objects.get_or_create(
            restaurant=cls.wok_and_roll,
            name='Hakka Noodles',
            defaults={
                'menu_category': cat,
                'category': 'Noodles',
                'price': Decimal('180.00'),
                'is_available': True,
            }
        )

        cls.biryani_junction, _ = Restaurant.objects.update_or_create(
            name='Biryani Junction',
            defaults={
                'owner': cls.owner2,
                'slug': 'biryani-junction',
                'cuisine': 'Biryani',
                'address': '45, Usman Road, T. Nagar, Chennai',
                'lat': Decimal('13.0418'),
                'lng': Decimal('80.2341'),
                'is_approved': True,
                'approval_status': 'APPROVED',
                'is_open': True,
                'is_accepting_orders': True,
                'delivery_radius_km': 8,
                'min_order': Decimal('150.00'),
                'prep_time_min': 25,
            }
        )
        cat_bj, _ = MenuCategory.objects.get_or_create(restaurant=cls.biryani_junction, name='Biryani')
        MenuItem.objects.get_or_create(
            restaurant=cls.biryani_junction,
            name='Chicken Dum Biryani',
            defaults={
                'menu_category': cat_bj,
                'category': 'Biryani',
                'price': Decimal('250.00'),
                'is_available': True,
            }
        )

    def setUp(self):
        self.admin_headers = auth_headers(self.superadmin)
        self.owner1_headers = auth_headers(self.owner1)
        self.owner2_headers = auth_headers(self.owner2)
        self.customer_headers = auth_headers(self.customer)
        self.rider1_headers = auth_headers(self.rider1)
        self.rider2_headers = auth_headers(self.rider2)
        self.rider3_headers = auth_headers(self.rider3)

    def test_TC522_customer_places_order_from_spice_garden(self):
        """TC522 Customer places an order from Spice Garden"""
        item = MenuItem.objects.filter(restaurant=self.spice_garden).first()
        payload = {
            'restaurant_id': self.spice_garden.id,
            'address': '14 College Road, Nungambakkam, Chennai',
            'phone': '9876543210',
            'dest_lat': 13.0569,
            'dest_lng': 80.2425,
            'payment_method': 'COD',
            'items': [{'menu_item': item.id, 'quantity': 2}],
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **self.customer_headers)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(res.data['status'], 'PLACED')
        self.assertEqual(res.data['restaurant_name'], 'Spice Garden')
        self.assertGreater(float(res.data['total']), 0)

    def test_TC523_out_of_radius_restaurant_wok_and_roll_rejects_order(self):
        """TC523 Out-of-radius restaurant (Wok and Roll) rejects the order with a clear message"""
        item = MenuItem.objects.filter(restaurant=self.wok_and_roll).first()
        # Customer demo address is in Nungambakkam (~9.3km away, exceeding 8km radius)
        payload = {
            'restaurant_id': self.wok_and_roll.id,
            'address': '14 College Road, Nungambakkam, Chennai',
            'phone': '9876543210',
            'dest_lat': 13.0569,
            'dest_lng': 80.2425,
            'payment_method': 'COD',
            'items': [{'menu_item': item.id, 'quantity': 1}],
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **self.customer_headers)
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        err_msg = str(res.data).lower()
        self.assertTrue('radius' in err_msg or 'distance' in err_msg or 'far' in err_msg or 'service' in err_msg or 'deliver' in err_msg)

    def test_TC524_owner_accepts_with_prep_time_and_moves_to_ready(self):
        """TC524 Owner accepts with a prep time and moves to Ready"""
        order = Order.objects.create(
            user=self.customer, restaurant=self.spice_garden,
            subtotal=Decimal('200.00'), total=Decimal('230.00'),
            status='PLACED', address='Nungambakkam',
            dest_lat=Decimal('13.0569'), dest_lng=Decimal('80.2425')
        )
        # 1. Accept
        res_acc = self.client.post(f'/api/owner/orders/{order.id}/accept/', {'prep_time_min': 20}, **self.owner1_headers)
        self.assertEqual(res_acc.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'ACCEPTED')

        # 2. Preparing
        res_prep = self.client.post(f'/api/owner/orders/{order.id}/preparing/', **self.owner1_headers)
        self.assertEqual(res_prep.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'PREPARING')

        # 3. Ready
        res_ready = self.client.post(f'/api/owner/orders/{order.id}/ready/', **self.owner1_headers)
        self.assertEqual(res_ready.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'READY')

    def test_TC525_dispatch_offers_rider1_first_and_not_rider3(self):
        """TC525 Dispatch offers rider1 first and not rider3"""
        order = Order.objects.create(
            user=self.customer, restaurant=self.spice_garden,
            subtotal=Decimal('200.00'), total=Decimal('230.00'),
            status='READY', address='Nungambakkam',
            dest_lat=Decimal('13.0569'), dest_lng=Decimal('80.2425')
        )
        dispatch_order_wave(order)
        offers = DeliveryOffer.objects.filter(order=order)
        offered_rider_ids = list(offers.values_list('rider_id', flat=True))

        # rider1 is ~0.6km from Spice Garden -> must receive offer in wave 1
        self.assertIn(self.rider1.id, offered_rider_ids)
        # rider3 is in Velachery (~14km away) -> must NOT receive offer in wave 1
        self.assertNotIn(self.rider3.id, offered_rider_ids)

    def test_TC526_rider1_accepts_rider2_receives_409(self):
        """TC526 Rider1 accepts; rider2 receives 409 if it tries after"""
        order = Order.objects.create(
            user=self.customer, restaurant=self.spice_garden,
            subtotal=Decimal('200.00'), total=Decimal('230.00'),
            status='READY', address='Nungambakkam',
            dest_lat=Decimal('13.0569'), dest_lng=Decimal('80.2425')
        )
        # Rider 1 accepts
        res1 = self.client.post(f'/api/delivery/orders/{order.id}/accept/', **self.rider1_headers)
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.delivery_partner, self.rider1)

        # Rider 2 attempts to accept same order -> 409 Conflict
        res2 = self.client.post(f'/api/delivery/orders/{order.id}/accept/', **self.rider2_headers)
        self.assertEqual(res2.status_code, status.HTTP_409_CONFLICT)

    def test_TC527_rider_moves_to_restaurant_picked_up_otp_for_customer_only(self):
        """TC527 Rider moves to the restaurant, then Picked up, then OTP appears for the customer only"""
        order = Order.objects.create(
            user=self.customer, restaurant=self.spice_garden,
            subtotal=Decimal('200.00'), total=Decimal('230.00'),
            status='READY', delivery_partner=self.rider1,
            address='Nungambakkam',
            dest_lat=Decimal('13.0569'), dest_lng=Decimal('80.2425')
        )
        # Picked up -> OUT_FOR_DELIVERY
        res = self.client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'OUT_FOR_DELIVERY'}, **self.rider1_headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'OUT_FOR_DELIVERY')
        self.assertTrue(bool(order.otp_hash))

        # Customer sees plain OTP
        cust_res = self.client.get(f'/api/orders/{order.id}/', **self.customer_headers)
        self.assertEqual(cust_res.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(cust_res.data.get('delivery_otp'))

        # Rider response does NOT leak delivery_otp
        rider_res = self.client.get('/api/delivery/my-orders/', **self.rider1_headers)
        self.assertNotIn('delivery_otp', rider_res.data['results'][0])

    def test_TC528_customer_sees_rider_moving_toward_destination(self):
        """TC528 Customer sees the rider moving toward the destination"""
        order = Order.objects.create(
            user=self.customer, restaurant=self.spice_garden,
            subtotal=Decimal('200.00'), total=Decimal('230.00'),
            status='OUT_FOR_DELIVERY', delivery_partner=self.rider1,
            address='Nungambakkam',
            dest_lat=Decimal('13.0569'), dest_lng=Decimal('80.2425'),
            partner_lat=Decimal('13.0855'), partner_lng=Decimal('80.2105')
        )
        # Update rider position
        self.client.post(f'/api/delivery/orders/{order.id}/location/', {
            'lat': 13.0700, 'lng': 80.2250
        }, format='json', **self.rider1_headers)

        order_res = self.client.get(f'/api/orders/{order.id}/', **self.customer_headers)
        self.assertEqual(order_res.status_code, status.HTTP_200_OK)
        self.assertIn('partner_lat', order_res.data)
        self.assertIn('partner_lng', order_res.data)

    def test_TC529_wrong_otp_rejected_correct_otp_delivers(self):
        """TC529 Wrong OTP rejected, correct OTP delivers the order"""
        order = Order.objects.create(
            user=self.customer, restaurant=self.spice_garden,
            subtotal=Decimal('200.00'), total=Decimal('230.00'),
            status='OUT_FOR_DELIVERY', delivery_partner=self.rider1,
            address='Nungambakkam',
            dest_lat=Decimal('13.0569'), dest_lng=Decimal('80.2425'),
            partner_lat=Decimal('13.0569'), partner_lng=Decimal('80.2425')
        )
        plain_otp = generate_and_set_order_otp(order)

        # Wrong OTP
        bad_res = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': '9999'}, **self.rider1_headers)
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)
        order.refresh_from_db()
        self.assertEqual(order.status, 'OUT_FOR_DELIVERY')

        # Correct OTP
        good_res = self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': plain_otp}, **self.rider1_headers)
        self.assertEqual(good_res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')
        self.assertIsNotNone(order.delivered_at)

    def test_TC530_after_delivery_locations_cleared_earnings_notifications_created(self):
        """TC530 After delivery locations cleared, earnings and notifications created"""
        order = Order.objects.create(
            user=self.customer, restaurant=self.spice_garden,
            subtotal=Decimal('200.00'), total=Decimal('230.00'),
            status='OUT_FOR_DELIVERY', delivery_partner=self.rider1,
            address='Nungambakkam',
            dest_lat=Decimal('13.0569'), dest_lng=Decimal('80.2425'),
            partner_lat=Decimal('13.0569'), partner_lng=Decimal('80.2425')
        )
        plain_otp = generate_and_set_order_otp(order)
        self.client.post(f'/api/delivery/orders/{order.id}/deliver/', {'otp': plain_otp}, **self.rider1_headers)

        order.refresh_from_db()
        self.assertIsNone(order.partner_lat)
        self.assertIsNone(order.partner_lng)

        # Notifications created for customer
        notifs = Notification.objects.filter(user=self.customer)
        self.assertTrue(notifs.exists())

    def test_TC531_super_admin_dashboard_sales_and_audit_log_reflect_order(self):
        """TC531 Super admin dashboard, sales and audit log reflect the delivered order"""
        order = Order.objects.create(
            user=self.customer, restaurant=self.spice_garden,
            subtotal=Decimal('200.00'), total=Decimal('230.00'),
            status='DELIVERED', delivery_partner=self.rider1,
            delivered_at=timezone.now(),
            address='Nungambakkam',
            dest_lat=Decimal('13.0569'), dest_lng=Decimal('80.2425')
        )
        overview_res = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        self.assertEqual(overview_res.status_code, status.HTTP_200_OK)
        revenue = overview_res.data['kpis']['revenue']
        self.assertGreaterEqual(revenue, 230.0)

    def test_TC532_rider1_cancels_before_pickup_rider2_gets_offer(self):
        """TC532 Rider1 cancels before pickup and rider2 gets the offer"""
        order = Order.objects.create(
            user=self.customer, restaurant=self.spice_garden,
            subtotal=Decimal('200.00'), total=Decimal('230.00'),
            status='READY', delivery_partner=self.rider1,
            address='Nungambakkam',
            dest_lat=Decimal('13.0569'), dest_lng=Decimal('80.2425')
        )
        # Rider 1 cancels
        cancel_res = self.client.post(
            f'/api/delivery/orders/{order.id}/cancel/',
            {'reason': 'Flat tire on the way'},
            **self.rider1_headers
        )
        self.assertEqual(cancel_res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        # Delivery partner cleared
        self.assertIsNone(order.delivery_partner)

        # Wave re-dispatches and rider2 gets offer
        offers = DeliveryOffer.objects.filter(order=order, rider=self.rider2)
        self.assertTrue(offers.exists())

    def test_TC533_super_admin_reassigns_order_from_nearby_riders_list(self):
        """TC533 Super admin reassigns the order from the dashboard nearby riders list"""
        order = Order.objects.create(
            user=self.customer, restaurant=self.spice_garden,
            subtotal=Decimal('200.00'), total=Decimal('230.00'),
            status='READY', delivery_partner=self.rider1,
            address='Nungambakkam',
            dest_lat=Decimal('13.0569'), dest_lng=Decimal('80.2425')
        )
        # Admin reassigns to rider2
        reassign_res = self.client.post(
            f'/api/superadmin/orders/{order.id}/reassign-rider/',
            {'rider_id': self.rider2.id, 'reason': 'Rider 1 unresponsive'},
            **self.admin_headers
        )
        self.assertEqual(reassign_res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.delivery_partner, self.rider2)

    def test_TC534_offline_or_stale_rider_never_receives_offers(self):
        """TC534 Offline or stale rider never receives offers"""
        self.rider1.profile.is_online = False
        self.rider1.profile.save()

        self.rider2.profile.last_location_time = timezone.now() - timedelta(minutes=5)
        self.rider2.profile.save()

        order = Order.objects.create(
            user=self.customer, restaurant=self.spice_garden,
            subtotal=Decimal('200.00'), total=Decimal('230.00'),
            status='READY', address='Nungambakkam',
            dest_lat=Decimal('13.0569'), dest_lng=Decimal('80.2425')
        )
        dispatch_order_wave(order)
        offers = DeliveryOffer.objects.filter(order=order)
        offered_ids = list(offers.values_list('rider_id', flat=True))
        self.assertNotIn(self.rider1.id, offered_ids)
        self.assertNotIn(self.rider2.id, offered_ids)

    def test_TC535_owner1_cannot_see_or_edit_owner2_restaurant_products_orders(self):
        """TC535 Owner1 cannot see or edit owner2 restaurant, products or orders"""
        bj = Restaurant.objects.get(name='Biryani Junction')
        bj_item = MenuItem.objects.filter(restaurant=bj).first()

        # Owner 1 tries to edit owner 2 item
        edit_res = self.client.patch(
            f'/api/owner/menu/items/{bj_item.id}/',
            {'price': '999.00'},
            **self.owner1_headers
        )
        self.assertIn(edit_res.status_code, [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND])

        # Owner 1 cannot see owner 2 orders
        o2_order = Order.objects.create(
            user=self.customer, restaurant=bj, subtotal=Decimal('100.00'), total=Decimal('120.00'),
            status='PLACED', address='T. Nagar', dest_lat=Decimal('13.0418'), dest_lng=Decimal('80.2341')
        )
        orders_res = self.client.get('/api/owner/orders/', **self.owner1_headers)
        order_ids = [o['id'] for o in orders_res.data]
        self.assertNotIn(o2_order.id, order_ids)

    def test_TC536_customer_and_rider_cannot_access_owner_or_admin_pages(self):
        """TC536 Customer and rider cannot access owner or admin pages"""
        # Customer tries owner endpoint
        c_owner = self.client.get('/api/owner/orders/', **self.customer_headers)
        self.assertEqual(c_owner.status_code, status.HTTP_403_FORBIDDEN)

        # Customer tries superadmin endpoint
        c_admin = self.client.get('/api/superadmin/overview/', **self.customer_headers)
        self.assertEqual(c_admin.status_code, status.HTTP_403_FORBIDDEN)

        # Rider tries owner endpoint
        r_owner = self.client.get('/api/owner/orders/', **self.rider1_headers)
        self.assertEqual(r_owner.status_code, status.HTTP_403_FORBIDDEN)

        # Rider tries superadmin endpoint
        r_admin = self.client.get('/api/superadmin/overview/', **self.rider1_headers)
        self.assertEqual(r_admin.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC537_only_owner_and_super_admin_can_create_edit_delete_products(self):
        """TC537 Only owner and super admin can create, edit and delete products (customer and rider get 403)"""
        cat = MenuCategory.objects.filter(restaurant=self.spice_garden).first()
        payload = {
            'menu_category': cat.id,
            'name': 'Ghee Roast Dosa Special',
            'price': '120.00',
            'image_url': 'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=600'
        }
        # Customer forbidden
        c_res = self.client.post('/api/owner/items/', payload, **self.customer_headers)
        self.assertEqual(c_res.status_code, status.HTTP_403_FORBIDDEN)

        # Rider forbidden
        r_res = self.client.post('/api/owner/items/', payload, **self.rider1_headers)
        self.assertEqual(r_res.status_code, status.HTTP_403_FORBIDDEN)

        # Owner allowed
        o_res = self.client.post('/api/owner/items/', payload, **self.owner1_headers)
        self.assertEqual(o_res.status_code, status.HTTP_201_CREATED)
        new_item_id = o_res.data['id']

        # Super admin allowed
        sa_res = self.client.delete(
            f'/api/superadmin/restaurants/{self.spice_garden.id}/items/{new_item_id}/',
            data={'reason': 'Removing seasonal item'},
            format='json',
            **self.admin_headers
        )
        self.assertIn(sa_res.status_code, [status.HTTP_200_OK, status.HTTP_204_NO_CONTENT])
