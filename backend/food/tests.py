from django.test import TestCase
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from decimal import Decimal
from food.models import (
    UserProfile, Restaurant, MenuItem, Order, OrderItem,
    Coupon, Address, Favorite, Review, OrderEvent
)


def make_user(username, role, password='testpass123'):
    user, _ = User.objects.get_or_create(username=username, defaults={'email': f'{username}@test.com'})
    user.set_password(password)
    user.save()
    UserProfile.objects.update_or_create(user=user, defaults={'role': role, 'is_online': True})
    return user


def make_restaurant():
    return Restaurant.objects.create(
        name='Test Spice Corner', cuisine='South Indian', address='123 Test St, Chennai',
        lat=Decimal('13.0418'), lng=Decimal('80.2341'), is_open=True, is_approved=True,
        is_accepting_orders=True, delivery_radius_km=Decimal('10.0'), delivery_time_min=25
    )


def make_menu_item(restaurant, name='Biryani', price=100, is_available=True):
    return MenuItem.objects.create(
        restaurant=restaurant, name=name, price=Decimal(str(price)), is_available=is_available
    )


class OrderTotalAndCalculationTest(TestCase):
    def test_total_calculation_with_coupon_and_tip(self):
        customer = make_user('cust1', 'CUSTOMER')
        restaurant = make_restaurant()
        item1 = make_menu_item(restaurant, 'Dosa', 100)
        item2 = make_menu_item(restaurant, 'Vada', 50)

        # Coupon: 20% off, max 50
        Coupon.objects.create(
            code='SAVE20', discount_type='PERCENT', value=Decimal('20'),
            min_order=Decimal('100'), max_discount=Decimal('50'), is_active=True
        )

        client = APIClient()
        client.force_authenticate(user=customer)
        # Order: 2 Dosa (200) + 1 Vada (50) = 250 subtotal
        # Distance: 13.0418, 80.2341 to 13.0518, 80.2441 (~1.5 km)
        # delivery_fee = 20 + 6*1.5 = ~29
        # tax = 5% of 250 = 12.50, platform_fee = 5.00, tip = 20.00
        # discount = 20% of 250 = 50.00
        # total = 250 + delivery_fee + 12.50 + 5.00 + 20.00 - 50.00
        resp = client.post('/api/orders/create/', {
            'restaurant': restaurant.id,
            'address': 'Test St, T. Nagar',
            'phone': '9999999999',
            'dest_lat': 13.0518,
            'dest_lng': 80.2441,
            'coupon_code': 'SAVE20',
            'tip': 20,
            'payment_method': 'UPI',
            'items': [
                {'menu_item': item1.id, 'quantity': 2},
                {'menu_item': item2.id, 'quantity': 1},
            ]
        }, format='json')

        self.assertEqual(resp.status_code, 201)
        data = resp.data
        self.assertEqual(Decimal(str(data['subtotal'])), Decimal('250.00'))
        self.assertEqual(Decimal(str(data['discount'])), Decimal('50.00'))
        self.assertEqual(Decimal(str(data['tip'])), Decimal('20.00'))
        self.assertEqual(data['payment_status'], 'PAID')  # UPI marks PAID in test mode
        self.assertTrue(Decimal(str(data['delivery_fee'])) > Decimal('20.00'))


class DeliveryFeeFreeOver499Test(TestCase):
    def test_free_delivery_above_499(self):
        customer = make_user('cust_free', 'CUSTOMER')
        restaurant = make_restaurant()
        item = make_menu_item(restaurant, 'Special Thali', 500)

        client = APIClient()
        client.force_authenticate(user=customer)
        resp = client.post('/api/orders/create/', {
            'restaurant': restaurant.id,
            'address': 'Far away address',
            'phone': '9999999999',
            'dest_lat': 13.0800,
            'dest_lng': 80.2800,
            'items': [{'menu_item': item.id, 'quantity': 1}]
        }, format='json')

        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Decimal(str(resp.data['delivery_fee'])), Decimal('0.00'))


