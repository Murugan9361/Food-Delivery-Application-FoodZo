import os
import sys
import re
from pathlib import Path
from urllib.parse import urlparse
from django.core.management.base import BaseCommand
from django.conf import settings
from food.notifications.twilio_client import normalize_phone_number, mask_phone_number


TWILIO_ERROR_HINTS = {
    '21608': "Unverified number on a trial account. Recipient must be verified in your Twilio Console (Phone Numbers > Verified Caller IDs).",
    '21211': "Invalid phone number format. Please ensure phone is in valid E.164 format with country code.",
    '21612': "Twilio sender ID is not enabled or provisioned for the destination region.",
    '21408': "Permission to send SMS to this region has not been enabled in your Twilio Geo-Permissions (Console > Messaging > Settings > Geo-Permissions).",
    '30007': "Carrier violation / spam filter: message content was filtered by the mobile telecom operator.",
    '30008': "Unknown delivery failure reported by mobile carrier.",
    '63007': "Twilio Messaging Service configuration error (e.g. pool is empty or sender is unverified).",
}


def mask_secret(value: str) -> str:
    """Mask a secret token, showing at most first 2 and last 2 characters."""
    if not value:
        return "<empty>"
    v = str(value).strip()
    if len(v) <= 4:
        return "********"
    return v[:2] + "********" + v[-2:]


def mask_twilio_sid(sid: str) -> str:
    """Mask a Twilio SID (e.g. AC********abcd or MG********1234)."""
    if not sid:
        return "<empty>"
    s = str(sid).strip()
    prefix = s[:2]
    if len(s) <= 6:
        return prefix + "****"
    return prefix + "********" + s[-4:]


