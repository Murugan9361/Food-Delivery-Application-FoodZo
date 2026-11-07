from decimal import Decimal
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from food.models import Order, OrderItem, Review
from .factories import make_user, make_restaurant, make_item, auth_headers


class AnalyticsReviewsTests(APITestCase):
    def setUp(self):
        self.owner = make_user('analytics_owner', role='RESTAURANT_OWNER', password='owner1234')
        self.restaurant = make_restaurant(self.owner, name='Metrics Bistro', is_approved=True)
        self.item = make_item(self.restaurant, name='Signature Curry', price=350)
        self.customer = make_user('analytics_customer', role='CUSTOMER', password='cust1234')

        # Delivered order with review
        self.order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='10 Park Ave',
            phone='9876543210',
            dest_lat=13.0827,
            dest_lng=80.2707,
            subtotal=Decimal('350.00'),
            delivery_fee=Decimal('30.00'),
            tax=Decimal('17.50'),
            commission_amount=Decimal('52.50'),
            restaurant_earning=Decimal('297.50'),
            total=Decimal('402.50'),
            status='DELIVERED',
            payment_status='PAID',
        )
        OrderItem.objects.create(
            order=self.order,
            menu_item=self.item,
            quantity=2,
            price=Decimal('700.00'),
            unit_price=Decimal('350.00')
        )
        self.review = Review.objects.create(
            order=self.order,
            user=self.customer,
            restaurant=self.restaurant,
            restaurant_rating=5,
            comment='Delicious food and very fast delivery!'
        )

    def test_TC197_revenue_chart_loads(self):
        headers = auth_headers(self.owner)
        res = self.client.get('/api/owner/analytics/', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('daily', res.data)
        self.assertGreater(len(res.data['daily']), 0)
        self.assertGreaterEqual(res.data['total_revenue'], 400.0)

    def test_TC198_orders_by_hour_chart(self):
        headers = auth_headers(self.owner)
        res = self.client.get('/api/owner/analytics/', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('by_hour', res.data)
        self.assertIsInstance(res.data['by_hour'], list)

    def test_TC199_top_dishes_list(self):
        headers = auth_headers(self.owner)
        res = self.client.get('/api/owner/analytics/', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('top_items', res.data)
        self.assertEqual(len(res.data['top_items']), 1)
        self.assertEqual(res.data['top_items'][0]['menu_item__name'], 'Signature Curry')
        self.assertEqual(res.data['top_items'][0]['total_qty'], 2)

    def test_TC200_date_range_filter(self):
        headers = auth_headers(self.owner)
        res = self.client.get('/api/owner/analytics/?days=7', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('total_orders', res.data)
        self.assertEqual(res.data['total_orders'], 1)

    def test_TC201_review_list(self):
        headers = auth_headers(self.owner)
        res = self.client.get('/api/owner/reviews/', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]['comment'], 'Delicious food and very fast delivery!')
        self.assertEqual(res.data[0]['restaurant_rating'], 5)

    def test_TC202_owner_reply_to_review(self):
        headers = auth_headers(self.owner)
        payload = {'reply': 'Thank you so much for your kind words! Hope to see you again soon.'}
        res = self.client.post(f'/api/owner/reviews/{self.review.id}/reply/', payload, format='json', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.review.refresh_from_db()
        self.assertEqual(self.review.owner_reply, payload['reply'])
        self.assertIsNotNone(self.review.replied_at)

    def test_TC203_settlement_summary(self):
        headers = auth_headers(self.owner)
        res = self.client.get('/api/owner/settlements/', **headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('total_earning', res.data)
        self.assertGreaterEqual(float(res.data['total_earning']), 290.0)
        self.assertIn('daily', res.data)
        self.assertIn('commission_percent', res.data)
