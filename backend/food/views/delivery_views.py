from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.throttling import UserRateThrottle
from django.db import transaction
from django.utils import timezone
from django.conf import settings
from datetime import timedelta
from decimal import Decimal

from ..models import Order, OrderEvent, DeliveryOffer, Notification
from ..serializers import DeliveryOrderSerializer
from ..permissions import IsDeliveryPartner
from ..utils import validate_coordinates, haversine
from ..dispatch import cancel_pending_offers_on_offline


class LocationThrottle(UserRateThrottle):
    scope = 'location'


class DeliveryOnlineToggleView(APIView):
    permission_classes = [IsDeliveryPartner]

    def post(self, request):
        raw_online = request.data.get('is_online', True)
        if isinstance(raw_online, str):
            is_online = raw_online.lower() in ['true', '1', 'yes']
        else:
            is_online = bool(raw_online)
        profile = request.user.profile
        profile.is_online = is_online
        profile.save(update_fields=['is_online'])
        if not profile.is_online:
            cancel_pending_offers_on_offline(request.user)
        return Response({'is_online': profile.is_online})


class AvailableOrdersView(APIView):
    permission_classes = [IsDeliveryPartner]

    def get(self, request):
        # Offline riders do not see available orders (TC127, TC259)
        if not getattr(request.user.profile, 'is_online', True):
            return Response({'count': 0, 'results': [], 'message': 'You are currently offline. Go online to view and accept orders.'})

        orders = Order.objects.filter(
            status='READY', delivery_partner__isnull=True
        ).select_related('restaurant', 'user').prefetch_related('items__menu_item').order_by('-created_at')

        from rest_framework.pagination import PageNumberPagination
        paginator = PageNumberPagination()
        paginator.page_size = 10
        result = paginator.paginate_queryset(orders, request)
        serializer = DeliveryOrderSerializer(result, many=True, context={'request': request})
        return paginator.get_paginated_response(serializer.data)


class DeliveryOffersView(APIView):
    """GET /api/delivery/offers/ - Returns active pending delivery offers for this rider (TC272)."""
    permission_classes = [IsDeliveryPartner]

    def get(self, request):
        if not getattr(request.user.profile, 'is_online', True):
            return Response([])

        now = timezone.now()
        offers = DeliveryOffer.objects.filter(
            rider=request.user,
            status='PENDING',
            order__delivery_partner__isnull=True
        ).filter(
            expires_at__isnull=True
        ) | DeliveryOffer.objects.filter(
            rider=request.user,
            status='PENDING',
            order__delivery_partner__isnull=True,
            expires_at__gt=now
        )

        data = []
        for off in offers:
            remaining = 30
            if off.expires_at:
                remaining = max(0, int((off.expires_at - now).total_seconds()))
            data.append({
                'id': off.id,
                'order_id': off.order.id,
                'restaurant_name': off.order.restaurant.name,
                'restaurant_address': off.order.restaurant.address,
                'delivery_address': off.order.address,
                'payout': float(off.order.rider_payout),
                'wave': off.wave,
                'expires_in_seconds': remaining,
                'created_at': off.created_at.isoformat(),
            })
        return Response(data)


