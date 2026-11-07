import io
from decimal import Decimal
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient
from food.models import Restaurant
from .factories import make_user, make_restaurant, make_item


class SettingsTests(TestCase):
    def setUp(self):
        self.owner = make_user('settings_owner', role='RESTAURANT_OWNER')
        self.restaurant = make_restaurant(
            owner=self.owner, name='Config Diner', is_approved=True,
            delivery_radius_km=Decimal('8.0'), min_order=Decimal('150.00')
        )
        self.customer = make_user('settings_diner', role='CUSTOMER')

        self.owner_client = APIClient()
        self.owner_client.force_authenticate(user=self.owner)

        self.cust_client = APIClient()
        self.cust_client.force_authenticate(user=self.customer)

    def test_SETTINGS_01_update_profile_hours_min_order_prep_time_radius(self):
        payload = {
            'cuisine': 'South Indian, Biryani',
            'min_order': 200,
            'prep_time_min': 30,
            'delivery_radius_km': 12,
            'packaging_charge': 15,
            'opening_time': '08:00:00',
            'closing_time': '23:00:00',
        }
        resp = self.owner_client.patch('/api/owner/restaurant/', payload, format='json')
        self.assertEqual(resp.status_code, 200)
        self.restaurant.refresh_from_db()
        self.assertEqual(self.restaurant.prep_time_min, 30)
        self.assertEqual(self.restaurant.min_order, Decimal('200.00'))
        self.assertEqual(self.restaurant.delivery_radius_km, Decimal('12.0'))

    def test_SETTINGS_02_validation_close_before_open_radius_range_bad_coords(self):
        # 1. Radius out of range (> 25)
        res_rad = self.owner_client.patch('/api/owner/restaurant/', {'delivery_radius_km': 30}, format='json')
        self.assertEqual(res_rad.status_code, 400)
        self.assertIn('delivery_radius_km', res_rad.data)

        # 2. Radius out of range (< 1)
        res_rad_low = self.owner_client.patch('/api/owner/restaurant/', {'delivery_radius_km': 0}, format='json')
        self.assertEqual(res_rad_low.status_code, 400)

        # 3. Bad coords (lat > 90)
        res_lat = self.owner_client.patch('/api/owner/restaurant/', {'lat': 99.0}, format='json')
        self.assertEqual(res_lat.status_code, 400)
        self.assertIn('lat', res_lat.data)

        # 4. Closing before opening
        res_hours = self.owner_client.patch('/api/owner/restaurant/', {
            'opening_time': '20:00:00',
            'closing_time': '08:00:00'
        }, format='json')
        self.assertEqual(res_hours.status_code, 400)
        self.assertIn('closing_time', res_hours.data)

    def test_SETTINGS_03_closed_restaurant_cannot_take_orders(self):
        self.restaurant.is_open = False
        self.restaurant.save(update_fields=['is_open'])
        item = make_item(self.restaurant, name='Dosa', price='100.00')

        resp = self.cust_client.post('/api/orders/create/', {
            'restaurant': self.restaurant.id,
            'address': 'Addr',
            'phone': '9876543210',
            'dest_lat': 13.045,
            'dest_lng': 80.235,
            'items': [{'menu_item': item.id, 'quantity': 1}]
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('closed', resp.data.get('detail', '').lower())

    def test_SETTINGS_04_min_order_and_radius_enforced_server_side(self):
        self.restaurant.min_order = Decimal('300.00')
        self.restaurant.delivery_radius_km = Decimal('4.0')
        self.restaurant.save(update_fields=['min_order', 'delivery_radius_km'])

        item = make_item(self.restaurant, name='Thali', price='100.00')

        # 1. Below min order (100 < 300)
        res_min = self.cust_client.post('/api/orders/create/', {
            'restaurant': self.restaurant.id,
            'address': 'Addr',
            'phone': '9876543210',
            'dest_lat': 13.045,
            'dest_lng': 80.235,
            'items': [{'menu_item': item.id, 'quantity': 1}]
        }, format='json')
        self.assertEqual(res_min.status_code, 400)
        self.assertIn('Minimum order', res_min.data.get('detail', ''))

        # 2. Outside radius (destination ~12km away)
        res_rad = self.cust_client.post('/api/orders/create/', {
            'restaurant': self.restaurant.id,
            'address': 'Far Addr',
            'phone': '9876543210',
            'dest_lat': 13.1500,
            'dest_lng': 80.3000,
            'items': [{'menu_item': item.id, 'quantity': 4}]  # 400 > 300 min
        }, format='json')
        self.assertEqual(res_rad.status_code, 400)
        self.assertIn('delivery radius', res_rad.data.get('detail', ''))

    def test_SETTINGS_05_image_upload_works_and_loads(self):
        # Create small test banner in memory
        file_obj = io.BytesIO()
        image = Image.new("RGB", size=(400, 200), color=(50, 150, 250))
        image.save(file_obj, 'jpeg')
        file_obj.seek(0)
        banner = SimpleUploadedFile("banner.jpg", file_obj.read(), content_type="image/jpeg")

        resp = self.owner_client.patch('/api/owner/restaurant/', {'banner': banner}, format='multipart')
        self.assertEqual(resp.status_code, 200)
        self.restaurant.refresh_from_db()
        self.assertTrue(bool(self.restaurant.banner))