class CouponRulesTest(TestCase):
    def test_first_order_only_coupon(self):
        customer = make_user('cust_first', 'CUSTOMER')
        restaurant = make_restaurant()
        item = make_menu_item(restaurant, 'Combo', 200)

        Coupon.objects.create(
            code='FIRST50', discount_type='PERCENT', value=Decimal('50'),
            min_order=Decimal('100'), first_order_only=True, is_active=True
        )

        client = APIClient()
        client.force_authenticate(user=customer)

        # Validate works on 1st order
        val_resp1 = client.post('/api/coupons/validate/', {'code': 'FIRST50', 'subtotal': 200}, format='json')
        self.assertEqual(val_resp1.status_code, 200)
        self.assertTrue(val_resp1.data['valid'])

        # Create first order
        client.post('/api/orders/create/', {
            'restaurant': restaurant.id,
            'address': 'Addr', 'phone': '1234567890',
            'dest_lat': 13.0418, 'dest_lng': 80.2341,
            'items': [{'menu_item': item.id, 'quantity': 1}]
        }, format='json')

        # Validate rejected on 2nd order
        val_resp2 = client.post('/api/coupons/validate/', {'code': 'FIRST50', 'subtotal': 200}, format='json')
        self.assertEqual(val_resp2.status_code, 400)
        self.assertFalse(val_resp2.data['valid'])


class ReviewOnlyAfterDeliveredTest(TestCase):
    def test_review_blocked_before_delivered(self):
        customer = make_user('cust_rev', 'CUSTOMER')
        restaurant = make_restaurant()

        order = Order.objects.create(
            user=customer, restaurant=restaurant,
            address='Addr', phone='1234567890',
            dest_lat=13.04, dest_lng=80.23, status='OUT_FOR_DELIVERY'
        )

        client = APIClient()
        client.force_authenticate(user=customer)
        resp = client.post(f'/api/orders/{order.id}/review/', {
            'restaurant_rating': 5,
            'comment': 'Amazing!'
        }, format='json')

        self.assertEqual(resp.status_code, 400)

        # Mark delivered
        order.status = 'DELIVERED'
        order.save()

        resp2 = client.post(f'/api/orders/{order.id}/review/', {
            'restaurant_rating': 5,
            'comment': 'Amazing!'
        }, format='json')
        self.assertEqual(resp2.status_code, 201)


class ReorderAvailabilityTest(TestCase):
    def test_reorder_filters_unavailable_items(self):
        customer = make_user('cust_reorder', 'CUSTOMER')
        restaurant = make_restaurant()
        item1 = make_menu_item(restaurant, 'Available Dosa', 80, is_available=True)
        item2 = make_menu_item(restaurant, 'Sold Out Dosa', 90, is_available=False)

        order = Order.objects.create(
            user=customer, restaurant=restaurant,
            address='Addr', phone='1234567890',
            dest_lat=13.04, dest_lng=80.23, status='DELIVERED'
        )
        OrderItem.objects.create(order=order, menu_item=item1, quantity=2, price=80)
        OrderItem.objects.create(order=order, menu_item=item2, quantity=1, price=90)

        client = APIClient()
        client.force_authenticate(user=customer)
        resp = client.post(f'/api/orders/{order.id}/reorder/')
        self.assertEqual(resp.status_code, 200)
        items = resp.data['items']
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['id'], item1.id)


