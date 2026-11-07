from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase

from food.models import (
    UserProfile, Restaurant, Order, OrderEvent, AuditLog, AdminAlert,
    CustomerProfile, RiderProfile, MenuItem, MenuCategory
)


class SuperAdminFlowTests(APITestCase):
    def setUp(self):
        # 1. Superadmin user
        self.superadmin = User.objects.create_user(
            username='superadmin', email='superadmin@foodzo.com', password='admin1234', is_staff=True, is_superuser=True
        )
        UserProfile.objects.create(user=self.superadmin, role='SUPER_ADMIN', full_name='Platform Admin')

        # 2. Restaurant Owner
        self.owner1 = User.objects.create_user(username='owner1', password='owner1234')
        UserProfile.objects.create(user=self.owner1, role='RESTAURANT_OWNER')
        self.restaurant1 = Restaurant.objects.create(
            owner=self.owner1, name='Anjappar Chettinad', cuisine='Chettinad', address='T. Nagar, Chennai',
            lat=Decimal('13.0405'), lng=Decimal('80.2335'), is_open=True, is_accepting_orders=True, approval_status='APPROVED'
        )

        # 3. Rider
        self.rider1 = User.objects.create_user(username='rider1', password='rider1234')
        UserProfile.objects.create(
            user=self.rider1, role='DELIVERY', is_online=True,
            current_lat=Decimal('13.0410'), current_lng=Decimal('80.2340'), last_location_time=timezone.now()
        )
        RiderProfile.objects.create(user=self.rider1, approval_status='APPROVED', vehicle_type='Bike')

        # 4. Customer
        self.customer = User.objects.create_user(username='demo', password='demo1234')
        UserProfile.objects.create(user=self.customer, role='CUSTOMER')
        CustomerProfile.objects.create(user=self.customer, is_blocked=False)

    def test_TC406_super_admin_login_lands_on_the_dashboard(self):
        resp = self.client.post('/api/login/', {'username': 'superadmin', 'password': 'admin1234'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['user']['role'], 'SUPER_ADMIN')
        self.assertTrue('access' in resp.data)

    def test_TC407_KPI_cards_match_the_database(self):
        Order.objects.create(
            user=self.customer, restaurant=self.restaurant1, subtotal=Decimal('400.00'),
            delivery_fee=Decimal('30.00'), platform_fee=Decimal('5.00'), commission_amount=Decimal('60.00'),
            total=Decimal('435.00'), status='PLACED', address='Chennai', dest_lat=Decimal('13.04'), dest_lng=Decimal('80.23')
        )
        self.client.force_authenticate(user=self.superadmin)
        resp = self.client.get('/api/superadmin/dashboard/?no_cache=1')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['kpis']['total_orders'], 1)
        self.assertEqual(resp.data['kpis']['active_orders'], 1)
        self.assertEqual(Decimal(str(resp.data['kpis']['gmv'])), Decimal('435.00'))

    def test_TC408_live_orders_table_shows_a_newly_placed_order(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant1, subtotal=Decimal('350.00'),
            total=Decimal('385.00'), status='PLACED', address='Anna Salai, Chennai',
            dest_lat=Decimal('13.042'), dest_lng=Decimal('80.235')
        )
        self.client.force_authenticate(user=self.superadmin)
        resp = self.client.get('/api/superadmin/orders/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        order_ids = [o['id'] for o in resp.data['results']]
        self.assertIn(order.id, order_ids)

    def test_TC409_live_map_shows_restaurant_rider_and_order_markers(self):
        Order.objects.create(
            user=self.customer, restaurant=self.restaurant1, subtotal=Decimal('350.00'),
            total=Decimal('385.00'), status='PLACED', address='Anna Salai',
            dest_lat=Decimal('13.042'), dest_lng=Decimal('80.235')
        )
        self.client.force_authenticate(user=self.superadmin)
        resp = self.client.get('/api/superadmin/map/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(len(resp.data['restaurants']) >= 1)
        self.assertTrue(len(resp.data['riders']) >= 1)
        self.assertTrue(len(resp.data['active_orders']) >= 1)

    def test_TC410_restaurant_approve_and_suspend_with_reason(self):
        self.client.force_authenticate(user=self.superadmin)
        # Suspend
        resp_susp = self.client.post(
            f'/api/superadmin/restaurants/{self.restaurant1.id}/suspend/',
            {'reason': 'Health inspection failed'}
        )
        self.assertEqual(resp_susp.status_code, status.HTTP_200_OK)
        self.restaurant1.refresh_from_db()
        self.assertEqual(self.restaurant1.approval_status, 'SUSPENDED')

        # Approve / Reactivate
        resp_appr = self.client.post(
            f'/api/superadmin/restaurants/{self.restaurant1.id}/reactivate/',
            {'reason': 'Passed re-inspection'}
        )
        self.assertEqual(resp_appr.status_code, status.HTTP_200_OK)
        self.restaurant1.refresh_from_db()
        self.assertEqual(self.restaurant1.approval_status, 'APPROVED')

    def test_TC411_rider_approve_and_suspend_with_reason(self):
        self.client.force_authenticate(user=self.superadmin)
        # Suspend
        resp_susp = self.client.post(
            f'/api/superadmin/riders/{self.rider1.id}/suspend/',
            {'reason': 'Violation of speed guidelines'}
        )
        self.assertEqual(resp_susp.status_code, status.HTTP_200_OK)
        self.rider1.rider_profile.refresh_from_db()
        self.assertEqual(self.rider1.rider_profile.approval_status, 'SUSPENDED')

        # Reactivate
        resp_appr = self.client.post(
            f'/api/superadmin/riders/{self.rider1.id}/reactivate/',
            {'reason': 'Completed driver safety course'}
        )
        self.assertEqual(resp_appr.status_code, status.HTTP_200_OK)
        self.rider1.rider_profile.refresh_from_db()
        self.assertEqual(self.rider1.rider_profile.approval_status, 'APPROVED')

    def test_TC412_orders_list_filters_and_order_detail_timeline(self):
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant1, subtotal=Decimal('350.00'),
            total=Decimal('385.00'), status='PLACED', address='Anna Salai',
            dest_lat=Decimal('13.042'), dest_lng=Decimal('80.235')
        )
        OrderEvent.objects.create(order=order, status='PLACED')
        self.client.force_authenticate(user=self.superadmin)
        resp = self.client.get(f'/api/superadmin/orders/{order.id}/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['id'], order.id)
        self.assertTrue(len(resp.data['events']) >= 1)

    def test_TC413_stuck_order_raises_an_alert(self):
        now = timezone.now()
        order = Order.objects.create(
            user=self.customer, restaurant=self.restaurant1, subtotal=Decimal('350.00'),
            total=Decimal('385.00'), status='PLACED', address='Anna Salai',
            dest_lat=Decimal('13.042'), dest_lng=Decimal('80.235')
        )
        # Backdate order to simulate stuck > 3 mins
        Order.objects.filter(pk=order.pk).update(
            created_at=now - timedelta(minutes=6),
            updated_at=now - timedelta(minutes=6)
        )
        from food.alert_engine import evaluate_admin_alerts
        evaluate_admin_alerts()

        alert = AdminAlert.objects.filter(order=order, status='OPEN').first()
        self.assertIsNotNone(alert)
        self.assertEqual(alert.type, 'STUCK_ORDER')

    def test_TC414_every_admin_action_writes_an_audit_log_row(self):
        self.client.force_authenticate(user=self.superadmin)
        initial_count = AuditLog.objects.count()
        resp = self.client.post(
            f'/api/superadmin/restaurants/{self.restaurant1.id}/commission/',
            {'commission_percent': 18.5, 'reason': 'Adjusted contract tier'}
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        new_count = AuditLog.objects.count()
        self.assertEqual(new_count, initial_count + 1)
        last_log = AuditLog.objects.last()
        self.assertEqual(last_log.actor, self.superadmin)
        self.assertEqual(last_log.reason, 'Adjusted contract tier')

    def test_TC415_customer_owner_and_rider_are_blocked_from_the_admin_panel(self):
        # Customer -> 403
        self.client.force_authenticate(user=self.customer)
        resp_cust = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(resp_cust.status_code, status.HTTP_403_FORBIDDEN)

        # Owner -> 403
        self.client.force_authenticate(user=self.owner1)
        resp_owner = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(resp_owner.status_code, status.HTTP_403_FORBIDDEN)

        # Rider -> 403
        self.client.force_authenticate(user=self.rider1)
        resp_rider = self.client.get('/api/superadmin/dashboard/')
        self.assertEqual(resp_rider.status_code, status.HTTP_403_FORBIDDEN)
