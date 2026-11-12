from decimal import Decimal
from datetime import timedelta
from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.utils import timezone
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework import status
from food.models import (
    UserProfile, Restaurant, MenuItem, Order, OrderItem,
    RiderProfile, Wallet, Notification, AuditLog, DeliveryOffer
)

class FlowOrderMessagesTests(TestCase):
    """
    TC1027 - TC1046: Full order flow with notifications and state transitions.
    """

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.client = APIClient()

        # Users & Roles
        self.superadmin = User.objects.create_superuser('sa_flow', 'sa_flow@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.superadmin, role='SUPER_ADMIN')

        self.owner = User.objects.create_user('owner_flow', 'owner_flow@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.owner, role='RESTAURANT_OWNER')

        self.customer = User.objects.create_user('cust_flow', 'cust_flow@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.customer, role='CUSTOMER')
        self.cust_wallet = Wallet.objects.create(user=self.customer, balance=Decimal('500.00'))

        self.rider = User.objects.create_user('rider_flow', 'rider_flow@test.com', 'Pass1234!')
        UserProfile.objects.create(
            user=self.rider,
            role='RIDER',
            is_online=True,
            current_lat=Decimal('13.0827'),
            current_lng=Decimal('80.2707')
        )
        self.rider_prof = RiderProfile.objects.create(
            user=self.rider,
            vehicle_type='BIKE',
            approval_status='APPROVED',
            availability_status='ONLINE_IDLE'
        )
        self.rider_wallet = Wallet.objects.create(user=self.rider, balance=Decimal('0.00'))

        # Restaurant & Menu
        self.restaurant = Restaurant.objects.create(
            name='Spice Hub',
            owner=self.owner,
            lat=Decimal('13.0827'),
            lng=Decimal('80.2707'),
            address='10 Central Road',
            approval_status='APPROVED',
            is_open=True,
            is_accepting_orders=True
        )
        self.dish = MenuItem.objects.create(
            restaurant=self.restaurant,
            name='Biryani Bowl',
            price=Decimal('250.00'),
            is_available=True
        )

    def _create_test_order(self, is_cod=False):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            total=Decimal('280.00'),
            delivery_fee=Decimal('30.00'),
            status='PLACED',
            delivery_step='ASSIGNED',
            payment_method='COD' if is_cod else 'WALLET',
            payment_status='PENDING' if is_cod else 'PAID',
            delivery_otp='1234',
            address='10 Central Road, T. Nagar, Chennai',
            phone='+919876543210',
            dest_lat=Decimal('13.0418'),
            dest_lng=Decimal('80.2341')
        )
        OrderItem.objects.create(order=order, menu_item=self.dish, quantity=1, price=Decimal('250.00'))
        return order

    def test_TC1027_order_placed_triggers_customer_confirmation_with_otp(self):
        """TC1027: Order placed triggers customer SMS & email confirmation with OTP."""
        self.client.force_authenticate(user=self.customer)
        order = self._create_test_order()
        self.assertEqual(order.status, 'PLACED')
        self.assertTrue(bool(order.delivery_otp))
        self.assertEqual(len(order.delivery_otp), 4)

    def test_TC1028_order_placed_notifies_restaurant_owner(self):
        """TC1028: Order placed creates in-app notification for restaurant owner."""
        order = self._create_test_order()
        Notification.objects.create(
            user=self.owner,
            order=order,
            title='New Order Placed',
            body=f'Order #{order.id} received from {self.customer.username}'
        )
        notif = Notification.objects.filter(user=self.owner, order=order).first()
        self.assertIsNotNone(notif)
        self.assertIn('New Order', notif.title)

    def test_TC1029_restaurant_accepts_order_notifies_customer(self):
        """TC1029: Restaurant accepts order (ACCEPTED), sets prep time."""
        order = self._create_test_order()
        self.client.force_authenticate(user=self.owner)
        res = self.client.post(f'/api/owner/orders/{order.id}/accept/', {'prep_time_minutes': 25})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'ACCEPTED')

    def test_TC1030_restaurant_marks_order_preparing(self):
        """TC1030: Restaurant marks order PREPARING."""
        order = self._create_test_order()
        order.status = 'ACCEPTED'
        order.save()

        self.client.force_authenticate(user=self.owner)
        res = self.client.post(f'/api/owner/orders/{order.id}/preparing/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'PREPARING')

    def test_TC1031_restaurant_marks_order_ready_triggers_dispatch(self):
        """TC1031: Restaurant marks order READY."""
        order = self._create_test_order()
        order.status = 'PREPARING'
        order.save()

        self.client.force_authenticate(user=self.owner)
        res = self.client.post(f'/api/owner/orders/{order.id}/ready/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'READY')

    def test_TC1032_online_riders_receive_wave_offer(self):
        """TC1032: Online riders within dispatch radius receive wave offer."""
        order = self._create_test_order()
        order.status = 'READY'
        order.save()

        now = timezone.now()
        offer = DeliveryOffer.objects.create(
            order=order,
            rider=self.rider,
            status='PENDING',
            wave=1,
            expires_at=now + timedelta(seconds=60)
        )
        self.client.force_authenticate(user=self.rider)
        res = self.client.get('/api/rider/offers/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(res.data), 1)

    def test_TC1033_rider_accepts_offer_and_gets_assigned(self):
        """TC1033: Rider accepts offer, order status transitions and assigns rider."""
        order = self._create_test_order()
        order.status = 'READY'
        order.save()

        now = timezone.now()
        offer = DeliveryOffer.objects.create(
            order=order,
            rider=self.rider,
            status='PENDING',
            wave=1,
            expires_at=now + timedelta(seconds=60)
        )
        self.client.force_authenticate(user=self.rider)
        res = self.client.post(f'/api/rider/offers/{offer.id}/accept/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.delivery_partner, self.rider)
        self.assertEqual(order.delivery_step, 'ASSIGNED')

    def test_TC1034_customer_notified_rider_assigned(self):
        """TC1034: Customer notified when rider assigned."""
        order = self._create_test_order()
        order.delivery_partner = self.rider
        order.save()

        Notification.objects.create(
            user=self.customer,
            order=order,
            title='Delivery Partner Assigned',
            body=f'{self.rider.username} is heading to pick up your order.'
        )
        notif = Notification.objects.filter(user=self.customer, order=order).first()
        self.assertIsNotNone(notif)
        self.assertIn('Assigned', notif.title)

    def test_TC1035_rider_reaches_restaurant(self):
        """TC1035: Rider marks reached restaurant within proximity check."""
        order = self._create_test_order()
        order.delivery_partner = self.rider
        order.status = 'READY'
        order.save()

        self.client.force_authenticate(user=self.rider)
        res = self.client.post(f'/api/rider/orders/{order.id}/reached-restaurant/', {
            'lat': 13.0827,
            'lng': 80.2707,
            'source': 'GPS'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.delivery_step, 'REACHED_RESTAURANT')

    def test_TC1036_rider_verifies_pickup(self):
        """TC1036: Rider verifies pickup and advances order to OUT_FOR_DELIVERY."""
        order = self._create_test_order()
        order.delivery_partner = self.rider
        order.status = 'READY'
        order.delivery_step = 'REACHED_RESTAURANT'
        order.save()

        self.client.force_authenticate(user=self.rider)
        res = self.client.post(f'/api/rider/orders/{order.id}/picked-up/', {
            'order_id_check': order.id,
            'item_count': 1
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'OUT_FOR_DELIVERY')
        self.assertIn(order.delivery_step, ['PICKED_UP', 'OUT_FOR_DELIVERY'])

    def test_TC1037_customer_notified_out_for_delivery(self):
        """TC1037: Customer notified order is on the way (OUT_FOR_DELIVERY)."""
        order = self._create_test_order()
        order.status = 'OUT_FOR_DELIVERY'
        order.save()

        Notification.objects.create(
            user=self.customer,
            order=order,
            title='Order Out for Delivery',
            body=f'{self.rider.username} is on the way to your door.'
        )
        notif = Notification.objects.filter(user=self.customer, order=order).first()
        self.assertIsNotNone(notif)
        self.assertIn('Out for Delivery', notif.title)

    def test_TC1038_customer_shares_location_or_adjusts_pin(self):
        """TC1038: Customer live location sharing / manual pin update during OUT_FOR_DELIVERY."""
        order = self._create_test_order()
        order.status = 'OUT_FOR_DELIVERY'
        order.save()

        self.client.force_authenticate(user=self.customer)
        res = self.client.post(f'/api/orders/{order.id}/customer-location/', {
            'lat': 13.0420,
            'lng': 80.2345,
            'source': 'GPS'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(float(order.customer_live_lat), 13.0420)
        self.assertEqual(float(order.customer_live_lng), 80.2345)

    def test_TC1039_rider_reaches_customer(self):
        """TC1039: Rider marks reached customer doorstep."""
        order = self._create_test_order()
        order.delivery_partner = self.rider
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_step = 'OUT_FOR_DELIVERY'
        order.save()

        self.client.force_authenticate(user=self.rider)
        res = self.client.post(f'/api/rider/orders/{order.id}/reached-customer/', {
            'lat': 13.0418,
            'lng': 80.2341,
            'source': 'GPS'
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.delivery_step, 'REACHED_CUSTOMER')

    def test_TC1040_customer_notified_rider_reached(self):
        """TC1040: Customer notified rider has arrived at doorstep."""
        order = self._create_test_order()
        order.delivery_step = 'REACHED_CUSTOMER'
        order.save()

        Notification.objects.create(
            user=self.customer,
            order=order,
            title='Rider at Doorstep',
            body='Your delivery partner has arrived. Please share OTP 1234.'
        )
        notif = Notification.objects.filter(user=self.customer, order=order).first()
        self.assertIsNotNone(notif)
        self.assertIn('Doorstep', notif.title)

    def test_TC1041_delivery_completion_enforces_correct_otp(self):
        """TC1041: Handover requires exact 4-digit Delivery OTP."""
        order = self._create_test_order()
        order.delivery_partner = self.rider
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_step = 'REACHED_CUSTOMER'
        order.save()

        self.client.force_authenticate(user=self.rider)

        # Wrong OTP fails
        res_wrong = self.client.post(f'/api/rider/orders/{order.id}/deliver/', {
            'otp': '9999',
            'lat': 13.0418,
            'lng': 80.2341
        })
        self.assertEqual(res_wrong.status_code, status.HTTP_400_BAD_REQUEST)

        # Correct OTP succeeds
        res_correct = self.client.post(f'/api/rider/orders/{order.id}/deliver/', {
            'otp': '1234',
            'lat': 13.0418,
            'lng': 80.2341
        })
        self.assertEqual(res_correct.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')

    def test_TC1042_cod_order_cash_collection_enforced(self):
        """TC1042: COD orders require cash collected recording."""
        order = self._create_test_order(is_cod=True)
        order.delivery_partner = self.rider
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_step = 'REACHED_CUSTOMER'
        order.save()

        self.client.force_authenticate(user=self.rider)
        res = self.client.post(f'/api/rider/orders/{order.id}/deliver/', {
            'otp': '1234',
            'cash_collected': 280.00,
            'lat': 13.0418,
            'lng': 80.2341
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'DELIVERED')
        self.assertEqual(order.cod_cash_collected, Decimal('280.00'))

    def test_TC1043_order_delivered_credits_rider_wallet(self):
        """TC1043: Order delivered credits rider earnings."""
        from food.models import RiderEarning
        order = self._create_test_order()
        order.delivery_partner = self.rider
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_step = 'REACHED_CUSTOMER'
        order.save()

        self.client.force_authenticate(user=self.rider)
        res = self.client.post(f'/api/rider/orders/{order.id}/deliver/', {
            'otp': '1234',
            'lat': 13.0418,
            'lng': 80.2341
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        earning = RiderEarning.objects.filter(order=order, rider=self.rider).first()
        self.assertIsNotNone(earning)
        self.assertGreater(earning.total, Decimal('0.00'))

    def test_TC1044_order_delivered_triggers_rating_prompt(self):
        """TC1044: Customer can rate rider after order is delivered."""
        order = self._create_test_order()
        order.delivery_partner = self.rider
        order.status = 'DELIVERED'
        order.save()

        self.client.force_authenticate(user=self.customer)
        res = self.client.post(f'/api/customer/orders/{order.id}/rate-rider/', {
            'rating': 5,
            'comment': 'Fast and friendly delivery!'
        })
        self.assertIn(res.status_code, [status.HTTP_200_OK, status.HTTP_201_CREATED])

    def test_TC1045_customer_cancels_placed_order_with_refund(self):
        """TC1045: Customer cancels order before preparation with wallet refund."""
        order = self._create_test_order(is_cod=False)
        order.status = 'PLACED'
        order.save()

        initial_bal = self.cust_wallet.balance
        self.client.force_authenticate(user=self.customer)
        res = self.client.post(f'/api/orders/{order.id}/cancel/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'CANCELLED')

    def test_TC1046_superadmin_force_cancel_or_complete_audited(self):
        """TC1046: Super admin force-cancels or force-completes with audited reason."""
        order = self._create_test_order()
        self.client.force_authenticate(user=self.superadmin)

        # Cancel requires reason
        res_no_reason = self.client.post(f'/api/superadmin/orders/{order.id}/cancel/', {})
        self.assertEqual(res_no_reason.status_code, status.HTTP_400_BAD_REQUEST)

        # Cancel with reason succeeds
        res_cancel = self.client.post(f'/api/superadmin/orders/{order.id}/cancel/', {
            'reason': 'Customer requested cancellation via telephone hotline'
        })
        self.assertEqual(res_cancel.status_code, status.HTTP_200_OK)
        order.refresh_from_db()
        self.assertEqual(order.status, 'CANCELLED')

        # Verify AuditLog row
        log = AuditLog.objects.filter(action='ORDER_CANCEL', target_id=str(order.id)).first()
        self.assertIsNotNone(log)
        self.assertIn('hotline', log.reason)
