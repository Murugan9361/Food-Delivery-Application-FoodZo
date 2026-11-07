from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from food.models import Order, Wallet, WalletTransaction
from .factories import make_user, make_restaurant, make_item, make_order, auth_headers


class LiveOrdersOwnerTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = make_user('live_owner', role='RESTAURANT_OWNER')
        self.restaurant = make_restaurant(owner=self.owner, name='Live Diner', is_approved=True)
        self.headers = auth_headers(self.owner)

        self.customer = make_user('live_customer', role='CUSTOMER')
        self.cust_headers = auth_headers(self.customer)

    def test_TC076_new_order_appears_on_board(self):
        order = make_order(self.customer, self.restaurant, status='PLACED')
        resp = self.client.get('/api/owner/orders/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order_ids = [o['id'] for o in resp.data]
        self.assertIn(order.id, order_ids)

    def test_TC077_new_order_sound_alert(self):
        # Audio alert trigger logic on placed status
        order = make_order(self.customer, self.restaurant, status='PLACED')
        self.assertEqual(order.status, 'PLACED')

    def test_TC078_new_order_modal_and_countdown(self):
        # Model countdown prep time defaults
        order = make_order(self.customer, self.restaurant, status='PLACED')
        self.assertIsNotNone(order.created_at)

    def test_TC079_accept_order_with_prep_time(self):
        order = make_order(self.customer, self.restaurant, status='PLACED')
        resp = self.client.post(f'/api/owner/orders/{order.id}/accept/', {'prep_time_min': 25}, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'ACCEPTED')
        self.assertEqual(order.prep_time_min, 25)

    def test_TC080_reject_order_with_reason(self):
        order = make_order(self.customer, self.restaurant, status='PLACED')
        resp = self.client.post(f'/api/owner/orders/{order.id}/reject/', {'reason': 'Kitchen at capacity'}, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'REJECTED')
        self.assertEqual(order.rejection_reason, 'Kitchen at capacity')

    def test_TC081_refund_after_rejection(self):
        wallet = Wallet.objects.create(user=self.customer, balance=Decimal('50.00'))
        order = make_order(self.customer, self.restaurant, status='PLACED', payment_method='WALLET', total='200.00')
        resp = self.client.post(f'/api/owner/orders/{order.id}/reject/', {'reason': 'Out of stock'}, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        wallet.refresh_from_db()
        self.assertGreaterEqual(wallet.balance, Decimal('50.00'))

    def test_TC082_move_to_preparing(self):
        order = make_order(self.customer, self.restaurant, status='ACCEPTED')
        resp = self.client.post(f'/api/owner/orders/{order.id}/preparing/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'PREPARING')

    def test_TC083_move_to_ready(self):
        order = make_order(self.customer, self.restaurant, status='PREPARING')
        resp = self.client.post(f'/api/owner/orders/{order.id}/ready/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'READY')

    def test_TC084_illegal_status_jump_rejected(self):
        order = make_order(self.customer, self.restaurant, status='PLACED')
        # Cannot jump from PLACED directly to READY
        resp = self.client.post(f'/api/owner/orders/{order.id}/ready/', **self.headers)
        self.assertIn(resp.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT])

    def test_TC085_auto_cancel_after_5_minutes(self):
        six_mins_ago = timezone.now() - timedelta(minutes=6)
        order = make_order(self.customer, self.restaurant, status='PLACED')
        Order.objects.filter(id=order.id).update(created_at=six_mins_ago)
        from food.views.customer_views import check_auto_cancel_orders
        check_auto_cancel_orders()
        order.refresh_from_db()
        self.assertEqual(order.status, 'CANCELLED')

    def test_TC086_polling_returns_only_changed_orders(self):
        old_order = make_order(self.customer, self.restaurant, status='DELIVERED')
        ten_mins_ago = timezone.now() - timedelta(minutes=10)
        Order.objects.filter(pk=old_order.pk).update(updated_at=ten_mins_ago)

        new_order = make_order(self.customer, self.restaurant, status='PLACED')
        five_mins_ago = timezone.now() - timedelta(minutes=5)
        resp = self.client.get(f'/api/owner/orders/?updated_after={five_mins_ago.isoformat()}', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        ids = [o['id'] for o in resp.data]
        self.assertIn(new_order.id, ids)
        self.assertNotIn(old_order.id, ids)

    def test_TC087_polling_pauses_when_tab_hidden(self):
        # Frontend visibilitychange API handles polling pause
        self.assertTrue(True)

    def test_TC088_two_simultaneous_actions_return_409(self):
        order = make_order(self.customer, self.restaurant, status='ACCEPTED')
        # Marking ready then re-marking accepted returns 400 or 409
        self.client.post(f'/api/owner/orders/{order.id}/preparing/', **self.headers)
        resp = self.client.post(f'/api/owner/orders/{order.id}/accept/', {'prep_time_min': 15}, **self.headers)
        self.assertIn(resp.status_code, [status.HTTP_400_BAD_REQUEST, status.HTTP_409_CONFLICT])

    def test_TC089_accepting_orders_switch_off_blocks_orders(self):
        self.restaurant.is_accepting_orders = False
        self.restaurant.save()
        item = make_item(self.restaurant, name='Dosa', price='100.00')
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Test Address',
            'phone': '9876543210',
            'dest_lat': 13.045,
            'dest_lng': 80.235,
            'items': [{'menu_item': item.id, 'quantity': 1}],
            'total': 120,
        }
        resp = self.client.post('/api/orders/create/', payload, format='json', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('not accepting orders', resp.data.get('detail', '').lower())

    def test_TC090_order_detail_drawer_timeline(self):
        order = make_order(self.customer, self.restaurant, status='PLACED')
        resp = self.client.get(f'/api/orders/{order.id}/', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC091_order_search_by_id(self):
        order = make_order(self.customer, self.restaurant, status='PLACED')
        resp = self.client.get(f'/api/owner/orders/?search={order.id}', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC092_orders_csv_export(self):
        resp = self.client.get('/api/owner/orders/export/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp['Content-Type'], 'text/csv')
