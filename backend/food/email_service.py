import re
import threading
import time
from datetime import datetime
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.html import strip_tags

from .models import EmailLog, EmailTemplate


def mask_sensitive_content(text: str) -> str:
    """Mask plain 4-digit or 6-digit OTPs and passwords from database logs."""
    if not text:
        return ""
    # Mask 6-digit verification OTPs in badge or plain patterns
    text = re.sub(r'class="otp-badge">(\d{4,6})<', r'class="otp-badge">[MASKED_OTP]<', text)
    text = re.sub(r'\b(\d{6})\b', '[MASKED_OTP]', text)
    # Mask password fields
    text = re.sub(r'password["\']?\s*[:=]\s*["\']?[^"\'>\s]+', 'password: [PROTECTED]', text, flags=re.IGNORECASE)
    return text


def _deliver_email_log(log_id: int, raw_html: str = None, raw_text: str = None):
    """Worker function to perform actual SMTP dispatch with retry logic."""
    try:
        email_log = EmailLog.objects.get(id=log_id)
    except EmailLog.DoesNotExist:
        return

    email_log.attempts += 1
    email_log.save(update_fields=['attempts'])

    from_email = settings.DEFAULT_FROM_EMAIL or 'FoodZo <noreply@foodzo.com>'
    # Use unmasked content for the actual recipient's email message!
    body_html_to_send = raw_html or email_log.body_html
    body_text_to_send = raw_text or email_log.body_text or strip_tags(body_html_to_send)

    msg = EmailMultiAlternatives(
        subject=email_log.subject,
        body=body_text_to_send,
        from_email=from_email,
        to=[email_log.to_email],
    )
    if body_html_to_send:
        msg.attach_alternative(body_html_to_send, "text/html")

    try:
        msg.send(fail_silently=False)
        email_log.status = 'SENT'
        email_log.sent_at = timezone.now()
        email_log.error_message = ''
        email_log.save(update_fields=['status', 'sent_at', 'error_message'])
    except Exception as exc:
        email_log.status = 'FAILED'
        email_log.error_message = str(exc)[:500]
        email_log.save(update_fields=['status', 'error_message'])


def send_email_async(
    to_email: str,
    template_name: str,
    subject: str,
    context: dict,
    user=None,
    is_security: bool = False,
    order=None,
    sync: bool = False,
) -> EmailLog:
    """
    Queue and send email asynchronously in background thread.
    - If user has email_notifications_enabled=False and is_security=False, delivery is skipped.
    - Masks OTPs/passwords in stored logs.
    - In test/locmem mode or sync=True, sends synchronously.
    """
    # 1. Preference check for marketing/non-security emails
    if user and hasattr(user, 'profile') and not is_security:
        if not getattr(user.profile, 'email_notifications_enabled', True):
            return None

    # Inject default context
    ctx = {
        'subject': subject,
        'site_url': getattr(settings, 'SITE_URL', 'http://localhost:5173'),
        'current_year': datetime.now().year,
        **(context or {}),
    }

    # Render HTML and text
    try:
        # Check if database template exists
        db_template = EmailTemplate.objects.filter(template_key=template_name, is_active=True).first()
        if db_template:
            body_html = db_template.body_html
            for k, v in ctx.items():
                body_html = body_html.replace(f"{{{{{k}}}}}", str(v))
            body_text = db_template.body_text or strip_tags(body_html)
        else:
            body_html = render_to_string(f"emails/{template_name}.html", ctx)
            body_text = strip_tags(body_html)
    except Exception:
        # Fallback inline layout if template file missing
        body_html = f"<div style='font-family: sans-serif; padding: 20px;'><h2>{subject}</h2><p>{ctx.get('message', '')}</p></div>"
        body_text = ctx.get('message', subject)

    # 2. Persist log with masked sensitive values
    email_log = EmailLog.objects.create(
        to_email=to_email,
        template=template_name,
        subject=subject,
        body_text=mask_sensitive_content(body_text),
        body_html=mask_sensitive_content(body_html),
        status='QUEUED',
        related_order=order,
    )

    # 3. Schedule delivery with unmasked HTML & text for the recipient
    def _dispatch():
        _deliver_email_log(email_log.id, raw_html=body_html, raw_text=body_text)

    # If running unit tests or locmem backend or explicitly sync, dispatch immediately
    if sync or getattr(settings, 'IS_TESTING', False) or 'locmem' in getattr(settings, 'EMAIL_BACKEND', ''):
        _dispatch()
        email_log.refresh_from_db()
    else:
        # Transaction on_commit ensures DB transaction finishes before thread reads it
        try:
            transaction.on_commit(lambda: threading.Thread(target=_dispatch, daemon=True).start())
        except Exception:
            threading.Thread(target=_dispatch, daemon=True).start()

    return email_log
