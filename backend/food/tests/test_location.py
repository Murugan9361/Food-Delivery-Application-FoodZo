from decimal import Decimal
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from food.models import Order
from .factories import make_user, make_restaurant, make_order


class LocationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.customer = make_user('loc_cust', role='CUSTOMER')
        self.rider = make_user('loc_rider', role='DELIVERY')
        self.restaurant = make_restaurant(name='GPS Diner', is_approved=True)

        self.order = make_order(
            self.customer, self.restaurant, status='OUT_FOR_DELIVERY',
            dest_lat=Decimal('13.0400'), dest_lng=Decimal('80.2300'),
            delivery_partner=self.rider, delivery_otp='4321'
        )

        self.cust_client = APIClient()
        self.cust_client.force_authenticate(user=self.customer)

        self.rider_client = APIClient()
        self.rider_client.force_authenticate(user=self.rider)

    def test_LOC_01_lat_lng_range_validation(self):
        # Invalid latitude (> 90)
        res_lat = self.cust_client.post(f'/api/orders/{self.order.id}/customer-location/', {
            'lat': 95.0,
            'lng': 80.0,
        }, format='json')
        self.assertEqual(res_lat.status_code, 400)

        # Invalid longitude (> 180)
        res_lng = self.cust_client.post(f'/api/orders/{self.order.id}/customer-location/', {
            'lat': 13.0,
            'lng': 195.0,
        }, format='json')
        self.assertEqual(res_lng.status_code, 400)

    def test_LOC_02_location_throttle_12_per_minute(self):
        # 12 requests succeed, 13th is throttled (429)
        hit_throttle = False
        for i in range(15):
            res = self.cust_client.post(f'/api/orders/{self.order.id}/customer-location/', {
                'lat': 13.0401,
                'lng': 80.2301,
                'source': 'GPS'
            }, format='json')
            if res.status_code == 429:
                hit_throttle = True
                break
        self.assertTrue(hit_throttle)

    def test_LOC_03_manual_mode_saves_with_source_manual(self):
        res = self.cust_client.post(f'/api/orders/{self.order.id}/customer-location/', {
            'lat': 13.0450,
            'lng': 80.2350,
            'source': 'MANUAL',
            'confirmed': True
        }, format='json')
        self.assertEqual(res.status_code, 200)
        self.order.refresh_from_db()
        self.assertTrue(self.order.is_manual_location)
        self.assertEqual(self.order.customer_location_source, 'MANUAL')

    @override_settings(DEBUG=False)
    def test_LOC_04_delivered_blocked_when_rider_far_in_gps_mode(self):
        # Rider is far (> 150m) from destination in GPS mode
        self.order.is_manual_location = False
        self.order.partner_lat = Decimal('13.1000')  # ~6.6km away
        self.order.partner_lng = Decimal('80.2300')
        self.order.save()

        res = self.rider_client.post(f'/api/delivery/orders/{self.order.id}/status/', {
            'status': 'DELIVERED'
        })
        self.assertEqual(res.status_code, 400)
        self.assertIn('away', res.data.get('detail', ''))

    def test_LOC_05_manual_mode_needs_delivery_otp(self):
        self.order.is_manual_location = True
        self.order.customer_location_source = 'MANUAL'
        self.order.save()

        # Without valid OTP -> fails
        res_fail = self.rider_client.post(f'/api/delivery/orders/{self.order.id}/status/', {
            'status': 'DELIVERED',
            'delivery_otp': '0000'
        })
        self.assertEqual(res_fail.status_code, 400)

        # With matching OTP -> succeeds
        res_pass = self.rider_client.post(f'/api/delivery/orders/{self.order.id}/status/', {
            'status': 'DELIVERED',
            'delivery_otp': '4321'
        })
        self.assertEqual(res_pass.status_code, 200)

    def test_LOC_06_customer_live_location_cleared_after_delivered(self):
        # Put live coords
        self.order.customer_live_lat = Decimal('13.0401')
        self.order.customer_live_lng = Decimal('80.2301')
        self.order.save()

        # Mark DELIVERED
        self.rider_client.post(f'/api/delivery/orders/{self.order.id}/status/', {
            'status': 'DELIVERED',
            'delivery_otp': '4321'
        })

        self.order.refresh_from_db()
        self.assertIsNone(self.order.customer_live_lat)
        self.assertIsNone(self.order.customer_live_lng)

    def test_LOC_07_rider_reads_customer_location_only_while_order_active(self):
        # Once order is DELIVERED, posting customer location returns 400 (not active tracking state)
        self.order.status = 'DELIVERED'
        self.order.save(update_fields=['status'])

        res = self.cust_client.post(f'/api/orders/{self.order.id}/customer-location/', {
            'lat': 13.0401,
            'lng': 80.2301
        }, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('active tracking state', res.data.get('detail', ''))