class OfflineRiderCannotSeeOrdersTest(TestCase):
    def test_offline_rider_sees_empty_list(self):
        rider = make_user('rider_offline', 'DELIVERY')
        rider.profile.is_online = False
        rider.profile.save()

        client = APIClient()
        client.force_authenticate(user=rider)
        resp = client.get('/api/delivery/available/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data['results']), 0)


class RolePermissionTest(TestCase):
    def setUp(self):
        self.customer = make_user('cust2', 'CUSTOMER')
        self.rider = make_user('rider2', 'DELIVERY')
        self.client = APIClient()

    def test_customer_cannot_access_delivery_endpoints(self):
        self.client.force_authenticate(user=self.customer)
        resp = self.client.get('/api/delivery/available/')
        self.assertEqual(resp.status_code, 403)

    def test_rider_cannot_create_order(self):
        restaurant = make_restaurant()
        item = make_menu_item(restaurant)
        self.client.force_authenticate(user=self.rider)
        resp = self.client.post('/api/orders/create/', {
            'restaurant': restaurant.id,
            'address': 'Addr', 'phone': '1234567890',
            'dest_lat': 13.0, 'dest_lng': 80.2,
            'items': [{'menu_item': item.id, 'quantity': 1}]
        }, format='json')
        self.assertEqual(resp.status_code, 403)


class DoubleAcceptTest(TestCase):
    def test_two_riders_cannot_accept_same_order(self):
        customer = make_user('cust3', 'CUSTOMER')
        rider1 = make_user('rider3a', 'DELIVERY')
        rider2 = make_user('rider3b', 'DELIVERY')
        restaurant = make_restaurant()

        order = Order.objects.create(
            user=customer, restaurant=restaurant,
            address='A', phone='1234567890',
            dest_lat=13.0, dest_lng=80.2, total=100, status='READY'
        )

        client1 = APIClient()
        client1.force_authenticate(user=rider1)
        client2 = APIClient()
        client2.force_authenticate(user=rider2)

        resp1 = client1.post(f'/api/delivery/orders/{order.id}/accept/')
        resp2 = client2.post(f'/api/delivery/orders/{order.id}/accept/')

        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(resp2.status_code, 400)


class DeliveredTooFarTest(TestCase):
    def setUp(self):
        from django.test.utils import override_settings
        self.override = override_settings(DEBUG=False)
        self.override.enable()

    def tearDown(self):
        self.override.disable()

    def test_delivered_blocked_when_too_far(self):
        customer = make_user('cust5', 'CUSTOMER')
        rider = make_user('rider5', 'DELIVERY')
        restaurant = make_restaurant()

        order = Order.objects.create(
            user=customer, restaurant=restaurant,
            address='A', phone='1234567890',
            dest_lat=13.0, dest_lng=80.2, total=100,
            status='OUT_FOR_DELIVERY', delivery_partner=rider,
            partner_lat=12.0, partner_lng=79.0,  # far away
        )

        client = APIClient()
        client.force_authenticate(user=rider)
        resp = client.post(f'/api/delivery/orders/{order.id}/status/', {'status': 'DELIVERED'})
        self.assertEqual(resp.status_code, 400)
        self.assertIn('away', resp.data['detail'])



# =============================================================
# MODULE A & B & C TESTS (10 New Tests)
# =============================================================
from datetime import timedelta
from django.utils import timezone
from food.models import MenuCategory, ItemVariant, AddonGroup, Addon, Wallet, WalletTransaction, Notification


class OwnerIsolationTest(TestCase):
    def test_owner_cannot_access_or_modify_other_restaurant_data(self):
        owner1 = make_user('own1', 'RESTAURANT_OWNER')
        owner2 = make_user('own2', 'RESTAURANT_OWNER')

        rest1 = Restaurant.objects.create(
            name='Rest 1', owner=owner1, cuisine='South Indian', address='Addr 1',
            lat=Decimal('13.04'), lng=Decimal('80.23'), is_approved=True, is_open=True
        )
        rest2 = Restaurant.objects.create(
            name='Rest 2', owner=owner2, cuisine='North Indian', address='Addr 2',
            lat=Decimal('13.05'), lng=Decimal('80.24'), is_approved=True, is_open=True
        )

        item2 = MenuItem.objects.create(restaurant=rest2, name='Butter Chicken', price=Decimal('250.00'))

        client = APIClient()
        client.force_authenticate(user=owner1)

        # Owner 1 tries to edit Owner 2's item
        resp = client.patch(f'/api/owner/items/{item2.id}/', {'name': 'Hacked Dish'})
        self.assertEqual(resp.status_code, 404)
        item2.refresh_from_db()
        self.assertEqual(item2.name, 'Butter Chicken')


class UnapprovedOwnerBlockedTest(TestCase):
    def test_unapproved_owner_blocked_with_403(self):
        owner = make_user('pending_own', 'RESTAURANT_OWNER')
        Restaurant.objects.create(
            name='Pending Diner', owner=owner, cuisine='Cafe', address='Beach Rd',
            lat=Decimal('13.04'), lng=Decimal('80.23'), is_approved=False
        )

        client = APIClient()
        client.force_authenticate(user=owner)
        resp = client.get('/api/owner/categories/')
        self.assertEqual(resp.status_code, 403)


class OwnerOrderAcceptRejectTest(TestCase):
    def test_owner_accept_and_reject_flow(self):
        owner = make_user('own_accept', 'RESTAURANT_OWNER')
        customer = make_user('cust_order', 'CUSTOMER')
        rest = Restaurant.objects.create(
            name='Active Cafe', owner=owner, cuisine='Cafe', address='MG Rd',
            lat=Decimal('13.04'), lng=Decimal('80.23'), is_approved=True, is_open=True, is_accepting_orders=True
        )
        order = Order.objects.create(
            user=customer, restaurant=rest, address='Home', phone='9876543210',
            dest_lat=Decimal('13.041'), dest_lng=Decimal('80.231'), total=Decimal('200.00'), status='PLACED'
        )

        client = APIClient()
        client.force_authenticate(user=owner)

        # Accept
        resp_acc = client.post(f'/api/owner/orders/{order.id}/accept/', {'prep_time_min': 25})
        self.assertEqual(resp_acc.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, 'ACCEPTED')
        self.assertEqual(order.prep_time_min, 25)

        # Create another order to reject
        order2 = Order.objects.create(
            user=customer, restaurant=rest, address='Home', phone='9876543210',
            dest_lat=Decimal('13.041'), dest_lng=Decimal('80.231'), total=Decimal('150.00'), status='PLACED'
        )
        resp_rej = client.post(f'/api/owner/orders/{order2.id}/reject/', {'reason': 'Out of ingredients'})
        self.assertEqual(resp_rej.status_code, 200)
        order2.refresh_from_db()
        self.assertEqual(order2.status, 'REJECTED')
        self.assertEqual(order2.rejection_reason, 'Out of ingredients')


class AutoCancelStaleOrdersTest(TestCase):
    def test_stale_order_auto_cancelled_with_wallet_refund(self):
        from food.views.customer_views import check_auto_cancel_orders
        customer = make_user('stale_cust', 'CUSTOMER')
        rest = make_restaurant()

        wallet = Wallet.objects.create(user=customer, balance=Decimal('50.00'))

        order = Order.objects.create(
            user=customer, restaurant=rest, address='Home', phone='9876543210',
            dest_lat=Decimal('13.041'), dest_lng=Decimal('80.231'), total=Decimal('100.00'),
            status='PLACED', payment_method='WALLET', payment_status='PAID'
        )
        # Manually backdate created_at to 6 minutes ago
        six_mins_ago = timezone.now() - timedelta(minutes=6)
        Order.objects.filter(pk=order.pk).update(created_at=six_mins_ago)

        check_auto_cancel_orders()

        order.refresh_from_db()
        self.assertEqual(order.status, 'CANCELLED')
        self.assertEqual(order.payment_status, 'REFUNDED')
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, Decimal('150.00'))  # 50 + 100 refunded


