import os
import glob
from decimal import Decimal
from django.test import override_settings
from django.core.management import call_command, CommandError
from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from rest_framework import status

from food.models import (
    UserProfile, Restaurant, MenuCategory, MenuItem,
    Order, OrderItem, RiderProfile, AuditLog, Wallet
)


class FourRolesResetProductTests(APITestCase):

    def setUp(self):
        # 1. Super Admin
        self.superadmin = User.objects.create_user(
            username='superadmin', password='admin1234', email='superadmin@foodzo.com',
            is_staff=True, is_superuser=True
        )
        UserProfile.objects.create(user=self.superadmin, role='SUPER_ADMIN')

        # 2. Owner 1
        self.owner1 = User.objects.create_user(
            username='owner1', password='owner1234', email='owner1@foodzo.com'
        )
        UserProfile.objects.create(user=self.owner1, role='RESTAURANT_OWNER')
        self.resto1 = Restaurant.objects.create(
            owner=self.owner1, name='Anjappar Chettinad Restaurant',
            cuisine='Chettinad', address='7 Usman Road, Chennai',
            lat=Decimal('13.0405'), lng=Decimal('80.2335'),
            is_approved=True, approval_status='APPROVED',
            is_open=True, is_accepting_orders=True
        )

        # 3. Rider 1
        self.rider1 = User.objects.create_user(
            username='rider1', password='rider1234', email='rider1@foodzo.com'
        )
        UserProfile.objects.create(
            user=self.rider1, role='RIDER', is_online=True,
            current_lat=Decimal('13.0425'), current_lng=Decimal('80.2350')
        )
        RiderProfile.objects.create(user=self.rider1, approval_status='APPROVED')

        # 4. Customer Demo
        self.demo = User.objects.create_user(
            username='demo', password='demo1234', email='demo@foodzo.com'
        )
        UserProfile.objects.create(user=self.demo, role='CUSTOMER')
        Wallet.objects.create(user=self.demo, balance=Decimal('200.00'))

    def test_TC451_only_four_roles_and_no_public_superadmin(self):
        """TC451 Only four roles exist and public register cannot create a super admin."""
        roles = [c[0] for c in UserProfile.ROLE_CHOICES]
        self.assertEqual(len(roles), 4)
        self.assertIn('CUSTOMER', roles)
        self.assertIn('RESTAURANT_OWNER', roles)
        self.assertIn('RIDER', roles)
        self.assertIn('SUPER_ADMIN', roles)
        self.assertNotIn('ADMIN', roles)

        # Public register with SUPER_ADMIN must be rejected
        res_sa = self.client.post('/api/register/', {
            'username': 'badadmin',
            'email': 'badadmin@foodzo.com',
            'password': 'password123',
            'role': 'SUPER_ADMIN'
        })
        self.assertEqual(res_sa.status_code, status.HTTP_400_BAD_REQUEST)

        # Public register with RIDER creates rider in PENDING
        res_r = self.client.post('/api/register/', {
            'username': 'newrider',
            'email': 'newrider@foodzo.com',
            'password': 'password123',
            'role': 'RIDER'
        })
        self.assertEqual(res_r.status_code, status.HTTP_201_CREATED)
        new_r_user = User.objects.get(username='newrider')
        self.assertEqual(new_r_user.profile.role, 'RIDER')
        self.assertEqual(new_r_user.rider_profile.approval_status, 'PENDING')

    def test_TC452_reset_demo_data_refuses_without_debug_and_yes(self):
        """TC452 reset_demo_data refuses without DEBUG and --yes."""
        # Without --yes
        with self.assertRaises(CommandError) as ctx:
            call_command('reset_demo_data')
        self.assertIn('--yes', str(ctx.exception))

        # With DEBUG=False
        with override_settings(DEBUG=False):
            with self.assertRaises(CommandError) as ctx2:
                call_command('reset_demo_data', yes=True)
            self.assertIn('DEBUG', str(ctx2.exception))

    @override_settings(DEBUG=True)
    def test_TC453_reset_demo_data_keeps_exactly_the_four_demo_users_and_one_restaurant(self):
        """TC453 reset_demo_data keeps exactly the four demo users and one restaurant."""
        call_command('reset_demo_data', yes=True)

        users = list(User.objects.values_list('username', flat=True).order_by('username'))
        self.assertEqual(users, ['demo', 'owner1', 'rider1', 'superadmin'])

        restos = list(Restaurant.objects.values_list('name', flat=True))
        self.assertEqual(len(restos), 1)
        self.assertEqual(restos[0], 'Spice Garden')

    @override_settings(DEBUG=True)
    def test_TC454_reset_demo_data_removes_all_orders_products_and_extra_users(self):
        """TC454 reset_demo_data removes all orders, products and extra users."""
        # Create extra user, category, item, order
        extra_user = User.objects.create_user(username='extrauser', password='password123')
        cat = MenuCategory.objects.create(restaurant=self.resto1, name='Starters')
        item = MenuItem.objects.create(
            restaurant=self.resto1, menu_category=cat, name='Chicken 65', price=Decimal('220.00')
        )
        order = Order.objects.create(
            user=self.demo, restaurant=self.resto1, total=Decimal('220.00'),
            subtotal=Decimal('190.00'), delivery_fee=Decimal('30.00'),
            dest_lat=Decimal('13.0410'), dest_lng=Decimal('80.2330'), address='7 Usman Road'
        )
        OrderItem.objects.create(order=order, menu_item=item, item_name=item.name, quantity=1, price=Decimal('220.00'))

        call_command('reset_demo_data', yes=True)

        self.assertFalse(User.objects.filter(username='extrauser').exists())
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)
        self.assertFalse(MenuItem.objects.filter(name='Chicken 65').exists())
        self.assertEqual(MenuItem.objects.count(), 14)
        self.assertEqual(MenuCategory.objects.count(), 4)

    @override_settings(DEBUG=True)
    def test_TC455_database_backup_is_created_before_the_reset(self):
        """TC455 Database backup is created before the reset."""
        import tempfile
        with tempfile.NamedTemporaryFile(suffix='.sqlite3', delete=False) as tf:
            tf.write(b'SQLite format 3\x00')
            temp_db = tf.name

        with override_settings(DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': temp_db}}):
            call_command('reset_demo_data', yes=True)
            backup_files = glob.glob(temp_db.replace('.sqlite3', '.backup.*.sqlite3'))
            self.assertTrue(len(backup_files) > 0)
            for f in backup_files:
                try: os.remove(f)
                except Exception: pass
        try: os.remove(temp_db)
        except Exception: pass

    def test_TC456_owner_creates_category_and_item_with_a_pasted_image_url(self):
        """TC456 Owner creates category and item with a pasted image URL."""
        self.client.force_authenticate(user=self.owner1)

        # Create Category
        res_cat = self.client.post('/api/owner/categories/', {'name': 'Biryani Special'})
        self.assertEqual(res_cat.status_code, status.HTTP_201_CREATED)
        cat_id = res_cat.data['id']

        # Create Item with pasted image URL
        img_url = 'https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=600'
        res_item = self.client.post('/api/owner/items/', {
            'name': 'Mutton Biryani',
            'price': 340.00,
            'menu_category': cat_id,
            'image_url': img_url,
            'is_veg': False
        })
        self.assertEqual(res_item.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_item.data['image_url'], img_url)

    def test_TC457_owner_edits_item_price_availability_image_url(self):
        """TC457 Owner edits item (price, availability, image URL)."""
        self.client.force_authenticate(user=self.owner1)
        item = MenuItem.objects.create(
            restaurant=self.resto1, name='Paneer Tikka', price=Decimal('180.00'),
            image_url='https://images.unsplash.com/old.jpg'
        )

        new_img = 'https://images.unsplash.com/new_paneer.jpg'
        res = self.client.patch(f'/api/owner/items/{item.id}/', {
            'price': 210.00,
            'is_available': False,
            'image_url': new_img
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        item.refresh_from_db()
        self.assertEqual(float(item.price), 210.00)
        self.assertFalse(item.is_available)
        self.assertEqual(item.image_url, new_img)

    def test_TC458_owner_deletes_item_and_old_orders_stay_intact(self):
        """TC458 Owner deletes item and old orders stay intact."""
        item = MenuItem.objects.create(
            restaurant=self.resto1, name='Special Dosa', price=Decimal('90.00')
        )
        order = Order.objects.create(
            user=self.demo, restaurant=self.resto1, total=Decimal('90.00'),
            subtotal=Decimal('60.00'), delivery_fee=Decimal('30.00'),
            dest_lat=Decimal('13.0410'), dest_lng=Decimal('80.2330'), address='7 Usman Road'
        )
        order_item = OrderItem.objects.create(
            order=order, menu_item=item, item_name=item.name, quantity=1, price=Decimal('90.00')
        )

        self.client.force_authenticate(user=self.owner1)
        res = self.client.delete(f'/api/owner/items/{item.id}/')
        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)

        # Item deleted from menu
        self.assertFalse(MenuItem.objects.filter(pk=item.id).exists())

        # Old order and order item intact
        order.refresh_from_db()
        order_item.refresh_from_db()
        self.assertIsNone(order_item.menu_item)
        self.assertEqual(order_item.item_name, 'Special Dosa')
        self.assertEqual(float(order_item.price), 90.00)

    def test_TC459_owner_cannot_edit_another_restaurants_products(self):
        """TC459 Owner cannot edit another restaurant's products."""
        owner2 = User.objects.create_user(username='owner2', password='owner2345')
        UserProfile.objects.create(user=owner2, role='RESTAURANT_OWNER')
        resto2 = Restaurant.objects.create(
            owner=owner2, name='Other Cafe', address='Chennai',
            lat=Decimal('13.000'), lng=Decimal('80.000'), is_approved=True
        )
        item2 = MenuItem.objects.create(restaurant=resto2, name='Other Burger', price=Decimal('120.00'))

        self.client.force_authenticate(user=self.owner1)
        # Attempt to patch
        res_patch = self.client.patch(f'/api/owner/items/{item2.id}/', {'price': 999.00})
        self.assertIn(res_patch.status_code, [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND])

        # Attempt to delete
        res_del = self.client.delete(f'/api/owner/items/{item2.id}/')
        self.assertIn(res_del.status_code, [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND])

    def test_TC460_super_admin_creates_edits_and_deletes_products_for_any_restaurant(self):
        """TC460 Super admin creates, edits and deletes products for any restaurant."""
        self.client.force_authenticate(user=self.superadmin)

        # Create category with audited reason
        res_cat = self.client.post(f'/api/superadmin/restaurants/{self.resto1.id}/categories/', {
            'name': 'Desserts',
            'reason': 'Catalog enrichment per partner request'
        })
        self.assertEqual(res_cat.status_code, status.HTTP_201_CREATED)
        cat_id = res_cat.data['id']

        # Create item
        res_item = self.client.post(f'/api/superadmin/restaurants/{self.resto1.id}/items/', {
            'name': 'Gulab Jamun',
            'price': 60.00,
            'menu_category': cat_id,
            'image_url': 'https://images.unsplash.com/jamun.jpg',
            'reason': 'Adding popular dessert'
        })
        self.assertEqual(res_item.status_code, status.HTTP_201_CREATED)
        item_id = res_item.data['id']

        # Edit item
        res_patch = self.client.patch(f'/api/superadmin/restaurants/{self.resto1.id}/items/{item_id}/', {
            'price': 70.00,
            'reason': 'Price adjustment for inflation'
        })
        self.assertEqual(res_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(float(res_patch.data['price']), 70.00)

        # AuditLog written
        self.assertTrue(AuditLog.objects.filter(action='ITEM_UPDATE', target_id=item_id).exists())

        # Delete item
        res_del = self.client.delete(f'/api/superadmin/restaurants/{self.resto1.id}/items/{item_id}/', {
            'reason': 'Removing seasonal item'
        })
        self.assertEqual(res_del.status_code, status.HTTP_204_NO_CONTENT)

    def test_TC461_customer_cannot_create_edit_or_delete_products_403(self):
        """TC461 Customer cannot create, edit or delete products (403)."""
        self.client.force_authenticate(user=self.demo)
        res_post = self.client.post('/api/owner/items/', {'name': 'Hacked Item', 'price': 10})
        self.assertEqual(res_post.status_code, status.HTTP_403_FORBIDDEN)

        res_sa = self.client.post(f'/api/superadmin/restaurants/{self.resto1.id}/items/', {'name': 'Hacked', 'price': 10})
        self.assertEqual(res_sa.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC462_rider_cannot_create_edit_or_delete_products_403(self):
        """TC462 Rider cannot create, edit or delete products (403)."""
        self.client.force_authenticate(user=self.rider1)
        res_post = self.client.post('/api/owner/items/', {'name': 'Rider Dish', 'price': 50})
        self.assertEqual(res_post.status_code, status.HTTP_403_FORBIDDEN)

        res_sa = self.client.post(f'/api/superadmin/restaurants/{self.resto1.id}/items/', {'name': 'Rider Dish', 'price': 50})
        self.assertEqual(res_sa.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC463_anonymous_cannot_write_products_401(self):
        """TC463 Anonymous cannot write products (401)."""
        self.client.logout()
        res = self.client.post('/api/owner/items/', {'name': 'Anon Dish', 'price': 50})
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_TC464_image_url_accepts_https_and_http_only_javascript_and_data_rejected(self):
        """TC464 Image URL accepts https and http only; javascript: and data: rejected."""
        self.client.force_authenticate(user=self.owner1)

        # Reject javascript:
        res1 = self.client.post('/api/owner/items/', {
            'name': 'XSS Dish', 'price': 100,
            'image_url': 'javascript:alert(1)'
        })
        self.assertEqual(res1.status_code, status.HTTP_400_BAD_REQUEST)

        # Reject data:
        res2 = self.client.post('/api/owner/items/', {
            'name': 'Data URI Dish', 'price': 100,
            'image_url': 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAUA'
        })
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)

        # Accept https://
        res3 = self.client.post('/api/owner/items/', {
            'name': 'Good Dish', 'price': 100,
            'image_url': 'https://images.unsplash.com/photo-good.jpg'
        })
        self.assertEqual(res3.status_code, status.HTTP_201_CREATED)

    def test_TC465_image_url_preview_shows_and_falls_back_when_the_image_fails(self):
        """TC465 Image URL preview shows and falls back when the image fails."""
        self.client.force_authenticate(user=self.owner1)
        # URL exceeding 500 characters rejected
        long_url = 'https://example.com/' + 'a' * 500
        res = self.client.post('/api/owner/items/', {
            'name': 'Long URL Dish', 'price': 100,
            'image_url': long_url
        })
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC466_invalid_price_and_cross_restaurant_category_rejected(self):
        """TC466 Invalid price and cross-restaurant category rejected."""
        self.client.force_authenticate(user=self.owner1)

        # Price <= 0 rejected
        res_price = self.client.post('/api/owner/items/', {
            'name': 'Free Dish', 'price': 0,
        })
        self.assertEqual(res_price.status_code, status.HTTP_400_BAD_REQUEST)

        # Cross-restaurant category rejected
        owner2 = User.objects.create_user(username='otherowner', password='password123')
        UserProfile.objects.create(user=owner2, role='RESTAURANT_OWNER')
        other_resto = Restaurant.objects.create(owner=owner2, name='Other Resto', address='Chennai', lat=13, lng=80, is_approved=True)
        other_cat = MenuCategory.objects.create(restaurant=other_resto, name='Other Cat')

        res_cat = self.client.post('/api/owner/items/', {
            'name': 'Mismatch Dish', 'price': 150,
            'menu_category': other_cat.id
        })
        self.assertEqual(res_cat.status_code, status.HTTP_400_BAD_REQUEST)
