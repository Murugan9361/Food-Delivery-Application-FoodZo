from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from .factories import make_user, make_restaurant, auth_headers


class OwnerSidebarTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = make_user('owner_sidebar', role='RESTAURANT_OWNER')
        self.restaurant = make_restaurant(owner=self.owner, name='Sidebar Cafe', is_approved=True)
        self.headers = auth_headers(self.owner)

        self.pending_owner = make_user('pending_sidebar', role='RESTAURANT_OWNER')
        self.pending_restaurant = make_restaurant(owner=self.pending_owner, name='Pending Cafe', is_approved=False)
        self.pending_headers = auth_headers(self.pending_owner)

    def test_TC012_overview_endpoint_loads(self):
        resp = self.client.get('/api/owner/restaurant/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['name'], 'Sidebar Cafe')

    def test_TC013_live_orders_endpoint_loads(self):
        resp = self.client.get('/api/owner/orders/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC014_menu_categories_endpoint_loads(self):
        resp = self.client.get('/api/owner/categories/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC015_orders_history_endpoint_loads(self):
        resp = self.client.get('/api/owner/orders/?status=DELIVERED', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC016_offers_coupons_endpoint_loads(self):
        resp = self.client.get('/api/owner/coupons/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC017_reviews_endpoint_loads(self):
        resp = self.client.get('/api/owner/reviews/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC018_analytics_endpoint_loads(self):
        resp = self.client.get('/api/owner/analytics/?days=7', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC019_settings_endpoint_loads(self):
        resp = self.client.get('/api/owner/restaurant/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('delivery_radius_km', resp.data)

    def test_TC020_settlements_endpoint_loads(self):
        resp = self.client.get('/api/owner/settlements/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_TC025_unknown_owner_route_shows_404(self):
        resp = self.client.get('/api/owner/nonexistent-route-xyz/', **self.headers)
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_TC028_pending_owner_sees_approval_screen(self):
        # Pending owner gets 403 on operational endpoints
        resp_orders = self.client.get('/api/owner/orders/', **self.pending_headers)
        self.assertEqual(resp_orders.status_code, status.HTTP_403_FORBIDDEN)
        # But can check status endpoint
        resp_status = self.client.get('/api/owner/restaurant/status/', **self.pending_headers)
        self.assertEqual(resp_status.status_code, status.HTTP_200_OK)
        self.assertFalse(resp_status.data['is_approved'])
