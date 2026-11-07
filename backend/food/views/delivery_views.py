from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.throttling import UserRateThrottle
from django.db import transaction
from django.utils import timezone
from django.conf import settings
from datetime import timedelta
from decimal import Decimal

from ..models import Order, OrderEvent
from ..serializers import DeliveryOrderSerializer
from ..permissions import IsDeliveryPartner
from ..utils import validate_coordinates, haversine


class LocationThrottle(UserRateThrottle):
    scope = 'location'


class DeliveryOnlineToggleView(APIView):
    permission_classes = [IsDeliveryPartner]

    def post(self, request):
        is_online = request.data.get('is_online', True)
        profile = request.user.profile
        profile.is_online = bool(is_online)
        profile.save(update_fields=['is_online'])
        return Response({'is_online': profile.is_online})


class AvailableOrdersView(APIView):
    permission_classes = [IsDeliveryPartner]

    def get(self, request):
        # Offline riders do not see available orders
        if not getattr(request.user.profile, 'is_online', True):
            return Response({'count': 0, 'results': [], 'message': 'You are currently offline. Go online to view and accept orders.'})

        orders = Order.objects.filter(
            status='READY', delivery_partner__isnull=True
        ).select_related('restaurant', 'user').prefetch_related('items__menu_item').order_by('-created_at')

        from rest_framework.pagination import PageNumberPagination
        paginator = PageNumberPagination()
        paginator.page_size = 10
        result = paginator.paginate_queryset(orders, request)
        serializer = DeliveryOrderSerializer(result, many=True)
        return paginator.get_paginated_response(serializer.data)


