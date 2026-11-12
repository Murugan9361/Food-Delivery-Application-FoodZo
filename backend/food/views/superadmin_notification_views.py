import csv
import re
from datetime import timedelta
from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.throttling import UserRateThrottle

from food.models import SmsLog, SmsTemplate, EmailLog, Order, AuditLog
from food.permissions import IsSuperAdmin
from food.audit import log_admin_action
from food.notifications.twilio_client import (
    TwilioSMSService,
    normalize_phone_number,
    mask_phone_number,
    mask_sms_body,
    calculate_gsm7_segments,
)
from food.notifications.service import (
    DEFAULT_SMS_TEMPLATES,
    SECURITY_EVENTS,
    render_sms_body,
    _dispatch_single_sms,
)
from food.email_service import _deliver_email_log, send_email_async
from django.core.validators import validate_email
from django.core.exceptions import ValidationError


def mask_email_address(email_str: str) -> str:
    """Mask email address for audit and display."""
    if not email_str or '@' not in str(email_str):
        return str(email_str or '')
    u, d = str(email_str).split('@', 1)
    if len(u) <= 2:
        return u[:1] + '***@' + d
    return u[:2] + '***' + u[-1:] + '@' + d


class SuperAdminTestEmailThrottle(UserRateThrottle):
    rate = '3/hour'
    scope = 'test_email'


class SuperAdminEmailStatusView(APIView):
    """
    GET /api/superadmin/email/status/
    Returns Email backend configuration, masked credentials, and real delivery status.
    """
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        backend = getattr(settings, 'EMAIL_BACKEND', '')
        host = getattr(settings, 'EMAIL_HOST', '')
        port = getattr(settings, 'EMAIL_PORT', 587)
        user = getattr(settings, 'EMAIL_HOST_USER', '')
        use_tls = getattr(settings, 'EMAIL_USE_TLS', False)
        use_ssl = getattr(settings, 'EMAIL_USE_SSL', False)
        from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', '')

        is_smtp = 'smtp' in backend.lower()
        is_console = 'console' in backend.lower()
        is_locmem = 'locmem' in backend.lower()

        if is_smtp:
            status_label = "Delivering via SMTP"
        elif is_console:
            status_label = "Console only: NOT delivered"
        elif is_locmem:
            status_label = "In-memory: Locmem (Testing only)"
        else:
            status_label = f"Active Backend: {backend}"

        is_configured = bool(host and (is_console or is_locmem or user))

        return Response({
            'backend': backend,
            'status_label': status_label,
            'host': host,
            'port': port,
            'use_tls': use_tls,
            'use_ssl': use_ssl,
            'user_masked': mask_email_address(user),
            'default_from_email': from_email,
            'configured': is_configured,
        })


