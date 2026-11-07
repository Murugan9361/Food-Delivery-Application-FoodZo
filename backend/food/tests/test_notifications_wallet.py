from decimal import Decimal
from rest_framework import status
from rest_framework.test import APITestCase
from food.models import Order, OrderItem, Notification, Wallet, WalletTransaction
from .factories import make_user, make_restaurant, make_item, auth_headers


class NotificationsWalletTests(APITestCase):
    def setUp(self):
        self.owner = make_user('notif_owner', role='RESTAURANT_OWNER', password='owner1234')
        self.restaurant = make_restaurant(self.owner, name='Wallet Resto', is_approved=True)
        self.item = make_item(self.restaurant, name='Biryani', price=250)

        self.customer = make_user('wallet_customer', role='CUSTOMER', password='cust1234')
        self.wallet, _ = Wallet.objects.get_or_create(user=self.customer, defaults={'balance': Decimal('1000.00')})
        self.wallet.balance = Decimal('1000.00')
        self.wallet.save()

    def test_TC190_notification_on_status_change(self):
        headers = auth_headers(self.customer)
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Test Road',
            'phone': '9999999999',
            'dest_lat': 13.0827,
            'dest_lng': 80.2707,
            'payment_method': 'COD',
            'items': [{'menu_item': self.item.id, 'quantity': 1}],
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **headers)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order_id = res.data['id']

        # Verify notification was generated for this order
        notif = Notification.objects.filter(user=self.customer, order_id=order_id).first()
        self.assertIsNotNone(notif)
        self.assertIn('Order Placed', notif.title)

    def test_TC191_unread_badge_count(self):
        Notification.objects.create(user=self.customer, title='Notif 1', body='Body 1', is_read=False)
        Notification.objects.create(user=self.customer, title='Notif 2', body='Body 2', is_read=False)
        Notification.objects.create(user=self.customer, title='Notif 3', body='Body 3', is_read=True)

        headers = auth_headers(self.customer)
        res = self.client.get('/api/notifications/', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['unread_count'], 2)

    def test_TC192_mark_notification_as_read(self):
        notif = Notification.objects.create(user=self.customer, title='Notif 1', body='Body 1', is_read=False)
        headers = auth_headers(self.customer)

        res = self.client.patch('/api/notifications/', {'id': notif.id}, format='json', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        notif.refresh_from_db()
        self.assertTrue(notif.is_read)

        # Bulk mark all as read
        Notification.objects.create(user=self.customer, title='Notif 2', body='Body 2', is_read=False)
        res_bulk = self.client.patch('/api/notifications/', {}, format='json', **headers)
        self.assertEqual(res_bulk.status_code, status.HTTP_200_OK)
        unread = Notification.objects.filter(user=self.customer, is_read=False).count()
        self.assertEqual(unread, 0)

    def test_TC193_wallet_balance_shown(self):
        headers = auth_headers(self.customer)
        res = self.client.get('/api/wallet/', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(float(res.data['balance']), 1000.0)

    def test_TC194_wallet_refund_on_cancellation(self):
        headers = auth_headers(self.customer)
        # Place order using WALLET
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Test Road',
            'phone': '9999999999',
            'dest_lat': 13.0827,
            'dest_lng': 80.2707,
            'payment_method': 'WALLET',
            'items': [{'menu_item': self.item.id, 'quantity': 1}],
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **headers)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        order_id = res.data['id']
        order_total = Decimal(str(res.data['total']))

        self.wallet.refresh_from_db()
        expected_balance_after_pay = Decimal('1000.00') - order_total
        self.assertEqual(self.wallet.balance, expected_balance_after_pay)

        # Cancel the order
        res_cancel = self.client.post(f'/api/orders/{order_id}/cancel/', **headers)
        self.assertEqual(res_cancel.status_code, status.HTTP_200_OK)

        # Wallet should be refunded back to 1000.00
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('1000.00'))

        # Check refund transaction
        tx = WalletTransaction.objects.filter(wallet=self.wallet, type='CREDIT').first()
        self.assertIsNotNone(tx)
        self.assertIn('Refund', tx.description)

    def test_TC195_wallet_used_at_checkout(self):
        headers = auth_headers(self.customer)
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Test Road',
            'phone': '9999999999',
            'dest_lat': 13.0827,
            'dest_lng': 80.2707,
            'payment_method': 'WALLET',
            'items': [{'menu_item': self.item.id, 'quantity': 2}],
        }
        res = self.client.post('/api/orders/create/', payload, format='json', **headers)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['payment_method'], 'WALLET')
        self.assertEqual(res.data['payment_status'], 'PAID')

        # Check insufficient balance scenario
        self.wallet.balance = Decimal('10.00')
        self.wallet.save()
        res_insufficient = self.client.post('/api/orders/create/', payload, format='json', **headers)
        self.assertEqual(res_insufficient.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Insufficient wallet balance', res_insufficient.data['detail'])

    def test_TC196_referral_credit(self):
        headers = auth_headers(self.customer)
        # Verify wallet top-up works and user has unique referral code
        self.assertTrue(bool(self.customer.profile.referral_code))

        topup_res = self.client.post('/api/wallet/', {'amount': '250.00'}, format='json', **headers)
        self.assertEqual(topup_res.status_code, status.HTTP_200_OK)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('1250.00'))