class OwnerAnalyticsTest(TestCase):
    def test_analytics_aggregations(self):
        owner = make_user('own_stats', 'RESTAURANT_OWNER')
        cust = make_user('cust_stats', 'CUSTOMER')
        rest = Restaurant.objects.create(
            name='Stats Bistro', owner=owner, cuisine='Bistro', address='Church St',
            lat=Decimal('13.04'), lng=Decimal('80.23'), is_approved=True, is_open=True
        )

        for _ in range(3):
            Order.objects.create(
                user=cust, restaurant=rest, address='Home', phone='9876543210',
                dest_lat=Decimal('13.041'), dest_lng=Decimal('80.231'), total=Decimal('300.00'),
                status='DELIVERED', payment_status='PAID'
            )

        client = APIClient()
        client.force_authenticate(user=owner)
        resp = client.get('/api/owner/analytics/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['total_orders'], 3)
        self.assertEqual(resp.data['total_revenue'], 900.0)


class VariantAndAddonPricingTest(TestCase):
    def test_server_side_variant_and_addon_price_recalculation(self):
        cust = make_user('cust_custom', 'CUSTOMER')
        rest = Restaurant.objects.create(
            name='Custom Diner', cuisine='Indian', address='Main Rd',
            lat=Decimal('13.040'), lng=Decimal('80.230'), is_approved=True, is_open=True, is_accepting_orders=True
        )
        biryani = MenuItem.objects.create(restaurant=rest, name='Dum Biryani', price=Decimal('200.00'), is_available=True)
        var_full = ItemVariant.objects.create(menu_item=biryani, name='Full', price=Decimal('350.00'))

        grp = AddonGroup.objects.create(menu_item=biryani, name='Sides', min_select=0, max_select=2)
        egg = Addon.objects.create(group=grp, name='Extra Egg', price=Decimal('20.00'), is_available=True)

        client = APIClient()
        client.force_authenticate(user=cust)

        # Place order with Full variant (350) + Extra Egg (20) = 370 unit price
        resp = client.post('/api/orders/create/', {
            'restaurant': rest.id,
            'address': 'Flat 1, Chennai',
            'phone': '9876543210',
            'dest_lat': Decimal('13.041'),
            'dest_lng': Decimal('80.231'),
            'items': [
                {
                    'menu_item': biryani.id,
                    'quantity': 2,
                    'variant_name': 'Full',
                    'addons': [{'id': egg.id}]
                }
            ]
        }, format='json')

        self.assertEqual(resp.status_code, 201)
        # Subtotal should be 370 * 2 = 740
        self.assertEqual(Decimal(str(resp.data['subtotal'])), Decimal('740.00'))


class DeliveryRadiusRejectionTest(TestCase):
    def test_delivery_outside_radius_is_rejected(self):
        cust = make_user('cust_far', 'CUSTOMER')
        rest = Restaurant.objects.create(
            name='Local Pizzeria', cuisine='Pizza', address='Local St',
            lat=Decimal('13.0400'), lng=Decimal('80.2300'),
            is_approved=True, is_open=True, is_accepting_orders=True,
            delivery_radius_km=Decimal('5.0')
        )
        item = MenuItem.objects.create(restaurant=rest, name='Margherita', price=Decimal('250.00'), is_available=True)

        client = APIClient()
        client.force_authenticate(user=cust)

        # Destination 15 km away (lat 13.15, lng 80.30)
        resp = client.post('/api/orders/create/', {
            'restaurant': rest.id,
            'address': 'Far Away, Chennai',
            'phone': '9876543210',
            'dest_lat': Decimal('13.1800'),
            'dest_lng': Decimal('80.3000'),
            'items': [{'menu_item': item.id, 'quantity': 1}]
        }, format='json')

        self.assertEqual(resp.status_code, 400)
        self.assertIn('delivery radius', resp.data['detail'])


class ScheduledOrderValidationTest(TestCase):
    def test_scheduled_order_must_be_45_min_in_advance(self):
        cust = make_user('cust_sched', 'CUSTOMER')
        rest = Restaurant.objects.create(
            name='Future Cafe', cuisine='Cafe', address='Future St',
            lat=Decimal('13.0400'), lng=Decimal('80.2300'),
            is_approved=True, is_open=True, is_accepting_orders=True
        )
        item = MenuItem.objects.create(restaurant=rest, name='Sandwich', price=Decimal('150.00'), is_available=True)

        client = APIClient()
        client.force_authenticate(user=cust)

        # Schedule only 10 minutes from now (invalid)
        too_soon = timezone.now() + timedelta(minutes=10)
        resp = client.post('/api/orders/create/', {
            'restaurant': rest.id,
            'address': 'Home',
            'phone': '9876543210',
            'dest_lat': Decimal('13.0410'),
            'dest_lng': Decimal('80.2310'),
            'scheduled_for': too_soon.isoformat(),
            'items': [{'menu_item': item.id, 'quantity': 1}]
        }, format='json')

        self.assertEqual(resp.status_code, 400)
        self.assertIn('45 minutes', resp.data['detail'])


class RestaurantSpecificCouponTest(TestCase):
    def test_coupon_restricted_to_other_restaurant_fails(self):
        cust = make_user('cust_coup', 'CUSTOMER')
        rest_a = Restaurant.objects.create(
            name='Restaurant A', cuisine='A', address='A',
            lat=Decimal('13.04'), lng=Decimal('80.23'), is_approved=True, is_open=True, is_accepting_orders=True
        )
        rest_b = Restaurant.objects.create(
            name='Restaurant B', cuisine='B', address='B',
            lat=Decimal('13.04'), lng=Decimal('80.23'), is_approved=True, is_open=True, is_accepting_orders=True
        )
        Coupon.objects.create(
            code='ONLYA20', restaurant=rest_a, discount_type='PERCENT',
            value=Decimal('20.00'), min_order=Decimal('100.00'), is_active=True
        )

        client = APIClient()
        client.force_authenticate(user=cust)

        resp = client.post('/api/coupons/validate/', {
            'code': 'ONLYA20',
            'subtotal': '200.00',
            'restaurant_id': rest_b.id,
        })

        self.assertEqual(resp.status_code, 400)
        self.assertIn('valid only at Restaurant A', resp.data['detail'])


class WalletPaymentAndRefundTest(TestCase):
    def test_wallet_payment_deduction_and_cancel_refund(self):
        cust = make_user('cust_wall', 'CUSTOMER')
        rest = Restaurant.objects.create(
            name='Wallet Cafe', cuisine='Cafe', address='Wallet St',
            lat=Decimal('13.04'), lng=Decimal('80.23'), is_approved=True, is_open=True, is_accepting_orders=True
        )
        item = MenuItem.objects.create(restaurant=rest, name='Salad', price=Decimal('200.00'), is_available=True)

        wallet = Wallet.objects.create(user=cust, balance=Decimal('500.00'))

        client = APIClient()
        client.force_authenticate(user=cust)

        # Place order with WALLET
        resp = client.post('/api/orders/create/', {
            'restaurant': rest.id,
            'address': 'Home',
            'phone': '9876543210',
            'dest_lat': Decimal('13.0410'),
            'dest_lng': Decimal('80.2310'),
            'payment_method': 'WALLET',
            'items': [{'menu_item': item.id, 'quantity': 1}]
        }, format='json')

        self.assertEqual(resp.status_code, 201)
        order_id = resp.data['id']
        total = Decimal(str(resp.data['total']))

        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, Decimal('500.00') - total)

        # Cancel order
        resp_cancel = client.post(f'/api/orders/{order_id}/cancel/')
        self.assertEqual(resp_cancel.status_code, 200)

        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, Decimal('500.00'))  # Full refund restored


