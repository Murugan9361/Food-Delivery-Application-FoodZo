from decimal import Decimal
from rest_framework import status
from rest_framework.test import APITestCase
from food.models import Order
from .factories import make_user, make_restaurant, make_item, auth_headers


class RoleAccessTests(APITestCase):
    def setUp(self):
        # Users for the 3 distinct roles
        self.customer = make_user('role_cust', role='CUSTOMER', password='cust1234')
        self.customer2 = make_user('role_cust2', role='CUSTOMER', password='cust1234')

        self.ownerA = make_user('role_owner_a', role='RESTAURANT_OWNER', password='ownerA1234')
        self.restaurantA = make_restaurant(self.ownerA, name='Anjappar Resto A', is_approved=True)
        self.itemA = make_item(self.restaurantA, name='Chettinad Chicken', price=320)

        self.ownerB = make_user('role_owner_b', role='RESTAURANT_OWNER', password='ownerB1234')
        self.restaurantB = make_restaurant(self.ownerB, name='Bistro Resto B', is_approved=True)
        self.itemB = make_item(self.restaurantB, name='Mutton Biryani', price=450)

        self.rider = make_user('role_rider', role='DELIVERY', password='rider1234')
        self.rider2 = make_user('role_rider2', role='DELIVERY', password='rider1234')

        # Sample order for testing visibility
        self.orderA = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurantA,
            address='123 Anna Nagar, Chennai',
            phone='9876543210',
            dest_lat=Decimal('13.0418'),
            dest_lng=Decimal('80.2341'),
            subtotal=Decimal('320.00'),
            delivery_fee=Decimal('30.00'),
            tax=Decimal('16.00'),
            total=Decimal('366.00'),
            status='READY',
            delivery_otp='4321'
        )

    def test_TC252_customer_opens_owner_pages_blocked(self):
        headers = auth_headers(self.customer)
        endpoints = [
            '/api/owner/orders/',
            '/api/owner/restaurant/',
            '/api/owner/analytics/',
            '/api/owner/settlements/',
            '/api/owner/coupons/',
        ]
        for ep in endpoints:
            res = self.client.get(ep, **headers)
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN, f"Customer was not blocked on {ep}")

    def test_TC253_customer_opens_rider_dashboard_blocked(self):
        headers = auth_headers(self.customer)
        endpoints = [
            ('/api/delivery/available/', 'get'),
            ('/api/delivery/my-orders/', 'get'),
            ('/api/delivery/earnings/', 'get'),
            ('/api/delivery/online/', 'post'),
        ]
        for ep, method in endpoints:
            res = self.client.get(ep, **headers) if method == 'get' else self.client.post(ep, {}, **headers)
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN, f"Customer was not blocked on {ep}")

    def test_TC254_rider_opens_owner_pages_blocked(self):
        headers = auth_headers(self.rider)
        endpoints = [
            '/api/owner/orders/',
            '/api/owner/restaurant/',
            '/api/owner/analytics/',
            '/api/owner/settlements/',
        ]
        for ep in endpoints:
            res = self.client.get(ep, **headers)
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN, f"Rider was not blocked on {ep}")

    def test_TC255_rider_opens_customer_checkout_blocked(self):
        headers = auth_headers(self.rider)
        payload = {
            'restaurant': self.restaurantA.id,
            'address': 'Rider Home St',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'payment_method': 'COD',
            'items': [{'menu_item': self.itemA.id, 'quantity': 1}],
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **headers)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC256_owner_opens_rider_dashboard_blocked(self):
        headers = auth_headers(self.ownerA)
        endpoints = [
            '/api/delivery/available/',
            '/api/delivery/my-orders/',
            '/api/delivery/earnings/',
        ]
        for ep in endpoints:
            res = self.client.get(ep, **headers)
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN, f"Owner was not blocked on {ep}")

    def test_TC257_owner_places_customer_order_blocked(self):
        headers = auth_headers(self.ownerA)
        payload = {
            'restaurant': self.restaurantA.id,
            'address': 'Owner Villa',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'payment_method': 'COD',
            'items': [{'menu_item': self.itemA.id, 'quantity': 1}],
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **headers)
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC258_owner_sees_only_own_restaurant_data(self):
        headersA = auth_headers(self.ownerA)
        # Owner A accessing /api/owner/orders/ sees only restaurantA orders
        res = self.client.get('/api/owner/orders/', **headersA)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        orders = res.data if isinstance(res.data, list) else res.data.get('orders', [])
        ids = [o['id'] for o in orders]
        self.assertIn(self.orderA.id, ids)

        # Order created for Restaurant B
        orderB = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurantB,
            address='456 Beach Rd',
            phone='9876543210',
            dest_lat=Decimal('13.0418'),
            dest_lng=Decimal('80.2341'),
            subtotal=Decimal('450.00'),
            total=Decimal('500.00'),
            status='PLACED'
        )
        res_after = self.client.get('/api/owner/orders/', **headersA)
        orders_after = res_after.data if isinstance(res_after.data, list) else res_after.data.get('orders', [])
        ids_after = [o['id'] for o in orders_after]
        self.assertNotIn(orderB.id, ids_after)

    def test_TC259_rider_sees_only_ready_orders_near_them(self):
        # Create an order in PREPARING status
        Order.objects.create(
            user=self.customer,
            restaurant=self.restaurantA,
            address='789 Road',
            phone='9876543210',
            dest_lat=Decimal('13.0418'),
            dest_lng=Decimal('80.2341'),
            subtotal=Decimal('300.00'),
            total=Decimal('350.00'),
            status='PREPARING'
        )
        headers = auth_headers(self.rider)
        res = self.client.get('/api/delivery/available/', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        results = res.data.get('results', [])
        # Only READY orders should be present
        for o in results:
            self.assertEqual(o['status'], 'READY')

    def test_TC260_rider_sees_customer_phone_and_live_location_only_after_accepting(self):
        headers = auth_headers(self.rider)
        # 1. Before acceptance (in available orders list)
        res_avail = self.client.get('/api/delivery/available/', **headers)
        self.assertEqual(res_avail.status_code, status.HTTP_200_OK)
        results = res_avail.data.get('results', [])
        matching = next((o for o in results if o['id'] == self.orderA.id), None)
        self.assertIsNotNone(matching)
        self.assertIsNone(matching.get('customer_phone'))
        self.assertIsNone(matching.get('customer_live_lat'))

        # 2. After acceptance
        res_accept = self.client.post(f'/api/delivery/orders/{self.orderA.id}/accept/', **headers)
        self.assertEqual(res_accept.status_code, status.HTTP_200_OK)
        self.assertEqual(res_accept.data.get('customer_phone'), '9876543210')

    def test_TC261_customer_sees_only_own_orders(self):
        headers_cust2 = auth_headers(self.customer2)
        # Customer 2 attempts to view Customer 1's order
        res = self.client.get(f'/api/orders/{self.orderA.id}/', **headers_cust2)
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_TC262_customer_sees_rider_only_for_own_active_order(self):
        headers = auth_headers(self.customer)
        # Order A not assigned to rider yet
        res = self.client.get(f'/api/orders/{self.orderA.id}/', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIsNone(res.data.get('partner_lat'))
        self.assertIsNone(res.data.get('delivery_partner'))

        # Assign rider and set partner location
        self.orderA.delivery_partner = self.rider
        self.orderA.partner_lat = Decimal('13.0425')
        self.orderA.partner_lng = Decimal('80.2350')
        self.orderA.save()

        res_assigned = self.client.get(f'/api/orders/{self.orderA.id}/', **headers)
        self.assertEqual(res_assigned.status_code, status.HTTP_200_OK)
        self.assertEqual(float(res_assigned.data.get('partner_lat')), 13.0425)

        # Once DELIVERED, partner coordinates are cleared
        self.orderA.status = 'DELIVERED'
        self.orderA.save()
        res_delivered = self.client.get(f'/api/orders/{self.orderA.id}/', **headers)
        self.assertIsNone(res_delivered.data.get('partner_lat'))

    def test_TC263_owner_sees_rider_phone_only_after_rider_accepts(self):
        headers = auth_headers(self.ownerA)
        # 1. Before acceptance
        res_before = self.client.get('/api/owner/orders/', **headers)
        orders = res_before.data if isinstance(res_before.data, list) else res_before.data.get('orders', [])
        ord_data = next((o for o in orders if o['id'] == self.orderA.id), None)
        self.assertIsNotNone(ord_data)
        self.assertIsNone(ord_data.get('delivery_partner_phone'))

        # 2. After rider accepts
        self.orderA.delivery_partner = self.rider
        self.orderA.save()
        res_after = self.client.get('/api/owner/orders/', **headers)
        orders_after = res_after.data if isinstance(res_after.data, list) else res_after.data.get('orders', [])
        ord_after = next((o for o in orders_after if o['id'] == self.orderA.id), None)
        self.assertIsNotNone(ord_after)
        self.assertEqual(ord_after.get('delivery_partner_phone'), '9876543210')

    def test_TC264_logged_out_user_opens_protected_page_redirected(self):
        endpoints = [
            '/api/orders/',
            '/api/orders/create/',
            '/api/owner/orders/',
            '/api/delivery/available/',
            '/api/wallet/',
        ]
        for ep in endpoints:
            res = self.client.get(ep)
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED, f"Unauthenticated request allowed on {ep}")
