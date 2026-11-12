#!/usr/bin/env python
"""
Live Verification Diagnostic Script (Optional Manual Verification).

IMPORTANT:
- NEVER runs by default. NEVER runs in automated CI/CD.
- Strictly gated: only runs when RUN_LIVE=1 and both LIVE_TEST_EMAIL and LIVE_TEST_PHONE
  are explicitly provided in the calling environment.
- Dispatches exactly ONE real email and ONE real SMS.
- Never prints unmasked credentials or phone numbers.
"""

import os
import sys
from pathlib import Path

# Setup Django environment
BACKEND_DIR = Path(__file__).resolve().parent.parent / 'backend'
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django
django.setup()

from django.conf import settings
from django.core.mail import EmailMessage
from food.notifications.twilio_client import TwilioSMSService, normalize_phone_number, mask_phone_number


def mask_secret(v: str) -> str:
    if not v:
        return "<empty>"
    s = str(v).strip()
    if len(s) <= 4:
        return "********"
    return s[:2] + "********" + s[-2:]


def main():
    print("=" * 70)
    print("FOODZO LIVE EMAIL & SMS DISPATCH VERIFICATION")
    print("=" * 70)

    run_live = os.environ.get('RUN_LIVE', '').strip()
    target_email = os.environ.get('LIVE_TEST_EMAIL', '').strip()
    target_phone = os.environ.get('LIVE_TEST_PHONE', '').strip()

    if run_live != '1' or not target_email or not target_phone:
        print("[NOTICE] Live check skipped.")
        print("To execute a live real-world delivery test, run:")
        print("  $env:RUN_LIVE=\"1\"; $env:LIVE_TEST_EMAIL=\"you@example.com\"; $env:LIVE_TEST_PHONE=\"+91XXXXXXXXXX\"; python scripts/live_check.py")
        sys.exit(0)

    norm_phone, phone_err = normalize_phone_number(target_phone)
    if phone_err:
        print(f"[FAIL] Invalid LIVE_TEST_PHONE: {phone_err}")
        sys.exit(1)

    print(f"Target Email: {target_email[:2]}***@{target_email.split('@')[-1]}")
    print(f"Target Phone: {mask_phone_number(norm_phone)}")
    print("-" * 70)

    # 1. Live Email Dispatch
    email_success = False
    try:
        from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'FoodZo <noreply@foodzo.com>')
        subject = "FoodZo Live SMTP Diagnostic Test"
        body = (
            "This is a verified live delivery test message dispatched by scripts/live_check.py.\n"
            "If you are reading this email, live SMTP delivery is working perfectly."
        )
        msg = EmailMessage(
            subject=subject,
            body=body,
            from_email=from_email,
            to=[target_email]
        )
        count = msg.send(fail_silently=False)
        if count > 0:
            print(f"[PASS] Real email sent to {target_email[:2]}***@{target_email.split('@')[-1]}")
            email_success = True
        else:
            print("[FAIL] Real email returned 0 sent messages.")
    except Exception as exc:
        print(f"[FAIL] Real email dispatch failed: {exc}")

    # 2. Live SMS Dispatch
    sms_success = False
    try:
        sms_body = "FoodZo Live Check: Automated SMS verification successful. System is operational."
        res = TwilioSMSService.send_sms(norm_phone, sms_body)
        if res.get('success'):
            print(f"[PASS] Real SMS sent to {mask_phone_number(norm_phone)}. Provider SID: {mask_secret(res.get('sid', ''))}")
            sms_success = True
        else:
            print(f"[FAIL] Real SMS dispatch failed: [{res.get('error_code')}] {res.get('error_message')}")
    except Exception as exc:
        print(f"[FAIL] Real SMS dispatch exception: {exc}")

    print("=" * 70)
    if email_success and sms_success:
        print("LIVE CHECK RESULT: ALL PASS")
        sys.exit(0)
    else:
        print("LIVE CHECK RESULT: FAIL")
        sys.exit(1)


if __name__ == '__main__':
    main()