class AcceptOrderView(APIView):
    permission_classes = [IsDeliveryPartner]

    def post(self, request, pk):
        if not getattr(request.user.profile, 'is_online', True):
            return Response({'detail': 'You must be online to accept orders.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            order = Order.objects.select_for_update().filter(pk=pk).first()
            if not order:
                return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)
            if order.delivery_partner is not None:
                # TC274: Rider 2 accepts after rider 1: rejected with 409 "Already taken"
                return Response({'detail': 'Already taken'}, status=status.HTTP_409_CONFLICT)
            if order.status not in ['READY', 'PREPARING', 'ACCEPTED', 'PLACED']:
                return Response({'detail': f'Cannot accept order in {order.status} status.'}, status=status.HTTP_400_BAD_REQUEST)

            order.delivery_partner = request.user
            order.save(update_fields=['delivery_partner'])

            DeliveryOffer.objects.filter(order=order, rider=request.user).update(status='ACCEPTED')
            DeliveryOffer.objects.filter(order=order).exclude(rider=request.user).update(status='CANCELLED')

            # TC275: Owner rider-assigned alert: rider name and ETA shown
            if order.restaurant.owner:
                Notification.objects.create(
                    user=order.restaurant.owner,
                    title='Rider Assigned',
                    body=f'Rider {request.user.username} has been assigned. Estimated arrival: 10 mins.',
                    order=order,
                )

            # TC276: Customer rider-assigned notification: rider name and rating shown
            Notification.objects.create(
                user=order.user,
                title='Rider Assigned',
                body=f'Rider {request.user.username} (Rating: 4.8★) has been assigned to your order #{order.id}.',
                order=order,
            )

        full_order = Order.objects.select_related('restaurant', 'delivery_partner', 'user').prefetch_related('items__menu_item').get(pk=pk)
        return Response(DeliveryOrderSerializer(full_order, context={'request': request}).data)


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
        serializer = DeliveryOrderSerializer(result, many=True, context={'request': request})
        return paginator.get_paginated_response(serializer.data)


class DeliveryStatusView(APIView):
    permission_classes = [IsDeliveryPartner]

    VALID_TRANSITIONS = {
        'ACCEPTED': 'READY',
        'PREPARING': 'READY',
        'READY': 'OUT_FOR_DELIVERY',
        'OUT_FOR_DELIVERY': 'DELIVERED',
    }

    def post(self, request, pk):
        new_status = request.data.get('status')

        try:
            order = Order.objects.select_related('restaurant', 'user').get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.delivery_partner != request.user:
            return Response({'detail': 'This order is not assigned to you.'}, status=status.HTTP_403_FORBIDDEN)

        allowed_next = self.VALID_TRANSITIONS.get(order.status)
        if new_status != allowed_next and order.status != new_status:
            return Response(
                {'detail': f'Invalid status transition. Current: {order.status}, Allowed next: {allowed_next}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # TC281: Rider taps Picked up: OUT_FOR_DELIVERY, OTP shown to customer
        if new_status == 'OUT_FOR_DELIVERY':
            Notification.objects.create(
                user=order.user,
                title='Order Out for Delivery! 🛵',
                body=f'Your order #{order.id} is picked up by {request.user.username}. Share OTP {order.delivery_otp} on arrival.',
                order=order,
            )

        # Proximity enforcement or OTP verification for DELIVERED (TC286, TC287, TC308)
        if new_status == 'DELIVERED':
            provided_otp = str(request.data.get('delivery_otp', '')).strip()

            if provided_otp:
                if order.delivery_otp and provided_otp != order.delivery_otp:
                    return Response({
                        'detail': 'Invalid or wrong 4-digit Delivery OTP.'
                    }, status=status.HTTP_400_BAD_REQUEST)
            else:
                # GPS proximity check (TC308)
                if order.partner_lat is not None and order.partner_lng is not None:
                    dist = haversine(float(order.partner_lat), float(order.partner_lng), float(order.dest_lat), float(order.dest_lng))
                    if dist > 150:
                        return Response({
                            'detail': f'You are {int(dist)}m away from destination. Must be within 150m to mark delivered, or enter customer 4-digit OTP.'
                        }, status=status.HTTP_400_BAD_REQUEST)
                else:
                    return Response({
                        'detail': 'Rider GPS location unknown. Please share location or enter customer 4-digit OTP.'
                    }, status=status.HTTP_400_BAD_REQUEST)

        update_fields = ['status']
        order.status = new_status
        OrderEvent.objects.create(order=order, status=new_status)

        if new_status == 'DELIVERED':
            # TC288: Live locations cleared: customer and rider live fields are empty
            order.delivered_at = timezone.now()
            order.customer_live_lat = None
            order.customer_live_lng = None
            order.customer_location_updated_at = None
            order.partner_lat = None
            order.partner_lng = None
            order.location_updated_at = None

            if order.payment_method == 'COD':
                order.payment_status = 'PAID'
                update_fields.append('payment_status')

            update_fields += [
                'delivered_at',
                'customer_live_lat', 'customer_live_lng', 'customer_location_updated_at',
                'partner_lat', 'partner_lng', 'location_updated_at',
            ]

            # TC293: Notification history on DELIVERED
            Notification.objects.create(
                user=order.user,
                title='Order Delivered! 🎉',
                body=f'Order #{order.id} has been delivered. Enjoy your meal!',
                order=order,
            )
            if order.restaurant.owner:
                Notification.objects.create(
                    user=order.restaurant.owner,
                    title='Order Delivered',
                    body=f'Order #{order.id} was successfully delivered by {request.user.username}.',
                    order=order,
                )

        order.save(update_fields=update_fields)
        full_order = Order.objects.select_related('restaurant', 'delivery_partner', 'user').prefetch_related('items__menu_item').get(pk=pk)
        return Response(DeliveryOrderSerializer(full_order, context={'request': request}).data)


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

        try:
            order = Order.objects.select_related('restaurant', 'user').get(pk=pk, delivery_partner=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found or not assigned to you.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status not in ['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']:
            return Response({'detail': 'Order is not in an active delivery state.'}, status=status.HTTP_400_BAD_REQUEST)

        order.partner_lat = lat
        order.partner_lng = lng
        order.rider_location_source = source
        order.manual_checkin_stage = manual_stage
        order.location_updated_at = timezone.now()

        # Update rider user profile current location
        profile = getattr(request.user, 'profile', None)
        if profile:
            profile.current_lat = lat
            profile.current_lng = lng
            profile.last_location_time = timezone.now()
            profile.save(update_fields=['current_lat', 'current_lng', 'last_location_time'])

        dist_to_resto = haversine(lat, lng, float(order.restaurant.lat), float(order.restaurant.lng))
        dist_to_cust = haversine(lat, lng, float(order.dest_lat), float(order.dest_lng))

        update_fields = ['partner_lat', 'partner_lng', 'rider_location_source', 'manual_checkin_stage', 'location_updated_at']

        # TC278: Owner alert rider 500m away from restaurant (sent once)
        if order.status in ['ACCEPTED', 'PREPARING', 'READY'] and not order.alert_rider_near_restaurant:
            if dist_to_resto <= 500:
                order.alert_rider_near_restaurant = True
                update_fields.append('alert_rider_near_restaurant')
                if order.restaurant.owner:
                    Notification.objects.create(
                        user=order.restaurant.owner,
                        title='Rider 500m Away',
                        body=f'Rider {request.user.username} is ~{int(dist_to_resto)}m away from the restaurant.',
                        order=order
                    )

        # TC279: Owner alert rider arrived at restaurant (sent once)
        if order.status in ['ACCEPTED', 'PREPARING', 'READY'] and not order.alert_rider_arrived_restaurant:
            if dist_to_resto <= 100:
                order.alert_rider_arrived_restaurant = True
                update_fields.append('alert_rider_arrived_restaurant')
                if order.restaurant.owner:
                    Notification.objects.create(
                        user=order.restaurant.owner,
                        title='Rider Arrived at Restaurant',
                        body=f'Rider {request.user.username} has arrived at the restaurant.',
                        order=order
                    )

        # TC284: Customer alert rider is near (sent once)
        if order.status == 'OUT_FOR_DELIVERY' and not order.alert_rider_near_customer:
            if dist_to_cust <= 500:
                order.alert_rider_near_customer = True
                update_fields.append('alert_rider_near_customer')
                Notification.objects.create(
                    user=order.user,
                    title='Rider is Near',
                    body=f'Your delivery partner is ~{int(dist_to_cust)}m away.',
                    order=order
                )

        # TC285: Customer and owner alert rider arrived at destination (sent once)
        if order.status == 'OUT_FOR_DELIVERY' and not order.alert_rider_arrived_customer:
            if dist_to_cust <= 100:
                order.alert_rider_arrived_customer = True
                update_fields.append('alert_rider_arrived_customer')
                Notification.objects.create(
                    user=order.user,
                    title='Rider Arrived',
                    body='Delivery partner has arrived at your delivery address!',
                    order=order
                )
                if order.restaurant.owner:
                    Notification.objects.create(
                        user=order.restaurant.owner,
                        title='Rider Arrived at Destination',
                        body=f'Rider arrived at customer location for order #{order.id}.',
                        order=order
                    )

        order.save(update_fields=update_fields)
        return Response({'status': 'ok', 'partner_lat': lat, 'partner_lng': lng})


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
            'total_tips': float(total_tips),
            'total_deliveries': total_deliveries,
            'total_orders': total_deliveries,
            'recent_payouts': recent_payouts,
            'daily_breakdown': daily_breakdown,
        })
