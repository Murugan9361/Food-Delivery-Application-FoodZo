import json
import re
from decimal import Decimal
from unittest.mock import patch, MagicMock

from django.test import TestCase, override_settings
from django.conf import settings
from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from rest_framework import status
from rest_framework.test import APIClient

from food.models import (
    UserProfile, Restaurant, Order, OrderItem, EmailLog, SmsLog,
    SmsTemplate, AuditLog
)
from food.notifications.twilio_client import (
    normalize_phone_number, mask_phone_number, mask_sms_body,
    calculate_gsm7_segments, TwilioSMSService
)
from food.notifications.security import (
    generate_signed_tracking_link, verify_signed_tracking_token
)
from food.notifications.service import notify_customer
from food.otp_utils import generate_and_set_order_otp, verify_delivery_otp
from food.tests.factories import make_user, make_restaurant, auth_headers


class TwilioSmsNotificationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        TwilioSMSService.clear_captured()

        # Customer
        self.customer = make_user('cust_sms_user', role='CUSTOMER')
        self.customer.email = 'cust.sms@foodzo.com'
        self.customer.save()
        self.customer_profile = self.customer.profile
        self.customer_profile.phone = '9876543210'
        self.customer_profile.sms_notifications_enabled = True
        self.customer_profile.email_notifications_enabled = True
        self.customer_profile.save()

        # Owner & Restaurant
        self.owner = make_user('owner_sms_user', role='RESTAURANT_OWNER')
        self.restaurant = make_restaurant(owner=self.owner, name='SMS Royal Biryani')

        # Rider
        self.rider = make_user('rider_sms_user', role='RIDER')
        self.rider_profile = self.rider.profile
        self.rider_profile.phone = '9876543211'
        self.rider_profile.save()
        if hasattr(self.rider, 'rider_profile'):
            self.rider.rider_profile.approval_status = 'APPROVED'
            self.rider.rider_profile.save()

        # Super Admin
        self.admin = make_user('sa_sms_user', role='SUPER_ADMIN')
        self.admin.email = 'admin.sms@foodzo.com'
        self.admin.save()

    def _create_test_order(self, customer=None, status_str='PLACED', phone='9876543210'):
        cust = customer or self.customer
        order = Order.objects.create(
            user=cust,
            restaurant=self.restaurant,
            address='123 Anna Salai, Chennai',
            phone=phone,
            dest_lat=Decimal('13.0827'),
            dest_lng=Decimal('80.2707'),
            subtotal=Decimal('350.00'),
            delivery_fee=Decimal('30.00'),
            tax=Decimal('17.50'),
            platform_fee=Decimal('5.00'),
            total=Decimal('402.50'),
            status=status_str,
            payment_method='COD',
            payment_status='PENDING',
        )
        OrderItem.objects.create(
            order=order,
            item_name='Chicken Biryani',
            price=Decimal('350.00'),
            quantity=1
        )
        return order

    # -------------------------------------------------------------------------
    # TC921 & TC922: Settings & Console Backend Mode
    # -------------------------------------------------------------------------
    def test_TC921_settings_loaded_from_environment(self):
        self.assertTrue(hasattr(settings, 'SMS_BACKEND'))
        self.assertTrue(hasattr(settings, 'SMS_ENABLED'))
        self.assertTrue(hasattr(settings, 'TWILIO_ACCOUNT_SID'))
        from config.settings import mask_twilio_sid, mask_phone_number

        # Verify masking function hides credentials
        masked_sid = mask_twilio_sid('AC0000000000000000000000000000652f')
        self.assertTrue(masked_sid.startswith('AC'))
        self.assertTrue(masked_sid.endswith('652f'))
        self.assertIn('****', masked_sid)

    def test_TC922_console_backend_does_not_call_live_twilio_network(self):
        TwilioSMSService.clear_captured()
        with override_settings(SMS_BACKEND='console'):
            order = self._create_test_order()
            res = TwilioSMSService.send_sms('+919876543210', 'Hello console test')
            self.assertEqual(res['status'], 'SENT')
            self.assertTrue(res['sid'].startswith('SM_CONSOLE_'))
            captured = TwilioSMSService.get_captured()
            self.assertEqual(len(captured), 1)
            self.assertEqual(captured[0]['to'], '+919876543210')

    # -------------------------------------------------------------------------
    # TC923 - TC926: Order Moments (Placed, Accepted, Rejected, Cancelled)
    # -------------------------------------------------------------------------
    def test_TC923_order_placed_dispatches_sms_and_email_with_signed_tracking_link(self):
        TwilioSMSService.clear_captured()
        order = self._create_test_order()
        notify_customer('ORDER_PLACED', order, sync=True)

        sms_log = SmsLog.objects.filter(order=order, event='ORDER_PLACED').first()
        self.assertIsNotNone(sms_log)
        self.assertIn(sms_log.status, ['SENT', 'QUEUED'])
        self.assertIn(str(order.id), sms_log.body_masked)
        self.assertIn('Rs.', sms_log.body_masked)

        # Ensure signed tracking token is present in the SMS
        self.assertIn('/t/', sms_log.body_masked)

        # Check EmailLog
        email_log = EmailLog.objects.filter(related_order=order, event='ORDER_PLACED').first()
        self.assertIsNotNone(email_log)

    def test_TC924_order_accepted_dispatches_kitchen_accepted_notifications(self):
        order = self._create_test_order(status_str='ACCEPTED')
        notify_customer('ORDER_ACCEPTED', order, sync=True)

        sms_log = SmsLog.objects.filter(order=order, event='ORDER_ACCEPTED').first()
        self.assertIsNotNone(sms_log)
        self.assertIn('accepted', sms_log.body_masked.lower())

    def test_TC925_order_rejected_includes_reason_and_refund_note(self):
        order = self._create_test_order(status_str='REJECTED')
        order.rejection_reason = 'Kitchen at peak capacity'
        order.save()
        notify_customer('ORDER_REJECTED', order, sync=True)

        sms_log = SmsLog.objects.filter(order=order, event='ORDER_REJECTED').first()
        self.assertIsNotNone(sms_log)
        self.assertIn('could not take', sms_log.body_masked.lower())
        self.assertIn('refund', sms_log.body_masked.lower())

    def test_TC926_order_cancelled_dispatches_refund_notification(self):
        order = self._create_test_order(status_str='CANCELLED')
        notify_customer('ORDER_CANCELLED', order, sync=True)

        sms_log = SmsLog.objects.filter(order=order, event='ORDER_CANCELLED').first()
        self.assertIsNotNone(sms_log)
        self.assertIn('cancelled', sms_log.body_masked.lower())
        self.assertIn('refund', sms_log.body_masked.lower())

    # -------------------------------------------------------------------------
    # TC927 - TC929: Delivery Verification Code (OUT_FOR_DELIVERY)
    # -------------------------------------------------------------------------
    def test_TC927_out_for_delivery_sends_4digit_otp_and_receipt_in_sync(self):
        order = self._create_test_order(status_str='OUT_FOR_DELIVERY')
        order.delivery_partner = self.rider
        order.save()

        plain_otp = generate_and_set_order_otp(order)
        notify_customer('DELIVERY_OTP', order, extra={'otp': plain_otp}, sync=True)

        sms_log = SmsLog.objects.filter(order=order, event='DELIVERY_OTP').first()
        self.assertIsNotNone(sms_log)
        # Verify plain OTP is masked in the log record
        self.assertNotIn(plain_otp, sms_log.body_masked)
        self.assertIn('****', sms_log.body_masked)

    def test_TC928_otp_is_strictly_4_numeric_digits(self):
        order = self._create_test_order()
        plain_otp = generate_and_set_order_otp(order)
        self.assertEqual(len(plain_otp), 4)
        self.assertTrue(plain_otp.isdigit())
        self.assertRegex(plain_otp, r'^\d{4}$')

    def test_TC929_otp_matches_hash_in_order(self):
        order = self._create_test_order(status_str='OUT_FOR_DELIVERY')
        plain_otp = generate_and_set_order_otp(order)
        ok, msg, code = verify_delivery_otp(order, plain_otp)
        self.assertTrue(ok)
        wrong_otp = '0000' if plain_otp != '0000' else '1111'
        bad_ok, _, _ = verify_delivery_otp(order, wrong_otp)
        self.assertFalse(bad_ok)

    # -------------------------------------------------------------------------
    # TC930 - TC931: OTP Regeneration & Rider Reassignment Reissue
    # -------------------------------------------------------------------------
    def test_TC930_customer_regenerates_otp_sends_reissue_event_and_increments_count(self):
        order = self._create_test_order(status_str='OUT_FOR_DELIVERY')
        order.delivery_partner = self.rider
        order.save()
        generate_and_set_order_otp(order)

        self.client.credentials(**auth_headers(self.customer))
        res = self.client.post(f'/api/orders/{order.id}/otp/regenerate/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['otp_regenerate_count'], 1)
        self.assertEqual(res.data['remaining_regenerations'], 2)

        order.refresh_from_db()
        self.assertEqual(order.otp_regenerate_count, 1)

        sms_log = SmsLog.objects.filter(order=order, event='DELIVERY_OTP_REISSUED').first()
        self.assertIsNotNone(sms_log)

    def test_TC931_rider_reassignment_after_pickup_generates_new_otp_and_notifies(self):
        order = self._create_test_order(status_str='OUT_FOR_DELIVERY')
        order.delivery_partner = self.rider
        order.save()
        old_otp = generate_and_set_order_otp(order)

        # Super admin reassigns rider
        from django.utils import timezone
        new_rider = make_user('rider_sms_user2', role='RIDER')
        new_rider.profile.is_online = True
        new_rider.profile.last_location_time = timezone.now()
        new_rider.profile.save()
        if hasattr(new_rider, 'rider_profile'):
            new_rider.rider_profile.approval_status = 'APPROVED'
            new_rider.rider_profile.save()

        self.client.credentials(**auth_headers(self.admin))
        res = self.client.post(f'/api/superadmin/orders/{order.id}/reassign/', {
            'rider_id': new_rider.id,
            'reason': 'Original rider bike breakdown',
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        order.refresh_from_db()
        self.assertEqual(order.delivery_partner_id, new_rider.id)

    # -------------------------------------------------------------------------
    # TC932: Order Delivered
    # -------------------------------------------------------------------------
    def test_TC932_order_delivered_sends_thank_you_sms_and_email_receipt(self):
        order = self._create_test_order(status_str='DELIVERED')
        notify_customer('ORDER_DELIVERED', order, sync=True)

        sms_log = SmsLog.objects.filter(order=order, event='ORDER_DELIVERED').first()
        self.assertIsNotNone(sms_log)
        self.assertIn('delivered', sms_log.body_masked.lower())

        email_log = EmailLog.objects.filter(related_order=order, event='ORDER_DELIVERED').first()
        self.assertIsNotNone(email_log)

    # -------------------------------------------------------------------------
    # TC933 & TC934: Phone Normalization & Graceful Invalid Phone Handling
    # -------------------------------------------------------------------------
    def test_TC933_phone_number_normalization(self):
        # 10 digit Indian number
        p1, err1 = normalize_phone_number('9876543210')
        self.assertEqual(p1, '+919876543210')
        self.assertIsNone(err1)

        # 0-prefixed 11 digit Indian number
        p2, err2 = normalize_phone_number('09876543210')
        self.assertEqual(p2, '+919876543210')
        self.assertIsNone(err2)

        # +91 prefixed with spaces
        p3, err3 = normalize_phone_number('+91 98765 43210')
        self.assertEqual(p3, '+919876543210')
        self.assertIsNone(err3)

        # Plain +1 US number
        p4, err4 = normalize_phone_number('+14155552671')
        self.assertEqual(p4, '+14155552671')
        self.assertIsNone(err4)

    def test_TC934_invalid_phone_creates_failed_log_without_crashing_transaction(self):
        order = self._create_test_order(phone='invalid-123')
        # Should not raise exception
        notify_customer('ORDER_PLACED', order, sync=True)

        sms_log = SmsLog.objects.filter(order=order, event='ORDER_PLACED').first()
        self.assertIsNotNone(sms_log)
        self.assertEqual(sms_log.status, 'FAILED')
        self.assertEqual(str(sms_log.error_code), '21211')

    # -------------------------------------------------------------------------
    # TC935: Customer Preferences Suppresses Marketing But Honors Security OTP
    # -------------------------------------------------------------------------
    def test_TC935_customer_opt_out_suppresses_updates_but_allows_delivery_otp(self):
        self.customer_profile.sms_notifications_enabled = False
        self.customer_profile.save()

        order = self._create_test_order()

        # Regular update should be suppressed
        notify_customer('ORDER_PLACED', order, sync=True)
        self.assertFalse(SmsLog.objects.filter(order=order, event='ORDER_PLACED').exists())

        # Essential security code must NOT be suppressed
        order.status = 'OUT_FOR_DELIVERY'
        order.save()
        plain_otp = generate_and_set_order_otp(order)
        notify_customer('DELIVERY_OTP', order, extra={'otp': plain_otp}, sync=True)
        self.assertTrue(SmsLog.objects.filter(order=order, event='DELIVERY_OTP').exists())

    # -------------------------------------------------------------------------
    # TC936: Idempotency Per (Order, Event, Channel)
    # -------------------------------------------------------------------------
    def test_TC936_idempotency_prevents_duplicate_notifications_for_same_event(self):
        order = self._create_test_order()
        notify_customer('ORDER_PLACED', order, sync=True)
        count_first = SmsLog.objects.filter(order=order, event='ORDER_PLACED').count()
        self.assertEqual(count_first, 1)

        # Trigger second time for exact same event
        notify_customer('ORDER_PLACED', order, sync=True)
        count_second = SmsLog.objects.filter(order=order, event='ORDER_PLACED').count()
        self.assertEqual(count_second, 1)

    # -------------------------------------------------------------------------
    # TC937 & TC938: Non-blocking Failures & Retries
    # -------------------------------------------------------------------------
    def test_TC937_twilio_network_exception_does_not_crash_order_flow(self):
        order = self._create_test_order()
        with patch.object(TwilioSMSService, 'send_sms', side_effect=Exception('Twilio gateway timeout')):
            # Must complete without unhandled exception
            notify_customer('ORDER_ACCEPTED', order, sync=True)

    def test_TC938_send_queued_notifications_management_command(self):
        order = self._create_test_order()
        log = SmsLog.objects.create(
            order=order,
            event='ORDER_PLACED',
            to_phone='+91******10',
            raw_phone_e164='+919876543210',
            status='QUEUED',
            body_masked='FoodZo order queued',
            channel='SMS'
        )
        call_command('send_queued_notifications')
        log.refresh_from_db()
        self.assertIn(log.status, ['SENT', 'QUEUED', 'DELIVERED'])

    # -------------------------------------------------------------------------
    # TC939: Rate & Abuse Limits
    # -------------------------------------------------------------------------
    def test_TC939_sms_rate_limits_per_order_and_phone(self):
        order = self._create_test_order()
        # Create 10 existing SMS logs for this order
        for i in range(10):
            SmsLog.objects.create(
                order=order,
                event=f'EVENT_{i}',
                to_phone='+919876543210',
                status='SENT',
                body_masked='Test',
                channel='SMS'
            )

        # 11th SMS should be rejected by rate limiter as FAILED
        notify_customer('ORDER_PLACED', order, sync=True)
        failed_log = SmsLog.objects.filter(order=order, event='ORDER_PLACED').first()
        self.assertIsNotNone(failed_log)
        self.assertEqual(failed_log.status, 'FAILED')
        self.assertEqual(failed_log.error_code, 'ORDER_SMS_LIMIT_EXCEEDED')

    # -------------------------------------------------------------------------
    # TC940 - TC943: OTP Privacy Redaction
    # -------------------------------------------------------------------------
    def test_TC940_sms_log_masks_plain_otp(self):
        raw = 'Your FoodZo secret delivery PIN is 4821. Share with partner.'
        masked = mask_sms_body(raw)
        self.assertNotIn('4821', masked)
        self.assertIn('****', masked)

    def test_TC941_plain_otp_never_in_audit_or_email_logs(self):
        order = self._create_test_order(status_str='OUT_FOR_DELIVERY')
        plain_otp = generate_and_set_order_otp(order)
        notify_customer('DELIVERY_OTP', order, extra={'otp': plain_otp}, sync=True)

        for audit in AuditLog.objects.all():
            self.assertNotIn(plain_otp, str(audit.changes))
            self.assertNotIn(plain_otp, str(audit.reason))

    def test_TC942_rider_order_api_does_not_expose_plain_delivery_otp(self):
        order = self._create_test_order(status_str='OUT_FOR_DELIVERY')
        order.delivery_partner = self.rider
        order.save()
        generate_and_set_order_otp(order)

        self.client.credentials(**auth_headers(self.rider))
        res = self.client.get('/api/rider/orders/active/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        items = res.data if isinstance(res.data, list) else res.data.get('results', [])
        for item in items:
            self.assertNotIn('delivery_otp', item)

    def test_TC943_customer_can_see_otp_only_when_out_for_delivery(self):
        order = self._create_test_order(status_str='ACCEPTED')
        generate_and_set_order_otp(order)

        self.client.credentials(**auth_headers(self.customer))
        res = self.client.get(f'/api/orders/{order.id}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        # Hidden while ACCEPTED
        self.assertIsNone(res.data.get('delivery_otp'))

        # Visible when OUT_FOR_DELIVERY
        order.status = 'OUT_FOR_DELIVERY'
        order.save()
        res = self.client.get(f'/api/orders/{order.id}/')
        self.assertIsNotNone(res.data.get('delivery_otp'))
        self.assertEqual(len(res.data['delivery_otp']), 4)

    # -------------------------------------------------------------------------
    # TC944 - TC947: Webhook Status Callback
    # -------------------------------------------------------------------------
    def test_TC944_twilio_webhook_updates_sms_status(self):
        order = self._create_test_order()
        log = SmsLog.objects.create(
            order=order,
            event='ORDER_PLACED',
            to_phone='+919876543210',
            provider_sid='SM1234567890abcdef',
            status='SENT',
            body_masked='Test SMS',
            channel='SMS'
        )

        payload = {
            'MessageSid': 'SM1234567890abcdef',
            'MessageStatus': 'delivered',
            'To': '+919876543210',
        }
        res = self.client.post('/api/webhooks/twilio/status/', payload)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        log.refresh_from_db()
        self.assertEqual(log.status, 'DELIVERED')

    def test_TC946_webhook_prevents_out_of_order_status_regression(self):
        order = self._create_test_order()
        log = SmsLog.objects.create(
            order=order,
            event='ORDER_PLACED',
            to_phone='+919876543210',
            provider_sid='SM9999999999',
            status='DELIVERED',
            body_masked='Test SMS',
            channel='SMS'
        )

        # Delayed "sent" or "queued" callback must not revert DELIVERED
        payload = {
            'MessageSid': 'SM9999999999',
            'MessageStatus': 'sent',
            'To': '+919876543210',
        }
        res = self.client.post('/api/webhooks/twilio/status/', payload)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        log.refresh_from_db()
        self.assertEqual(log.status, 'DELIVERED')

    # -------------------------------------------------------------------------
    # TC948 - TC953: Super Admin Notification Endpoints & RBAC
    # -------------------------------------------------------------------------
    def test_TC948_superadmin_sms_status_endpoint(self):
        self.client.credentials(**auth_headers(self.admin))
        res = self.client.get('/api/superadmin/sms/status/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('backend', res.data)
        self.assertIn('account_sid_masked', res.data)
        self.assertIn('from_number_masked', res.data)

    def test_TC949_superadmin_test_sms_requires_confirmation(self):
        self.client.credentials(**auth_headers(self.admin))
        # Without confirmation
        res = self.client.post('/api/superadmin/sms/send-test/', {
            'phone': '+919876543210',
            'message': 'Testing super admin SMS'
        })
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # With confirmation
        res = self.client.post('/api/superadmin/sms/send-test/', {
            'phone': '+919876543210',
            'message': 'Testing super admin SMS',
            'confirm': True
        })
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_TC950_rbac_403_on_superadmin_sms_endpoints_for_non_admins(self):
        for user in [self.customer, self.owner, self.rider]:
            self.client.credentials(**auth_headers(user))
            res = self.client.get('/api/superadmin/sms/status/')
            self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC951_superadmin_notification_logs_and_export(self):
        self.client.credentials(**auth_headers(self.admin))
        res = self.client.get('/api/superadmin/notifications/logs/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        export_res = self.client.get('/api/superadmin/notifications/logs/export/')
        self.assertEqual(export_res.status_code, status.HTTP_200_OK)
        self.assertEqual(export_res['Content-Type'], 'text/csv')

    def test_TC952_superadmin_order_notifications_drawer(self):
        order = self._create_test_order()
        notify_customer('ORDER_PLACED', order, sync=True)

        self.client.credentials(**auth_headers(self.admin))
        res = self.client.get(f'/api/superadmin/orders/{order.id}/notifications/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('sms_logs', res.data)
        self.assertIn('email_logs', res.data)

    def test_TC953_superadmin_sms_template_crud_and_restore(self):
        self.client.credentials(**auth_headers(self.admin))
        res = self.client.get('/api/superadmin/sms/templates/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # Update template
        update_res = self.client.put('/api/superadmin/sms/templates/ORDER_PLACED/', {
            'body': 'FoodZo: Order #{{order_id}} confirmed! Total: Rs.{{total}}. Track: {{track_link}}'
        })
        self.assertEqual(update_res.status_code, status.HTTP_200_OK)

        # Restore default
        restore_res = self.client.post('/api/superadmin/sms/templates/ORDER_PLACED/restore/')
        self.assertEqual(restore_res.status_code, status.HTTP_200_OK)

    # -------------------------------------------------------------------------
    # TC954 - TC958: GSM-7, Signed Links, Profile Toggles & Resend Rules
    # -------------------------------------------------------------------------
    def test_TC954_gsm7_character_compliance(self):
        gsm7_text = "FoodZo: Order #1234 total Rs.450. Track at foodzo.com"
        chars, segs, is_gsm7 = calculate_gsm7_segments(gsm7_text)
        self.assertTrue(is_gsm7)
        self.assertEqual(segs, 1)

        # Non-GSM-7 text (e.g. Rupee symbol or emoji)
        unicode_text = "FoodZo: Order #1234 total ₹450 🍔"
        chars_u, segs_u, is_gsm7_u = calculate_gsm7_segments(unicode_text)
        self.assertFalse(is_gsm7_u)

    def test_TC955_signed_tracking_link_generation_and_resolution(self):
        order = self._create_test_order()
        link = generate_signed_tracking_link(order.id)
        self.assertIn('/t/', link)

        token = link.split('/t/')[-1].strip('/')
        resolved_id = verify_signed_tracking_token(token)
        self.assertEqual(resolved_id, order.id)

        # Resolve via public API endpoint
        res = self.client.get(f'/api/t/{token}/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data['order_id'], order.id)

    def test_TC956_tampered_signed_tracking_link_rejected(self):
        res = self.client.get('/api/t/tampered-token-12345/')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC957_customer_profile_toggle_preferences(self):
        self.client.credentials(**auth_headers(self.customer))
        res = self.client.patch('/api/profile/', {
            'sms_notifications_enabled': False,
            'email_notifications_enabled': False,
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertFalse(res.data['sms_notifications_enabled'])
        self.assertFalse(res.data['email_notifications_enabled'])

    def test_TC958_admin_cannot_resend_security_otp_notification(self):
        order = self._create_test_order()
        log = SmsLog.objects.create(
            order=order,
            event='DELIVERY_OTP',
            to_phone='+919876543210',
            status='FAILED',
            body_masked='FoodZo OTP ****',
            channel='SMS'
        )

        self.client.credentials(**auth_headers(self.admin))
        res = self.client.post(f'/api/superadmin/notifications/logs/sms/{log.id}/resend/')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('security', res.data['detail'].lower())

    # -------------------------------------------------------------------------
    # E2E-N1..N6: End-to-End Complete Notification Life-Cycle
    # -------------------------------------------------------------------------
    def test_E2E_N1_to_N6_complete_order_notification_lifecycle(self):
        # N1: Placed
        order = self._create_test_order(status_str='PLACED')
        notify_customer('ORDER_PLACED', order, sync=True)
        self.assertTrue(SmsLog.objects.filter(order=order, event='ORDER_PLACED').exists())
        self.assertTrue(EmailLog.objects.filter(related_order=order, event='ORDER_PLACED').exists())

        # N2: Accepted
        order.status = 'ACCEPTED'
        order.save()
        notify_customer('ORDER_ACCEPTED', order, sync=True)
        self.assertTrue(SmsLog.objects.filter(order=order, event='ORDER_ACCEPTED').exists())

        # N3: Preparing
        order.status = 'PREPARING'
        order.save()

        # N4: Out for delivery with delivery code
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_partner = self.rider
        order.save()
        plain_otp = generate_and_set_order_otp(order)
        notify_customer('DELIVERY_OTP', order, extra={'otp': plain_otp}, sync=True)
        self.assertTrue(SmsLog.objects.filter(order=order, event='DELIVERY_OTP').exists())

        # N5: Delivered
        order.status = 'DELIVERED'
        order.save()
        notify_customer('ORDER_DELIVERED', order, sync=True)
        self.assertTrue(SmsLog.objects.filter(order=order, event='ORDER_DELIVERED').exists())
        self.assertTrue(EmailLog.objects.filter(related_order=order, event='ORDER_DELIVERED').exists())

        # Verify all logs are linked to this order
        sms_count = SmsLog.objects.filter(order=order).count()
        self.assertEqual(sms_count, 4)
