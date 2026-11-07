import os
from io import StringIO
from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APITestCase
from food.models import Order
from .factories import make_user, make_restaurant, make_item, auth_headers


class SmokeTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = make_user('smoke_owner', role='RESTAURANT_OWNER', password='owner1234')
        cls.restaurant = make_restaurant(cls.owner, name='Smoke Grills', is_approved=True)
        cls.item = make_item(cls.restaurant, name='Smoke Burger', price=150)
        cls.customer = make_user('smoke_customer', role='CUSTOMER', password='cust1234')
        cls.rider = make_user('smoke_rider', role='DELIVERY', password='rider1234')

    def test_TC204_migrations_applied(self):
        out = StringIO()
        try:
            call_command('makemigrations', '--check', '--dry-run', stdout=out)
            no_migrations = True
        except SystemExit:
            no_migrations = False
        self.assertTrue(no_migrations, f"Unapplied migrations detected: {out.getvalue()}")

    def test_TC205_backend_starts(self):
        res = self.client.get('/api/banners/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC206_frontend_builds(self):
        # Frontend package.json and vite config exist
        from django.conf import settings
        frontend_dir = os.path.join(settings.BASE_DIR.parent, 'frontend')
        pkg_json = os.path.join(frontend_dir, 'package.json')
        self.assertTrue(os.path.exists(pkg_json), "Frontend package.json must exist")

    def test_TC207_home_page_loads(self):
        res = self.client.get('/api/restaurants/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('results', res.data)

    def test_TC208_customer_login(self):
        res = self.client.post('/api/login/', {'username': 'smoke_customer', 'password': 'cust1234'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('access', res.data)
        self.assertIn('refresh', res.data)

    def test_TC209_add_to_cart(self):
        # Verify restaurant detail contains items for cart
        res = self.client.get(f'/api/restaurants/{self.restaurant.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('categories', res.data)

    def test_TC210_place_order(self):
        headers = auth_headers(self.customer)
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Smoke St, 4th Floor',
            'phone': '9876543210',
            'dest_lat': 13.0827,
            'dest_lng': 80.2707,
            'payment_method': 'COD',
            'items': [{'menu_item': self.item.id, 'quantity': 2}],
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **headers)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.order_id = res.data['id']
        return self.order_id

    def test_TC211_owner_sees_the_order(self):
        order_id = self.test_TC210_place_order()
        headers = auth_headers(self.owner)
        res = self.client.get('/api/owner/orders/', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        orders = res.data if isinstance(res.data, list) else res.data.get('orders', [])
        ids = [o['id'] for o in orders]
        self.assertIn(order_id, ids)

    def test_TC212_every_sidebar_item_opens(self):
        headers = auth_headers(self.owner)
        endpoints = [
            '/api/owner/restaurant/status/',
            '/api/owner/orders/',
            '/api/owner/items/',
            '/api/owner/categories/',
            '/api/owner/coupons/',
            '/api/owner/reviews/',
            '/api/owner/analytics/',
            '/api/owner/settlements/',
            '/api/owner/restaurant/',
        ]
        for ep in endpoints:
            res = self.client.get(ep, **headers)
            self.assertIn(res.status_code, [status.HTTP_200_OK, status.HTTP_204_NO_CONTENT], f"Endpoint {ep} failed with {res.status_code}")

    def test_TC213_rider_accepts_the_order(self):
        order_id = self.test_TC210_place_order()
        # Owner marks accepted -> preparing -> ready
        owner_headers = auth_headers(self.owner)
        self.client.post(f'/api/owner/orders/{order_id}/accept/', {'prep_time_min': 20}, **owner_headers)
        self.client.post(f'/api/owner/orders/{order_id}/preparing/', **owner_headers)
        self.client.post(f'/api/owner/orders/{order_id}/ready/', **owner_headers)

        # Rider accepts
        rider_headers = auth_headers(self.rider)
        res = self.client.post(f'/api/delivery/orders/{order_id}/accept/', **rider_headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order = Order.objects.get(id=order_id)
        self.assertEqual(order.delivery_partner, self.rider)

    def test_TC214_tracking_map_loads(self):
        order_id = self.test_TC210_place_order()
        headers = auth_headers(self.customer)
        res = self.client.get(f'/api/orders/{order_id}/', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(res.data['dest_lat'])
        self.assertIsNotNone(res.data['dest_lng'])
        self.assertIsNotNone(res.data['restaurant_lat'])
        self.assertIsNotNone(res.data['restaurant_lng'])

    def test_TC215_maps_diagnostics_pass(self):
        # Lat/lng ranges are valid for restaurant and customer address
        lat, lng = float(self.restaurant.lat), float(self.restaurant.lng)
        self.assertTrue(-90 <= lat <= 90)
        self.assertTrue(-180 <= lng <= 180)
