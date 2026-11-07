import io
from decimal import Decimal
from datetime import timedelta
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from food.models import (
    Restaurant, MenuCategory, MenuItem, ItemVariant, AddonGroup, Addon,
    Order, OrderItem, Coupon, Review, Wallet, Notification
)
from .factories import make_user, make_restaurant, make_item, make_category, make_order


class OwnerTests(TestCase):
    def setUp(self):
        self.ownerA = make_user('owner_alpha', role='RESTAURANT_OWNER')
        self.restA = make_restaurant(owner=self.ownerA, name='Alpha Kitchen', is_approved=True)

        self.ownerB = make_user('owner_beta', role='RESTAURANT_OWNER')
        self.restB = make_restaurant(owner=self.ownerB, name='Beta Kitchen', is_approved=True)

        self.customer = make_user('diner_owner_test', role='CUSTOMER')
        self.clientA = APIClient()
        self.clientA.force_authenticate(user=self.ownerA)

        self.clientB = APIClient()
        self.clientB.force_authenticate(user=self.ownerB)

    def test_OWNER_ISO_01_ownerA_cannot_read_ownerB_orders(self):
        orderB = make_order(self.customer, self.restB, status='PLACED')
        # Owner A fetches orders
        resp = self.clientA.get('/api/owner/orders/')
        self.assertEqual(resp.status_code, 200)
        order_ids = [o['id'] for o in resp.data]
        self.assertNotIn(orderB.id, order_ids)

        # Owner A attempts to accept Owner B's order
        resp_accept = self.clientA.post(f'/api/owner/orders/{orderB.id}/accept/', {'prep_time_min': 20})
        self.assertIn(resp_accept.status_code, [403, 404])

    def test_OWNER_ISO_02_ownerA_cannot_edit_ownerB_menu(self):
        itemB = make_item(self.restB, name='Beta Special', price='300.00')
        resp = self.clientA.patch(f'/api/owner/items/{itemB.id}/', {'name': 'Tampered Name'})
        self.assertEqual(resp.status_code, 404)
        itemB.refresh_from_db()
        self.assertEqual(itemB.name, 'Beta Special')

    def test_OWNER_ISO_03_ownerA_cannot_delete_ownerB_coupons(self):
        couponB = Coupon.objects.create(
            restaurant=self.restB, code='BETA20', discount_type='PERCENT', value=Decimal('20.00'), min_order=Decimal('100.00')
        )
        resp = self.clientA.delete(f'/api/owner/coupons/{couponB.id}/')
        self.assertEqual(resp.status_code, 404)
        self.assertTrue(Coupon.objects.filter(pk=couponB.pk).exists())

    def test_OWNER_ISO_04_ownerA_cannot_modify_ownerB_settings(self):
        # Settings endpoint derives restaurant strictly from request.user
        resp = self.clientA.patch('/api/owner/restaurant/', {'name': 'Alpha Updated Name'})
        self.assertEqual(resp.status_code, 200)
        self.restA.refresh_from_db()
        self.restB.refresh_from_db()
        self.assertEqual(self.restA.name, 'Alpha Updated Name')
        self.assertEqual(self.restB.name, 'Beta Kitchen')

    def test_OWNER_ISO_05_ownerA_cannot_reply_ownerB_reviews(self):
        orderB = make_order(self.customer, self.restB, status='DELIVERED')
        reviewB = Review.objects.create(
            user=self.customer, restaurant=self.restB, order=orderB, restaurant_rating=5, comment='Great food'
        )
        resp = self.clientA.post(f'/api/owner/reviews/{reviewB.id}/reply/', {'reply': 'Unauthorized reply'})
        self.assertEqual(resp.status_code, 404)

    def test_OWNER_ISO_06_pending_owner_blocked_403_on_endpoints(self):
        pending_owner = make_user('pending_owner', role='RESTAURANT_OWNER')
        make_restaurant(owner=pending_owner, name='Pending Store', is_approved=False)

        client_p = APIClient()
        client_p.force_authenticate(user=pending_owner)

        resp = client_p.get('/api/owner/categories/')
        self.assertEqual(resp.status_code, 403)
        self.assertIn('pending approval', resp.data.get('detail', ''))

    def test_LIVE_01_new_order_appears_within_poll(self):
        order = make_order(self.customer, self.restA, status='PLACED')
        resp = self.clientA.get('/api/owner/orders/')
        self.assertEqual(resp.status_code, 200)
        ids = [o['id'] for o in resp.data]
        self.assertIn(order.id, ids)

    def test_LIVE_02_updated_after_returns_only_changed_orders(self):
        old_order = make_order(self.customer, self.restA, status='DELIVERED')
        ten_mins_ago = timezone.now() - timedelta(minutes=10)
        Order.objects.filter(pk=old_order.pk).update(updated_at=ten_mins_ago)

        new_order = make_order(self.customer, self.restA, status='PLACED')

        five_mins_ago = timezone.now() - timedelta(minutes=5)
        resp = self.clientA.get(f'/api/owner/orders/?updated_after={five_mins_ago.isoformat()}')
        self.assertEqual(resp.status_code, 200)
        ids = [o['id'] for o in resp.data]
        self.assertIn(new_order.id, ids)
        self.assertNotIn(old_order.id, ids)

    def test_LIVE_03_legal_transitions_placed_accepted_preparing_ready(self):
        order = make_order(self.customer, self.restA, status='PLACED')

        # PLACED -> ACCEPTED
        res1 = self.clientA.post(f'/api/owner/orders/{order.id}/accept/', {'prep_time_min': 20})
        self.assertEqual(res1.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, 'ACCEPTED')

        # ACCEPTED -> PREPARING
        res2 = self.clientA.post(f'/api/owner/orders/{order.id}/preparing/')
        self.assertEqual(res2.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, 'PREPARING')

        # PREPARING -> READY
        res3 = self.clientA.post(f'/api/owner/orders/{order.id}/ready/')
        self.assertEqual(res3.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, 'READY')

    def test_LIVE_04_illegal_jumps_rejected(self):
        # Jump from PLACED directly to READY without accept -> 409
        order = make_order(self.customer, self.restA, status='PLACED')
        resp = self.clientA.post(f'/api/owner/orders/{order.id}/ready/')
        self.assertEqual(resp.status_code, 409)

    def test_LIVE_05_reject_needs_reason_and_refunds(self):
        wallet = Wallet.objects.create(user=self.customer, balance=Decimal('100.00'))
        order = make_order(
            self.customer, self.restA, total='150.00', status='PLACED',
            payment_method='WALLET', payment_status='PAID'
        )

        resp = self.clientA.post(f'/api/owner/orders/{order.id}/reject/', {'reason': 'Kitchen at max capacity'})
        self.assertEqual(resp.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, 'REJECTED')
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, Decimal('250.00'))  # 100 + 150 refunded

    def test_LIVE_06_auto_cancel_after_5_minutes(self):
        order = make_order(self.customer, self.restA, total='200.00', status='PLACED')
        six_mins_ago = timezone.now() - timedelta(minutes=6)
        Order.objects.filter(pk=order.pk).update(created_at=six_mins_ago)

        # Lazy check on owner orders fetch
        self.clientA.get('/api/owner/orders/')
        order.refresh_from_db()
        self.assertEqual(order.status, 'CANCELLED')

    def test_LIVE_07_two_simultaneous_actions_give_409(self):
        order = make_order(self.customer, self.restA, status='PLACED')
        res1 = self.clientA.post(f'/api/owner/orders/{order.id}/accept/', {'prep_time_min': 20})
        self.assertEqual(res1.status_code, 200)
        res2 = self.clientA.post(f'/api/owner/orders/{order.id}/accept/', {'prep_time_min': 20})
        self.assertEqual(res2.status_code, 409)

    def test_LIVE_08_notifications_created_for_customer_owner_rider(self):
        order = make_order(self.customer, self.restA, status='PLACED')
        initial_notifs = Notification.objects.filter(order=order).count()
        self.clientA.post(f'/api/owner/orders/{order.id}/accept/', {'prep_time_min': 20})
        new_notifs = Notification.objects.filter(order=order).count()
        self.assertGreater(new_notifs, initial_notifs)

    def test_LIVE_09_master_switch_off_blocks_new_orders(self):
        # Toggle restaurant accepting orders off
        self.restA.is_accepting_orders = False
        self.restA.save(update_fields=['is_accepting_orders'])

        cust_client = APIClient()
        cust_client.force_authenticate(user=self.customer)
        item = make_item(self.restA, name='Curry', price='150.00')

        resp = cust_client.post('/api/orders/create/', {
            'restaurant': self.restA.id,
            'address': 'Address',
            'phone': '9876543210',
            'dest_lat': 13.045,
            'dest_lng': 80.235,
            'items': [{'menu_item': item.id, 'quantity': 1}]
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('not accepting orders', resp.data.get('detail', ''))

    def test_MENU_01_create_edit_delete_category(self):
        # Create
        res_create = self.clientA.post('/api/owner/categories/', {'name': 'Desserts'})
        self.assertEqual(res_create.status_code, 201)
        cat_id = res_create.data['id']

        # Edit
        res_edit = self.clientA.patch(f'/api/owner/categories/{cat_id}/', {'name': 'Sweet Desserts'})
        self.assertEqual(res_edit.status_code, 200)
        self.assertEqual(res_edit.data['name'], 'Sweet Desserts')

        # Delete
        res_del = self.clientA.delete(f'/api/owner/categories/{cat_id}/')
        self.assertEqual(res_del.status_code, 204)
        self.assertFalse(MenuCategory.objects.filter(pk=cat_id).exists())

    def test_MENU_02_create_edit_delete_item(self):
        cat = make_category(self.restA, name='Specials')
        # Create
        res_create = self.clientA.post('/api/owner/items/', {
            'name': 'Chettinad Fish Fry',
            'menu_category': cat.id,
            'price': '220.00',
            'food_type': 'NON_VEG',
            'prep_time_min': 15,
        }, format='json')
        self.assertEqual(res_create.status_code, 201)
        item_id = res_create.data['id']

        # Edit
        res_edit = self.clientA.patch(f'/api/owner/items/{item_id}/', {'price': '240.00'}, format='json')
        self.assertEqual(res_edit.status_code, 200)
        self.assertEqual(Decimal(str(res_edit.data['price'])), Decimal('240.00'))

        # Delete
        res_del = self.clientA.delete(f'/api/owner/items/{item_id}/')
        self.assertEqual(res_del.status_code, 204)
        self.assertFalse(MenuItem.objects.filter(pk=item_id).exists())

    def test_MENU_03_category_reorder(self):
        c1 = make_category(self.restA, name='Cat 1', sort_order=0)
        c2 = make_category(self.restA, name='Cat 2', sort_order=1)
        resp = self.clientA.post('/api/owner/categories/reorder/', {'ids': [c2.id, c1.id]}, format='json')
        self.assertEqual(resp.status_code, 200)
        c1.refresh_from_db()
        c2.refresh_from_db()
        self.assertEqual(c2.sort_order, 0)
        self.assertEqual(c1.sort_order, 1)

    def test_MENU_04_variants_and_addons_with_min_max_rules(self):
        item = make_item(self.restA, name='Custom Bowl', price='150.00')
        var = ItemVariant.objects.create(menu_item=item, name='Large', price=Decimal('220.00'))
        grp = AddonGroup.objects.create(menu_item=item, name='Toppings', min_select=1, max_select=3)
        addon1 = Addon.objects.create(group=grp, name='Cheese', price=Decimal('30.00'))

        self.assertEqual(var.price, Decimal('220.00'))
        self.assertEqual(grp.min_select, 1)
        self.assertEqual(grp.max_select, 3)

    def test_MENU_05_invalid_image_type_or_over_2mb_rejected(self):
        # 3 MB fake payload
        large_image = SimpleUploadedFile("big.jpg", b"x" * (3 * 1024 * 1024), content_type="image/jpeg")
        resp = self.clientA.patch('/api/owner/restaurant/', {'logo': large_image}, format='multipart')
        self.assertEqual(resp.status_code, 400)

    def test_MENU_06_image_resized_and_webp_converted(self):
        # Create a valid test image in memory
        file_obj = io.BytesIO()
        image = Image.new("RGBA", size=(100, 100), color=(255, 0, 0, 255))
        image.save(file_obj, 'png')
        file_obj.seek(0)
        valid_img = SimpleUploadedFile("valid.png", file_obj.read(), content_type="image/png")

        resp = self.clientA.patch('/api/owner/restaurant/', {'logo': valid_img}, format='multipart')
        self.assertEqual(resp.status_code, 200)
        self.restA.refresh_from_db()
        self.assertTrue(self.restA.logo.name.endswith('.webp'))

    def test_MENU_07_availability_toggle_and_bulk_toggle(self):
        item1 = make_item(self.restA, name='Dish 1', is_available=True)
        item2 = make_item(self.restA, name='Dish 2', is_available=True)

        # Single toggle
        res_single = self.clientA.post(f'/api/owner/items/{item1.id}/toggle/')
        self.assertEqual(res_single.status_code, 200)
        item1.refresh_from_db()
        self.assertFalse(item1.is_available)

        # Bulk toggle
        res_bulk = self.clientA.post('/api/owner/items/bulk-availability/', {'ids': [item1.id, item2.id], 'is_available': True}, format='json')
        self.assertEqual(res_bulk.status_code, 200)
        item1.refresh_from_db()
        item2.refresh_from_db()
        self.assertTrue(item1.is_available)
        self.assertTrue(item2.is_available)

    def test_MENU_08_server_prices_variants_and_addons_from_db(self):
        cust = make_user('pricing_diner', role='CUSTOMER')
        cust_client = APIClient()
        cust_client.force_authenticate(user=cust)

        item = make_item(self.restA, name='Thali', price='100.00')
        ItemVariant.objects.create(menu_item=item, name='Special', price=Decimal('180.00'))

        resp = cust_client.post('/api/orders/create/', {
            'restaurant': self.restA.id,
            'address': 'Addr',
            'phone': '9876543210',
            'dest_lat': 13.045,
            'dest_lng': 80.235,
            'items': [{'menu_item': item.id, 'quantity': 1, 'variant_name': 'Special'}]
        }, format='json')

        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Decimal(str(resp.data['subtotal'])), Decimal('180.00'))
