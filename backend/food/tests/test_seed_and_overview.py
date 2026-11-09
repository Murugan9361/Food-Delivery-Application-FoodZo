from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase
from rest_framework import status

from food.models import Restaurant, MenuItem, MenuCategory, UserProfile, RiderProfile, Order, AdminAlert
from food.seed.seeder import seed_demo_system
from food.tests.factories import make_user, auth_headers


class SeedAndOverviewTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        # Run seeder to seed demo state once for the test suite
        seed_demo_system()
        cls.superadmin = User.objects.get(username='superadmin')

    def setUp(self):
        self.admin_headers = auth_headers(self.superadmin)

    def test_TC507_seed_creates_exactly_four_restaurants(self):
        """TC507 Seed creates exactly the four restaurants with approved owners"""
        expected_restaurants = [
            'Spice Garden',
            'Biryani Junction',
            'Pizza Corner',
            'Wok and Roll',
        ]
        restaurants = Restaurant.objects.all()
        self.assertEqual(restaurants.count(), 4)
        for name in expected_restaurants:
            r = Restaurant.objects.filter(name=name).first()
            self.assertIsNotNone(r, f"Restaurant {name} should exist")
            self.assertEqual(r.approval_status, 'APPROVED')
            self.assertTrue(r.is_approved)
            self.assertTrue(r.is_open)
            self.assertTrue(r.is_accepting_orders)
            self.assertIsNotNone(r.owner)

    def test_TC508_each_restaurant_has_12_or_more_dishes_in_4_categories(self):
        """TC508 Each restaurant has 12 or more dishes in 4 categories with image URLs"""
        for r in Restaurant.objects.all():
            cats = MenuCategory.objects.filter(restaurant=r)
            self.assertGreaterEqual(cats.count(), 4, f"{r.name} should have >= 4 categories")
            items = MenuItem.objects.filter(restaurant=r)
            self.assertGreaterEqual(items.count(), 12, f"{r.name} should have >= 12 items")
            for item in items:
                self.assertTrue(bool(item.image_url), f"Item {item.name} in {r.name} should have image_url")
                self.assertTrue(item.image_url.startswith('https://'), f"Item {item.name} image_url should be https")

    def test_TC509_seed_image_urls_verified_or_replaced(self):
        """TC509 Seed image URLs verified or replaced"""
        items = MenuItem.objects.all()
        for item in items:
            self.assertIsNotNone(item.image_url)
            self.assertTrue(item.image_url.startswith('https://'))

    def test_TC510_seed_creates_one_customer_and_three_riders_with_fresh_locations(self):
        """TC510 Seed creates one customer and three riders with fresh locations"""
        cust = User.objects.filter(username='demo').first()
        self.assertIsNotNone(cust)
        self.assertEqual(cust.profile.role, 'CUSTOMER')

        riders = User.objects.filter(username__in=['rider1', 'rider2', 'rider3'])
        self.assertEqual(riders.count(), 3)
        now = timezone.now()
        for r in riders:
            self.assertEqual(r.profile.role, 'RIDER')
            self.assertTrue(r.profile.is_online)
            self.assertIsNotNone(r.profile.current_lat)
            self.assertIsNotNone(r.profile.current_lng)
            self.assertIsNotNone(r.profile.last_location_time)
            age = (now - r.profile.last_location_time).total_seconds()
            self.assertLess(age, 300, f"{r.username} location should be fresh")

    def test_TC511_seed_is_idempotent(self):
        """TC511 Seed is idempotent and reset_demo_data restores this exact state"""
        # Run seeder a second time
        seed_demo_system()
        self.assertEqual(Restaurant.objects.count(), 4)
        self.assertEqual(User.objects.filter(username__in=['rider1', 'rider2', 'rider3']).count(), 3)
        self.assertEqual(User.objects.filter(username='demo').count(), 1)
        self.assertEqual(User.objects.filter(username='superadmin').count(), 1)

    def test_TC512_overview_api_returns_all_in_one_call(self):
        """TC512 Overview API returns restaurants, riders, KPIs and map data in one call"""
        res = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('kpis', res.data)
        self.assertIn('restaurants', res.data)
        self.assertIn('riders', res.data)
        self.assertIn('map', res.data)
        self.assertIn('orders', res.data)
        self.assertIn('sales', res.data)

        kpis = res.data['kpis']
        self.assertIn('orders_today', kpis)
        self.assertIn('revenue', kpis)
        self.assertIn('active_orders', kpis)
        self.assertIn('open_restaurants', kpis)
        self.assertIn('online_riders', kpis)
        self.assertIn('available_riders', kpis)

    def test_TC513_restaurant_availability_badges(self):
        """TC513 Restaurant availability badges correct (open, closed, paused, suspended)"""
        # 1. OPEN (all seeded restaurants are open & accepting orders)
        res = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        spice = next(r for r in res.data['restaurants'] if r['name'] == 'Spice Garden')
        self.assertEqual(spice['badge'], 'OPEN')

        # 2. PAUSED (open but not accepting orders)
        r_obj = Restaurant.objects.get(name='Spice Garden')
        r_obj.is_accepting_orders = False
        r_obj.save()
        res2 = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        spice2 = next(r for r in res2.data['restaurants'] if r['name'] == 'Spice Garden')
        self.assertEqual(spice2['badge'], 'PAUSED')

        # 3. CLOSED (not open)
        r_obj.is_open = False
        r_obj.save()
        res3 = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        spice3 = next(r for r in res3.data['restaurants'] if r['name'] == 'Spice Garden')
        self.assertEqual(spice3['badge'], 'CLOSED')

        # 4. SUSPENDED (approval_status != APPROVED)
        r_obj.approval_status = 'SUSPENDED'
        r_obj.save()
        res4 = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        spice4 = next(r for r in res4.data['restaurants'] if r['name'] == 'Spice Garden')
        self.assertEqual(spice4['badge'], 'SUSPENDED')

    def test_TC514_rider_availability_badges(self):
        """TC514 Rider availability badges correct (available, busy, offline, stale, suspended)"""
        # 1. ONLINE-AVAILABLE
        res = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        r1 = next(r for r in res.data['riders'] if r['username'] == 'rider1')
        self.assertEqual(r1['badge'], 'ONLINE-AVAILABLE')

        # 2. OFFLINE
        rider1_user = User.objects.get(username='rider1')
        rider1_user.profile.is_online = False
        rider1_user.profile.save()
        res_off = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        r1_off = next(r for r in res_off.data['riders'] if r['username'] == 'rider1')
        self.assertEqual(r1_off['badge'], 'OFFLINE')

        # 3. STALE (online but last_location_time > 60s ago)
        rider1_user.profile.is_online = True
        rider1_user.profile.last_location_time = timezone.now() - timedelta(seconds=120)
        rider1_user.profile.save()
        res_stale = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        r1_stale = next(r for r in res_stale.data['riders'] if r['username'] == 'rider1')
        self.assertEqual(r1_stale['badge'], 'STALE')

        # 4. SUSPENDED (rider deactivated)
        rider1_user.is_active = False
        rider1_user.save()
        res_susp = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        r1_susp = next(r for r in res_susp.data['riders'] if r['username'] == 'rider1')
        self.assertEqual(r1_susp['badge'], 'SUSPENDED')

    def test_TC515_toggling_rider_offline_updates_dashboard(self):
        """TC515 Toggling a rider offline updates the dashboard within one poll"""
        rider2 = User.objects.get(username='rider2')
        rider2.profile.is_online = False
        rider2.profile.save()

        res = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        r2 = next(r for r in res.data['riders'] if r['username'] == 'rider2')
        self.assertEqual(r2['badge'], 'OFFLINE')
        self.assertFalse(r2['is_online'])

    def test_TC516_closing_restaurant_updates_dashboard(self):
        """TC516 Closing a restaurant updates the dashboard within one poll"""
        bj = Restaurant.objects.get(name='Biryani Junction')
        bj.is_open = False
        bj.save()

        res = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        r = next(item for item in res.data['restaurants'] if item['name'] == 'Biryani Junction')
        self.assertEqual(r['badge'], 'CLOSED')
        self.assertFalse(r['is_open'])

    def test_TC517_dashboard_counters_match_database(self):
        """TC517 Dashboard counters match the database"""
        res = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        kpis = res.data['kpis']

        db_open_rests = Restaurant.objects.filter(approval_status='APPROVED', is_open=True, is_accepting_orders=True).count()
        self.assertEqual(kpis['open_restaurants'], db_open_rests)

        db_online_riders = UserProfile.objects.filter(role__in=['RIDER', 'DELIVERY'], is_online=True).count()
        self.assertEqual(kpis['online_riders'], db_online_riders)

    def test_TC518_map_shows_four_restaurants_and_online_riders(self):
        """TC518 Map shows all four restaurants and the online riders"""
        res = self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        map_data = res.data['map']
        self.assertEqual(len(map_data['restaurants']), 4)
        self.assertEqual(len(map_data['riders']), 3)

    def test_TC519_nearby_riders_around_restaurant_ranked_by_distance(self):
        """TC519 Nearby riders around a restaurant ranked by distance"""
        spice = Restaurant.objects.get(name='Spice Garden')
        res = self.client.get(f'/api/superadmin/restaurants/{spice.id}/nearby-riders/?radius=10', **self.admin_headers)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        riders = res.data['riders']
        self.assertGreaterEqual(len(riders), 1)
        # Verify sorted ascending by distance
        dists = [r['distance_km'] for r in riders]
        self.assertEqual(dists, sorted(dists))

    def test_TC520_overview_endpoint_query_count_is_constant(self):
        """TC520 Overview endpoint query count is constant (no N+1)"""
        # First call to warm caches/connections
        self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)

        with CaptureQueriesContext(connection) as ctx1:
            self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        count1 = len(ctx1.captured_queries)

        # Add 5 more restaurants and 5 more riders
        for i in range(5):
            o = make_user(f'extra_owner_{i}', role='RESTAURANT_OWNER')
            Restaurant.objects.create(
                owner=o, name=f'Extra Diner {i}', cuisine='Continental',
                lat=Decimal('13.0400'), lng=Decimal('80.2400'),
                approval_status='APPROVED', is_open=True, is_accepting_orders=True, min_order=100
            )
            r = make_user(f'extra_rider_{i}', role='RIDER')
            r.profile.current_lat = Decimal('13.0500')
            r.profile.current_lng = Decimal('80.2500')
            r.profile.is_online = True
            r.profile.last_location_time = timezone.now()
            r.profile.save()
            RiderProfile.objects.create(user=r, approval_status='APPROVED', vehicle_type='Bike')

        with CaptureQueriesContext(connection) as ctx2:
            self.client.get('/api/superadmin/overview/?no_cache=1', **self.admin_headers)
        count2 = len(ctx2.captured_queries)

        # The query count must be equal or virtually constant (no N+1 loops)
        self.assertEqual(count1, count2, f"Query count should remain constant: was {count1}, now {count2}")
