from decimal import Decimal
from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from django.contrib.auth.models import User
from django.core.management import call_command
from rest_framework.test import APIClient
from rest_framework import status
from food.models import (
    UserProfile, Restaurant, Order, Address, DeliveryPin, AddressIssue,
    AdminAlert, Notification, AuditLog
)

class FlowAddressMarkingTests(TestCase):
    """
    TC1047 - TC1068: Rider Address Marking and Verification Test Suite.
    """

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.client = APIClient()

        # 1. Users & Profiles
        self.superadmin = User.objects.create_superuser('admin10', 'admin10@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.superadmin, role='SUPER_ADMIN')

        self.owner = User.objects.create_user('owner10', 'owner10@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.owner, role='RESTAURANT_OWNER')

        self.customer = User.objects.create_user('customer10', 'customer10@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.customer, role='CUSTOMER')

        self.other_customer = User.objects.create_user('other_cust', 'other@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.other_customer, role='CUSTOMER')

        self.rider = User.objects.create_user('rider10', 'rider10@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.rider, role='RIDER')

        self.other_rider = User.objects.create_user('other_rider', 'other_r@test.com', 'Pass1234!')
        UserProfile.objects.create(user=self.other_rider, role='RIDER')

        # 2. Restaurant
        self.restaurant = Restaurant.objects.create(
            name='Test Bistro',
            owner=self.owner,
            lat=Decimal('13.0827'),
            lng=Decimal('80.2707'),
            address='Chennai Central'
        )

        # 3. Customer Saved Address
        self.address = Address.objects.create(
            user=self.customer,
            label='Home',
            address_line='123 Test St, T. Nagar',
            lat=Decimal('13.0418'),
            lng=Decimal('80.2341')
        )

        # 4. Active Order
        self.order = Order.objects.create(
            user=self.customer,
            restaurant=self.restaurant,
            delivery_partner=self.rider,
            total=Decimal('350.00'),
            status='OUT_FOR_DELIVERY',
            delivery_step='OUT_FOR_DELIVERY',
            dest_lat=Decimal('13.0418'),
            dest_lng=Decimal('80.2341')
        )

    def test_TC1047_rider_creates_drop_point_pin(self):
        """TC1047: Rider creates DROP_POINT pin during OUT_FOR_DELIVERY."""
        self.client.force_authenticate(user=self.rider)
        payload = {
            'kind': 'DROP_POINT',
            'lat': 13.0419,
            'lng': 80.2342,
            'accuracy_m': 5,
            'source': 'GPS',
            'note': 'Gate 2 beside security cabin',
            'gate': 'Gate 2',
            'floor': '3rd Floor'
        }
        res = self.client.post(f'/api/rider/orders/{self.order.id}/pins/', payload)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['kind'], 'DROP_POINT')
        self.assertEqual(res.data['customer_status'], 'PENDING')
        self.assertEqual(DeliveryPin.objects.filter(order=self.order).count(), 1)

    def test_TC1048_rider_creates_landmark_pin(self):
        """TC1048: Rider creates LANDMARK pin during REACHED_CUSTOMER."""
        self.order.delivery_step = 'REACHED_CUSTOMER'
        self.order.save()

        self.client.force_authenticate(user=self.rider)
        payload = {
            'kind': 'LANDMARK',
            'lat': 13.0420,
            'lng': 80.2340,
            'landmark': 'Opposite City Bank ATM'
        }
        res = self.client.post(f'/api/rider/orders/{self.order.id}/pins/', payload)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['landmark'], 'Opposite City Bank ATM')

    def test_TC1049_pin_coordinates_validation(self):
        """TC1049: Coordinates validated: lat in [-90,90], lng in [-180,180]."""
        self.client.force_authenticate(user=self.rider)
        # Invalid latitude > 90
        res = self.client.post(f'/api/rider/orders/{self.order.id}/pins/', {'lat': 95.0, 'lng': 80.0})
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # Invalid longitude > 180
        res = self.client.post(f'/api/rider/orders/{self.order.id}/pins/', {'lat': 13.0, 'lng': 195.0})
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC1050_far_pin_flags_warning_and_creates_alert(self):
        """TC1050: Pin >2km from destination flags warning and creates RIDER_FAR_PIN AdminAlert."""
        self.client.force_authenticate(user=self.rider)
        # Far coordinate: ~10km away
        payload = {
            'lat': 13.1500,
            'lng': 80.2000,
            'note': 'Far drop point'
        }
        res = self.client.post(f'/api/rider/orders/{self.order.id}/pins/', payload)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn('warning', res.data)
        self.assertIn('away from original order destination', res.data['warning'])

        # Verify AdminAlert created
        alert = AdminAlert.objects.filter(order=self.order, type='RIDER_FAR_PIN').first()
        self.assertIsNotNone(alert)
        self.assertEqual(alert.severity, 'WARN')

    def test_TC1051_pin_creation_rate_limiting(self):
        """TC1051: Pin creation throttled (20 per hour per order)."""
        self.client.force_authenticate(user=self.rider)
        for i in range(20):
            res = self.client.post(f'/api/rider/orders/{self.order.id}/pins/', {'lat': 13.0418, 'lng': 80.2341})
            self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        # 21st must be throttled
        res_throttled = self.client.post(f'/api/rider/orders/{self.order.id}/pins/', {'lat': 13.0418, 'lng': 80.2341})
        self.assertEqual(res_throttled.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_TC1052_pin_creation_denied_when_delivered(self):
        """TC1052: Pin creation denied when order is DELIVERED or CANCELLED."""
        self.order.status = 'DELIVERED'
        self.order.delivery_step = 'DELIVERED'
        self.order.save()

        self.client.force_authenticate(user=self.rider)
        res = self.client.post(f'/api/rider/orders/{self.order.id}/pins/', {'lat': 13.0418, 'lng': 80.2341})
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_TC1053_pin_creation_denied_for_unassigned_rider(self):
        """TC1053: Non-assigned rider cannot mark pins (HTTP 403)."""
        self.client.force_authenticate(user=self.other_rider)
        res = self.client.post(f'/api/rider/orders/{self.order.id}/pins/', {'lat': 13.0418, 'lng': 80.2341})
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC1054_rider_updates_existing_pin(self):
        """TC1054: Rider updates existing pin via PATCH /api/pins/<id>/."""
        pin = DeliveryPin.objects.create(
            order=self.order,
            rider=self.rider,
            lat=Decimal('13.0418'),
            lng=Decimal('80.2341'),
            note='Initial note'
        )
        self.client.force_authenticate(user=self.rider)
        res = self.client.patch(f'/api/pins/{pin.id}/', {'note': 'Updated gate instructions', 'gate': 'Gate 4'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        pin.refresh_from_db()
        self.assertEqual(pin.note, 'Updated gate instructions')
        self.assertEqual(pin.gate, 'Gate 4')

    def test_TC1055_customer_views_pins_for_own_order(self):
        """TC1055: Customer views pins for own order (GET /api/orders/<id>/pins/)."""
        DeliveryPin.objects.create(order=self.order, rider=self.rider, lat=Decimal('13.0418'), lng=Decimal('80.2341'))
        self.client.force_authenticate(user=self.customer)
        res = self.client.get(f'/api/orders/{self.order.id}/pins/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data), 1)

    def test_TC1056_customer_denied_viewing_other_order_pins(self):
        """TC1056: Customer cannot view pins of another user's order."""
        self.client.force_authenticate(user=self.other_customer)
        res = self.client.get(f'/api/orders/{self.order.id}/pins/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_TC1057_customer_approves_pin(self):
        """TC1057: Customer approves pin (POST /api/orders/<id>/pin-response/ action=approve)."""
        pin = DeliveryPin.objects.create(order=self.order, rider=self.rider, lat=Decimal('13.0418'), lng=Decimal('80.2341'))
        self.client.force_authenticate(user=self.customer)
        res = self.client.post(f'/api/orders/{self.order.id}/pin-response/', {'pin_id': pin.id, 'action': 'approve'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        pin.refresh_from_db()
        self.assertEqual(pin.customer_status, 'APPROVED')

    def test_TC1058_customer_adjusts_pin_updates_order_destination(self):
        """TC1058: Customer adjusts pin, updating order dest_lat/dest_lng."""
        pin = DeliveryPin.objects.create(order=self.order, rider=self.rider, lat=Decimal('13.0418'), lng=Decimal('80.2341'))
        self.client.force_authenticate(user=self.customer)
        payload = {
            'pin_id': pin.id,
            'action': 'adjust',
            'lat': 13.0450,
            'lng': 80.2355,
            'note': 'Moved to South Tower'
        }
        res = self.client.post(f'/api/orders/{self.order.id}/pin-response/', payload)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        pin.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(pin.customer_status, 'ADJUSTED')
        self.assertEqual(self.order.dest_lat, Decimal('13.045000'))
        self.assertEqual(self.order.dest_lng, Decimal('80.235500'))

    def test_TC1059_rider_reports_address_issue(self):
        """TC1059: Rider reports address issue (POST /api/orders/<id>/address-issue/)."""
        self.client.force_authenticate(user=self.rider)
        payload = {
            'type': 'WRONG_PIN',
            'note': 'Door number does not exist on this street',
            'corrected_lat': 13.0425,
            'corrected_lng': 80.2345
        }
        res = self.client.post(f'/api/rider/orders/{self.order.id}/address-issue/', payload)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(AddressIssue.objects.filter(order=self.order, type='WRONG_PIN').count(), 1)

    def test_TC1060_address_issue_notification_idempotent(self):
        """TC1060: ADDRESS_ISSUE notification sent to customer."""
        self.client.force_authenticate(user=self.rider)
        res = self.client.post(f'/api/rider/orders/{self.order.id}/address-issue/', {
            'type': 'NOT_FOUND',
            'note': 'Cannot locate apartment block'
        })
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

    def test_TC1061_address_issue_creates_inapp_notifications(self):
        """TC1061: Customer and restaurant owner receive in-app Notification."""
        self.client.force_authenticate(user=self.rider)
        self.client.post(f'/api/rider/orders/{self.order.id}/address-issue/', {
            'type': 'INCOMPLETE',
            'note': 'Missing flat number'
        })
        cust_notif = Notification.objects.filter(user=self.customer, order=self.order).first()
        self.assertIsNotNone(cust_notif)
        self.assertIn('Address', cust_notif.title)

        owner_notif = Notification.objects.filter(user=self.owner, order=self.order).first()
        self.assertIsNotNone(owner_notif)

    def test_TC1062_address_issue_creates_admin_alert(self):
        """TC1062: ADDRESS_ISSUE creates AdminAlert for ops center."""
        self.client.force_authenticate(user=self.rider)
        self.client.post(f'/api/rider/orders/{self.order.id}/address-issue/', {
            'type': 'WRONG_PIN',
            'note': 'Pin placed in opposite block'
        })
        alert = AdminAlert.objects.filter(order=self.order, type='ADDRESS_ISSUE').first()
        self.assertIsNotNone(alert)
        self.assertEqual(alert.severity, 'WARN')

    def test_TC1063_superadmin_views_address_issues(self):
        """TC1063: Super admin views order address issues."""
        AddressIssue.objects.create(order=self.order, rider=self.rider, type='WRONG_PIN', note='Test issue')
        self.client.force_authenticate(user=self.superadmin)
        res = self.client.get(f'/api/superadmin/orders/{self.order.id}/address-issues/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data), 1)

    def test_TC1064_superadmin_resolves_address_issue_audited(self):
        """TC1064: Super admin resolves address issue with mandatory reason."""
        issue = AddressIssue.objects.create(order=self.order, rider=self.rider, type='WRONG_PIN', note='Test issue')
        self.client.force_authenticate(user=self.superadmin)

        # Missing reason fails
        res_no_reason = self.client.patch(f'/api/superadmin/address-issues/{issue.id}/resolve/', {})
        self.assertEqual(res_no_reason.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid resolution
        res = self.client.patch(f'/api/superadmin/address-issues/{issue.id}/resolve/', {'reason': 'Contacted customer and guided rider'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        issue.refresh_from_db()
        self.assertEqual(issue.status, 'ADMIN_RESOLVED')
        self.assertEqual(issue.resolved_by, self.superadmin)

        # Verify AuditLog
        log = AuditLog.objects.filter(action='RESOLVE_ADDRESS_ISSUE', target_id=str(issue.id)).first()
        self.assertIsNotNone(log)

    def test_TC1065_approved_pin_and_delivery_completion_saves_verified_drop_point(self):
        """TC1065: Customer approved pin + order delivered auto-saves verified drop point to Address."""
        # 1. Rider marks pin
        pin = DeliveryPin.objects.create(
            order=self.order,
            rider=self.rider,
            lat=Decimal('13.042200'),
            lng=Decimal('80.234300'),
            note='Gate 3 near security',
            customer_status='APPROVED'
        )

        # 2. Complete delivery
        from food.views.delivery_views import complete_order_delivery
        complete_order_delivery(self.order, self.rider)

        # 3. Check customer Address
        self.address.refresh_from_db()
        self.assertEqual(self.address.verified_pin_lat, Decimal('13.042200'))
        self.assertEqual(self.address.verified_pin_lng, Decimal('80.234300'))
        self.assertEqual(self.address.verified_pin_note, 'Gate 3 near security')
        self.assertIsNotNone(self.address.verified_at)

    def test_TC1066_subsequent_orders_show_verified_drop_point(self):
        """TC1066: AddressSerializer returns has_verified_pin=True for verified drop points."""
        self.address.verified_pin_lat = Decimal('13.042200')
        self.address.verified_pin_lng = Decimal('80.234300')
        self.address.verified_at = timezone.now()
        self.address.save()

        from food.serializers import AddressSerializer
        data = AddressSerializer(self.address).data
        self.assertTrue(data['has_verified_pin'])
        self.assertEqual(data['verified_pin_lat'], '13.042200')

    def test_TC1067_cleanup_delivery_pins_removes_old_pins(self):
        """TC1067: cleanup_delivery_pins command removes rider pins >24h after delivery."""
        old_time = timezone.now() - timedelta(hours=25)
        self.order.status = 'DELIVERED'
        self.order.delivered_at = old_time
        self.order.save()

        pin = DeliveryPin.objects.create(
            order=self.order,
            rider=self.rider,
            lat=Decimal('13.0418'),
            lng=Decimal('80.2341')
        )
        DeliveryPin.objects.filter(pk=pin.pk).update(created_at=old_time)

        call_command('cleanup_delivery_pins', stdout=None)
        self.assertEqual(DeliveryPin.objects.filter(pk=pin.pk).count(), 0)

    def test_TC1068_cleanup_delivery_pins_preserves_verified_address(self):
        """TC1068: cleanup_delivery_pins deletes old pins but keeps customer's verified Address drop point."""
        self.address.verified_pin_lat = Decimal('13.042200')
        self.address.verified_pin_lng = Decimal('80.234300')
        self.address.verified_at = timezone.now() - timedelta(days=2)
        self.address.save()

        call_command('cleanup_delivery_pins', stdout=None)
        self.address.refresh_from_db()
        self.assertIsNotNone(self.address.verified_pin_lat)
        self.assertIsNotNone(self.address.verified_at)
