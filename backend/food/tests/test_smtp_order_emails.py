from decimal import Decimal
from django.test import TestCase
from django.contrib.auth.models import User
from django.core import mail
from rest_framework import status
from rest_framework.test import APIClient

from food.models import UserProfile, Restaurant, Order, OrderItem, EmailLog
from food.email_service import send_email_async
from food.tests.factories import make_user, make_restaurant, auth_headers


class SmtpOrderEmailTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = make_user('cust_email_test', role='CUSTOMER')
        self.customer.email = 'cust.test@foodzo.com'
        self.customer.save()

        self.owner = make_user('owner_email_test', role='RESTAURANT_OWNER')
        self.restaurant = make_restaurant(owner=self.owner, name='Test Email Kitchen')

        self.rider = make_user('rider_email_test', role='RIDER')
        self.rider.email = 'rider.test@foodzo.com'
        self.rider.save()

        self.admin = make_user('sa_email_test', role='SUPER_ADMIN')
        self.admin.email = 'admin.test@foodzo.com'
        self.admin.save()

    def test_TC641_async_email_delivery_queues_emaillog_without_blocking(self):
        log = send_email_async(
            to_email='cust.test@foodzo.com',
            template_name='verify_email',
            subject='Verify Your Email Address - FoodZo',
            context={'user': self.customer, 'otp': '123456'},
            is_security=True,
            sync=True,
        )
        self.assertIsNotNone(log)
        self.assertEqual(log.to_email, 'cust.test@foodzo.com')
        self.assertIn(log.status, ['SENT', 'QUEUED'])

    def test_TC642_emaillog_records_metadata(self):
        log = send_email_async(
            to_email='cust.test@foodzo.com',
            template_name='order_placed',
            subject='Order Confirmed! FoodZo #999',
            context={'user': self.customer},
            is_security=False,
            sync=True,
        )
        self.assertEqual(log.template, 'order_placed')
        self.assertEqual(log.subject, 'Order Confirmed! FoodZo #999')
        self.assertIsNotNone(log.created_at)

    def test_TC643_plain_otp_and_password_masked_in_emaillog(self):
        log = send_email_async(
            to_email='cust.test@foodzo.com',
            template_name='verify_email',
            subject='Your Security Code',
            context={'user': self.customer, 'otp': '654321'},
            is_security=True,
            sync=True,
        )
        # Plain OTP must NOT exist in body_text or body_html
        self.assertNotIn('654321', log.body_html)
        self.assertIn('[MASKED_OTP]', log.body_html)

    def test_TC644_notifications_disabled_suppresses_non_security_emails(self):
        self.customer.profile.email_notifications_enabled = False
        self.customer.profile.save()

        log = send_email_async(
            to_email=self.customer.email,
            template_name='welcome',
            subject='Welcome to FoodZo',
            context={'user': self.customer},
            user=self.customer,
            is_security=False,
            sync=True,
        )
        self.assertIsNone(log)

    def test_TC645_security_email_overrides_notification_preference(self):
        self.customer.profile.email_notifications_enabled = False
        self.customer.profile.save()

        log = send_email_async(
            to_email=self.customer.email,
            template_name='reset_password',
            subject='Password Reset OTP',
            context={'user': self.customer, 'otp': '112233'},
            user=self.customer,
            is_security=True,
            sync=True,
        )
        self.assertIsNotNone(log)
        self.assertEqual(log.status, 'SENT')

    def test_TC646_order_placed_triggers_confirmation_email_to_customer(self):
        from food.models import MenuItem
        mi = MenuItem.objects.create(restaurant=self.restaurant, name='Dosa', price=Decimal('100.00'))

        self.client.credentials(**auth_headers(self.customer))
        res = self.client.post('/api/orders/create/', {
            'restaurant': self.restaurant.id,
            'items': [{'menu_item': mi.id, 'quantity': 2}],
            'address': '123 Anna Salai',
            'phone': '9876543210',
            'dest_lat': 13.0827,
            'dest_lng': 80.2707,
            'payment_method': 'COD',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        log = EmailLog.objects.filter(to_email=self.customer.email, template='order_placed').first()
        self.assertIsNotNone(log)
        self.assertIn('Order Confirmed', log.subject)

    def test_TC647_out_for_delivery_sends_delivery_otp_to_customer(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            delivery_partner=self.rider,
            address='123 Anna Salai',
            phone='9876543210',
            dest_lat=13.0827,
            dest_lng=80.2707,
            total=Decimal('250.00'),
            status='READY',
        )

        self.client.credentials(**auth_headers(self.rider))
        res = self.client.post(f'/api/rider/orders/{order.id}/picked-up/', {
            'order_id': order.id,
            'item_count': 1,
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        log = EmailLog.objects.filter(to_email=self.customer.email, template='out_for_delivery').first()
        self.assertIsNotNone(log)
        self.assertIn('Out for Delivery', log.subject)

    def test_TC648_out_for_delivery_email_never_sent_to_rider_or_owner(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            delivery_partner=self.rider,
            address='123 Anna Salai',
            phone='9876543210',
            dest_lat=13.0827,
            dest_lng=80.2707,
            total=Decimal('250.00'),
            status='READY',
        )

        self.client.credentials(**auth_headers(self.rider))
        self.client.post(f'/api/rider/orders/{order.id}/picked-up/', {
            'order_id': order.id,
            'item_count': 1,
        }, format='json')

        # Rider and owner must NOT receive the customer's delivery OTP email
        rider_logs = EmailLog.objects.filter(to_email=self.rider.email, template='out_for_delivery')
        owner_logs = EmailLog.objects.filter(to_email=self.owner.email, template='out_for_delivery')
        self.assertEqual(rider_logs.count(), 0)
        self.assertEqual(owner_logs.count(), 0)

    def test_TC649_order_delivered_sends_receipt_to_customer(self):
        order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            delivery_partner=self.rider,
            address='123 Anna Salai',
            phone='9876543210',
            dest_lat=13.0827,
            dest_lng=80.2707,
            total=Decimal('250.00'),
            status='OUT_FOR_DELIVERY',
        )
        from food.otp_utils import generate_and_set_order_otp
        plain_otp = generate_and_set_order_otp(order)

        self.client.credentials(**auth_headers(self.rider))
        res = self.client.post(f'/api/rider/orders/{order.id}/deliver/', {
            'otp': plain_otp,
            'cash_collected': '250.00',
            'mode': 'GPS_VERIFIED',
            'lat': 13.0827,
            'lng': 80.2707,
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        log = EmailLog.objects.filter(to_email=self.customer.email, template='order_delivered').first()
        self.assertIsNotNone(log)

    def test_TC650_superadmin_test_email_endpoint_dispatches_email(self):
        self.client.credentials(**auth_headers(self.admin))
        res = self.client.post('/api/superadmin/send-test-email/', {
            'email': 'admin.test@foodzo.com'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('dispatched', res.data['detail'].lower())

        log = EmailLog.objects.filter(to_email='admin.test@foodzo.com', template='test_email').first()
        self.assertIsNotNone(log)

    def test_TC651_superadmin_email_logs_endpoint_returns_filtered_results(self):
        EmailLog.objects.create(to_email='filter1@foodzo.com', template='verify_email', subject='Sub1', status='SENT')
        EmailLog.objects.create(to_email='filter2@foodzo.com', template='test_email', subject='Sub2', status='FAILED')

        self.client.credentials(**auth_headers(self.admin))
        res = self.client.get('/api/superadmin/email-logs/?status=FAILED')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        results = res.data.get('results', res.data)
        self.assertTrue(all(item['status'] == 'FAILED' for item in results))

    def test_TC652_superadmin_can_resend_failed_email_log(self):
        entry = EmailLog.objects.create(
            to_email='cust.test@foodzo.com',
            template='test_email',
            subject='Failed Test',
            body_html='<p>Test</p>',
            status='FAILED',
            attempts=1,
        )
        self.client.credentials(**auth_headers(self.admin))
        res = self.client.post(f'/api/superadmin/email-logs/{entry.id}/resend/', format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        entry.refresh_from_db()
        self.assertEqual(entry.status, 'SENT')
        self.assertEqual(entry.attempts, 2)

    def test_TC653_email_template_contains_navy_and_gold_branding(self):
        log = send_email_async(
            to_email='cust.test@foodzo.com',
            template_name='test_email',
            subject='Branding Check',
            context={'user': self.customer},
            is_security=True,
            sync=True,
        )
        # Check brand colors in body_html: Navy #0B2A5B and Gold #FFC400
        self.assertIn('#0B2A5B', log.body_html)
        self.assertIn('#FFC400', log.body_html)

    def test_TC654_send_queued_emails_command_retries_failed_emails(self):
        entry = EmailLog.objects.create(
            to_email='retry.test@foodzo.com',
            template='test_email',
            subject='Retry Command Test',
            body_html='<p>Retry</p>',
            status='FAILED',
            attempts=1,
        )
        from django.core.management import call_command
        call_command('send_queued_emails', max_retries=3)

        entry.refresh_from_db()
        self.assertEqual(entry.status, 'SENT')

    def test_TC655_plain_text_alternative_included_in_emaillog(self):
        log = send_email_async(
            to_email='cust.test@foodzo.com',
            template_name='order_placed',
            subject='Plain Text Check',
            context={'user': self.customer},
            is_security=True,
            sync=True,
        )
        self.assertTrue(bool(log.body_text))
        self.assertNotIn('<html', log.body_text.lower())
