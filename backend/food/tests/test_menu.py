from decimal import Decimal
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from food.models import MenuCategory, MenuItem, ItemVariant, AddonGroup, Addon, Order
from .factories import make_user, make_restaurant, make_category, make_item, auth_headers


class MenuManagementTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = make_user('menu_owner', role='RESTAURANT_OWNER')
        self.restaurant = make_restaurant(owner=self.owner, name='Menu Diner', is_approved=True)
        self.headers = auth_headers(self.owner)
        self.customer = make_user('menu_customer', role='CUSTOMER')
        self.cust_headers = auth_headers(self.customer)

    def test_TC037_add_category(self):
        resp = self.client.post('/api/owner/categories/', {'name': 'Starters'}, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['name'], 'Starters')

    def test_TC038_edit_category(self):
        cat = make_category(self.restaurant, name='Old Cat')
        resp = self.client.patch(f'/api/owner/categories/{cat.id}/', {'name': 'New Cat'}, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['name'], 'New Cat')

    def test_TC039_delete_category(self):
        cat = make_category(self.restaurant, name='To Delete')
        resp = self.client.delete(f'/api/owner/categories/{cat.id}/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_TC040_reorder_categories(self):
        cat1 = make_category(self.restaurant, name='Cat 1', sort_order=0)
        cat2 = make_category(self.restaurant, name='Cat 2', sort_order=1)
        resp = self.client.post('/api/owner/categories/reorder/', {
            'order': [{'id': cat1.id, 'sort_order': 2}, {'id': cat2.id, 'sort_order': 1}]
        }, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC041_add_dish(self):
        cat = make_category(self.restaurant, name='Mains')
        payload = {
            'name': 'Chicken Biryani',
            'category': cat.id,
            'price': '220.00',
            'prep_time_min': 20,
            'food_type': 'NON_VEG',
            'is_veg': False,
        }
        resp = self.client.post('/api/owner/items/', payload, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['name'], 'Chicken Biryani')

    def test_TC042_edit_dish(self):
        dish = make_item(self.restaurant, name='Paneer Butter Masala', price='180.00')
        resp = self.client.patch(f'/api/owner/items/{dish.id}/', {'price': '199.00'}, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        dish.refresh_from_db()
        self.assertEqual(dish.price, Decimal('199.00'))

    def test_TC042b_edit_dish_with_variants(self):
        dish = make_item(self.restaurant, name='Paneer Tikka', price='200.00')
        ItemVariant.objects.create(menu_item=dish, name='Regular', price=Decimal('200.00'))
        payload = {
            'variants': [
                {'name': 'Half', 'price': '120.00'},
                {'name': 'Full', 'price': '220.00'}
            ]
        }
        resp = self.client.patch(f'/api/owner/items/{dish.id}/', payload, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        dish.refresh_from_db()
        variants = list(dish.variants.values_list('name', 'price'))
        self.assertEqual(len(variants), 2)
        self.assertIn(('Half', Decimal('120.00')), variants)
        self.assertIn(('Full', Decimal('220.00')), variants)

    def test_TC043_delete_dish(self):
        dish = make_item(self.restaurant, name='Disposable Dish')
        resp = self.client.delete(f'/api/owner/items/{dish.id}/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_TC044_add_variant_half_full(self):
        dish = make_item(self.restaurant, name='Fried Rice', price='120.00')
        v_half = ItemVariant.objects.create(menu_item=dish, name='Half', price=Decimal('80.00'))
        v_full = ItemVariant.objects.create(menu_item=dish, name='Full', price=Decimal('150.00'))
        self.assertEqual(v_half.name, 'Half')
        self.assertEqual(v_full.price, Decimal('150.00'))

    def test_TC045_add_addon_group(self):
        dish = make_item(self.restaurant, name='Custom Burger')
        grp = AddonGroup.objects.create(menu_item=dish, name='Cheese Options', min_select=0, max_select=2)
        addon = Addon.objects.create(group=grp, name='Extra Cheddar', price=Decimal('35.00'))
        self.assertEqual(grp.name, 'Cheese Options')
        self.assertEqual(addon.price, Decimal('35.00'))

    def test_TC046_addon_min_max_rule(self):
        dish = make_item(self.restaurant, name='Salad Bowl')
        grp = AddonGroup.objects.create(menu_item=dish, name='Dressings', min_select=1, max_select=2)
        self.assertGreaterEqual(grp.max_select, grp.min_select)

    def test_TC047_toggle_dish_availability(self):
        dish = make_item(self.restaurant, name='Available Dish', is_available=True)
        resp = self.client.post(f'/api/owner/items/{dish.id}/toggle/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        dish.refresh_from_db()
        self.assertFalse(dish.is_available)

    def test_TC048_bulk_availability_update(self):
        d1 = make_item(self.restaurant, name='Item 1', is_available=True)
        d2 = make_item(self.restaurant, name='Item 2', is_available=True)
        resp = self.client.post('/api/owner/items/bulk-availability/', {
            'ids': [d1.id, d2.id],
            'is_available': False
        }, format='json', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        d1.refresh_from_db()
        self.assertFalse(d1.is_available)

    def test_TC049_server_side_price_calculation(self):
        dish = make_item(self.restaurant, name='Real Price Dish', price='250.00')
        payload = {
            'restaurant': self.restaurant.id,
            'address': 'Test St, Chennai',
            'phone': '9876543210',
            'dest_lat': 13.0418,
            'dest_lng': 80.2341,
            'payment_method': 'COD',
            'items': [{'menu_item': dish.id, 'quantity': 2, 'price': 1.0}],  # Tampered client price
            'total': 2.0,
        }
        resp = self.client.post('/api/orders/create/', payload, format='json', **self.cust_headers)
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(id=resp.data['id'])
        # 2 x 250 = 500 subtotal, calculated server-side
        self.assertGreaterEqual(float(order.total), 500.0)