class OwnerOrderTransitionsAndConflictTest(TestCase):
    def setUp(self):
        self.owner = make_user('owner_trans', 'RESTAURANT_OWNER')
        self.restaurant = Restaurant.objects.create(
            owner=self.owner, name='Owner Trans Kitchen', cuisine='Fast Food',
            address='123 Trans St', lat=Decimal('13.04'), lng=Decimal('80.23'),
            is_approved=True, is_open=True, is_accepting_orders=True
        )
        self.item = MenuItem.objects.create(
            restaurant=self.restaurant, name='Burger', price=Decimal('120.00'), is_available=True
        )
        self.customer = make_user('cust_trans', 'CUSTOMER')
        self.wallet = Wallet.objects.create(user=self.customer, balance=Decimal('500.00'))
        self.order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant, address='Test St',
            phone='9876543210', dest_lat=Decimal('13.041'), dest_lng=Decimal('80.231'),
            subtotal=Decimal('120.00'), total=Decimal('150.00'), payment_method='WALLET',
            payment_status='PAID', status='PLACED'
        )

    def test_status_transitions_and_409_conflict(self):
        client = APIClient()
        client.force_authenticate(user=self.owner)

        # 1. Accept order
        res_accept = client.post(f'/api/owner/orders/{self.order.id}/accept/', {'prep_time_min': 25})
        self.assertEqual(res_accept.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'ACCEPTED')
        self.assertEqual(self.order.prep_time_min, 25)
        self.assertTrue(bool(self.order.delivery_otp))

        # 2. Re-accepting already accepted order should return 409 Conflict
        res_conflict = client.post(f'/api/owner/orders/{self.order.id}/accept/', {'prep_time_min': 25})
        self.assertEqual(res_conflict.status_code, 409)

        # 3. Advance to PREPARING
        res_prep = client.post(f'/api/owner/orders/{self.order.id}/preparing/')
        self.assertEqual(res_prep.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'PREPARING')

        # 4. Advance to READY
        res_ready = client.post(f'/api/owner/orders/{self.order.id}/ready/')
        self.assertEqual(res_ready.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'READY')

    def test_reject_refunds_wallet_and_returns_conflict_if_already_modified(self):
        client = APIClient()
        client.force_authenticate(user=self.owner)

        # Reject placed order
        initial_balance = self.wallet.balance
        res_reject = client.post(f'/api/owner/orders/{self.order.id}/reject/', {'reason': 'Out of ingredients'})
        self.assertEqual(res_reject.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'REJECTED')
        self.assertEqual(self.order.rejection_reason, 'Out of ingredients')

        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, initial_balance + self.order.total)

        # Second reject on already REJECTED order returns 409 Conflict
        res_conflict = client.post(f'/api/owner/orders/{self.order.id}/reject/', {'reason': 'Again'})
        self.assertEqual(res_conflict.status_code, 409)


