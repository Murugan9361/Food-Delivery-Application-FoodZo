import re
from decimal import Decimal
from django.utils import timezone
from django.utils.html import strip_tags
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import UserRateThrottle

from food.models import Order, DeliveryPin, AddressIssue, AdminAlert, Notification, Address
from food.permissions import IsDeliveryPartner, IsSuperAdmin
from food.audit import log_admin_action
from food.utils import haversine


class RiderPinThrottle(UserRateThrottle):
    rate = '20/hour'
    scope = 'rider_pin'


class RiderIssueThrottle(UserRateThrottle):
    rate = '20/hour'
    scope = 'rider_issue'


class DeliveryPinSerializer(serializers.ModelSerializer):
    rider_name = serializers.CharField(source='rider.username', read_only=True)

    class Meta:
        model = DeliveryPin
        fields = [
            'id', 'order', 'rider', 'rider_name', 'kind',
            'lat', 'lng', 'accuracy_m', 'source', 'note',
            'gate', 'floor', 'landmark', 'customer_status',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'order', 'rider', 'created_at', 'updated_at']


class AddressIssueSerializer(serializers.ModelSerializer):
    rider_name = serializers.CharField(source='rider.username', read_only=True)
    resolved_by_name = serializers.CharField(source='resolved_by.username', read_only=True)

    class Meta:
        model = AddressIssue
        fields = [
            'id', 'order', 'rider', 'rider_name', 'type',
            'corrected_lat', 'corrected_lng', 'note', 'status',
            'resolved_by', 'resolved_by_name', 'resolved_at',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'order', 'rider', 'resolved_by', 'resolved_at', 'created_at', 'updated_at']


