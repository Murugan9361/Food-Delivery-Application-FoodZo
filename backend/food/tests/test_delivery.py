from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient
from food.models import Order
from .factories import make_user, make_restaurant, make_item, make_order


class DeliveryTests(TestCase):
    def setUp(self):
        self.rider1 = make_user('rider_primary', role='DELIVERY', is_online=True)
        self.rider2 = make_user('rider_secondary', role='DELIVERY', is_online=True)
        self.customer = make_user('rider_test_cust', role='CUSTOMER')
        self.restaurant = make_restaurant(name='Rider Grill', is_approved=True)

        self.client1 = APIClient()
        self.client1.force_authenticate(user=self.rider1)

        self.client2 = APIClient()
        self.client2.force_authenticate(user=self.rider2)

    def test_DELIVERY_01_offline_rider_sees_no_orders(self):
        # When rider is offline, /api/delivery/available/ returns empty results
        self.rider1.profile.is_online = False
        self.rider1.profile.save()

        # An order is READY
        make_order(self.customer, self.restaurant, status='READY')

        resp = self.client1.get('/api/delivery/available/')
        self.assertEqual(resp.status_code, 200)
        orders = resp.data.get('results', resp.data)
        self.assertEqual(len(orders), 0)

    def test_DELIVERY_02_only_ready_orders_listed(self):
        # Create orders in various states
        make_order(self.customer, self.restaurant, status='PLACED')
        make_order(self.customer, self.restaurant, status='PREPARING')
        ready_order = make_order(self.customer, self.restaurant, status='READY')

        resp = self.client1.get('/api/delivery/available/')
        self.assertEqual(resp.status_code, 200)
        orders = resp.data.get('results', resp.data)
        ids = [o['id'] for o in orders]
        self.assertIn(ready_order.id, ids)
        self.assertEqual(len(orders), 1)

    def test_DELIVERY_03_two_riders_cannot_accept_same_order(self):
        order = make_order(self.customer, self.restaurant, status='READY')

        # Rider 1 accepts first
        res1 = self.client1.post(f'/api/delivery/orders/{order.id}/accept/')
        self.assertEqual(res1.status_code, 200)

        # Rider 2 tries to accept same order -> rejected
        res2 = self.client2.post(f'/api/delivery/orders/{order.id}/accept/')
        self.assertEqual(res2.status_code, 400)

    def test_DELIVERY_04_status_order_ready_out_for_delivery_delivered(self):
        order = make_order(
            self.customer, self.restaurant, status='READY', delivery_otp='7890',
            dest_lat=Decimal('13.045'), dest_lng=Decimal('80.235')
        )
        self.client1.post(f'/api/delivery/orders/{order.id}/accept/')

        # Transition to OUT_FOR_DELIVERY
        res_transit = self.client1.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'OUT_FOR_DELIVERY'})
        self.assertEqual(res_transit.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, 'OUT_FOR_DELIVERY')

        # Transition to DELIVERED with valid OTP
        res_deliv = self.client1.post(f'/api/delivery/orders/{order.id}/status/', {
            'status': 'DELIVERED',
            'delivery_otp': '7890'
        })
        self.assertEqual(res_deliv.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')

    def test_DELIVERY_05_only_assigned_rider_can_update(self):
        order = make_order(
            self.customer, self.restaurant, status='READY', delivery_partner=self.rider1
        )
        # Rider 2 tries to update status of Rider 1's order
        resp = self.client2.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'DELIVERED'})
        self.assertEqual(resp.status_code, 403)

    def test_DELIVERY_06_earnings_update_after_delivery(self):
        order = make_order(
            self.customer, self.restaurant, status='OUT_FOR_DELIVERY',
            delivery_partner=self.rider1, delivery_otp='9999', total='200.00', delivery_fee='40.00',
            dest_lat=Decimal('13.045'), dest_lng=Decimal('80.235')
        )

        res_earnings_before = self.client1.get('/api/delivery/earnings/')
        delivered_count_before = res_earnings_before.data.get('total_orders', 0)

        # Mark delivered
        self.client1.post(f'/api/delivery/orders/{order.id}/status/', {
            'status': 'DELIVERED',
            'delivery_otp': '9999'
        })

        res_earnings_after = self.client1.get('/api/delivery/earnings/')
        self.assertEqual(res_earnings_after.data.get('total_orders', 0), delivered_count_before + 1)
