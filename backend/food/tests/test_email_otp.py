from datetime import timedelta
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from food.models import UserProfile, EmailLog
from food.otp_utils import generate_and_set_email_otp, compute_email_otp_hash


class EmailOtpTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_TC626_registration_triggers_verification_email_and_sets_hash(self):
        payload = {
            'full_name': 'Devika Rao',
            'username': 'devika_rao',
            'email': 'devika@example.com',
            'phone': '9876543250',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        user = User.objects.get(username='devika_rao')
        self.assertFalse(user.profile.is_email_verified)
        self.assertTrue(user.profile.email_otp_hash)

        # Check EmailLog created
        log = EmailLog.objects.filter(to_email='devika@example.com', template='verify_email').first()
        self.assertIsNotNone(log)
        self.assertIn('[MASKED_OTP]', log.body_html)

    def test_TC627_correct_6digit_otp_verifies_email_and_issues_tokens(self):
        user = User.objects.create_user(username='otp_user', email='otp_user@example.com', password='SecurePassword123!')
        profile = UserProfile.objects.create(user=user, role='CUSTOMER', phone='+919876543251', is_email_verified=False)
        plain_otp = generate_and_set_email_otp(profile)

        res = self.client.post('/api/auth/verify-email/', {'email': 'otp_user@example.com', 'otp': plain_otp}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertTrue(res.data['is_email_verified'])
        self.assertIn('access', res.data)

        profile.refresh_from_db()
        self.assertTrue(profile.is_email_verified)
        self.assertEqual(profile.email_otp_hash, '')

    def test_TC628_plain_otp_is_never_stored_in_db(self):
        user = User.objects.create_user(username='hash_check_user', email='hash@example.com', password='SecurePassword123!')
        profile = UserProfile.objects.create(user=user, role='CUSTOMER', phone='+919876543252', is_email_verified=False)
        plain_otp = generate_and_set_email_otp(profile)

        # Check that plain OTP is not in any database column of UserProfile or User
        self.assertNotEqual(profile.email_otp_hash, plain_otp)
        self.assertEqual(len(profile.email_otp_hash), 64)  # SHA-256 hex digest length

    def test_TC629_wrong_otp_rejected_and_attempts_increment(self):
        user = User.objects.create_user(username='wrong_otp_user', email='wrong@example.com', password='SecurePassword123!')
        profile = UserProfile.objects.create(user=user, role='CUSTOMER', phone='+919876543253', is_email_verified=False)
        generate_and_set_email_otp(profile)

        res = self.client.post('/api/auth/verify-email/', {'email': 'wrong@example.com', 'otp': '000000'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        profile.refresh_from_db()
        self.assertEqual(profile.email_otp_attempts, 1)

    def test_TC630_five_failed_attempts_locks_verification_for_15_mins(self):
        user = User.objects.create_user(username='lockout_user', email='lock@example.com', password='SecurePassword123!')
        profile = UserProfile.objects.create(user=user, role='CUSTOMER', phone='+919876543254', is_email_verified=False)
        generate_and_set_email_otp(profile)

        for _ in range(4):
            self.client.post('/api/auth/verify-email/', {'email': 'lock@example.com', 'otp': '111111'}, format='json')

        # 5th attempt triggers lock
        res5 = self.client.post('/api/auth/verify-email/', {'email': 'lock@example.com', 'otp': '111111'}, format='json')
        self.assertEqual(res5.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        profile.refresh_from_db()
        self.assertIsNotNone(profile.email_otp_locked_until)
        self.assertGreater(profile.email_otp_locked_until, timezone.now())

    def test_TC631_locked_account_rejects_even_correct_otp_with_429(self):
        user = User.objects.create_user(username='locked_correct_user', email='locked@example.com', password='SecurePassword123!')
        profile = UserProfile.objects.create(user=user, role='CUSTOMER', phone='+919876543255', is_email_verified=False)
        plain_otp = generate_and_set_email_otp(profile)

        # Manually lock
        profile.email_otp_locked_until = timezone.now() + timedelta(minutes=15)
        profile.save()

        res = self.client.post('/api/auth/verify-email/', {'email': 'locked@example.com', 'otp': plain_otp}, format='json')
        self.assertEqual(res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_TC632_expired_otp_rejected_with_400(self):
        user = User.objects.create_user(username='expired_otp_user', email='expired@example.com', password='SecurePassword123!')
        profile = UserProfile.objects.create(user=user, role='CUSTOMER', phone='+919876543256', is_email_verified=False)
        plain_otp = generate_and_set_email_otp(profile)

        # Move expiry to past
        profile.email_otp_expires_at = timezone.now() - timedelta(minutes=1)
        profile.save()

        res = self.client.post('/api/auth/verify-email/', {'email': 'expired@example.com', 'otp': plain_otp}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('expired', str(res.data).lower())

    def test_TC633_resend_otp_enforces_60s_cooldown(self):
        user = User.objects.create_user(username='cooldown_user', email='cooldown@example.com', password='SecurePassword123!')
        profile = UserProfile.objects.create(user=user, role='CUSTOMER', phone='+919876543257', is_email_verified=False)
        generate_and_set_email_otp(profile)

        # Immediate resend should be blocked by 60s cooldown
        res = self.client.post('/api/auth/resend-otp/', {'email': 'cooldown@example.com'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn('seconds', str(res.data).lower())

    def test_TC634_resend_otp_generates_new_otp_and_invalidates_old(self):
        user = User.objects.create_user(username='rotate_user', email='rotate@example.com', password='SecurePassword123!')
        profile = UserProfile.objects.create(user=user, role='CUSTOMER', phone='+919876543258', is_email_verified=False)
        old_otp = generate_and_set_email_otp(profile)

        # Rewind time past cooldown
        profile.email_otp_last_sent_at = timezone.now() - timedelta(seconds=65)
        profile.save()

        res = self.client.post('/api/auth/resend-otp/', {'email': 'rotate@example.com'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # Old OTP must now fail
        res_old = self.client.post('/api/auth/verify-email/', {'email': 'rotate@example.com', 'otp': old_otp}, format='json')
        self.assertEqual(res_old.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC635_resend_otp_to_nonexistent_email_returns_generic_200(self):
        res = self.client.post('/api/auth/resend-otp/', {'email': 'nobody_exists@example.com'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('sent', str(res.data).lower())

    def test_TC636_unverified_user_login_rejected_with_403(self):
        user = User.objects.create_user(username='unverified_login_user', email='unverified@example.com', password='ValidPassword123!')
        UserProfile.objects.create(user=user, role='CUSTOMER', phone='+919876543259', is_email_verified=False)

        res = self.client.post('/api/auth/login/', {'username': 'unverified_login_user', 'password': 'ValidPassword123!'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(res.data['code'], 'EMAIL_NOT_VERIFIED')

    def test_TC637_forgot_password_triggers_email_with_otp(self):
        user = User.objects.create_user(username='forgot_user', email='forgot@example.com', password='OldPassword123!')
        UserProfile.objects.create(user=user, role='CUSTOMER', phone='+919876543260', is_email_verified=True)

        res = self.client.post('/api/auth/forgot-password/', {'email': 'forgot@example.com'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        log = EmailLog.objects.filter(to_email='forgot@example.com', template='reset_password').first()
        self.assertIsNotNone(log)

    def test_TC638_reset_password_with_valid_otp_and_strong_password(self):
        user = User.objects.create_user(username='reset_user', email='reset@example.com', password='OldPassword123!')
        profile = UserProfile.objects.create(user=user, role='CUSTOMER', phone='+919876543261', is_email_verified=True)
        plain_otp = generate_and_set_email_otp(profile)

        res = self.client.post('/api/auth/reset-password/', {
            'email': 'reset@example.com',
            'otp': plain_otp,
            'new_password': 'BrandNewPassword123!',
            'confirm_password': 'BrandNewPassword123!',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        # Old password must fail, new password must succeed
        res_old = self.client.post('/api/auth/login/', {'username': 'reset_user', 'password': 'OldPassword123!'})
        self.assertEqual(res_old.status_code, status.HTTP_401_UNAUTHORIZED)

        res_new = self.client.post('/api/auth/login/', {'username': 'reset_user', 'password': 'BrandNewPassword123!'})
        self.assertEqual(res_new.status_code, status.HTTP_200_OK)

    def test_TC639_reset_password_with_weak_password_rejected(self):
        user = User.objects.create_user(username='weak_reset_user', email='weak_reset@example.com', password='OldPassword123!')
        profile = UserProfile.objects.create(user=user, role='CUSTOMER', phone='+919876543262', is_email_verified=True)
        plain_otp = generate_and_set_email_otp(profile)

        res = self.client.post('/api/auth/reset-password/', {
            'email': 'weak_reset@example.com',
            'otp': plain_otp,
            'new_password': 'weak',
            'confirm_password': 'weak',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC640_check_availability_endpoint_validates_username_and_disposable(self):
        User.objects.create_user(username='taken_user', email='taken@example.com', password='Pass123!Secure')

        # Check taken username
        res1 = self.client.get('/api/auth/check-availability/?type=username&value=taken_user')
        self.assertEqual(res1.status_code, status.HTTP_200_OK)
        self.assertFalse(res1.data['available'])

        # Check reserved username
        res2 = self.client.get('/api/auth/check-availability/?type=username&value=admin')
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertFalse(res2.data['available'])

        # Check valid fresh username
        res3 = self.client.get('/api/auth/check-availability/?type=username&value=brand_new_valid_user')
        self.assertEqual(res3.status_code, status.HTTP_200_OK)
        self.assertTrue(res3.data['available'])

        # Check disposable email
        res4 = self.client.get('/api/auth/check-availability/?type=email&value=foo@mailinator.com')
        self.assertEqual(res4.status_code, status.HTTP_200_OK)
        self.assertFalse(res4.data['available'])
