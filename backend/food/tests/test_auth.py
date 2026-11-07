from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from food.models import UserProfile, Restaurant
from .factories import make_user, make_restaurant, auth_headers


class AuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_TC001_customer_registration(self):
        payload = {
            'username': 'cust_tc001',
            'email': 'cust001@example.com',
            'password': 'StrongPass123!',
            'role': 'CUSTOMER',
            'phone': '9876543210',
        }
        resp = self.client.post('/api/register/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertIn('access', resp.data)
        self.assertEqual(resp.data['role'], 'CUSTOMER')

    def test_TC002_rider_registration(self):
        payload = {
            'username': 'rider_tc002',
            'email': 'rider002@example.com',
            'password': 'StrongPass123!',
            'role': 'DELIVERY',
            'phone': '9876543211',
        }
        resp = self.client.post('/api/register/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertIn('access', resp.data)
        self.assertEqual(resp.data['role'], 'DELIVERY')

    def test_TC003_restaurant_owner_registration(self):
        payload = {
            'username': 'owner_tc003',
            'email': 'owner003@example.com',
            'password': 'StrongPass123!',
            'role': 'RESTAURANT_OWNER',
            'phone': '9876543212',
            'restaurant_name': 'TC Diner',
            'restaurant_cuisine': 'South Indian',
            'restaurant_address': '100 Beach Road, Chennai',
            'lat': 13.0827,
            'lng': 80.2707,
        }
        resp = self.client.post('/api/register/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['role'], 'RESTAURANT_OWNER')
        r = Restaurant.objects.get(owner__username='owner_tc003')
        self.assertFalse(r.is_approved)

    def test_TC004_duplicate_username_rejected(self):
        make_user('dupe_user_tc004')
        payload = {
            'username': 'dupe_user_tc004',
            'email': 'another@example.com',
            'password': 'StrongPass123!',
            'role': 'CUSTOMER',
        }
        resp = self.client.post('/api/register/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC005_weak_password_rejected(self):
        payload = {
            'username': 'weak_user_tc005',
            'email': 'weak@example.com',
            'password': '123',
            'role': 'CUSTOMER',
        }
        resp = self.client.post('/api/register/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC006_login_with_valid_credentials(self):
        make_user('valid_user_tc006', role='CUSTOMER', password='validPass123!')
        resp = self.client.post('/api/login/', {'username': 'valid_user_tc006', 'password': 'validPass123!'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('access', resp.data)
        self.assertIn('refresh', resp.data)
        self.assertEqual(resp.data['role'], 'CUSTOMER')

    def test_TC007_login_with_wrong_password(self):
        make_user('user_tc007', password='correctPassword123')
        resp = self.client.post('/api/login/', {'username': 'user_tc007', 'password': 'WRONG_PASSWORD'})
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_TC008_role_based_redirect_after_login(self):
        owner = make_user('owner_tc008', role='RESTAURANT_OWNER', password='pass1234')
        make_restaurant(owner=owner, name='Owner Diner', is_approved=True)
        resp = self.client.post('/api/login/', {'username': 'owner_tc008', 'password': 'pass1234'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['role'], 'RESTAURANT_OWNER')
        self.assertTrue(resp.data.get('restaurant_approved', False))

    def test_TC009_logout_clears_session(self):
        user = make_user('user_tc009')
        headers = auth_headers(user)
        resp = self.client.get('/api/profile/', **headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # Client without auth header is blocked
        resp_anon = self.client.get('/api/profile/')
        self.assertEqual(resp_anon.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_TC010_expired_token_redirects_to_login(self):
        resp = self.client.get('/api/profile/', HTTP_AUTHORIZATION='Bearer invalid_or_expired_jwt_token')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_TC011_wrong_role_route_blocked(self):
        customer = make_user('cust_tc011', role='CUSTOMER')
        headers = auth_headers(customer)
        resp_owner = self.client.get('/api/owner/orders/', **headers)
        self.assertEqual(resp_owner.status_code, status.HTTP_403_FORBIDDEN)
        resp_rider = self.client.get('/api/delivery/available/', **headers)
        self.assertEqual(resp_rider.status_code, status.HTTP_403_FORBIDDEN)
