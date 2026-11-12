import os
import re
import threading
from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from pathlib import Path

from food.models import Order, SmsLog, SmsTemplate, EmailLog
from food.email_service import send_email_async
from .twilio_client import (
    TwilioSMSService,
    normalize_phone_number,
    mask_phone_number,
    mask_sms_body,
    calculate_gsm7_segments,
)
from .security import generate_signed_tracking_link

SMS_TEMPLATES_DIR = Path(__file__).resolve().parent / 'templates' / 'sms'

# Events classification
SECURITY_EVENTS = {'DELIVERY_OTP', 'DELIVERY_OTP_REISSUED'}
SUPPORTED_EVENTS = {
    'ORDER_PLACED',
    'ORDER_ACCEPTED',
    'ORDER_REJECTED',
    'ORDER_CANCELLED',
    'DELIVERY_OTP',
    'DELIVERY_OTP_REISSUED',
    'ORDER_DELIVERED',
    'ADDRESS_ISSUE',
}

# Mapping of SMS/Notification event to HTML Email template
EVENT_EMAIL_TEMPLATES = {
    'ORDER_PLACED': ('order_placed', 'Order Confirmed! FoodZo #{code}'),
    'ORDER_ACCEPTED': ('order_accepted', 'Kitchen Accepted Order #{code} - FoodZo'),
    'ORDER_REJECTED': ('order_rejected', 'Order #{code} Update - Unable to Fulfill'),
    'ORDER_CANCELLED': ('order_cancelled', 'Order #{code} Cancelled'),
    'DELIVERY_OTP': ('out_for_delivery', 'Your Order is Out for Delivery! Code #{code}'),
    'DELIVERY_OTP_REISSUED': ('delivery_otp_reissued', 'New Delivery Code for Order #{code}'),
    'ORDER_DELIVERED': ('order_delivered', 'Order #{code} Delivered - Enjoy your Meal!'),
    'ADDRESS_ISSUE': ('address_issue', 'Action Required: Address Confirmation for Order #{code}'),
}

DEFAULT_SMS_TEMPLATES = {
    'ORDER_PLACED': "{brand}: Order #{code} placed at {restaurant}. Total Rs.{total}. Track: {short_link}",
    'ORDER_ACCEPTED': "{brand}: {restaurant} accepted order #{code}. Ready in about {prep} min. We are finding your rider.",
    'ORDER_REJECTED': "{brand}: Sorry, {restaurant} could not take order #{code}. Reason: {reason}. Refund of Rs.{refund} initiated.",
    'ORDER_CANCELLED': "{brand}: Order #{code} cancelled. Reason: {reason}. Refund of Rs.{refund} initiated.",
    'DELIVERY_OTP': "{brand}: Your delivery code for order #{code} is {otp}. Share it with your rider only on delivery. Valid 2 hrs.",
    'DELIVERY_OTP_REISSUED': "{brand}: New delivery code for order #{code}: {otp}. The old code no longer works. Share only with your rider.",
    'ORDER_DELIVERED': "{brand}: Order #{code} delivered. Thank you! Rate your order: {short_link}",
    'ADDRESS_ISSUE': "{brand}: Your rider cannot find your address for order #{code}. Open the app to confirm your location.",
}


def get_sms_template_text(event: str) -> str:
    """Retrieve template from database or fallback to file/default string."""
    db_tpl = SmsTemplate.objects.filter(event=event, is_active=True).first()
    if db_tpl and db_tpl.template_text.strip():
        return db_tpl.template_text.strip()

    file_path = SMS_TEMPLATES_DIR / f"{event.lower()}.txt"
    if file_path.exists():
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if content:
                    return content
        except Exception:
            pass

    return DEFAULT_SMS_TEMPLATES.get(event, "{brand}: Update for order #{code}.")


def render_sms_body(event: str, order: Order, extra: dict = None) -> str:
    """Render plain text GSM-7 SMS message for event with strict variable substitutions."""
    template_str = get_sms_template_text(event)
    brand = getattr(settings, 'SMS_BRAND', 'FoodZo')
    short_link = generate_signed_tracking_link(order.id) if order else ''

    extra = extra or {}
    prep = extra.get('prep', getattr(order, 'prep_time_min', 20) if order else 20)
    reason = extra.get('reason', getattr(order, 'rejection_reason', 'Order unfulfilled') if order else 'Order unfulfilled')
    refund = extra.get('refund', getattr(order, 'total', '0.00') if order else '0.00')
    otp = str(extra.get('otp', '')).strip()

    # Total formatted without decimal if .00 or standard 2 places
    total = str(getattr(order, 'total', '0.00')) if order else '0.00'
    restaurant_name = order.restaurant.name if (order and order.restaurant) else 'Restaurant'
    code = str(order.id) if order else ''

    rendered = template_str.replace('{brand}', brand)\
                           .replace('{code}', code)\
                           .replace('{restaurant}', restaurant_name)\
                           .replace('{total}', total)\
                           .replace('{short_link}', short_link)\
                           .replace('{prep}', str(prep))\
                           .replace('{reason}', str(reason))\
                           .replace('{refund}', str(refund))\
                           .replace('{otp}', otp)

    return rendered