class Command(BaseCommand):
    help = "Verify Twilio SMS configuration, sender format, callback URL, and perform read-only credential check without dispatching messages."

    def add_arguments(self, parser):
        parser.add_argument(
            '--to',
            dest='to_phone',
            type=str,
            default='',
            help='Recipient phone number to validate against E.164 and Twilio trial rules.'
        )

    def handle(self, *args, **options):
        self.stdout.write("=" * 70)
        self.stdout.write("FOODZO TWILIO SMS CONFIGURATION & READINESS DIAGNOSTICS")
        self.stdout.write("=" * 70)

        all_passed = True
        to_phone = options.get('to_phone') or ''

        # 1. Environment & .env Discovery
        base_dir = getattr(settings, 'BASE_DIR', Path.cwd())
        env_path = getattr(settings, 'ENV_FILE_PATH', None)
        if not env_path or not Path(env_path).exists():
            candidate = Path(base_dir) / '.env'
            if candidate.exists():
                env_path = str(candidate)

        self.stdout.write(f"[1] Environment Discovery:")
        if env_path and Path(env_path).exists():
            self.stdout.write(f"    Loaded .env path: {env_path}")
            found_keys = []
            try:
                with open(env_path, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#') and '=' in line:
                            k = line.split('=', 1)[0].strip()
                            if 'SMS' in k or 'TWILIO' in k:
                                found_keys.append(k)
                self.stdout.write(f"    SMS keys found in .env: {', '.join(found_keys) if found_keys else 'None'}")
            except Exception as e:
                self.stdout.write(f"    Notice reading .env file: {e}")
        else:
            self.stdout.write("    Loaded .env path: <none (loaded from process environment)>")

        backend = getattr(settings, 'SMS_BACKEND', 'console')
        enabled = getattr(settings, 'SMS_ENABLED', True)
        account_sid = getattr(settings, 'TWILIO_ACCOUNT_SID', '')
        auth_token = getattr(settings, 'TWILIO_AUTH_TOKEN', '')
        messaging_service_sid = getattr(settings, 'TWILIO_MESSAGING_SERVICE_SID', '')
        from_number = getattr(settings, 'TWILIO_FROM_NUMBER', '')
        callback_url = getattr(settings, 'TWILIO_STATUS_CALLBACK_URL', '')
        brand = getattr(settings, 'SMS_BRAND', 'FoodZo')

        self.stdout.write(f"    SMS_BACKEND:                  {backend}")
        self.stdout.write(f"    SMS_ENABLED:                  {enabled}")
        self.stdout.write(f"    TWILIO_ACCOUNT_SID:           {mask_twilio_sid(account_sid)}")
        self.stdout.write(f"    TWILIO_AUTH_TOKEN:            {mask_secret(auth_token)}")
        self.stdout.write(f"    TWILIO_MESSAGING_SERVICE_SID: {mask_twilio_sid(messaging_service_sid)}")
        self.stdout.write(f"    TWILIO_FROM_NUMBER:           {mask_phone_number(from_number)}")
        self.stdout.write(f"    TWILIO_STATUS_CALLBACK_URL:   {callback_url}")
        self.stdout.write(f"    SMS_BRAND:                    {brand}")

        # 2. SMS Backend Check
        self.stdout.write("\n[2] Backend Engine Verification:")
        is_console = 'console' in backend.lower()
        is_twilio = 'twilio' in backend.lower()

        if is_console:
            self.stdout.write(self.style.WARNING("    [NOTICE] SMS_BACKEND is set to 'console'. Console sends nothing and says so: outgoing SMS are printed to terminal and NOT delivered to telecom carriers."))
        elif is_twilio:
            self.stdout.write(self.style.SUCCESS("    [PASS] SMS_BACKEND is set to 'twilio'."))
        else:
            self.stdout.write(f"    [INFO] Custom SMS backend: {backend}")

        # 3. Credentials Presence
        self.stdout.write("\n[3] Twilio Credentials Check:")
        if is_twilio:
            if not account_sid or not account_sid.startswith('AC'):
                self.stdout.write(self.style.ERROR("    [FAIL] TWILIO_ACCOUNT_SID is missing or does not start with 'AC'."))
                all_passed = False
            else:
                self.stdout.write(self.style.SUCCESS(f"    [PASS] TWILIO_ACCOUNT_SID present: {mask_twilio_sid(account_sid)}"))

            if not auth_token or len(auth_token) < 16:
                self.stdout.write(self.style.ERROR("    [FAIL] TWILIO_AUTH_TOKEN is missing or too short."))
                all_passed = False
            else:
                self.stdout.write(self.style.SUCCESS("    [PASS] TWILIO_AUTH_TOKEN is populated."))
        else:
            self.stdout.write("    Skipped (backend is not twilio).")

        # 4. Sender Format Validation
        self.stdout.write("\n[4] Sender Format Validation:")
        if messaging_service_sid:
            if not messaging_service_sid.startswith('MG') or len(messaging_service_sid) != 34:
                self.stdout.write(self.style.ERROR("    [FAIL] TWILIO_MESSAGING_SERVICE_SID must begin with 'MG' and be 34 characters long."))
                all_passed = False
            else:
                self.stdout.write(self.style.SUCCESS(f"    [PASS] Messaging Service SID format valid: {mask_twilio_sid(messaging_service_sid)}"))
        elif from_number:
            # Check for spaces or personal format
            if ' ' in from_number:
                self.stdout.write(self.style.ERROR(f"    [FAIL] TWILIO_FROM_NUMBER contains spaces ('{from_number}'). Sender must be contiguous E.164 without spaces."))
                all_passed = False
            elif not from_number.startswith('+'):
                self.stdout.write(self.style.ERROR(f"    [FAIL] TWILIO_FROM_NUMBER must be in E.164 format starting with '+' (e.g. +12345678901), found: '{from_number}'."))
                all_passed = False
            # Check if looks like a personal Indian mobile number rather than a Twilio number / service
            elif re.match(r'^\+91[6-9]\d{9}$', from_number):
                self.stdout.write(self.style.ERROR(
                    f"    [FAIL] TWILIO_FROM_NUMBER looks like an unapproved personal mobile number ({mask_phone_number(from_number)}). "
                    "Twilio does not permit personal consumer SIM numbers as outbound SMS sender IDs in India without DLT registration. "
                    "Use a Twilio US/UK provisioned number, an approved alphanumeric sender ID, or a Messaging Service SID (MG...)."
                ))
                all_passed = False
            else:
                self.stdout.write(self.style.SUCCESS(f"    [PASS] From sender format valid: {mask_phone_number(from_number)}"))
        elif is_twilio:
            self.stdout.write(self.style.ERROR("    [FAIL] Neither TWILIO_MESSAGING_SERVICE_SID nor TWILIO_FROM_NUMBER is configured."))
            all_passed = False

        # 5. Callback URL Format Validation
        self.stdout.write("\n[5] Delivery Status Callback URL Validation:")
        if callback_url:
            parsed = urlparse(callback_url)
            if not parsed.scheme or not parsed.netloc:
                self.stdout.write(self.style.ERROR(f"    [FAIL] TWILIO_STATUS_CALLBACK_URL is not a valid URL: '{callback_url}'"))
                all_passed = False
            elif parsed.scheme not in ('http', 'https'):
                self.stdout.write(self.style.ERROR(f"    [FAIL] TWILIO_STATUS_CALLBACK_URL must use http or https scheme: '{callback_url}'"))
                all_passed = False
            else:
                self.stdout.write(self.style.SUCCESS(f"    [PASS] Callback URL valid: {callback_url}"))
        else:
            self.stdout.write(self.style.WARNING("    [NOTICE] No TWILIO_STATUS_CALLBACK_URL configured. Twilio delivery receipts will not update local database logs asynchronously."))

        # 6. Read-Only Credential Check Against Twilio API (Sends NO messages!)
        self.stdout.write("\n[6] Read-Only Twilio API Account Verification (No SMS Dispatched):")
        if is_twilio and account_sid and auth_token:
            try:
                from twilio.rest import Client
                client = Client(account_sid, auth_token)
                account = client.api.accounts(account_sid).fetch()
                self.stdout.write(self.style.SUCCESS(
                    f"    [PASS] Twilio API authenticated successfully. Account: {account.friendly_name} | Status: {account.status} | Type: {account.type}"
                ))
            except Exception as exc:
                err_code = str(getattr(exc, 'code', ''))
                hint = TWILIO_ERROR_HINTS.get(err_code, str(exc))
                self.stdout.write(self.style.ERROR(f"    [FAIL] Twilio API verification failed: {exc}"))
                if err_code in TWILIO_ERROR_HINTS:
                    self.stdout.write(self.style.WARNING(f"    Hint: {hint}"))
                all_passed = False
        else:
            self.stdout.write("    Skipped (console mode or credentials missing).")

        # 7. Recipient Format & Friendly Error Mapping Check (if --to provided)
        if to_phone:
            self.stdout.write("\n[7] Target Recipient Validation:")
            norm_phone, err = normalize_phone_number(to_phone)
            if err or not norm_phone:
                self.stdout.write(self.style.ERROR(f"    [FAIL] Recipient phone validation failed: {err}"))
                self.stdout.write(self.style.WARNING(f"    Hint: {TWILIO_ERROR_HINTS['21211']}"))
                all_passed = False
            else:
                self.stdout.write(self.style.SUCCESS(f"    [PASS] Recipient normalized to E.164: {mask_phone_number(norm_phone)}"))
                if is_twilio:
                    self.stdout.write(f"    Note for trial accounts: Ensure {mask_phone_number(norm_phone)} is added to your Twilio verified caller IDs.")

        self.stdout.write("=" * 70)
        if all_passed:
            self.stdout.write(self.style.SUCCESS("OVERALL SMS STATUS: PASS"))
            return
        else:
            self.stdout.write(self.style.ERROR("OVERALL SMS STATUS: FAIL"))
            return
