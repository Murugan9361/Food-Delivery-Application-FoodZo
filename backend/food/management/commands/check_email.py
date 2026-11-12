import os
import sys
import re
import socket
import smtplib
from pathlib import Path
from email.utils import parseaddr
from django.core.management.base import BaseCommand
from django.conf import settings
from django.core.mail import EmailMessage


def mask_secret(value: str) -> str:
    """Mask a password or secret token, showing at most first 2 and last 2 characters."""
    if not value:
        return "<empty>"
    v = str(value).strip()
    if len(v) <= 4:
        return "********"
    return v[:2] + "********" + v[-2:]


def mask_email(email_str: str) -> str:
    """Mask an email address for safe display."""
    if not email_str:
        return "<empty>"
    name, addr = parseaddr(str(email_str).strip())
    if '@' not in addr:
        return mask_secret(addr)
    user, domain = addr.split('@', 1)
    if len(user) <= 2:
        masked_user = user[:1] + "***"
    else:
        masked_user = user[:2] + "***" + user[-1:]
    return f"{masked_user}@{domain}"


class Command(BaseCommand):
    help = "Verify email configuration, SMTP handshake, login, and dispatch a test message."

    def add_arguments(self, parser):
        parser.add_argument(
            '--to',
            dest='to_email',
            type=str,
            default='',
            help='Recipient email address for the diagnostic test message.'
        )

    def handle(self, *args, **options):
        self.stdout.write("=" * 70)
        self.stdout.write("FOODZO EMAIL CONFIGURATION & CONNECTIVITY DIAGNOSTICS")
        self.stdout.write("=" * 70)

        all_passed = True
        to_email = options.get('to_email') or ''

        # 1. Environment & .env file discovery
        base_dir = getattr(settings, 'BASE_DIR', Path.cwd())
        env_path = getattr(settings, 'ENV_FILE_PATH', None)
        if not env_path or not Path(env_path).exists():
            candidate = Path(base_dir) / '.env'
            if candidate.exists():
                env_path = str(candidate)

        self.stdout.write(f"[1] Environment Discovery:")
        if env_path and Path(env_path).exists():
            self.stdout.write(f"    Loaded .env path: {env_path}")
            # Scan keys from .env
            found_keys = []
            try:
                with open(env_path, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#') and '=' in line:
                            k = line.split('=', 1)[0].strip()
                            if 'EMAIL' in k or 'MAIL' in k:
                                found_keys.append(k)
                self.stdout.write(f"    Email keys found in .env: {', '.join(found_keys) if found_keys else 'None'}")
            except Exception as e:
                self.stdout.write(f"    Notice reading .env file: {e}")
        else:
            self.stdout.write("    Loaded .env path: <none (loaded from process environment)>")

        backend = getattr(settings, 'EMAIL_BACKEND', '')
        host = getattr(settings, 'EMAIL_HOST', '')
        port = getattr(settings, 'EMAIL_PORT', 587)
        user = getattr(settings, 'EMAIL_HOST_USER', '')
        password = getattr(settings, 'EMAIL_HOST_PASSWORD', '')
        use_tls = getattr(settings, 'EMAIL_USE_TLS', False)
        use_ssl = getattr(settings, 'EMAIL_USE_SSL', False)
        from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', '')
        timeout = getattr(settings, 'EMAIL_TIMEOUT', 10)

        self.stdout.write(f"    EMAIL_BACKEND:       {backend}")
        self.stdout.write(f"    EMAIL_HOST:          {host or '<empty>'}")
        self.stdout.write(f"    EMAIL_PORT:          {port}")
        self.stdout.write(f"    EMAIL_HOST_USER:     {mask_email(user)}")
        self.stdout.write(f"    EMAIL_HOST_PASSWORD: {mask_secret(password)}")
        self.stdout.write(f"    EMAIL_USE_TLS:       {use_tls}")
        self.stdout.write(f"    EMAIL_USE_SSL:       {use_ssl}")
        self.stdout.write(f"    DEFAULT_FROM_EMAIL:  {from_email}")
        self.stdout.write(f"    EMAIL_TIMEOUT:       {timeout}s")

        # 2. Backend Type Check
        self.stdout.write("\n[2] Backend Type Verification:")
        is_console = 'console' in backend.lower()
        is_locmem = 'locmem' in backend.lower()
        is_smtp = 'smtp' in backend.lower()

        if is_console:
            self.stdout.write(self.style.ERROR("    [FAIL] console backend never delivers when real delivery is expected."))
            all_passed = False
        elif is_locmem:
            self.stdout.write(self.style.WARNING("    [WARN] in-memory (locmem) backend selected (used for unit testing only)."))
        elif is_smtp:
            self.stdout.write(self.style.SUCCESS("    [PASS] SMTP delivery backend configured."))
        else:
            self.stdout.write(f"    [INFO] Custom backend configured: {backend}")

        # 3. TLS / SSL Consistency
        self.stdout.write("\n[3] Security Protocol Consistency:")
        if use_tls and use_ssl:
            self.stdout.write(self.style.ERROR("    [FAIL] EMAIL_USE_TLS and EMAIL_USE_SSL are both True. Only one protocol can be enabled."))
            all_passed = False
        elif use_ssl and port == 587:
            self.stdout.write(self.style.WARNING("    [WARN] Port 587 is typically used with TLS (STARTTLS), but EMAIL_USE_SSL is enabled."))
        elif use_tls and port == 465:
            self.stdout.write(self.style.WARNING("    [WARN] Port 465 is typically used with SSL (SMTPS), but EMAIL_USE_TLS is enabled."))
        else:
            sec_label = "SSL (SMTPS)" if use_ssl else ("TLS (STARTTLS)" if use_tls else "Unencrypted / Plain")
            self.stdout.write(self.style.SUCCESS(f"    [PASS] Protocol configuration valid: {sec_label} on port {port}."))

        # 4. Sender vs Login Account Verification
        self.stdout.write("\n[4] Sender vs Login Account Verification:")
        _, from_addr = parseaddr(from_email)
        if user and from_addr and from_addr.lower() != user.lower():
            self.stdout.write(self.style.WARNING(f"    [WARN] DEFAULT_FROM_EMAIL address ({from_addr}) differs from EMAIL_HOST_USER ({mask_email(user)}). Some SMTP relays (e.g. Gmail) may rewrite or reject mismatched senders."))
        else:
            self.stdout.write(self.style.SUCCESS(f"    [PASS] From sender matches or aligns with login user: {from_addr or '<not set>'}."))

        # If not SMTP (e.g. console/locmem), stop before live network connect unless test requested
        if not is_smtp:
            if is_console:
                self.stdout.write("\n" + self.style.ERROR("RESULT: FAILED (console backend never delivers)."))
                return
            else:
                self.stdout.write("\n" + self.style.SUCCESS("RESULT: PASSED (Non-SMTP backend configuration validated)."))
                return

        # 5. DNS Resolution & TCP Socket Connect
        self.stdout.write("\n[5] DNS Resolution & TCP Connection:")
        if not host:
            self.stdout.write(self.style.ERROR("    [FAIL] EMAIL_HOST is missing."))
            all_passed = False
        else:
            try:
                ip = socket.gethostbyname(host)
                self.stdout.write(self.style.SUCCESS(f"    [PASS] Resolved {host} -> {ip}"))
            except Exception as exc:
                self.stdout.write(self.style.ERROR(f"    [FAIL] DNS resolution failed for {host}: {exc}"))
                all_passed = False

            try:
                s = socket.create_connection((host, int(port)), timeout=float(timeout))
                s.close()
                self.stdout.write(self.style.SUCCESS(f"    [PASS] TCP connection established to {host}:{port} within {timeout}s."))
            except Exception as exc:
                self.stdout.write(self.style.ERROR(f"    [FAIL] TCP connection failed to {host}:{port}: {exc}"))
                all_passed = False

        # 6. SMTP Handshake & Login
        self.stdout.write("\n[6] SMTP Handshake & Authentication:")
        smtp_client = None
        try:
            if use_ssl:
                smtp_client = smtplib.SMTP_SSL(host, port, timeout=float(timeout))
            else:
                smtp_client = smtplib.SMTP(host, port, timeout=float(timeout))

            ehlo_code, ehlo_resp = smtp_client.ehlo()
            self.stdout.write(f"    EHLO greeting: {ehlo_code} {ehlo_resp.decode('utf-8', errors='ignore').splitlines()[0] if ehlo_resp else ''}")

            if use_tls:
                tls_code, tls_resp = smtp_client.starttls()
                self.stdout.write(f"    STARTTLS:      {tls_code} {tls_resp.decode('utf-8', errors='ignore') if tls_resp else ''}")
                smtp_client.ehlo()

            if user and password:
                login_code, login_resp = smtp_client.login(user, password)
                login_msg = login_resp.decode('utf-8', errors='ignore') if isinstance(login_resp, bytes) else str(login_resp)
                self.stdout.write(self.style.SUCCESS(f"    [PASS] SMTP login successful. Code: {login_code} ({login_msg.strip()})"))
            else:
                self.stdout.write(self.style.WARNING("    [NOTICE] No SMTP credentials provided; proceeding unauthenticated."))

        except smtplib.SMTPAuthenticationError as auth_err:
            self.stdout.write(self.style.ERROR(f"    [FAIL] SMTP Authentication failed ({auth_err.smtp_code}): {auth_err.smtp_error}"))
            all_passed = False
        except Exception as exc:
            self.stdout.write(self.style.ERROR(f"    [FAIL] SMTP Handshake error: {exc}"))
            all_passed = False
        finally:
            if smtp_client:
                try:
                    smtp_client.quit()
                except Exception:
                    pass

        # 7. Test Message Dispatch
        self.stdout.write("\n[7] Test Message Dispatch:")
        if not to_email:
            self.stdout.write("    No --to recipient specified. Skipping test email dispatch. (Pass --to <email> to test live delivery).")
        else:
            try:
                subject = "FoodZo Diagnostic SMTP Verification Test"
                body = (
                    f"Hello,\n\n"
                    f"This is an automated diagnostic test message from the FoodZo Platform.\n"
                    f"SMTP Host: {host}:{port}\n"
                    f"Sender: {from_email}\n"
                    f"Timestamp: {settings.TIME_ZONE}\n\n"
                    f"If you received this message, your SMTP configuration is fully operational."
                )
                msg = EmailMessage(
                    subject=subject,
                    body=body,
                    from_email=from_email,
                    to=[to_email]
                )
                sent_count = msg.send(fail_silently=False)
                if sent_count > 0:
                    self.stdout.write(self.style.SUCCESS(f"    [PASS] Test message successfully delivered to {to_email}."))
                else:
                    self.stdout.write(self.style.ERROR(f"    [FAIL] Message send returned 0."))
                    all_passed = False
            except Exception as exc:
                self.stdout.write(self.style.ERROR(f"    [FAIL] Test message dispatch failed: {exc}"))
                all_passed = False

        self.stdout.write("=" * 70)
        if all_passed:
            self.stdout.write(self.style.SUCCESS("OVERALL EMAIL STATUS: PASS"))
            return
        else:
            self.stdout.write(self.style.ERROR("OVERALL EMAIL STATUS: FAIL"))
            return