class OwnerAutoCancelStaleOrdersTest(TestCase):
    def test_lazy_auto_cancel_on_owner_order_fetch(self):
        from django.utils import timezone
        from datetime import timedelta

        owner = make_user('owner_stale', 'RESTAURANT_OWNER')
        rest = Restaurant.objects.create(
            owner=owner, name='Stale Rest', cuisine='Fast Food',
            address='Stale St', lat=Decimal('13.04'), lng=Decimal('80.23'),
            is_approved=True, is_open=True, is_accepting_orders=True
        )
        cust = make_user('cust_stale', 'CUSTOMER')
        w = Wallet.objects.create(user=cust, balance=Decimal('100.00'))

        order = Order.objects.create(
            user=cust, restaurant=rest, address='Stale St',
            phone='9876543210', dest_lat=Decimal('13.041'), dest_lng=Decimal('80.231'),
            subtotal=Decimal('100.00'), total=Decimal('120.00'), payment_method='WALLET',
            payment_status='PAID', status='PLACED'
        )
        # Set created_at to 6 minutes ago
        Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(minutes=6))

        client = APIClient()
        client.force_authenticate(user=owner)
        res = client.get('/api/owner/orders/')
        self.assertEqual(res.status_code, 200)

        order.refresh_from_db()
        self.assertEqual(order.status, 'CANCELLED')
        w.refresh_from_db()
        self.assertEqual(w.balance, Decimal('220.00'))