class SuperAdminSendTestEmailView(APIView):
    """
    POST /api/superadmin/email/send-test/
    Dispatches an audited test Email.
    Rate limited to 3 per hour. Requires confirm: True.
    """
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminTestEmailThrottle]

    def post(self, request):
        to_email = request.data.get('email', '').strip()
        confirmed = request.data.get('confirmed', False) or request.data.get('confirm', False)

        if not to_email:
            return Response({'detail': 'Email address is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if not confirmed:
            return Response({'detail': 'Confirmation is required before sending a test email.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            validate_email(to_email)
        except ValidationError:
            return Response({'detail': 'Invalid email address format.'}, status=status.HTTP_400_BAD_REQUEST)

        masked_to = mask_email_address(to_email)

        # Dispatch email
        try:
            email_log = send_email_async(
                to_email=to_email,
                template_name='test_email',
                subject='FoodZo Platform Test Email',
                context={
                    'message': 'This is an administrative diagnostic test email from the FoodZo Platform Central Settings.',
                    'admin_user': request.user.username,
                },
                user=request.user,
                is_security=True,
                sync=True,
            )
            is_sent = bool(email_log and email_log.status == 'SENT')
        except Exception as exc:
            return Response({'detail': f'Email dispatch failed: {exc}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # Audit log
        log_admin_action(
            request,
            'SEND_TEST_EMAIL',
            'EmailLog',
            getattr(email_log, 'id', 0),
            {},
            {'to_email': masked_to, 'status': getattr(email_log, 'status', 'SENT')},
            f'Sent test email to {masked_to}'
        )

        return Response({
            'detail': f'Test email dispatched to {masked_to} successfully.',
            'status': getattr(email_log, 'status', 'SENT'),
            'log_id': getattr(email_log, 'id', None),
        })

TWILIO_ERROR_HINTS = {
    '21608': 'Unverified trial number. Twilio trial accounts can only message verified caller IDs. Add this number in Twilio Console > Verified Caller IDs.',
    '21211': 'Invalid phone number format. Please ensure phone is a valid 10-digit mobile number.',
    '30007': 'Carrier filtered / message blocked. The carrier spam filter rejected this message.',
    '30008': 'Unknown delivery failure reported by mobile carrier.',
    '21408': 'Permission to send SMS to this region has not been enabled on Twilio.',
    '63007': 'Twilio messaging service configuration issue.',
    'ORDER_SMS_LIMIT_EXCEEDED': 'Maximum threshold of 10 SMS per order reached.',
    'DAILY_PHONE_LIMIT_EXCEEDED': 'Daily limit of 30 SMS per phone number reached.',
    'INVALID_PHONE': 'Recipient mobile number was invalid or missing.',
}

ALLOWED_TEMPLATE_VARIABLES = {
    'brand', 'code', 'restaurant', 'total', 'short_link', 'prep', 'reason', 'refund', 'otp',
    'order_id', 'track_link', 'customer_name'
}


class SuperAdminTestSmsThrottle(UserRateThrottle):
    rate = '3/hour'
    scope = 'test_sms'


class SuperAdminSmsStatusView(APIView):
    """
    GET /api/superadmin/sms/status/
    Returns SMS backend configuration, masked credentials, sender details, and readiness.
    """
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        sid = getattr(settings, 'TWILIO_ACCOUNT_SID', '')
        token = getattr(settings, 'TWILIO_AUTH_TOKEN', '')
        messaging_sid = getattr(settings, 'TWILIO_MESSAGING_SERVICE_SID', '')
        from_number = getattr(settings, 'TWILIO_FROM_NUMBER', '')
        callback_url = getattr(settings, 'TWILIO_STATUS_CALLBACK_URL', '')
        backend = getattr(settings, 'SMS_BACKEND', 'console')
        enabled = getattr(settings, 'SMS_ENABLED', True)
        brand = getattr(settings, 'SMS_BRAND', 'FoodZo')

        is_configured = bool(sid and token and (messaging_sid or from_number))

        from_masked = settings.mask_phone_number(from_number) if hasattr(settings, 'mask_phone_number') else from_number
        return Response({
            'backend': backend,
            'enabled': enabled,
            'account_sid_masked': settings.mask_twilio_sid(sid) if hasattr(settings, 'mask_twilio_sid') else (sid[:2] + '********' + sid[-4:] if len(sid) > 6 else '****'),
            'sender': messaging_sid or from_masked,
            'from_number_masked': from_masked,
            'messaging_service_sid_masked': messaging_sid,
            'callback_url': callback_url,
            'brand': brand,
            'configured': is_configured,
        })


class SuperAdminSendTestSmsView(APIView):
    """
    POST /api/superadmin/sms/send-test/
    Dispatches an audited test SMS.
    Rate limited to 3 per hour. Requires confirmed: True.
    """
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminTestSmsThrottle]

    def post(self, request):
        phone_input = request.data.get('phone', '').strip()
        confirmed = request.data.get('confirmed', False) or request.data.get('confirm', False)

        if not phone_input:
            return Response({'detail': 'Phone number is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if not confirmed:
            return Response({'detail': 'Confirmation is required before sending a test SMS.'}, status=status.HTTP_400_BAD_REQUEST)

        e164_phone, err = normalize_phone_number(phone_input)
        if err or not e164_phone:
            return Response({'detail': err or 'Invalid phone number format.'}, status=status.HTTP_400_BAD_REQUEST)

        brand = getattr(settings, 'SMS_BRAND', 'FoodZo')
        test_body = f"{brand}: Test SMS notification from platform administration. System is operational."
        segments = calculate_gsm7_segments(test_body)
        masked_phone = mask_phone_number(e164_phone)

        # Dispatch via Twilio Service
        result = TwilioSMSService.send_sms(e164_phone, test_body)

        sms_log = SmsLog.objects.create(
            order=None,
            event='TEST_SMS',
            to_phone=masked_phone,
            raw_phone_e164=e164_phone,
            provider_sid=result.get('sid', ''),
            status='SENT' if result['success'] else 'FAILED',
            error_code=result.get('error_code', ''),
            error_message=result.get('error_message', ''),
            body_masked=mask_sms_body(test_body),
            segments=segments,
            sent_at=timezone.now() if result['success'] else None,
            attempts=1,
        )

        # Log admin audit
        log_admin_action(
            request,
            'SEND_TEST_SMS',
            'SmsLog',
            sms_log.id,
            {},
            {'to_phone': masked_phone, 'status': sms_log.status, 'provider_sid': sms_log.provider_sid},
            f'Sent test SMS to {masked_phone}'
        )

        if result['success']:
            return Response({
                'success': True,
                'message': f'Test SMS sent to {masked_phone}',
                'sid': result.get('sid', ''),
                'status': 'SENT',
            })
        else:
            hint = TWILIO_ERROR_HINTS.get(str(result.get('error_code', '')), '')
            return Response({
                'success': False,
                'detail': f"SMS delivery failed: {result.get('error_message', 'Unknown error')}",
                'error_code': result.get('error_code', ''),
                'hint': hint,
            }, status=status.HTTP_400_BAD_REQUEST)


class SuperAdminNotificationLogsView(APIView):
    """
    GET /api/superadmin/notifications/logs/
    Unified listing of SMS and Email logs with status, channel, event, and order filters.
    """
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        channel_filter = request.query_params.get('channel', 'ALL').upper()
        status_filter = request.query_params.get('status', 'ALL').upper()
        event_filter = request.query_params.get('event', '').strip()
        order_id = request.query_params.get('order_id', '').strip()
        search = request.query_params.get('search', '').strip().lower()
        date_from = request.query_params.get('date_from', '').strip()
        date_to = request.query_params.get('date_to', '').strip()

        logs = []

        # 1. Fetch SMS Logs
        if channel_filter in ['ALL', 'SMS']:
            sms_qs = SmsLog.objects.select_related('order').all()
            if status_filter != 'ALL':
                sms_qs = sms_qs.filter(status=status_filter)
            if event_filter:
                sms_qs = sms_qs.filter(event=event_filter)
            if order_id:
                sms_qs = sms_qs.filter(order_id=order_id)
            if date_from:
                d = parse_date(date_from)
                if d:
                    sms_qs = sms_qs.filter(created_at__date__gte=d)
            if date_to:
                d = parse_date(date_to)
                if d:
                    sms_qs = sms_qs.filter(created_at__date__lte=d)

            for item in sms_qs[:100]:
                if search and (search not in item.to_phone.lower() and search not in item.body_masked.lower() and search not in (item.error_message or '').lower()):
                    continue
                hint = TWILIO_ERROR_HINTS.get(str(item.error_code), '')
                logs.append({
                    'id': item.id,
                    'channel': 'SMS',
                    'order_id': item.order_id,
                    'event': item.event,
                    'recipient': item.to_phone,
                    'status': item.status,
                    'provider_sid': item.provider_sid,
                    'error_code': item.error_code,
                    'error_message': item.error_message,
                    'error_hint': hint,
                    'attempts': item.attempts,
                    'body': item.body_masked,
                    'segments': item.segments,
                    'created_at': item.created_at.isoformat() if item.created_at else None,
                    'sent_at': item.sent_at.isoformat() if item.sent_at else None,
                    'delivered_at': item.delivered_at.isoformat() if item.delivered_at else None,
                    'is_otp': item.event in SECURITY_EVENTS,
                })

        # 2. Fetch Email Logs
        if channel_filter in ['ALL', 'EMAIL']:
            email_qs = EmailLog.objects.select_related('related_order').all()
            if status_filter != 'ALL':
                email_qs = email_qs.filter(status=status_filter)
            if event_filter:
                email_qs = email_qs.filter(event=event_filter)
            if order_id:
                email_qs = email_qs.filter(related_order_id=order_id)
            if date_from:
                d = parse_date(date_from)
                if d:
                    email_qs = email_qs.filter(created_at__date__gte=d)
            if date_to:
                d = parse_date(date_to)
                if d:
                    email_qs = email_qs.filter(created_at__date__lte=d)

            for eitem in email_qs[:100]:
                if search and (search not in eitem.to_email.lower() and search not in eitem.subject.lower() and search not in (eitem.error_message or '').lower()):
                    continue
                logs.append({
                    'id': eitem.id,
                    'channel': 'EMAIL',
                    'order_id': eitem.related_order_id,
                    'event': eitem.event or eitem.template,
                    'recipient': eitem.to_email,
                    'status': eitem.status,
                    'provider_sid': '',
                    'error_code': '',
                    'error_message': eitem.error_message,
                    'error_hint': '',
                    'attempts': eitem.attempts,
                    'body': eitem.subject,
                    'segments': 1,
                    'created_at': eitem.created_at.isoformat() if eitem.created_at else None,
                    'sent_at': eitem.sent_at.isoformat() if eitem.sent_at else None,
                    'delivered_at': None,
                    'is_otp': (eitem.event in SECURITY_EVENTS) or ('otp' in eitem.template.lower()),
                })

        # Sort descending by created_at
        logs.sort(key=lambda x: x['created_at'] or '', reverse=True)

        return Response({
            'results': logs[:150],
            'total': len(logs),
        })


class SuperAdminNotificationLogsExportView(APIView):
    """
    GET /api/superadmin/notifications/logs/export/
    Exports notification logs to CSV attachment.
    """
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="notification_logs.csv"'

        writer = csv.writer(response)
        writer.writerow(['ID', 'Channel', 'Order ID', 'Event', 'Recipient', 'Status', 'Attempts', 'Error Code', 'Error Message', 'Created At', 'Sent At'])

        sms_qs = SmsLog.objects.all().order_by('-created_at')[:500]
        for s in sms_qs:
            writer.writerow([s.id, 'SMS', s.order_id or '', s.event, s.to_phone, s.status, s.attempts, s.error_code, s.error_message, s.created_at, s.sent_at or ''])

        email_qs = EmailLog.objects.all().order_by('-created_at')[:500]
        for e in email_qs:
            writer.writerow([e.id, 'EMAIL', e.related_order_id or '', e.event or e.template, e.to_email, e.status, e.attempts, '', e.error_message, e.created_at, e.sent_at or ''])

        return response


class SuperAdminNotificationResendView(APIView):
    """
    POST /api/superadmin/notifications/logs/<channel>/<id>/resend/
    Resends a FAILED notification.
    Security rule: OTP messages can NEVER be resent from logs!
    """
    permission_classes = [IsSuperAdmin]

    def post(self, request, channel, log_id):
        channel_upper = channel.upper()

        if channel_upper == 'SMS':
            try:
                item = SmsLog.objects.get(id=log_id)
            except SmsLog.DoesNotExist:
                return Response({'detail': 'SMS Log not found.'}, status=status.HTTP_404_NOT_FOUND)

            if item.status != 'FAILED':
                return Response({'detail': f'Only FAILED messages can be resent (current status: {item.status}).'}, status=status.HTTP_400_BAD_REQUEST)

            if item.event in SECURITY_EVENTS:
                return Response({'detail': 'Security OTP messages cannot be resent from administrative logs for security reasons.'}, status=status.HTTP_400_BAD_REQUEST)

            _dispatch_single_sms(item.id)
            item.refresh_from_db()

            log_admin_action(request, 'RESEND_NOTIFICATION_SMS', 'SmsLog', item.id, {'old_status': 'FAILED'}, {'new_status': item.status}, f'Resent SMS log #{item.id}')
            return Response({'status': item.status, 'message': f'SMS retry completed: status {item.status}'})

        elif channel_upper == 'EMAIL':
            try:
                item = EmailLog.objects.get(id=log_id)
            except EmailLog.DoesNotExist:
                return Response({'detail': 'Email Log not found.'}, status=status.HTTP_404_NOT_FOUND)

            if item.status != 'FAILED':
                return Response({'detail': f'Only FAILED emails can be resent (current status: {item.status}).'}, status=status.HTTP_400_BAD_REQUEST)

            if item.event in SECURITY_EVENTS or 'otp' in item.template.lower():
                return Response({'detail': 'Security OTP emails cannot be resent from administrative logs.'}, status=status.HTTP_400_BAD_REQUEST)

            _deliver_email_log(item.id)
            item.refresh_from_db()

            log_admin_action(request, 'RESEND_NOTIFICATION_EMAIL', 'EmailLog', item.id, {'old_status': 'FAILED'}, {'new_status': item.status}, f'Resent Email log #{item.id}')
            return Response({'status': item.status, 'message': f'Email retry completed: status {item.status}'})

        return Response({'detail': 'Invalid channel.'}, status=status.HTTP_400_BAD_REQUEST)


class SuperAdminOrderNotificationsView(APIView):
    """
    GET /api/superadmin/orders/<id>/notifications/
    Lists all notifications (SMS + Email) for a specific order.
    """
    permission_classes = [IsSuperAdmin]

    def get(self, request, pk):
        try:
            order = Order.objects.get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        notifications = []
        for s in SmsLog.objects.filter(order=order).order_by('-created_at'):
            notifications.append({
                'id': s.id,
                'channel': 'SMS',
                'event': s.event,
                'recipient': s.to_phone,
                'status': s.status,
                'error_code': s.error_code,
                'error_message': s.error_message,
                'body': s.body_masked,
                'created_at': s.created_at.isoformat() if s.created_at else None,
                'sent_at': s.sent_at.isoformat() if s.sent_at else None,
                'delivered_at': s.delivered_at.isoformat() if s.delivered_at else None,
            })

        for e in EmailLog.objects.filter(related_order=order).order_by('-created_at'):
            notifications.append({
                'id': e.id,
                'channel': 'EMAIL',
                'event': e.event or e.template,
                'recipient': e.to_email,
                'status': e.status,
                'error_code': '',
                'error_message': e.error_message,
                'body': e.subject,
                'created_at': e.created_at.isoformat() if e.created_at else None,
                'sent_at': e.sent_at.isoformat() if e.sent_at else None,
                'delivered_at': None,
            })

        notifications.sort(key=lambda x: x['created_at'] or '', reverse=True)
        sms_list = [n for n in notifications if n['channel'] == 'SMS']
        email_list = [n for n in notifications if n['channel'] == 'EMAIL']
        return Response({
            'order_id': order.id,
            'sms_logs': sms_list,
            'email_logs': email_list,
            'results': notifications
        })


class SuperAdminSmsTemplateListView(APIView):
    """
    GET /api/superadmin/sms/templates/
    Lists SMS templates with current text, system default, and required variables.
    """
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        db_templates = {t.event: t.template_text for t in SmsTemplate.objects.filter(is_active=True)}
        results = []

        for event, default_text in DEFAULT_SMS_TEMPLATES.items():
            current_text = db_templates.get(event, default_text)
            requires_otp = event in SECURITY_EVENTS
            variables = re.findall(r'\{([a-zA-Z_]+)\}', default_text)

            results.append({
                'event': event,
                'template_text': current_text,
                'default_text': default_text,
                'is_customized': current_text != default_text,
                'requires_otp': requires_otp,
                'allowed_variables': list(ALLOWED_TEMPLATE_VARIABLES),
                'variables_used': variables,
            })

        return Response({'results': results})


class SuperAdminSmsTemplateDetailView(APIView):
    """
    POST /api/superadmin/sms/templates/<event>/
    Updates SMS template text with variable validation.
    POST /api/superadmin/sms/templates/<event>/restore/ restores default.
    """
    permission_classes = [IsSuperAdmin]

    def put(self, request, event):
        return self.post(request, event)

    def patch(self, request, event):
        return self.post(request, event)

    def post(self, request, event):
        event_upper = event.upper()
        if event_upper not in DEFAULT_SMS_TEMPLATES:
            return Response({'detail': f'Unsupported SMS event: {event}'}, status=status.HTTP_400_BAD_REQUEST)

        # Handle restore default action
        if request.path.endswith('/restore/') or request.data.get('restore', False):
            SmsTemplate.objects.filter(event=event_upper).delete()
            log_admin_action(request, 'RESTORE_SMS_TEMPLATE', 'SmsTemplate', 0, {}, {'event': event_upper}, f'Restored default SMS template for {event_upper}')
            return Response({
                'event': event_upper,
                'template_text': DEFAULT_SMS_TEMPLATES[event_upper],
                'is_customized': False,
                'message': 'Restored to default template'
            })

        template_text = request.data.get('template_text', '').strip() or request.data.get('body', '').strip()
        if not template_text:
            return Response({'detail': 'Template text cannot be empty.'}, status=status.HTTP_400_BAD_REQUEST)

        # Variable validation
        found_vars = re.findall(r'\{+([a-zA-Z0-9_]+)\}+', template_text)
        unknown_vars = [v for v in found_vars if v not in ALLOWED_TEMPLATE_VARIABLES]
        if unknown_vars:
            return Response({
                'detail': f"Template contains unknown variables: {', '.join(unknown_vars)}. Allowed: {', '.join(sorted(ALLOWED_TEMPLATE_VARIABLES))}"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Mandatory OTP variable check
        if event_upper in SECURITY_EVENTS and '{otp}' not in template_text:
            return Response({
                'detail': "The {otp} variable is mandatory in security delivery OTP templates."
            }, status=status.HTTP_400_BAD_REQUEST)

        tpl, _ = SmsTemplate.objects.update_or_create(
            event=event_upper,
            defaults={'template_text': template_text, 'is_active': True}
        )

        log_admin_action(request, 'UPDATE_SMS_TEMPLATE', 'SmsTemplate', tpl.id, {}, {'event': event_upper, 'template_text': template_text}, f'Updated SMS template for {event_upper}')

        return Response({
            'event': event_upper,
            'template_text': template_text,
            'is_customized': True,
            'message': 'Template updated successfully'
        })