class RiderOrderPinsView(APIView):
    """
    POST /api/rider/orders/<int:order_id>/pins/ - Mark drop point / landmark
    GET  /api/rider/orders/<int:order_id>/pins/ - List pins for assigned order
    """
    permission_classes = [IsAuthenticated]
    throttle_classes = [RiderPinThrottle]

    def _get_active_order(self, request, order_id):
        try:
            order = Order.objects.select_related('delivery_partner', 'user').get(pk=order_id)
        except Order.DoesNotExist:
            return None, Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        role = getattr(request.user.profile, 'role', '')
        if role not in ['RIDER', 'DELIVERY']:
            return None, Response({'detail': 'Only riders can mark drop points.'}, status=status.HTTP_403_FORBIDDEN)

        if order.delivery_partner != request.user:
            return None, Response({'detail': 'You are not the assigned rider for this order.'}, status=status.HTTP_403_FORBIDDEN)

        if order.status in ['DELIVERED', 'CANCELLED', 'REJECTED']:
            return None, Response({'detail': f'Cannot mark drop points after order is {order.status}.'}, status=status.HTTP_400_BAD_REQUEST)

        if order.status not in ['OUT_FOR_DELIVERY', 'REACHED_CUSTOMER']:
            return None, Response({'detail': f'Order must be OUT_FOR_DELIVERY or REACHED_CUSTOMER to mark drop point. Current: {order.status}'}, status=status.HTTP_400_BAD_REQUEST)

        return order, None

    def get(self, request, order_id):
        order, err_resp = self._get_active_order(request, order_id)
        if err_resp:
            return err_resp
        pins = DeliveryPin.objects.filter(order=order)
        return Response(DeliveryPinSerializer(pins, many=True).data)

    def post(self, request, order_id):
        order, err_resp = self._get_active_order(request, order_id)
        if err_resp:
            return err_resp

        lat = request.data.get('lat')
        lng = request.data.get('lng')
        accuracy = request.data.get('accuracy_m')
        source = request.data.get('source', 'GPS').upper()
        kind = request.data.get('kind', 'DROP_POINT').upper()
        note = strip_tags(str(request.data.get('note', '')).strip())[:200]
        gate = strip_tags(str(request.data.get('gate', '')).strip())[:50]
        floor = strip_tags(str(request.data.get('floor', '')).strip())[:50]
        landmark = strip_tags(str(request.data.get('landmark', '')).strip())[:150]

        if lat is None or lng is None:
            return Response({'detail': 'lat and lng are required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            lat_f = float(lat)
            lng_f = float(lng)
        except (ValueError, TypeError):
            return Response({'detail': 'Coordinates must be valid numbers.'}, status=status.HTTP_400_BAD_REQUEST)

        if not (-90.0 <= lat_f <= 90.0) or not (-180.0 <= lng_f <= 180.0):
            return Response({'detail': 'Latitude must be in [-90, 90] and longitude in [-180, 180].'}, status=status.HTTP_400_BAD_REQUEST)

        # Distance check against order destination: flag > 2km with warning and AdminAlert
        warning = None
        if order.dest_lat is not None and order.dest_lng is not None:
            dist_m = haversine(lat_f, lng_f, float(order.dest_lat), float(order.dest_lng))
            if dist_m > 2000:
                dist_km = dist_m / 1000.0
                warning = f"Warning: Marked drop point is {dist_km:.2f} km away from original order destination."
                AdminAlert.objects.create(
                    type='RIDER_FAR_PIN',
                    severity='WARN',
                    order=order,
                    rider=request.user,
                    message=f"Rider {request.user.username} marked drop point {dist_km:.2f} km from destination for Order #{order.id}."
                )

        pin = DeliveryPin.objects.create(
            order=order,
            rider=request.user,
            kind=kind if kind in ['DROP_POINT', 'LANDMARK', 'ISSUE_CORRECTION'] else 'DROP_POINT',
            lat=Decimal(str(round(lat_f, 6))),
            lng=Decimal(str(round(lng_f, 6))),
            accuracy_m=float(accuracy) if accuracy is not None else None,
            source=source if source in ['GPS', 'MANUAL'] else 'GPS',
            note=note,
            gate=gate,
            floor=floor,
            landmark=landmark,
            customer_status='PENDING'
        )

        resp_data = DeliveryPinSerializer(pin).data
        if warning:
            resp_data['warning'] = warning

        return Response(resp_data, status=status.HTTP_201_CREATED)


class RiderPinDetailView(APIView):
    """
    PATCH /api/pins/<int:pin_id>/ - Rider updates an existing drop point pin
    """
    permission_classes = [IsAuthenticated]
    throttle_classes = [RiderPinThrottle]

    def patch(self, request, pin_id):
        try:
            pin = DeliveryPin.objects.select_related('order').get(pk=pin_id)
        except DeliveryPin.DoesNotExist:
            return Response({'detail': 'Pin not found.'}, status=status.HTTP_404_NOT_FOUND)

        if pin.rider != request.user:
            return Response({'detail': 'Only the creator rider can update this pin.'}, status=status.HTTP_403_FORBIDDEN)

        if pin.order.status in ['DELIVERED', 'CANCELLED', 'REJECTED']:
            return Response({'detail': f'Cannot update pin after order is {pin.order.status}.'}, status=status.HTTP_400_BAD_REQUEST)

        if 'note' in request.data:
            pin.note = strip_tags(str(request.data['note']).strip())[:200]
        if 'gate' in request.data:
            pin.gate = strip_tags(str(request.data['gate']).strip())[:50]
        if 'floor' in request.data:
            pin.floor = strip_tags(str(request.data['floor']).strip())[:50]
        if 'landmark' in request.data:
            pin.landmark = strip_tags(str(request.data['landmark']).strip())[:150]

        if 'lat' in request.data and 'lng' in request.data:
            try:
                lat_f = float(request.data['lat'])
                lng_f = float(request.data['lng'])
                if not (-90.0 <= lat_f <= 90.0) or not (-180.0 <= lng_f <= 180.0):
                    return Response({'detail': 'Coordinates out of bounds.'}, status=status.HTTP_400_BAD_REQUEST)
                pin.lat = Decimal(str(round(lat_f, 6)))
                pin.lng = Decimal(str(round(lng_f, 6)))
            except (ValueError, TypeError):
                return Response({'detail': 'Invalid coordinates.'}, status=status.HTTP_400_BAD_REQUEST)

        pin.save()
        return Response(DeliveryPinSerializer(pin).data)


class RiderAddressIssueView(APIView):
    """
    POST /api/rider/orders/<int:order_id>/address-issue/ - Report wrong or incomplete address
    """
    permission_classes = [IsAuthenticated]
    throttle_classes = [RiderIssueThrottle]

    def post(self, request, order_id):
        try:
            order = Order.objects.select_related('delivery_partner', 'user', 'restaurant__owner').get(pk=order_id)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.delivery_partner != request.user:
            return Response({'detail': 'You are not assigned to this order.'}, status=status.HTTP_403_FORBIDDEN)

        if order.status in ['DELIVERED', 'CANCELLED', 'REJECTED']:
            return Response({'detail': f'Cannot report issue after order is {order.status}.'}, status=status.HTTP_400_BAD_REQUEST)

        issue_type = str(request.data.get('type', 'WRONG_PIN')).upper()
        if issue_type not in ['WRONG_PIN', 'INCOMPLETE', 'NOT_FOUND']:
            issue_type = 'WRONG_PIN'

        note = str(request.data.get('note', '')).strip()
        corr_lat = request.data.get('corrected_lat')
        corr_lng = request.data.get('corrected_lng')

        issue = AddressIssue.objects.create(
            order=order,
            rider=request.user,
            type=issue_type,
            note=note,
            corrected_lat=Decimal(str(corr_lat)) if corr_lat is not None else None,
            corrected_lng=Decimal(str(corr_lng)) if corr_lng is not None else None,
            status='OPEN'
        )

        # Notify customer (SMS & Email idempotent check)
        from food.notifications.service import notify_customer
        notify_customer(
            'ADDRESS_ISSUE',
            order,
            extra={
                'issue_type': issue_type,
                'note': note,
                'message': f"Your rider cannot find your address for order #{order.id}. Open the app to confirm your location."
            }
        )

        # In-app Customer Notification
        Notification.objects.create(
            user=order.user,
            title='Address Assistance Required',
            body=f'Your rider cannot find your delivery address for order #{order.id}. Please confirm or adjust your drop point.',
            order=order
        )

        # Restaurant Owner notice
        if order.restaurant and order.restaurant.owner:
            Notification.objects.create(
                user=order.restaurant.owner,
                title='Delivery Address Issue Reported',
                body=f'Rider reported address difficulty ({issue_type}) for order #{order.id}.',
                order=order
            )

        # Admin Alert
        AdminAlert.objects.create(
            type='ADDRESS_ISSUE',
            severity='WARN',
            order=order,
            rider=request.user,
            message=f"Rider {request.user.username} reported {issue_type} for Order #{order.id}: {note}"
        )

        return Response(AddressIssueSerializer(issue).data, status=status.HTTP_201_CREATED)


class CustomerOrderPinsView(APIView):
    """
    GET /api/orders/<int:order_id>/pins/ - Customer views pins for own order
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, order_id):
        try:
            order = Order.objects.get(pk=order_id)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        role = getattr(request.user.profile, 'role', '')
        if order.user != request.user and role != 'SUPER_ADMIN':
            return Response({'detail': 'You can only view pins for your own orders.'}, status=status.HTTP_403_FORBIDDEN)

        pins = DeliveryPin.objects.filter(order=order)
        return Response(DeliveryPinSerializer(pins, many=True).data)


class CustomerPinResponseView(APIView):
    """
    POST /api/orders/<int:order_id>/pin-response/ { pin_id, action: 'approve' | 'adjust', lat?, lng?, note? }
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, order_id):
        try:
            order = Order.objects.get(pk=order_id)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.user != request.user and getattr(request.user.profile, 'role', '') != 'SUPER_ADMIN':
            return Response({'detail': 'You can only respond to pins for your own orders.'}, status=status.HTTP_403_FORBIDDEN)

        pin_id = request.data.get('pin_id')
        action = str(request.data.get('action', 'approve')).lower()

        try:
            pin = DeliveryPin.objects.get(pk=pin_id, order=order)
        except DeliveryPin.DoesNotExist:
            return Response({'detail': 'Delivery pin not found for this order.'}, status=status.HTTP_404_NOT_FOUND)

        if action == 'approve':
            pin.customer_status = 'APPROVED'
            pin.save(update_fields=['customer_status'])

            # Update any open address issue
            AddressIssue.objects.filter(order=order, status='OPEN').update(status='CUSTOMER_RESPONDED')

            return Response({
                'detail': 'Drop point pin approved.',
                'pin': DeliveryPinSerializer(pin).data
            })

        elif action == 'adjust':
            pin.customer_status = 'ADJUSTED'
            new_lat = request.data.get('lat')
            new_lng = request.data.get('lng')
            new_note = request.data.get('note')

            if new_lat is not None and new_lng is not None:
                lat_f = float(new_lat)
                lng_f = float(new_lng)
                if not (-90.0 <= lat_f <= 90.0) or not (-180.0 <= lng_f <= 180.0):
                    return Response({'detail': 'Adjusted coordinates out of bounds.'}, status=status.HTTP_400_BAD_REQUEST)
                pin.lat = Decimal(str(round(lat_f, 6)))
                pin.lng = Decimal(str(round(lng_f, 6)))
                # Update order destination coordinates!
                order.dest_lat = pin.lat
                order.dest_lng = pin.lng
                order.save(update_fields=['dest_lat', 'dest_lng'])

            if new_note:
                pin.note = strip_tags(str(new_note).strip())[:200]

            pin.save()

            # Update any open address issue
            AddressIssue.objects.filter(order=order, status='OPEN').update(status='CUSTOMER_RESPONDED')

            return Response({
                'detail': 'Drop point pin adjusted and destination updated.',
                'pin': DeliveryPinSerializer(pin).data
            })

        return Response({'detail': 'Invalid action. Choose approve or adjust.'}, status=status.HTTP_400_BAD_REQUEST)


class SuperAdminOrderAddressIssuesView(APIView):
    """
    GET /api/superadmin/orders/<int:pk>/address-issues/
    """
    permission_classes = [IsSuperAdmin]

    def get(self, request, pk):
        try:
            order = Order.objects.get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        issues = AddressIssue.objects.filter(order=order)
        return Response(AddressIssueSerializer(issues, many=True).data)


class SuperAdminResolveAddressIssueView(APIView):
    """
    POST/PATCH /api/superadmin/orders/<int:pk>/address-issues/<int:issue_id>/resolve/
    """
    permission_classes = [IsSuperAdmin]

    def post(self, request, pk=None, issue_id=None):
        reason = request.data.get('reason', '').strip()
        if not reason:
            return Response({'detail': 'A non-empty reason is required for administrative resolution.'}, status=status.HTTP_400_BAD_REQUEST)

        target_issue_id = issue_id if issue_id is not None else pk
        try:
            if pk is not None and issue_id is not None:
                issue = AddressIssue.objects.select_related('order').get(pk=issue_id, order_id=pk)
            else:
                issue = AddressIssue.objects.select_related('order').get(pk=target_issue_id)
        except AddressIssue.DoesNotExist:
            return Response({'detail': 'Address issue not found.'}, status=status.HTTP_404_NOT_FOUND)

        corr_lat = request.data.get('corrected_lat')
        corr_lng = request.data.get('corrected_lng')

        if corr_lat is not None and corr_lng is not None:
            issue.corrected_lat = Decimal(str(corr_lat))
            issue.corrected_lng = Decimal(str(corr_lng))
            issue.order.dest_lat = issue.corrected_lat
            issue.order.dest_lng = issue.corrected_lng
            issue.order.save(update_fields=['dest_lat', 'dest_lng'])

        before = {'status': issue.status}
        issue.status = 'ADMIN_RESOLVED'
        issue.resolved_by = request.user
        issue.resolved_at = timezone.now()
        issue.save()

        log_admin_action(
            request,
            'RESOLVE_ADDRESS_ISSUE',
            'AddressIssue',
            issue.id,
            before,
            {'status': 'ADMIN_RESOLVED', 'resolved_at': issue.resolved_at.isoformat()},
            reason
        )

        return Response({
            'detail': f'Address issue #{issue.id} resolved by admin.',
            'issue': AddressIssueSerializer(issue).data
        })

    def patch(self, request, pk=None, issue_id=None):
        return self.post(request, pk, issue_id)