class ManualLocationAndOTPVerificationTest(TestCase):
    def test_manual_location_and_otp_handover(self):
        cust = make_user('cust_otp', 'CUSTOMER')
        rider = make_user('rider_otp', 'DELIVERY')
        rest = Restaurant.objects.create(
            name='OTP Diner', cuisine='Indian', address='OTP Road',
            lat=Decimal('13.0400'), lng=Decimal('80.2300'),
            is_approved=True, is_open=True, is_accepting_orders=True
        )
        order = Order.objects.create(
            user=cust, restaurant=rest, delivery_partner=rider, address='OTP Road',
            phone='9876543210', dest_lat=Decimal('13.0400'), dest_lng=Decimal('80.2300'),
            subtotal=Decimal('200.00'), total=Decimal('240.00'), status='OUT_FOR_DELIVERY',
            delivery_otp='5432'
        )

        client = APIClient()

        # Customer switches to manual location > 2km without confirmation
        client.force_authenticate(user=cust)
        res_unconfirmed = client.post(f'/api/orders/{order.id}/customer-location/', {
            'lat': 13.0800,  # ~4.4km away
            'lng': 80.2300,
            'source': 'MANUAL',
            'confirmed': False
        }, format='json')
        self.assertEqual(res_unconfirmed.status_code, 400)
        self.assertTrue(res_unconfirmed.data.get('requires_confirmation'))

        # Customer confirms location change
        res_confirmed = client.post(f'/api/orders/{order.id}/customer-location/', {
            'lat': 13.0800,
            'lng': 80.2300,
            'source': 'MANUAL',
            'confirmed': True
        }, format='json')
        self.assertEqual(res_confirmed.status_code, 200)
        order.refresh_from_db()
        self.assertTrue(order.is_manual_location)
        self.assertEqual(order.customer_location_source, 'MANUAL')

        # Rider marks delivered without OTP -> should fail
        client.force_authenticate(user=rider)
        res_fail = client.post(f'/api/delivery/orders/{order.id}/status/', {
            'status': 'DELIVERED',
            'delivery_otp': '0000'
        })
        self.assertEqual(res_fail.status_code, 400)

        # Rider marks delivered with valid OTP -> succeeds
        res_succ = client.post(f'/api/delivery/orders/{order.id}/status/', {
            'status': 'DELIVERED',
            'delivery_otp': '5432'
        })
        self.assertEqual(res_succ.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')

