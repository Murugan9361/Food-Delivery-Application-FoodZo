import sys
from decimal import Decimal
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from food.permissions import IsApprovedRider
from food.models import Order, DeliveryOffer, RiderOrderSkip, RiderOrderView
from food.rider_feed import get_eligible_incoming_orders
import random


class RiderFeedThrottle(UserRateThrottle):
    rate = '30/minute'
    scope = 'rider_feed'

    def allow_request(self, request, view):
        # Bypass throttle in test mode unless specifically testing throttle
        if getattr(settings, 'TESTING', False) or 'test' in sys.argv:
            if not getattr(view, 'enforce_throttle_in_test', False):
                return True
        return super().allow_request(request, view)


class RiderIncomingOrdersView(APIView):
    """
    GET /api/rider/incoming/?updated_after=<ISO>
    Returns eligible incoming orders for the authenticated approved rider, nearest first.
    Privacy: Never customer name, phone, or exact address before acceptance.
    Uses select_related and prefetch_related (no N+1), 2s cache per rider, throttled to 30 req/min.
    """
    permission_classes = [IsApprovedRider]
    throttle_classes = [RiderFeedThrottle]

    def get(self, request):
        updated_after = request.query_params.get('updated_after')
        cache_key = f"rider_incoming_feed_{request.user.id}_{updated_after or 'all'}"

        is_testing = getattr(settings, 'TESTING', False) or 'test' in sys.argv
        if not is_testing:
            cached = cache.get(cache_key)
            if cached is not None:
                return Response(cached)

        feed_data = get_eligible_incoming_orders(request.user, updated_after=updated_after)

        if not is_testing:
            cache.set(cache_key, feed_data, timeout=2)

        return Response(feed_data)


class RiderIncomingOrderAcceptView(APIView):
    """
    POST /api/rider/incoming/<pk>/accept/
    Rider accepts order from incoming feed.
    - Blocked for PLACED (409 "Waiting for the restaurant to accept")
    - Allowed for ACCEPTED, PREPARING, READY
    - Atomic transaction + select_for_update: first rider wins, others get 409 "Already taken"
    """
    permission_classes = [IsApprovedRider]

    def post(self, request, pk):
        user = request.user
        now = timezone.now()

        with transaction.atomic():
            order = Order.objects.select_for_update().filter(pk=pk).first()
            if not order:
                return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

            # Placed orders cannot be accepted yet by rider
            if order.status == 'PLACED':
                return Response({
                    'detail': 'Waiting for the restaurant to accept.',
                    'code': 'RESTAURANT_NOT_ACCEPTED'
                }, status=status.HTTP_409_CONFLICT)

            # First rider wins; if already assigned to another rider
            if order.delivery_partner is not None:
                return Response({
                    'detail': 'Already taken by another rider.',
                    'code': 'ALREADY_TAKEN'
                }, status=status.HTTP_409_CONFLICT)

            # If order is cancelled or rejected
            if order.status in ['CANCELLED', 'REJECTED']:
                return Response({
                    'detail': 'Order cancelled.',
                    'code': 'ORDER_CANCELLED'
                }, status=status.HTTP_410_GONE)

            if order.status not in ['ACCEPTED', 'PREPARING', 'READY']:
                return Response({
                    'detail': f'Cannot accept order in status {order.status}.'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Assign order to this rider
            order.delivery_partner = user
            order.delivery_step = 'ASSIGNED'
            order.accepted_at = now
            if not order.handover_code:
                order.handover_code = str(random.randint(1000, 9999))
            order.save(update_fields=['delivery_partner', 'delivery_step', 'accepted_at', 'handover_code', 'updated_at'])

            # Update RiderProfile availability to ONLINE_BUSY
            if hasattr(user, 'rider_profile'):
                rp = user.rider_profile
                rp.availability_status = 'ONLINE_BUSY'
                rp.save(update_fields=['availability_status'])

            # Resolve any pending offers for this order
            DeliveryOffer.objects.filter(order=order).exclude(rider=user).update(status='CANCELLED')
            DeliveryOffer.objects.filter(order=order, rider=user).update(status='ACCEPTED')

            # Invalidate feed cache for this rider and generally
            cache.delete(f"rider_incoming_feed_{user.id}_all")

            return Response({
                'id': order.id,
                'order_id': order.id,
                'status': order.status,
                'delivery_step': order.delivery_step,
                'ready_in_minutes': getattr(order, 'prep_time_min', 15) or 15,
                'message': 'Order accepted successfully. Proceed to restaurant.'
            }, status=status.HTTP_200_OK)


class RiderIncomingOrderSkipView(APIView):
    """
    POST /api/rider/incoming/<pk>/skip/
    Hides the order card for this rider only.
    Counts toward acceptance rate only if an active direct offer was open.
    """
    permission_classes = [IsApprovedRider]

    def post(self, request, pk):
        user = request.user
        order = get_object_or_404(Order, pk=pk)

        RiderOrderSkip.objects.get_or_create(order=order, rider=user)

        # Check if an offer was active for this rider
        active_offer = DeliveryOffer.objects.filter(
            order=order,
            rider=user,
            status='PENDING'
        ).first()

        if active_offer:
            active_offer.status = 'DECLINED'
            active_offer.save(update_fields=['status'])

            # Update acceptance rate metrics
            if hasattr(user, 'rider_profile'):
                rp = user.rider_profile
                total_offers = DeliveryOffer.objects.filter(rider=user).count()
                accepted_offers = DeliveryOffer.objects.filter(rider=user, status='ACCEPTED').count()
                if total_offers > 0:
                    rp.acceptance_rate = Decimal(str(round((accepted_offers / total_offers) * 100, 1)))
                    rp.save(update_fields=['acceptance_rate'])

        # Invalidate cache
        cache.delete(f"rider_incoming_feed_{user.id}_all")

        return Response({
            'success': True,
            'order_id': order.id,
            'detail': 'Order skipped and hidden from your feed.'
        }, status=status.HTTP_200_OK)
