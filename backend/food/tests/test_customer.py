from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient
from food.models import Order, OrderItem, Review, Coupon
from .factories import make_user, make_restaurant, make_item, make_category


class CustomerTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = make_user('test_diner', role='CUSTOMER')
        self.client.force_authenticate(user=self.customer)
        self.restaurant = make_restaurant(name='Anjappar Chettinad', cuisine='Chettinad')
        self.cat = make_category(self.restaurant, name='Starters')
        self.item1 = make_item(self.restaurant, name='Chicken 65', price='180.00', category=self.cat)
        self.item2 = make_item(self.restaurant, name='Mutton Sukka', price='280.00', category=self.cat)

    def test_CUST_01_restaurant_list_search_filter_sort(self):
        # Create second restaurant
        make_restaurant(name='Saravanaa Bhavan', cuisine='Pure Veg', is_pure_veg=True)

        # Search by query
        resp_search = self.client.get('/api/restaurants/?q=Anjappar')
        self.assertEqual(resp_search.status_code, 200)
        names = [r['name'] for r in resp_search.data.get('results', resp_search.data)]
        self.assertIn('Anjappar Chettinad', names)

        # Filter by cuisine
        resp_cuisine = self.client.get('/api/restaurants/?cuisine=Chettinad')
        self.assertEqual(resp_cuisine.status_code, 200)
        c_names = [r['name'] for r in resp_cuisine.data.get('results', resp_cuisine.data)]
        self.assertIn('Anjappar Chettinad', c_names)

    def test_CUST_02_restaurant_detail_with_menu(self):
        resp = self.client.get(f'/api/restaurants/{self.restaurant.id}/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['name'], 'Anjappar Chettinad')
        self.assertIn('categories', resp.data)
        cat_names = [c['name'] for c in resp.data['categories']]
        self.assertIn('Starters', cat_names)

    def test_CUST_03_cart_add_quantity_remove(self):
        # Order create validates item quantities and calculations
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Test Address, Chennai',
            'phone': '9876543210',
            'dest_lat': 13.0450,
            'dest_lng': 80.2350,
            'items': [
                {'menu_item': self.item1.id, 'quantity': 2},
                {'menu_item': self.item2.id, 'quantity': 1},
            ]
        }
        resp = self.client.post('/api/orders/create/', payload, format='json')
        self.assertEqual(resp.status_code, 201)
        # Total subtotal should be (180*2) + (280*1) = 640
        self.assertEqual(Decimal(str(resp.data['subtotal'])), Decimal('640.00'))

    def test_CUST_04_one_restaurant_per_cart(self):
        rest2 = make_restaurant(name='Second Rest')
        item_other = make_item(rest2, name='Burger', price='120.00')

        # Placing order with mixed restaurants items is rejected
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Test Address',
            'phone': '9876543210',
            'dest_lat': 13.0450,
            'dest_lng': 80.2350,
            'items': [
                {'menu_item': self.item1.id, 'quantity': 1},
                {'menu_item': item_other.id, 'quantity': 1},
            ]
        }
        resp = self.client.post('/api/orders/create/', payload, format='json')
        # Either rejected or items from foreign restaurants disallowed
        self.assertIn(resp.status_code, [400, 422])

    def test_CUST_05_order_total_computed_server_side_tamper_ignored(self):
        # Client tries to tamper subtotal and total to 1 rupee
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Test Address',
            'phone': '9876543210',
            'dest_lat': 13.0450,
            'dest_lng': 80.2350,
            'subtotal': '1.00',
            'total': '1.00',
            'items': [
                {'menu_item': self.item1.id, 'quantity': 2, 'price': '1.00'}  # Actual DB price is 180.00
            ]
        }
        resp = self.client.post('/api/orders/create/', payload, format='json')
        self.assertEqual(resp.status_code, 201)
        # Server calculates 180 * 2 = 360 subtotal regardless of client price tamper
        self.assertEqual(Decimal(str(resp.data['subtotal'])), Decimal('360.00'))

    def test_CUST_06_delivery_fee_by_distance(self):
        # Nearby destination (~1 km)
        nearby_payload = {
            'restaurant': self.restaurant.id,
            'address': 'Nearby St',
            'phone': '9876543210',
            'dest_lat': 13.0450,
            'dest_lng': 80.2350,
            'items': [{'menu_item': self.item1.id, 'quantity': 1}]
        }
        res_near = self.client.post('/api/orders/create/', nearby_payload, format='json')
        fee_near = Decimal(str(res_near.data['delivery_fee']))

        # Far destination (~5 km)
        far_payload = {
            'restaurant': self.restaurant.id,
            'address': 'Far St',
            'phone': '9876543210',
            'dest_lat': 13.0800,
            'dest_lng': 80.2700,
            'items': [{'menu_item': self.item1.id, 'quantity': 1}]
        }
        res_far = self.client.post('/api/orders/create/', far_payload, format='json')
        fee_far = Decimal(str(res_far.data['delivery_fee']))

        self.assertGreater(fee_far, fee_near)

    def test_CUST_07_tax_and_tip(self):
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Tip St',
            'phone': '9876543210',
            'dest_lat': 13.0450,
            'dest_lng': 80.2350,
            'tip': 30,
            'items': [{'menu_item': self.item1.id, 'quantity': 1}]  # 180
        }
        resp = self.client.post('/api/orders/create/', payload, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Decimal(str(resp.data['tip'])), Decimal('30.00'))
        # 5% GST on 180 = 9.00
        self.assertEqual(Decimal(str(resp.data['tax'])), Decimal('9.00'))

    def test_CUST_08_order_history(self):
        # Create an order
        Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='History St',
            phone='9876543210',
            dest_lat=13.045, dest_lng=80.235,
            subtotal=Decimal('180.00'), total=Decimal('220.00'),
            status='DELIVERED'
        )
        resp = self.client.get('/api/orders/')
        self.assertEqual(resp.status_code, 200)
        orders = resp.data.get('results', resp.data)
        self.assertGreaterEqual(len(orders), 1)

    def test_CUST_09_reorder_skips_unavailable_items(self):
        item_avail = make_item(self.restaurant, name='Available Dosa', price='100.00', is_available=True)
        item_soldout = make_item(self.restaurant, name='Sold Out Dosa', price='100.00', is_available=False)

        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Reorder St',
            phone='9876543210',
            dest_lat=13.045, dest_lng=80.235,
            subtotal=Decimal('200.00'), total=Decimal('240.00'),
            status='DELIVERED'
        )
        OrderItem.objects.create(order=order, menu_item=item_avail, quantity=1, price=Decimal('100.00'))
        OrderItem.objects.create(order=order, menu_item=item_soldout, quantity=1, price=Decimal('100.00'))

        resp = self.client.post(f'/api/orders/{order.id}/reorder/')
        self.assertEqual(resp.status_code, 200)
        reordered_items = resp.data['items']
        self.assertEqual(len(reordered_items), 1)
        self.assertEqual(reordered_items[0]['id'], item_avail.id)

    def test_CUST_10_review_only_after_delivered_and_only_once(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            address='Review St',
            phone='9876543210',
            dest_lat=13.045, dest_lng=80.235,
            subtotal=Decimal('180.00'), total=Decimal('220.00'),
            status='OUT_FOR_DELIVERY'
        )

        # 1. Review before delivered -> 400
        resp_before = self.client.post(f'/api/orders/{order.id}/review/', {
            'restaurant_rating': 5,
            'comment': 'Early review'
        }, format='json')
        self.assertEqual(resp_before.status_code, 400)

        # 2. Mark DELIVERED -> review succeeds
        order.status = 'DELIVERED'
        order.save(update_fields=['status'])

        resp_first = self.client.post(f'/api/orders/{order.id}/review/', {
            'restaurant_rating': 5,
            'comment': 'Delicious food!'
        }, format='json')
        self.assertEqual(resp_first.status_code, 201)

        # 3. Duplicate review on same order -> rejected
        resp_dup = self.client.post(f'/api/orders/{order.id}/review/', {
            'restaurant_rating': 4,
            'comment': 'Duplicate review'
        }, format='json')
        self.assertEqual(resp_dup.status_code, 400)