def _dispatch_single_sms(log_id: int, unmasked_body: str = None):
    """Worker function for single SMS delivery attempt with retry logic."""
    try:
        sms_log = SmsLog.objects.get(id=log_id)
    except SmsLog.DoesNotExist:
        return

    # Skip already delivered
    if sms_log.status == 'DELIVERED':
        return

    # Enforce max 3 attempts
    if sms_log.attempts >= 3 and sms_log.status == 'FAILED':
        return

    sms_log.attempts += 1
    sms_log.save(update_fields=['attempts'])

    # Determine body: reconstruct or send transient
    order = sms_log.order
    # If the log is for an OTP event and was already masked in DB, don't resend without raw OTP
    if sms_log.event in SECURITY_EVENTS and '****' in sms_log.body_masked:
        # Cannot resend masked OTP without original OTP
        if not sms_log.raw_phone_e164:
            sms_log.status = 'FAILED'
            sms_log.error_code = 'OTP_RESEND_BLOCKED'
            sms_log.error_message = 'Cannot resend masked security OTP from historical log'
            sms_log.save(update_fields=['status', 'error_code', 'error_message'])
            return

    # Dispatch using Twilio service
    body_to_send = unmasked_body or sms_log.body_masked
    result = TwilioSMSService.send_sms(sms_log.raw_phone_e164, body_to_send)

    if result['success']:
        sms_log.status = 'SENT'
        sms_log.provider_sid = result['sid']
        sms_log.sent_at = timezone.now()
        sms_log.error_code = ''
        sms_log.error_message = ''
        sms_log.segments = result.get('segments', 1)
        sms_log.save(update_fields=['status', 'provider_sid', 'sent_at', 'error_code', 'error_message', 'segments'])
    else:
        sms_log.status = 'FAILED'
        sms_log.error_code = result.get('error_code', 'DISPATCH_FAILED')
        sms_log.error_message = result.get('error_message', '')[:500]
        sms_log.save(update_fields=['status', 'error_code', 'error_message'])