class AcceptOrderView(APIView):
    permission_classes = [IsDeliveryPartner]

    def post(self, request, pk):
        if not getattr(request.user.profile, 'is_online', True):
            return Response({'detail': 'You must be online to accept orders.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            try:
                order = Order.objects.select_for_update().get(pk=pk, status='READY', delivery_partner__isnull=True)
            except Order.DoesNotExist:
                return Response({'detail': 'Order not available or already accepted by another partner.'}, status=status.HTTP_400_BAD_REQUEST)

            order.delivery_partner = request.user
            order.save(update_fields=['delivery_partner'])

        order = Order.objects.select_related('restaurant', 'delivery_partner', 'user').prefetch_related('items__menu_item').get(pk=pk)
        return Response(DeliveryOrderSerializer(order).data)


class DeliveryMyOrdersView(APIView):
    permission_classes = [IsDeliveryPartner]

    def get(self, request):
        orders = Order.objects.filter(
            delivery_partner=request.user
        ).select_related('restaurant', 'user').prefetch_related('items__menu_item').order_by('-created_at')

        from rest_framework.pagination import PageNumberPagination
        paginator = PageNumberPagination()
        paginator.page_size = 20
        result = paginator.paginate_queryset(orders, request)
        serializer = DeliveryOrderSerializer(result, many=True)
        return paginator.get_paginated_response(serializer.data)


class DeliveryStatusView(APIView):
    permission_classes = [IsDeliveryPartner]

    VALID_TRANSITIONS = {
        'READY': 'OUT_FOR_DELIVERY',
        'OUT_FOR_DELIVERY': 'DELIVERED',
    }

    def post(self, request, pk):
        new_status = request.data.get('status')

        try:
            order = Order.objects.select_related('restaurant').get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.delivery_partner != request.user:
            return Response({'detail': 'This order is not assigned to you.'}, status=status.HTTP_403_FORBIDDEN)

        allowed_next = self.VALID_TRANSITIONS.get(order.status)
        if new_status != allowed_next:
            return Response(
                {'detail': f'Invalid status transition. Current: {order.status}, Allowed next: {allowed_next}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Proximity enforcement or OTP verification for DELIVERED
        if new_status == 'DELIVERED':
            is_manual = (
                order.is_manual_location or
                order.customer_location_source == 'MANUAL' or
                order.rider_location_source == 'MANUAL'
            )
            provided_otp = str(request.data.get('delivery_otp', '')).strip()

            if is_manual or provided_otp:
                if not provided_otp or (order.delivery_otp and provided_otp != order.delivery_otp):
                    return Response({
                        'detail': 'Invalid or missing 4-digit Delivery OTP. Customer must provide the OTP to complete delivery.'
                    }, status=status.HTTP_400_BAD_REQUEST)
            elif not settings.DEBUG:
                if order.partner_lat is None or order.partner_lng is None:
                    return Response({'detail': 'Rider GPS location unknown. Please share location or enter 4-digit OTP.'}, status=status.HTTP_400_BAD_REQUEST)
                dist = haversine(order.partner_lat, order.partner_lng, order.dest_lat, order.dest_lng)
                radius = getattr(settings, 'DELIVERY_RADIUS_METERS', 150)
                if dist > radius:
                    return Response(
                        {'detail': f'You are {dist:.0f}m away from destination. Must be within {radius}m to mark delivered, or enter customer 4-digit OTP.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

        update_fields = ['status']
        order.status = new_status

        # Create OrderEvent timeline entry
        OrderEvent.objects.create(order=order, status=new_status)

        if new_status == 'DELIVERED':
            order.delivered_at = timezone.now()
            order.customer_live_lat = None
            order.customer_live_lng = None
            order.customer_location_updated_at = None
            order.partner_lat = None
            order.partner_lng = None
            order.location_updated_at = None
            # If Cash on delivery, mark PAID on delivered
            if order.payment_method == 'COD':
                order.payment_status = 'PAID'
                update_fields.append('payment_status')

            update_fields += [
                'delivered_at',
                'customer_live_lat', 'customer_live_lng', 'customer_location_updated_at',
                'partner_lat', 'partner_lng', 'location_updated_at',
            ]

        order.save(update_fields=update_fields)
        full_order = Order.objects.select_related('restaurant', 'delivery_partner', 'user').prefetch_related('items__menu_item').get(pk=pk)
        return Response(DeliveryOrderSerializer(full_order).data)


class DeliveryLocationView(APIView):
    permission_classes = [IsDeliveryPartner]
    throttle_classes = [LocationThrottle]

    def post(self, request, pk):
        try:
            lat = float(request.data.get('lat'))
            lng = float(request.data.get('lng'))
            validate_coordinates(lat, lng)
        except (TypeError, ValueError) as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        source = request.data.get('source', 'GPS')
        manual_stage = request.data.get('manual_stage', '')

        updated = Order.objects.filter(
            pk=pk, delivery_partner=request.user, status__in=['READY', 'OUT_FOR_DELIVERY']
        ).update(
            partner_lat=lat,
            partner_lng=lng,
            rider_location_source=source,
            manual_checkin_stage=manual_stage,
            location_updated_at=timezone.now(),
        )

        if not updated:
            return Response({'detail': 'Order not found or not in an active delivery state.'}, status=status.HTTP_400_BAD_REQUEST)

        return Response({'status': 'ok'})


class DeliveryEarningsView(APIView):
    permission_classes = [IsDeliveryPartner]

    def get(self, request):
        now = timezone.now()
        start_of_today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start_of_week = start_of_today - timedelta(days=now.weekday())

        delivered_orders = Order.objects.filter(
            delivery_partner=request.user,
            status='DELIVERED'
        ).select_related('restaurant').order_by('-delivered_at', '-created_at')

        today_orders = [o for o in delivered_orders if (o.delivered_at or o.created_at) >= start_of_today]
        week_orders = [o for o in delivered_orders if (o.delivered_at or o.created_at) >= start_of_week]

        today_earnings = sum(o.rider_payout for o in today_orders)
        week_earnings = sum(o.rider_payout for o in week_orders)
        total_earnings = sum(o.rider_payout for o in delivered_orders)
        total_tips = sum(o.tip for o in delivered_orders)
        total_deliveries = len(delivered_orders)

        recent_payouts = [
            {
                'order_id': o.id,
                'restaurant': o.restaurant.name,
                'payout': float(o.rider_payout),
                'tip': float(o.tip),
                'date': (o.delivered_at or o.created_at).isoformat(),
            }
            for o in delivered_orders[:10]
        ]

        # Daily chart for last 7 days
        daily_breakdown = []
        for i in range(6, -1, -1):
            day_date = (now - timedelta(days=i)).date()
            day_payout = sum(
                float(o.rider_payout) for o in delivered_orders
                if (o.delivered_at or o.created_at).date() == day_date
            )
            daily_breakdown.append({
                'day': day_date.strftime('%a'),
                'date': day_date.strftime('%b %d'),
                'amount': round(day_payout, 2),
            })

        return Response({
            'today': float(today_earnings),
            'week': float(week_earnings),
            'total': float(total_earnings),
            'tips': float(total_tips),
            'deliveries_count': total_deliveries,
            'total_orders': total_deliveries,
            'daily_breakdown': daily_breakdown,
            'recent_payouts': recent_payouts,
        })
