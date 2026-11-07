from rest_framework import status
from rest_framework.test import APITestCase
from food.models import Order
from .factories import make_user, make_restaurant, make_item, auth_headers


class SecurityTests(APITestCase):
    def setUp(self):
        self.owner_user = make_user('sec_owner', role='RESTAURANT_OWNER', password='owner1234')
        self.restaurant = make_restaurant(self.owner_user, name='Sec Resto', is_approved=True)
        self.item = make_item(self.restaurant, name='Sec Burger', price=200)

        self.customer = make_user('sec_customer', role='CUSTOMER', password='cust1234')
        self.rider = make_user('sec_rider', role='DELIVERY', password='rider1234')

    def test_SEC_01_unauthenticated_requests_blocked(self):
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

    def test_SEC_02_customer_cannot_access_owner_or_rider_apis(self):
        headers = auth_headers(self.customer)
        res_owner = self.client.get('/api/owner/orders/', **headers)
        self.assertEqual(res_owner.status_code, status.HTTP_403_FORBIDDEN)

        res_owner_resto = self.client.get('/api/owner/restaurant/', **headers)
        self.assertEqual(res_owner_resto.status_code, status.HTTP_403_FORBIDDEN)

        res_rider = self.client.get('/api/delivery/available/', **headers)
        self.assertEqual(res_rider.status_code, status.HTTP_403_FORBIDDEN)

    def test_SEC_03_rider_cannot_access_customer_order_create_or_owner_apis(self):
        headers = auth_headers(self.rider)
        res_owner = self.client.get('/api/owner/orders/', **headers)
        self.assertEqual(res_owner.status_code, status.HTTP_403_FORBIDDEN)

        res_resto_settings = self.client.patch('/api/owner/restaurant/', {'name': 'Hacked'}, **headers)
        self.assertEqual(res_resto_settings.status_code, status.HTTP_403_FORBIDDEN)

    def test_SEC_04_client_price_tampering_ignored(self):
        headers = auth_headers(self.customer)
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Sec Road, Chennai',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'payment_method': 'COD',
            'items': [{'menu_item': self.item.id, 'quantity': 2, 'price': 1.0}],
            'total': 2.0,
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **headers)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(id=res.data['id'])
        # Item price is 200, qty 2 => 400 subtotal, plus standard delivery/gst
        # Server must calculate actual price from DB and ignore client price
        self.assertGreaterEqual(float(order.total), 400.0)

    def test_SEC_05_sql_injection_and_xss_protection(self):
        # SQL Injection attempt in search
        sql_payload = "' OR '1'='1"
        res = self.client.get(f'/api/restaurants/?search={sql_payload}')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # XSS injection attempt in search
        xss_payload = "<script>alert('xss')</script>"
        res = self.client.get(f'/api/restaurants/?search={xss_payload}')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
