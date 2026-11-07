from datetime import timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from food.models import (
    UserProfile, Restaurant, Order, OrderItem, MenuItem, MenuCategory,
    RiderProfile, RiderLocationHistory
)


class SuperAdminDashboardMapTests(APITestCase):

    def setUp(self):
        self.superadmin = User.objects.create_user(
            username='s_admin',
            email='admin@foodzo.com',
            password='Password123!',
            is_staff=True,
            is_superuser=True
        )
        UserProfile.objects.create(user=self.superadmin, role='SUPER_ADMIN')

        # Customer
        self.customer = User.objects.create_user(username='diner1', password='Password123!')
        UserProfile.objects.create(user=self.customer, role='CUSTOMER')

        # Restaurant
        self.resto = Restaurant.objects.create(
            name='Test Spices Hub',
            cuisine='Chettinad',
            address='10 Central St, Chennai',
            lat=Decimal('13.0400'),
            lng=Decimal('80.2300'),
            approval_status='APPROVED',
            is_approved=True,
            is_open=True,
            is_accepting_orders=True,
            commission_percent=Decimal('15.0')
        )

        cat = MenuCategory.objects.create(restaurant=self.resto, name='Main')
        self.item = MenuItem.objects.create(
            restaurant=self.resto,
            menu_category=cat,
            name='Spicy Curry',
            price=Decimal('200.00'),
            food_type='NON_VEG'
        )

        # Rider 1 (Online & Active)
        self.rider1 = User.objects.create_user(username='rider_live', password='Password123!')
        UserProfile.objects.create(
            user=self.rider1,
            role='DELIVERY',
            is_online=True,
            current_lat=Decimal('13.0420'),
            current_lng=Decimal('80.2320'),
            last_location_time=timezone.now()
        )
        RiderProfile.objects.create(user=self.rider1, approval_status='APPROVED', vehicle_type='Bike')

        # Rider 2 (Stale > 60s)
        self.rider2 = User.objects.create_user(username='rider_stale', password='Password123!')
        UserProfile.objects.create(
            user=self.rider2,
            role='DELIVERY',
            is_online=True,
            current_lat=Decimal('13.0500'),
            current_lng=Decimal('80.2400'),
            last_location_time=timezone.now() - timedelta(minutes=5)
        )
        RiderProfile.objects.create(user=self.rider2, approval_status='APPROVED', vehicle_type='Scooter')

        # Create active order
        self.active_order = Order.objects.create(
            user=self.customer,
            restaurant=self.resto,
            delivery_partner=self.rider1,
            status='OUT_FOR_DELIVERY',
            address='20 Marina Bay, Chennai',
            dest_lat=Decimal('13.0450'),
            dest_lng=Decimal('80.2350'),
            subtotal=Decimal('400.00'),
            delivery_fee=Decimal('30.00'),
            tax=Decimal('20.00'),
            platform_fee=Decimal('5.00'),
            total=Decimal('455.00'),
            commission_amount=Decimal('60.00'),
            rider_payout=Decimal('40.00'),
        )

        self.client.force_authenticate(user=self.superadmin)

    def test_TC320_kpi_cards_load(self):
        resp = self.client.get('/api/superadmin/dashboard/?range=today')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        kpis = resp.data['kpis']
        self.assertIn('orders', kpis)
        self.assertIn('gmv', kpis)
        self.assertIn('platform_revenue', kpis)
        self.assertIn('active_orders', kpis)
        self.assertIn('online_riders', kpis)
        self.assertIn('open_restaurants', kpis)

    def test_TC321_active_orders_count_matches_database(self):
        resp = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['kpis']['active_orders'], 1)

    def test_TC322_revenue_chart_date_range_filter(self):
        for rng in ['today', '7d', '30d']:
            resp = self.client.get(f'/api/superadmin/dashboard/?range={rng}')
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertEqual(resp.data['range'], rng)

    def test_TC323_orders_by_hour_and_status_donut(self):
        resp = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('status_breakdown', resp.data)
        self.assertIn('OUT_FOR_DELIVERY', resp.data['status_breakdown'])
        self.assertEqual(len(resp.data['orders_by_hour']), 24)

    def test_TC324_top_restaurants_and_top_riders_lists(self):
        resp = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn('top_restaurants', resp.data)
        self.assertIn('top_riders', resp.data)
        self.assertTrue(len(resp.data['top_restaurants']) >= 1)
        self.assertEqual(resp.data['top_restaurants'][0]['id'], self.resto.id)

    def test_TC325_auto_refresh_runs_and_returns_data(self):
        resp1 = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(resp1.status_code, status.HTTP_200_OK)
        resp2 = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)

    def test_TC326_map_shows_all_online_riders(self):
        resp = self.client.get('/api/superadmin/map/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        riders = resp.data['riders']
        usernames = [r['username'] for r in riders]
        self.assertIn('rider_live', usernames)
        self.assertIn('rider_stale', usernames)

    def test_TC327_map_shows_all_restaurants(self):
        resp = self.client.get('/api/superadmin/map/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        restaurants = resp.data['restaurants']
        names = [r['name'] for r in restaurants]
        self.assertIn('Test Spices Hub', names)

    def test_TC328_map_shows_active_orders_with_routes(self):
        resp = self.client.get('/api/superadmin/map/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        orders = resp.data['orders']
        self.assertTrue(len(orders) >= 1)
        order_entry = next(o for o in orders if o['id'] == self.active_order.id)
        self.assertEqual(order_entry['status'], 'OUT_FOR_DELIVERY')
        self.assertEqual(order_entry['restaurant_lat'], float(self.resto.lat))
        self.assertEqual(order_entry['dest_lat'], float(self.active_order.dest_lat))

    def test_TC329_map_filters_status_rider_restaurant(self):
        # Filter by status
        resp_status = self.client.get('/api/superadmin/map/?status=OUT_FOR_DELIVERY')
        self.assertEqual(resp_status.status_code, status.HTTP_200_OK)
        self.assertTrue(all(o['status'] == 'OUT_FOR_DELIVERY' for o in resp_status.data['orders']))

        # Filter by restaurant name
        resp_resto = self.client.get('/api/superadmin/map/?restaurant=Spices')
        self.assertEqual(resp_resto.status_code, status.HTTP_200_OK)
        self.assertTrue(all('Spices' in r['name'] for r in resp_resto.data['restaurants']))

        # Filter by rider
        resp_rider = self.client.get('/api/superadmin/map/?rider=stale')
        self.assertEqual(resp_rider.status_code, status.HTTP_200_OK)
        self.assertTrue(all('stale' in r['username'] for r in resp_rider.data['riders']))

    def test_TC330_rider_marker_card_data_available(self):
        resp = self.client.get('/api/superadmin/map/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        rider = next(r for r in resp.data['riders'] if r['username'] == 'rider_live')
        self.assertTrue(rider['is_online'])
        self.assertTrue(rider['is_busy'])
        self.assertEqual(rider['active_order_id'], self.active_order.id)

    def test_TC331_restaurant_marker_card_data_available(self):
        resp = self.client.get('/api/superadmin/map/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        resto = next(r for r in resp.data['restaurants'] if r['id'] == self.resto.id)
        self.assertEqual(resto['status'], 'APPROVED')
        self.assertTrue(resto['is_open'])
        self.assertTrue(resto['is_accepting_orders'])

    def test_TC332_stale_rider_shown_greyed(self):
        resp = self.client.get('/api/superadmin/map/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        stale_rider = next(r for r in resp.data['riders'] if r['username'] == 'rider_stale')
        self.assertTrue(stale_rider['is_stale'])

    def test_TC335_map_updates_with_updated_after_and_no_flicker(self):
        future_iso = (timezone.now() + timedelta(hours=1)).isoformat()
        resp = self.client.get(f'/api/superadmin/map/?updated_after={future_iso}')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data['orders']), 0)

    def test_TC354_rider_trail_for_the_last_30_minutes(self):
        now = timezone.now()
        # Create 3 trail points within 30m and 1 point older than 30m
        for i in range(3):
            RiderLocationHistory.objects.create(
                rider=self.rider1,
                lat=Decimal(f'13.04{20 + i}'),
                lng=Decimal(f'80.23{20 + i}'),
                heading=Decimal(f'{45 * i}'),
                created_at=now - timedelta(minutes=5 * i)
            )
        RiderLocationHistory.objects.create(
            rider=self.rider1,
            lat=Decimal('13.0100'),
            lng=Decimal('80.2100'),
            heading=Decimal('0'),
            created_at=now - timedelta(minutes=45)
        )

        resp = self.client.get(f'/api/superadmin/riders/{self.rider1.id}/trail/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data['points']), 3)
        self.assertEqual(resp.data['rider_id'], self.rider1.id)
