from decimal import Decimal
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from food.models import Order
from .factories import make_user, make_restaurant, make_item, make_order, auth_headers


class DeliveryRiderTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.rider1 = make_user('rider_tc_1', role='DELIVERY', is_online=True)
        self.headers1 = auth_headers(self.rider1)

        self.rider2 = make_user('rider_tc_2', role='DELIVERY', is_online=True)
        self.headers2 = auth_headers(self.rider2)

        self.restaurant = make_restaurant(name='Rider Diner', is_approved=True)
        self.customer = make_user('rider_cust', role='CUSTOMER')
        self.cust_headers = auth_headers(self.customer)

    def test_TC126_rider_online_toggle(self):
        resp = self.client.post('/api/delivery/online/', **self.headers1)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('is_online', resp.data)

    def test_TC127_offline_rider_sees_no_orders(self):
        self.rider1.profile.is_online = False
        self.rider1.profile.save()
        make_order(self.customer, self.restaurant, status='READY')
        resp = self.client.get('/api/delivery/available/', **self.headers1)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        results = resp.data.get('results', resp.data)
        self.assertEqual(len(results), 0)

    def test_TC128_only_ready_orders_listed(self):
        o_placed = make_order(self.customer, self.restaurant, status='PLACED')
        o_ready = make_order(self.customer, self.restaurant, status='READY')
        resp = self.client.get('/api/delivery/available/', **self.headers1)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        results = resp.data.get('results', resp.data)
        ids = [o['id'] for o in results]
        self.assertIn(o_ready.id, ids)
        self.assertNotIn(o_placed.id, ids)

    def test_TC129_accept_order(self):
        order = make_order(self.customer, self.restaurant, status='READY')
        resp = self.client.post(f'/api/delivery/orders/{order.id}/accept/', **self.headers1)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.delivery_partner, self.rider1)

    def test_TC130_two_riders_accept_same_order(self):
        order = make_order(self.customer, self.restaurant, status='READY')
        res1 = self.client.post(f'/api/delivery/orders/{order.id}/accept/', **self.headers1)
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        # Second rider gets conflict/error
        res2 = self.client.post(f'/api/delivery/orders/{order.id}/accept/', **self.headers2)
        self.assertIn(res2.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT])

    def test_TC131_picked_up_status(self):
        order = make_order(self.customer, self.restaurant, status='READY', delivery_partner=self.rider1)
        resp = self.client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'OUT_FOR_DELIVERY'}, format='json', **self.headers1)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'OUT_FOR_DELIVERY')

    def test_TC132_delivered_status(self):
        order = make_order(self.customer, self.restaurant, status='OUT_FOR_DELIVERY', delivery_partner=self.rider1, delivery_otp='8888')
        resp = self.client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'DELIVERED', 'delivery_otp': '8888'}, format='json', **self.headers1)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')

    def test_TC133_only_assigned_rider_can_update(self):
        order = make_order(self.customer, self.restaurant, status='READY', delivery_partner=self.rider1)
        resp = self.client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'OUT_FOR_DELIVERY'}, format='json', **self.headers2)
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC134_delivery_otp_shown_to_customer(self):
        order = make_order(self.customer, self.restaurant, status='OUT_FOR_DELIVERY', delivery_otp='7777')
        resp = self.client.get(f'/api/orders/{order.id}/', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data.get('delivery_otp'), '7777')

    def test_TC135_wrong_otp_rejected(self):
        order = make_order(self.customer, self.restaurant, status='OUT_FOR_DELIVERY', delivery_partner=self.rider1, delivery_otp='4321')
        resp = self.client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'DELIVERED', 'delivery_otp': '9999'}, format='json', **self.headers1)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC136_correct_otp_accepted(self):
        order = make_order(self.customer, self.restaurant, status='OUT_FOR_DELIVERY', delivery_partner=self.rider1, delivery_otp='4321')
        resp = self.client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'DELIVERED', 'delivery_otp': '4321'}, format='json', **self.headers1)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')

    def test_TC137_rider_earnings_update(self):
        order = make_order(self.customer, self.restaurant, status='OUT_FOR_DELIVERY', delivery_partner=self.rider1, delivery_otp='1111')
        self.client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'DELIVERED', 'delivery_otp': '1111'}, format='json', **self.headers1)
        resp = self.client.get('/api/delivery/earnings/', **self.headers1)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(resp.data.get('total_orders', 0), 1)

    def test_TC138_past_deliveries_list(self):
        make_order(self.customer, self.restaurant, status='DELIVERED', delivery_partner=self.rider1)
        resp = self.client.get('/api/delivery/my-orders/', **self.headers1)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
