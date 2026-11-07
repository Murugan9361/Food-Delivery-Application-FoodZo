from django.test import TestCase
from rest_framework.test import APIClient
from food.models import UserProfile, Restaurant
from .factories import make_user, make_restaurant


class AuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_AUTH_01_register_customer(self):
        payload = {
            'username': 'new_cust',
            'email': 'new_cust@example.com',
            'password': 'StrongPass123!',
            'role': 'CUSTOMER',
            'phone': '9876543210',
        }
        resp = self.client.post('/api/register/', payload, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertIn('access', resp.data)
        self.assertEqual(resp.data['role'], 'CUSTOMER')

    def test_AUTH_02_register_rider(self):
        payload = {
            'username': 'new_rider',
            'email': 'new_rider@example.com',
            'password': 'StrongPass123!',
            'role': 'DELIVERY',
            'phone': '9876543211',
        }
        resp = self.client.post('/api/register/', payload, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertIn('access', resp.data)
        self.assertEqual(resp.data['role'], 'DELIVERY')

    def test_AUTH_03_register_owner(self):
        payload = {
            'username': 'new_owner',
            'email': 'new_owner@example.com',
            'password': 'StrongPass123!',
            'role': 'RESTAURANT_OWNER',
            'restaurant_name': 'New Chettinad Kitchen',
            'restaurant_address': '10 Anna Salai, Chennai',
            'restaurant_cuisine': 'Chettinad',
            'phone': '9876543212',
        }
        resp = self.client.post('/api/register/', payload, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertIn('access', resp.data)
        self.assertEqual(resp.data['role'], 'RESTAURANT_OWNER')
        # Check restaurant was created with is_approved=False
        rest = Restaurant.objects.filter(owner__username='new_owner').first()
        self.assertIsNotNone(rest)
        self.assertFalse(rest.is_approved)

    def test_AUTH_04_duplicate_username_rejected(self):
        make_user('existing_user', role='CUSTOMER')
        payload = {
            'username': 'existing_user',
            'email': 'different_email@example.com',
            'password': 'Password123!',
            'role': 'CUSTOMER',
        }
        resp = self.client.post('/api/register/', payload, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('username', resp.data)

    def test_AUTH_05_weak_password_rejected(self):
        payload = {
            'username': 'weak_user',
            'email': 'weak@example.com',
            'password': '123',  # Too short (< 6 chars)
            'role': 'CUSTOMER',
        }
        resp = self.client.post('/api/register/', payload, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('password', resp.data)

    def test_AUTH_06_login_returns_role(self):
        make_user('login_user', role='DELIVERY', password='Password123!')
        resp = self.client.post('/api/login/', {'username': 'login_user', 'password': 'Password123!'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['role'], 'DELIVERY')
        self.assertIn('access', resp.data)

    def test_AUTH_07_wrong_password_gives_401(self):
        make_user('wrong_pass_user', role='CUSTOMER', password='CorrectPassword123')
        resp = self.client.post('/api/login/', {'username': 'wrong_pass_user', 'password': 'WrongPassword123'}, format='json')
        self.assertEqual(resp.status_code, 401)
        self.assertIn('detail', resp.data)

    def test_AUTH_08_expired_or_missing_token_blocked(self):
        # Unauthenticated request to protected endpoint returns 401
        resp = self.client.get('/api/me/')
        self.assertEqual(resp.status_code, 401)

    def test_AUTH_09_each_role_lands_on_own_home(self):
        # Verify /api/me/ accurately reports role and metadata for frontend redirection
        cust = make_user('cust_home', role='CUSTOMER')
        rider = make_user('rider_home', role='DELIVERY')
        owner = make_user('owner_home', role='RESTAURANT_OWNER')
        make_restaurant(owner=owner, name='Home Diner', is_approved=True)

        self.client.force_authenticate(user=cust)
        res_cust = self.client.get('/api/me/')
        self.assertEqual(res_cust.data['role'], 'CUSTOMER')

        self.client.force_authenticate(user=rider)
        res_rider = self.client.get('/api/me/')
        self.assertEqual(res_rider.data['role'], 'DELIVERY')

        self.client.force_authenticate(user=owner)
        res_owner = self.client.get('/api/me/')
        self.assertEqual(res_owner.data['role'], 'RESTAURANT_OWNER')
        self.assertTrue(res_owner.data['restaurant_approved'])

    def test_AUTH_10_wrong_role_routes_blocked(self):
        # Customer trying to access delivery endpoints is blocked with 403
        cust = make_user('wrong_role_cust', role='CUSTOMER')
        self.client.force_authenticate(user=cust)
        res_deliv = self.client.get('/api/delivery/available/')
        self.assertEqual(res_deliv.status_code, 403)

        # Rider trying to create customer order is blocked with 403
        rider = make_user('wrong_role_rider', role='DELIVERY')
        self.client.force_authenticate(user=rider)
        res_order = self.client.post('/api/orders/create/', {}, format='json')
        self.assertEqual(res_order.status_code, 403)
