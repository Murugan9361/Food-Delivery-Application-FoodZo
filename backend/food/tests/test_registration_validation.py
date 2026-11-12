from datetime import date, timedelta
from django.test import TestCase
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APIClient

from food.models import UserProfile, ReservedUsername, DisposableDomain, Restaurant


class RegistrationValidationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_TC593_valid_registration_creates_unverified_user(self):
        payload = {
            'full_name': 'Aarav Sharma',
            'username': 'aarav_sharma',
            'email': 'aarav.sharma@example.com',
            'phone': '9876543210',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertFalse(res.data['is_email_verified'])
        user = User.objects.get(username='aarav_sharma')
        self.assertFalse(user.profile.is_email_verified)
        self.assertTrue(bool(user.profile.email_otp_hash))

    def test_TC594_full_name_too_short_rejected(self):
        payload = {
            'full_name': 'A',
            'username': 'shortname_user',
            'email': 'short@example.com',
            'phone': '9876543211',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('full_name', str(res.data))

    def test_TC595_full_name_too_long_rejected(self):
        payload = {
            'full_name': 'A' * 65,
            'username': 'longname_user',
            'email': 'long@example.com',
            'phone': '9876543212',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('full_name', str(res.data))

    def test_TC596_full_name_with_numbers_or_symbols_rejected(self):
        payload = {
            'full_name': 'John Doe 123',
            'username': 'symbols_user',
            'email': 'symbols@example.com',
            'phone': '9876543213',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC597_username_with_invalid_characters_rejected(self):
        payload = {
            'full_name': 'Kavita Patel',
            'username': 'kavita@patel',
            'email': 'kavita@example.com',
            'phone': '9876543214',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC598_username_starting_with_digit_rejected(self):
        payload = {
            'full_name': 'Rohan Das',
            'username': '1rohan_das',
            'email': 'rohan@example.com',
            'phone': '9876543215',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC599_username_too_short_or_too_long_rejected(self):
        res1 = self.client.post('/api/auth/register/', {
            'username': 'ab', 'email': 'u1@example.com', 'password': 'SecurePassword123!', 'phone': '9876543216'
        }, format='json')
        self.assertEqual(res1.status_code, status.HTTP_400_BAD_REQUEST)

        res2 = self.client.post('/api/auth/register/', {
            'username': 'a' * 35, 'email': 'u2@example.com', 'password': 'SecurePassword123!', 'phone': '9876543217'
        }, format='json')
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC600_reserved_username_admin_rejected(self):
        payload = {
            'username': 'admin',
            'email': 'admin_fake@example.com',
            'password': 'SecurePassword123!',
            'phone': '9876543218',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('reserved', str(res.data).lower())

    def test_TC601_reserved_username_superadmin_rejected(self):
        payload = {
            'username': 'superadmin',
            'email': 'superadmin_fake@example.com',
            'password': 'SecurePassword123!',
            'phone': '9876543219',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC602_reserved_username_from_db_model_rejected(self):
        ReservedUsername.objects.create(username='custom_reserved')
        payload = {
            'username': 'custom_reserved',
            'email': 'custom_res@example.com',
            'password': 'SecurePassword123!',
            'phone': '9876543220',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC603_case_insensitive_duplicate_username_rejected(self):
        User.objects.create_user(username='ExistingUser', email='existing@example.com', password='ValidPass123!')
        payload = {
            'username': 'existinguser',
            'email': 'diff@example.com',
            'password': 'SecurePassword123!',
            'phone': '9876543221',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC604_disposable_email_domain_rejected(self):
        payload = {
            'username': 'dispo_user',
            'email': 'testuser@tempmail.com',
            'password': 'SecurePassword123!',
            'phone': '9876543222',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('disposable', str(res.data).lower())

    def test_TC605_disposable_email_from_db_model_rejected(self):
        DisposableDomain.objects.create(domain='fakejunkmail.org')
        payload = {
            'username': 'junk_user',
            'email': 'test@fakejunkmail.org',
            'password': 'SecurePassword123!',
            'phone': '9876543223',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC606_malformed_email_address_rejected(self):
        payload = {
            'username': 'bad_email_user',
            'email': 'not-an-email@nodomain',
            'password': 'SecurePassword123!',
            'phone': '9876543224',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC607_email_exceeding_254_chars_rejected(self):
        long_email = ('a' * 250) + '@example.com'
        payload = {
            'username': 'long_email_user',
            'email': long_email,
            'password': 'SecurePassword123!',
            'phone': '9876543225',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC608_duplicate_email_case_insensitive_rejected(self):
        User.objects.create_user(username='orig_user', email='MyEmail@example.com', password='ValidPass123!')
        payload = {
            'username': 'second_user',
            'email': 'myemail@example.com',
            'password': 'SecurePassword123!',
            'phone': '9876543226',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC609_email_normalized_to_lowercase_in_db(self):
        payload = {
            'username': 'upper_email_user',
            'email': 'MixedCase@Example.Com',
            'password': 'SecurePassword123!',
            'phone': '9876543227',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        u = User.objects.get(username='upper_email_user')
        self.assertEqual(u.email, 'mixedcase@example.com')

    def test_TC610_invalid_indian_phone_number_rejected(self):
        # 9 digits or starts with 1
        res1 = self.client.post('/api/auth/register/', {
            'username': 'p_bad1', 'email': 'p1@example.com', 'password': 'SecurePassword123!', 'phone': '987654321'
        }, format='json')
        self.assertEqual(res1.status_code, status.HTTP_400_BAD_REQUEST)

        res2 = self.client.post('/api/auth/register/', {
            'username': 'p_bad2', 'email': 'p2@example.com', 'password': 'SecurePassword123!', 'phone': '1234567890'
        }, format='json')
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC611_phone_normalized_with_plus91_prefix(self):
        payload = {
            'username': 'phone_norm_user',
            'email': 'phonenorm@example.com',
            'password': 'SecurePassword123!',
            'phone': '98765 43228',
            'role': 'CUSTOMER',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        u = User.objects.get(username='phone_norm_user')
        self.assertEqual(u.profile.phone, '+919876543228')

    def test_TC612_duplicate_phone_number_rejected(self):
        u1 = User.objects.create_user(username='u_ph1', email='u_ph1@example.com', password='SecurePassword123!')
        UserProfile.objects.create(user=u1, phone='+919876543229')

        res = self.client.post('/api/auth/register/', {
            'username': 'u_ph2', 'email': 'u_ph2@example.com', 'password': 'SecurePassword123!', 'phone': '9876543229'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC613_weak_password_under_8_chars_rejected(self):
        res = self.client.post('/api/auth/register/', {
            'username': 'pw_short', 'email': 'pw1@example.com', 'password': 'Pass1!', 'phone': '9876543230'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC614_password_without_uppercase_rejected(self):
        res = self.client.post('/api/auth/register/', {
            'username': 'pw_noupper', 'email': 'pw2@example.com', 'password': 'password123!', 'phone': '9876543231'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC615_password_without_lowercase_rejected(self):
        res = self.client.post('/api/auth/register/', {
            'username': 'pw_nolower', 'email': 'pw3@example.com', 'password': 'PASSWORD123!', 'phone': '9876543232'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC616_password_without_digit_rejected(self):
        res = self.client.post('/api/auth/register/', {
            'username': 'pw_nodigit', 'email': 'pw4@example.com', 'password': 'PasswordSpecial!', 'phone': '9876543233'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC617_password_without_special_character_rejected(self):
        res = self.client.post('/api/auth/register/', {
            'username': 'pw_nospecial', 'email': 'pw5@example.com', 'password': 'Password1234', 'phone': '9876543234'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC618_common_password_rejected(self):
        res = self.client.post('/api/auth/register/', {
            'username': 'pw_common', 'email': 'pw6@example.com', 'password': 'password123', 'phone': '9876543235'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC619_password_containing_username_rejected(self):
        res = self.client.post('/api/auth/register/', {
            'username': 'johnathan', 'email': 'johnathan@example.com', 'password': 'johnathanSecure123!', 'phone': '9876543236'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC620_password_with_consecutive_repeating_chars_rejected(self):
        res = self.client.post('/api/auth/register/', {
            'username': 'pw_repeats', 'email': 'repeats@example.com', 'password': 'Passwordaaa123!', 'phone': '9876543237'
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC621_honeypot_field_filled_rejected(self):
        payload = {
            'username': 'spambot_user',
            'email': 'bot@example.com',
            'phone': '9876543238',
            'password': 'SecurePassword123!',
            'honeypot': 'im_a_bot_filled_field',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('bot', str(res.data).lower())

    def test_TC622_customer_age_under_13_rejected(self):
        underage_dob = date.today() - timedelta(days=365 * 10)
        payload = {
            'username': 'child_customer',
            'email': 'child@example.com',
            'phone': '9876543239',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
            'date_of_birth': underage_dob.isoformat(),
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('13', str(res.data))

    def test_TC623_rider_age_under_18_rejected(self):
        minor_dob = date.today() - timedelta(days=365 * 16)
        payload = {
            'username': 'minor_rider',
            'email': 'minor.rider@example.com',
            'phone': '9876543240',
            'password': 'SecurePassword123!',
            'role': 'RIDER',
            'date_of_birth': minor_dob.isoformat(),
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('18', str(res.data))

    def test_TC624_rider_emergency_contact_same_as_phone_rejected(self):
        payload = {
            'username': 'same_phone_rider',
            'email': 'same.phone@example.com',
            'phone': '9876543241',
            'password': 'SecurePassword123!',
            'role': 'RIDER',
            'emergency_contact': '9876543241',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('emergency', str(res.data).lower())

    def test_TC625_restaurant_coordinates_outside_india_rejected(self):
        payload = {
            'username': 'foreign_owner',
            'email': 'foreign@example.com',
            'phone': '9876543242',
            'password': 'SecurePassword123!',
            'role': 'RESTAURANT_OWNER',
            'restaurant_name': 'London Diner',
            'restaurant_address': 'Oxford St, London',
            'lat': 51.5074,  # London
            'lng': -0.1278,
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('india', str(res.data).lower())

    def test_TC626_registration_with_empty_date_of_birth_succeeds(self):
        payload = {
            'full_name': 'Balaji R',
            'username': 'balaji_r_test',
            'email': 'balajir_test@example.com',
            'phone': '9876543243',
            'password': 'SecurePassword123!',
            'role': 'CUSTOMER',
            'date_of_birth': '',
            'fssai_number': '',
            'gstin_number': '',
        }
        res = self.client.post('/api/auth/register/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        user = User.objects.get(username='balaji_r_test')
        self.assertIsNone(user.profile.date_of_birth)
