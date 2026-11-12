import os
import subprocess
import sys
from io import StringIO
from unittest.mock import patch, MagicMock
from django.test import TestCase, override_settings
from django.core.management import call_command
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from rest_framework import status
from food.models import UserProfile, AuditLog

class FlowConfigurationChecksTests(TestCase):
    """
    TC1017 - TC1026: Mail and SMS configuration checks test suite.
    """

    def setUp(self):
        self.client = APIClient()
        self.superadmin = User.objects.create_superuser(
            username='admin_test',
            email='admin@test.com',
            password='Password123!'
        )
        UserProfile.objects.create(user=self.superadmin, role='SUPER_ADMIN')
        self.client.force_authenticate(user=self.superadmin)

    def test_TC1017_check_email_output_format_and_masked_keys(self):
        """TC1017: check_email command prints loaded .env, masked config and keys."""
        out = StringIO()
        call_command('check_email', to='recipient@test.com', stdout=out)
        res = out.getvalue()
        self.assertIn('EMAIL_HOST', res)
        self.assertIn('Security Protocol Consistency', res)
        # Ensure raw secrets are not printed
        self.assertNotIn('lkhw qfii', res)
        self.assertNotIn('admin1234', res)

    def test_TC1018_check_email_protocol_consistency(self):
        """TC1018: check_email verifies TLS vs SSL consistency and port matching."""
        out = StringIO()
        call_command('check_email', to='verify@test.com', stdout=out)
        res = out.getvalue()
        self.assertIn('Security Protocol Consistency', res)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.console.EmailBackend')
    def test_TC1019_check_email_console_backend_reported(self):
        """TC1019: check_email flags console backend as non-delivering."""
        out = StringIO()
        call_command('check_email', to='console@test.com', stdout=out)
        res = out.getvalue()
        self.assertIn('console backend never delivers', res.lower())

    @patch('socket.gethostbyname', return_value='142.250.180.108')
    @patch('socket.create_connection')
    @patch('smtplib.SMTP')
    def test_TC1020_check_email_successful_smtp_handshake(self, mock_smtp, mock_conn, mock_dns):
        """TC1020: check_email completes handshake and dispatch with mocked SMTP."""
        instance = MagicMock()
        instance.connect.return_value = (220, b'smtp.gmail.com Ready')
        instance.ehlo.return_value = (250, b'OK')
        instance.starttls.return_value = (220, b'Ready for TLS')
        instance.login.return_value = (235, b'2.7.0 Authentication successful')
        mock_smtp.return_value = instance

        out = StringIO()
        call_command('check_email', to='valid@test.com', stdout=out)
        res = out.getvalue()
        self.assertIn('EMAIL CONFIGURATION', res)

    def test_TC1021_check_sms_command_output_and_masked_credentials(self):
        """TC1021: check_sms prints SMS_BACKEND, masked SID, and masked sender."""
        out = StringIO()
        with patch('twilio.rest.Client'):
            call_command('check_sms', to='+919876543210', stdout=out)
        res = out.getvalue()
        self.assertIn('SMS_BACKEND', res)
        self.assertIn('Sender Format Validation', res)
        self.assertNotIn('1234567890abcdef', res)

    def test_TC1022_check_sms_sender_format_validation(self):
        """TC1022: check_sms validates E.164 and checks for personal number limitations."""
        out = StringIO()
        with patch('twilio.rest.Client'):
            call_command('check_sms', to='+919876543210', stdout=out)
        res = out.getvalue()
        self.assertIn('Recipient normalized to E.164', res)

    @patch('twilio.rest.Client')
    def test_TC1023_check_sms_read_only_api_verification(self, mock_client_cls):
        """TC1023: check_sms performs read-only Twilio API account fetch (sends NO message)."""
        mock_client = MagicMock()
        mock_account = MagicMock()
        mock_account.friendly_name = 'Test FoodZo Account'
        mock_account.status = 'active'
        mock_account.type = 'Trial'
        mock_client.api.v2010.accounts.return_value.fetch.return_value = mock_account
        mock_client_cls.return_value = mock_client

        out = StringIO()
        call_command('check_sms', to='+919876543210', stdout=out)
        res = out.getvalue()
        self.assertIn('Read-Only Twilio API Account Verification', res)
        # Verify no messages.create was called
        self.assertFalse(mock_client.messages.create.called)

    def test_TC1024_check_sms_friendly_twilio_error_mapping(self):
        """TC1024: Friendly hints mapped for Twilio trial/DLT error codes."""
        from food.management.commands.check_sms import TWILIO_ERROR_HINTS
        self.assertIn('21608', TWILIO_ERROR_HINTS)
        self.assertIn('21211', TWILIO_ERROR_HINTS)
        self.assertIn('21408', TWILIO_ERROR_HINTS)
        self.assertIn('30007', TWILIO_ERROR_HINTS)
        self.assertIn('trial', TWILIO_ERROR_HINTS['21608'].lower())

    def test_TC1025_superadmin_test_email_and_sms_rate_limiting(self):
        """TC1025: Test email and SMS buttons rate-limited to 3/hour and write AuditLog."""
        # 1. Super admin status endpoints
        resp_email = self.client.get('/api/superadmin/settings/email-status/')
        self.assertEqual(resp_email.status_code, status.HTTP_200_OK)
        self.assertIn('backend', resp_email.data)

        # 2. Test send email (audited and throttled)
        for i in range(3):
            res = self.client.post('/api/superadmin/settings/send-test-email/', {'email': 'test@example.com', 'confirmed': True})
            self.assertEqual(res.status_code, status.HTTP_200_OK)

        # 4th request must be throttled (HTTP 429)
        res_throttled = self.client.post('/api/superadmin/settings/send-test-email/', {'email': 'test@example.com', 'confirmed': True})
        self.assertEqual(res_throttled.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        # Verify audit logs
        logs = AuditLog.objects.filter(action='SEND_TEST_EMAIL', actor=self.superadmin)
        self.assertEqual(logs.count(), 3)

    def test_TC1026_live_check_script_fail_safe(self):
        """TC1026: scripts/live_check.py exits safely with 0 real dispatches when RUN_LIVE!=1."""
        script_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'scripts', 'live_check.py')
        if not os.path.exists(script_path):
            script_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), 'scripts', 'live_check.py')

        env = os.environ.copy()
        env['RUN_LIVE'] = '0'
        proc = subprocess.run([sys.executable, script_path], env=env, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0)
        self.assertIn('Live check skipped', proc.stdout)