def notify_customer(event: str, order: Order, extra: dict = None, sync: bool = False):
    """
    Unified Notification Service entrypoint for customer moments.
    Channels: SMS + EMAIL.
    - Idempotent: 1 send per (order, event, channel).
    - Non-blocking: background execution via thread / on_commit.
    - Security OTP passed once in memory, NEVER saved to raw logs.
    - Customer preference checks: skipped if disabled, except SECURITY_EVENTS (always sent).
    - Cost limits: max 10 SMS/order, max 30 SMS/phone/day.
    """
    if not order or event not in SUPPORTED_EVENTS:
        return {'sms': None, 'email': None}

    extra = extra or {}
    customer = order.user
    profile = getattr(customer, 'profile', None)

    is_security = event in SECURITY_EVENTS
    sms_pref = getattr(profile, 'sms_notifications_enabled', True) if profile else True
    email_pref = getattr(profile, 'email_notifications_enabled', True) if profile else True

    # =========================================================================
    # 1. SMS CHANNEL
    # =========================================================================
    sms_log = None
    raw_phone = order.phone or (profile.phone if profile else '')
    e164_phone, phone_err = normalize_phone_number(raw_phone)
    masked_phone = mask_phone_number(e164_phone or raw_phone)

    # Idempotency check: do not resend if already logged for this order+event
    existing_sms = SmsLog.objects.filter(order=order, event=event).first()
    if existing_sms:
        sms_log = existing_sms
    elif not is_security and not sms_pref:
        # Customer preference turned off for non-security order updates
        sms_log = None
    else:
        # Check Phone validity
        if phone_err or not e164_phone:
            sms_log = SmsLog.objects.create(
                order=order,
                event=event,
                to_phone=masked_phone or 'UNKNOWN',
                raw_phone_e164='',
                status='FAILED',
                error_code='21211',
                error_message=phone_err or 'Invalid phone number format',
                body_masked=mask_sms_body(render_sms_body(event, order, extra)),
                segments=1,
            )
        else:
            # Check Cost / Abuse Limits:
            # 1. Max 10 SMS per order
            order_sms_count = SmsLog.objects.filter(order=order).exclude(status='FAILED').count()
            # 2. Max 30 SMS per phone per day
            day_ago = timezone.now() - timedelta(days=1)
            daily_phone_count = SmsLog.objects.filter(to_phone=masked_phone, created_at__gte=day_ago).exclude(status='FAILED').count()

            if order_sms_count >= 10:
                sms_log = SmsLog.objects.create(
                    order=order,
                    event=event,
                    to_phone=masked_phone,
                    raw_phone_e164=e164_phone,
                    status='FAILED',
                    error_code='ORDER_SMS_LIMIT_EXCEEDED',
                    error_message='Maximum limit of 10 SMS per order reached',
                    body_masked=mask_sms_body(render_sms_body(event, order, extra)),
                    segments=1,
                )
            elif daily_phone_count >= 30:
                sms_log = SmsLog.objects.create(
                    order=order,
                    event=event,
                    to_phone=masked_phone,
                    raw_phone_e164=e164_phone,
                    status='FAILED',
                    error_code='DAILY_PHONE_LIMIT_EXCEEDED',
                    error_message='Daily limit of 30 SMS per phone number reached',
                    body_masked=mask_sms_body(render_sms_body(event, order, extra)),
                    segments=1,
                )
            else:
                # Render full text for SMS transmission
                unmasked_body = render_sms_body(event, order, extra)
                # Store strictly masked body in database
                masked_body = mask_sms_body(unmasked_body)
                segments = calculate_gsm7_segments(unmasked_body)

                sms_log = SmsLog.objects.create(
                    order=order,
                    event=event,
                    to_phone=masked_phone,
                    raw_phone_e164=e164_phone,
                    status='QUEUED',
                    body_masked=masked_body,
                    segments=segments,
                )

                # Worker dispatch closure passing unmasked text in-memory
                def _dispatch_sms():
                    try:
                        res = TwilioSMSService.send_sms(e164_phone, unmasked_body)
                        if res['success']:
                            sms_log.status = 'SENT'
                            sms_log.provider_sid = res['sid']
                            sms_log.sent_at = timezone.now()
                            sms_log.error_code = ''
                            sms_log.error_message = ''
                        else:
                            sms_log.status = 'FAILED'
                            sms_log.error_code = res.get('error_code', 'FAILED')
                            sms_log.error_message = res.get('error_message', '')[:500]
                        sms_log.attempts += 1
                        sms_log.save(update_fields=['status', 'provider_sid', 'sent_at', 'error_code', 'error_message', 'attempts'])
                    except Exception as e:
                        sms_log.status = 'FAILED'
                        sms_log.error_code = 'DISPATCH_EXCEPTION'
                        sms_log.error_message = str(e)[:500]
                        sms_log.attempts += 1
                        sms_log.save(update_fields=['status', 'error_code', 'error_message', 'attempts'])

                # Dispatch synchronously for testing or async background
                is_testing = getattr(settings, 'IS_TESTING', False)
                if sync or is_testing or getattr(settings, 'SMS_BACKEND', '').lower() == 'console':
                    _dispatch_sms()
                    sms_log.refresh_from_db()
                else:
                    try:
                        transaction.on_commit(lambda: threading.Thread(target=_dispatch_sms, daemon=True).start())
                    except Exception:
                        threading.Thread(target=_dispatch_sms, daemon=True).start()

    # =========================================================================
    # 2. EMAIL CHANNEL
    # =========================================================================
    email_log = None
    to_email = customer.email if customer else ''

    # Idempotency check for email
    existing_email = EmailLog.objects.filter(related_order=order, event=event).first()
    if existing_email:
        email_log = existing_email
    elif not is_security and not email_pref:
        email_log = None
    elif to_email:
        tpl_info = EVENT_EMAIL_TEMPLATES.get(event)
        if tpl_info:
            tpl_name, subject_fmt = tpl_info
            subject = subject_fmt.replace('{code}', str(order.id))

            email_ctx = {
                'user': customer,
                'order': order,
                'delivery_otp': extra.get('otp', ''),
                'prep': extra.get('prep', getattr(order, 'prep_time_min', 20)),
                'reason': extra.get('reason', getattr(order, 'rejection_reason', '')),
                'refund': extra.get('refund', getattr(order, 'total', '0.00')),
                'site_url': getattr(settings, 'SITE_URL', 'http://localhost:5173'),
            }

            email_log = send_email_async(
                to_email=to_email,
                template_name=tpl_name,
                subject=subject,
                context=email_ctx,
                user=customer,
                is_security=is_security,
                order=order,
                sync=sync,
            )
            if email_log:
                email_log.event = event
                email_log.channel = 'EMAIL'
                email_log.save(update_fields=['event', 'channel'])

    return {'sms': sms_log, 'email': email_log}
