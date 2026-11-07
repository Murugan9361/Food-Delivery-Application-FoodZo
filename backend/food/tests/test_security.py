import os
from rest_framework import status
from rest_framework.test import APITestCase
from django.conf import settings
from food.models import Order, MenuItem, MenuCategory, Coupon
from .factories import make_user, make_restaurant, make_item, make_category, make_coupon, auth_headers


class SecurityTests(APITestCase):
    def setUp(self):
        self.ownerA = make_user('sec_owner_a', role='RESTAURANT_OWNER', password='ownerA1234')
        self.restaurantA = make_restaurant(self.ownerA, name='Resto A', is_approved=True)
        self.catA = make_category(self.restaurantA, name='Cat A')
        self.itemA = make_item(self.restaurantA, category=self.catA, name='Item A', price=200)
        self.couponA = make_coupon(code='COUPONA10', restaurant=self.restaurantA, discount_type='FLAT', value=50)

        self.ownerB = make_user('sec_owner_b', role='RESTAURANT_OWNER', password='ownerB1234')
        self.restaurantB = make_restaurant(self.ownerB, name='Resto B', is_approved=True)
        self.catB = make_category(self.restaurantB, name='Cat B')
        self.itemB = make_item(self.restaurantB, category=self.catB, name='Item B', price=300)
        self.couponB = make_coupon(code='COUPONB20', restaurant=self.restaurantB, discount_type='FLAT', value=75)

        self.customer = make_user('sec_customer', role='CUSTOMER', password='cust1234')
        self.rider = make_user('sec_rider', role='DELIVERY', password='rider1234')

        # Order for Resto B
        self.orderB = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurantB,
            address='123 Test St',
            phone='9999999999',
            dest_lat=13.0827,
            dest_lng=80.2707,
            subtotal=300,
            delivery_fee=25,
            tax=15,
            total=340,
            status='PLACED'
        )

    def test_TC170_ownerA_cannot_read_ownerB_orders(self):
        headers = auth_headers(self.ownerA)
        res = self.client.get('/api/owner/orders/', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        orders = res.data if isinstance(res.data, list) else res.data.get('orders', [])
        order_ids = [o['id'] for o in orders]
        self.assertNotIn(self.orderB.id, order_ids)

    def test_TC171_ownerA_cannot_edit_ownerB_menu(self):
        headers = auth_headers(self.ownerA)
        # Attempt to modify Owner B's item
        res = self.client.patch(f'/api/owner/items/{self.itemB.id}/', {'name': 'Hacked Item'}, **headers)
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

        # Attempt to delete Owner B's category
        res_cat = self.client.delete(f'/api/owner/categories/{self.catB.id}/', **headers)
        self.assertEqual(res_cat.status_code, status.HTTP_404_NOT_FOUND)

    def test_TC172_ownerA_cannot_edit_ownerB_coupons(self):
        headers = auth_headers(self.ownerA)
        res = self.client.patch(f'/api/owner/coupons/{self.couponB.id}/', {'code': 'HACKED'}, **headers)
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_TC173_ownerA_cannot_edit_ownerB_settings(self):
        headers = auth_headers(self.ownerA)
        # Owner A's patch to /api/owner/restaurant/ only ever updates restaurantA, never restaurantB
        res = self.client.patch('/api/owner/restaurant/', {'name': 'Modified Resto A'}, **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.restaurantB.refresh_from_db()
        self.assertEqual(self.restaurantB.name, 'Resto B')

    def test_TC174_anonymous_blocked_on_protected_endpoints(self):
        endpoints = [
            ('/api/orders/', 'get'),
            ('/api/orders/create/', 'post'),
            ('/api/owner/orders/', 'get'),
            ('/api/delivery/available/', 'get'),
            ('/api/profile/', 'get'),
            ('/api/addresses/', 'get'),
        ]
        for url, method in endpoints:
            if method == 'get':
                res = self.client.get(url)
            else:
                res = self.client.post(url, {})
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED, f"Failed for {method.upper()} {url}")

    def test_TC175_customer_blocked_on_owner_endpoints(self):
        headers = auth_headers(self.customer)
        res_owner = self.client.get('/api/owner/orders/', **headers)
        self.assertEqual(res_owner.status_code, status.HTTP_403_FORBIDDEN)

        res_owner_resto = self.client.get('/api/owner/restaurant/', **headers)
        self.assertEqual(res_owner_resto.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC176_rider_blocked_on_owner_endpoints(self):
        headers = auth_headers(self.rider)
        res_owner = self.client.get('/api/owner/orders/', **headers)
        self.assertEqual(res_owner.status_code, status.HTTP_403_FORBIDDEN)

        res_resto_settings = self.client.patch('/api/owner/restaurant/', {'name': 'Hacked'}, **headers)
        self.assertEqual(res_resto_settings.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC177_client_price_tampering_ignored(self):
        headers = auth_headers(self.customer)
        payload = {
            'restaurant': self.restaurantA.id,
            'address': 'Sec Road, Chennai',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'payment_method': 'COD',
            'items': [{'menu_item': self.itemA.id, 'quantity': 2, 'price': 1.0}],
            'total': 2.0,
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **headers)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(id=res.data['id'])
        # Item price is 200, qty 2 => 400 subtotal, plus standard delivery/gst
        # Server must calculate actual price from DB and ignore client price
        self.assertGreaterEqual(float(order.total), 400.0)

    def test_TC178_api_key_not_in_source_code(self):
        # Scan source files to ensure no Google Maps API keys like AIza... are committed
        base_dir = settings.BASE_DIR.parent
        bad_keys = []
        for root, dirs, files in os.walk(base_dir):
            if any(p in root for p in ['node_modules', '.git', 'venv', '__pycache__', 'dist']):
                continue
            for file in files:
                if file.endswith(('.js', '.jsx', '.ts', '.tsx', '.py', '.html', '.json', '.md')):
                    # Exclude .env files which are gitignored and test_security itself
                    if file.startswith('.env') or file == 'test_security.py':
                        continue
                    filepath = os.path.join(root, file)
                    try:
                        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                            target_prefix = 'AIza' + 'Sy'
                            if target_prefix in content:
                                bad_keys.append(filepath)
                    except Exception:
                        pass
        self.assertEqual(bad_keys, [], f"Google Maps API Key found in tracked source files: {bad_keys}")

    def test_TC179_malicious_inputs_sanitized(self):
        # SQL Injection attempt in search
        sql_payload = "' OR '1'='1"
        res = self.client.get(f'/api/restaurants/?search={sql_payload}')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # XSS injection attempt in search
        xss_payload = "<script>alert('xss')</script>"
        res = self.client.get(f'/api/restaurants/?search={xss_payload}')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
