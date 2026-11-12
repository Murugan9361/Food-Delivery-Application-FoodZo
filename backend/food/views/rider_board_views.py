import sys
from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response

from ..models import Order, DeliveryOffer, Notification, AuditLog, AdminAlert, PlatformSetting
from ..permissions import IsSuperAdmin, IsRestaurantOwner
from ..rider_board import build_rider_board_data, evaluate_rider_eligibility
from ..email_service import send_email_async
from .superadmin_views import log_admin_action, require_reason


class SuperAdminOrderRidersView(APIView):
    """
    GET /api/superadmin/orders/<pk>/riders/
    Returns all riders with eligibility and reason fields.
    Cached for 3 seconds per (order, params).
    """
    permission_classes = [IsSuperAdmin]

    def get(self, request, pk):
        try:
            order = Order.objects.select_related('restaurant', 'delivery_partner').get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        scope = request.query_params.get('scope', 'nearby')
        try:
            radius_km = float(request.query_params.get('radius_km', 5.0))
        except (ValueError, TypeError):
            radius_km = 5.0

        around = request.query_params.get('around', 'restaurant')
        q = request.query_params.get('q')

        # Caching: 3 seconds (bypassed in test runner)
        is_testing = getattr(settings, 'TESTING', False) or 'test' in sys.argv
        cache_key = f"rider_board_sa_{order.id}_{scope}_{radius_km}_{around}_{q or ''}"

        if not is_testing:
            cached_data = cache.get(cache_key)
            if cached_data:
                return Response(cached_data)

        data = build_rider_board_data(order, scope=scope, radius_km=radius_km, around=around, q=q, is_owner=False)

        if not is_testing:
            cache.set(cache_key, data, timeout=3)

        return Response(data)


class OwnerOrderRidersView(APIView):
    """
    GET /api/owner/orders/<pk>/riders/
    Returns limited view (no phone, no coords, no vehicle number) for the owner's own orders only.
    """
    permission_classes = [IsRestaurantOwner]

    def get(self, request, pk):
        try:
            order = Order.objects.select_related('restaurant', 'restaurant__owner', 'delivery_partner').get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if not order.restaurant or order.restaurant.owner_id != request.user.id:
            return Response({'detail': 'You do not have permission to view riders for another restaurant.'}, status=status.HTTP_403_FORBIDDEN)

        scope = request.query_params.get('scope', 'nearby')
        try:
            radius_km = float(request.query_params.get('radius_km', 5.0))
        except (ValueError, TypeError):
            radius_km = 5.0

        around = request.query_params.get('around', 'restaurant')
        q = request.query_params.get('q')

        is_testing = getattr(settings, 'TESTING', False) or 'test' in sys.argv
        cache_key = f"rider_board_owner_{order.id}_{scope}_{radius_km}_{around}_{q or ''}"

        if not is_testing:
            cached_data = cache.get(cache_key)
            if cached_data:
                return Response(cached_data)

        data = build_rider_board_data(order, scope=scope, radius_km=radius_km, around=around, q=q, is_owner=True)

        if not is_testing:
            cache.set(cache_key, data, timeout=3)

        return Response(data)


class SuperAdminOrderDispatchView(APIView):
    """
    POST /api/superadmin/orders/<pk>/dispatch/
    Modes: "selected" | "direct" | "auto"
    """
    permission_classes = [IsSuperAdmin]

    def post(self, request, pk):
        try:
            order = Order.objects.select_related('restaurant', 'delivery_partner').get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.delivery_partner is not None:
            return Response({'detail': 'Order already has an assigned rider.', 'status': 'ALREADY_ASSIGNED'}, status=status.HTTP_400_BAD_REQUEST)

        mode = request.data.get('mode')
        rider_id = request.data.get('rider_id')
        if not mode and rider_id:
            from ..dispatch import manual_dispatch_rider
            try:
                target_rider = User.objects.get(pk=rider_id)
                res = manual_dispatch_rider(order, target_rider)
                return Response(res, status=status.HTTP_200_OK)
            except User.DoesNotExist:
                return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

        mode = mode or 'auto'
        reason = request.data.get('reason', '')
        override_ineligible = request.data.get('override_ineligible', False)

        ps = PlatformSetting.get_settings()
        cash_limit = Decimal(str(getattr(ps, 'cash_in_hand_limit', 2000.00) or 2000.00))

        if mode == 'direct':
            # Direct assignment requires reason
            if not reason:
                return Response({'detail': 'Reason is required for direct rider assignment.'}, status=status.HTTP_400_BAD_REQUEST)

            rider_id = request.data.get('rider_id') or (request.data.get('rider_ids', [None])[0])
            if not rider_id:
                return Response({'detail': 'rider_id is required for direct assignment.'}, status=status.HTTP_400_BAD_REQUEST)

            try:
                target_rider = User.objects.select_related('profile', 'rider_profile').get(pk=rider_id)
            except User.DoesNotExist:
                return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

            # Check eligibility
            dist_resto = 0
            active_count = target_rider.deliveries.filter(status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']).count()
            is_eligible, badge, ineligibility_reason, _ = evaluate_rider_eligibility(
                target_rider, order, dist_resto, active_count, cash_limit
            )

            if not is_eligible and not override_ineligible:
                return Response({
                    'detail': f'Cannot assign rider {target_rider.username}: {ineligibility_reason}. Provide reason to override.',
                    'ineligible': True,
                    'reason': ineligibility_reason
                }, status=status.HTTP_400_BAD_REQUEST)

            # Create direct offer with 60s timeout
            expires_at = timezone.now() + timedelta(seconds=60)
            DeliveryOffer.objects.filter(order=order, status='PENDING').update(status='EXPIRED')
            offer = DeliveryOffer.objects.create(
                order=order,
                rider=target_rider,
                status='PENDING',
                is_direct=True,
                expires_at=expires_at
            )

            # Log audit
            log_admin_action(
                request,
                'ORDER_DIRECT_ASSIGN',
                'Order',
                order.id,
                {'delivery_partner': None},
                {'offered_rider': target_rider.username, 'is_direct': True, 'expires_in': 60},
                reason
            )

            # Notify rider
            Notification.objects.create(
                user=target_rider,
                title='⚡ Direct Order Assignment from Super Admin',
                body=f'Order #{order.id} has been directly assigned to you! You have 60 seconds to accept.',
                order=order
            )

            return Response({
                'detail': f'Order #{order.id} directly offered to rider {target_rider.username}. 60s countdown active.',
                'mode': 'direct',
                'offer_id': offer.id,
                'rider_id': target_rider.id,
                'expires_at': expires_at.isoformat()
            })

        elif mode == 'selected':
            rider_ids = request.data.get('rider_ids', [])
            if not rider_ids or not isinstance(rider_ids, list):
                return Response({'detail': 'rider_ids list is required for selected dispatch mode.'}, status=status.HTTP_400_BAD_REQUEST)

            target_riders = list(User.objects.filter(id__in=rider_ids).select_related('profile', 'rider_profile'))
            if not target_riders:
                return Response({'detail': 'No valid riders found for selected IDs.'}, status=status.HTTP_400_BAD_REQUEST)

            # Check if any ineligible rider is selected without reason
            for r in target_riders:
                active_count = r.deliveries.filter(status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']).count()
                is_eligible, _, ineligibility_reason, _ = evaluate_rider_eligibility(
                    r, order, 0, active_count, cash_limit
                )
                if not is_eligible and not override_ineligible:
                    return Response({
                        'detail': f'Selected rider {r.username} is ineligible ({ineligibility_reason}). Provide reason to override.',
                        'ineligible': True,
                        'rider_id': r.id
                    }, status=status.HTTP_400_BAD_REQUEST)

            # Create offers for all selected riders
            expires_at = timezone.now() + timedelta(seconds=45)
            created_offers = []
            for r in target_riders:
                offer = DeliveryOffer.objects.create(
                    order=order,
                    rider=r,
                    status='PENDING',
                    expires_at=expires_at
                )
                created_offers.append(offer)
                Notification.objects.create(
                    user=r,
                    title='📦 New Delivery Request',
                    body=f'New order #{order.id} offered to you. Tap to accept!',
                    order=order
                )

            log_admin_action(
                request,
                'ORDER_MULTI_DISPATCH',
                'Order',
                order.id,
                {},
                {'mode': 'selected', 'rider_ids': [r.id for r in target_riders], 'offers_count': len(created_offers)},
                reason or 'Multi-rider dispatch'
            )

            return Response({
                'detail': f'Dispatched order #{order.id} to {len(created_offers)} riders. First to accept wins.',
                'mode': 'selected',
                'offers_count': len(created_offers)
            })

        elif mode == 'auto':
            # Auto-dispatch nearest 3
            data = build_rider_board_data(order, scope='all', radius_km=15.0)
            eligible_riders = [r for r in data['riders'] if r['is_eligible']][:3]

            if not eligible_riders:
                return Response({'detail': 'No eligible riders available nearby for auto-dispatch.'}, status=status.HTTP_400_BAD_REQUEST)

            target_ids = [r['id'] for r in eligible_riders]
            riders_to_offer = User.objects.filter(id__in=target_ids)
            expires_at = timezone.now() + timedelta(seconds=45)

            created_offers = []
            for r in riders_to_offer:
                offer = DeliveryOffer.objects.create(
                    order=order,
                    rider=r,
                    status='PENDING',
                    expires_at=expires_at
                )
                created_offers.append(offer)
                Notification.objects.create(
                    user=r,
                    title='📦 New Delivery Request',
                    body=f'New order #{order.id} offered to you. Tap to accept!',
                    order=order
                )

            log_admin_action(
                request,
                'ORDER_AUTO_DISPATCH',
                'Order',
                order.id,
                {},
                {'mode': 'auto', 'riders_offered': target_ids},
                'Auto-dispatched nearest 3 riders'
            )

            return Response({
                'detail': f'Auto-dispatched order #{order.id} to {len(created_offers)} nearest riders.',
                'mode': 'auto',
                'riders_offered': target_ids,
                'offers_count': len(created_offers)
            })

        return Response({'detail': f'Invalid mode {mode}. Choose selected, direct, or auto.'}, status=status.HTTP_400_BAD_REQUEST)


class OwnerOrderDispatchView(APIView):
    """
    POST /api/owner/orders/<pk>/dispatch/
    Owner dispatch view: allows modes "selected" and "auto" only. Mode "direct" is forbidden.
    """
    permission_classes = [IsRestaurantOwner]

    def post(self, request, pk):
        try:
            order = Order.objects.select_related('restaurant', 'restaurant__owner', 'delivery_partner').get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if not order.restaurant or order.restaurant.owner_id != request.user.id:
            return Response({'detail': 'You do not have permission to dispatch orders for another restaurant.'}, status=status.HTTP_403_FORBIDDEN)

        if order.delivery_partner is not None:
            return Response({'detail': 'Order already has an assigned rider.'}, status=status.HTTP_400_BAD_REQUEST)

        mode = request.data.get('mode')
        rider_id = request.data.get('rider_id')
        if not mode and rider_id:
            from ..dispatch import manual_dispatch_rider
            try:
                target_rider = User.objects.get(pk=rider_id)
                res = manual_dispatch_rider(order, target_rider)
                return Response(res, status=status.HTTP_200_OK)
            except User.DoesNotExist:
                return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

        mode = mode or 'auto'
        if mode == 'direct':
            return Response({'detail': 'Direct rider assignment is restricted to Super Administrators.'}, status=status.HTTP_403_FORBIDDEN)

        if mode == 'auto':
            data = build_rider_board_data(order, scope='all', radius_km=15.0, is_owner=True)
            eligible = [r for r in data['riders'] if r['is_eligible']][:3]
            if not eligible:
                return Response({'detail': 'No eligible riders available nearby for auto-dispatch.'}, status=status.HTTP_400_BAD_REQUEST)

            target_ids = [r['id'] for r in eligible]
            riders_to_offer = User.objects.filter(id__in=target_ids)
            expires_at = timezone.now() + timedelta(seconds=45)

            for r in riders_to_offer:
                DeliveryOffer.objects.create(
                    order=order,
                    rider=r,
                    status='PENDING',
                    expires_at=expires_at
                )
                Notification.objects.create(
                    user=r,
                    title='📦 New Delivery Request',
                    body=f'Order #{order.id} from {order.restaurant.name} offered to you.',
                    order=order
                )

            return Response({
                'detail': f'Auto-dispatched order #{order.id} to {len(eligible)} nearest riders.',
                'mode': 'auto',
                'offers_count': len(eligible)
            })

        elif mode == 'selected':
            rider_ids = request.data.get('rider_ids', [])
            if not rider_ids:
                return Response({'detail': 'rider_ids list is required.'}, status=status.HTTP_400_BAD_REQUEST)

            target_riders = list(User.objects.filter(id__in=rider_ids).select_related('profile', 'rider_profile'))
            expires_at = timezone.now() + timedelta(seconds=45)

            for r in target_riders:
                DeliveryOffer.objects.create(
                    order=order,
                    rider=r,
                    status='PENDING',
                    expires_at=expires_at
                )
                Notification.objects.create(
                    user=r,
                    title='📦 New Delivery Request',
                    body=f'Order #{order.id} from {order.restaurant.name} offered to you.',
                    order=order
                )

            return Response({
                'detail': f'Dispatched order #{order.id} to {len(target_riders)} selected riders.',
                'mode': 'selected',
                'offers_count': len(target_riders)
            })

        return Response({'detail': 'Invalid mode.'}, status=status.HTTP_400_BAD_REQUEST)


class SuperAdminRiderPhoneRevealView(APIView):
    """
    POST /api/superadmin/riders/<pk>/reveal-phone/
    Super admin only. Requires a reason and writes an AuditLog row.
    """
    permission_classes = [IsSuperAdmin]

    def post(self, request, pk, rider_id=None, *args, **kwargs):
        reason, err = require_reason(request)
        if err:
            return err

        target_rider_id = rider_id or pk
        try:
            rider = User.objects.select_related('profile').get(pk=target_rider_id)
        except User.DoesNotExist:
            return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

        phone = rider.profile.phone if hasattr(rider, 'profile') else ''

        log_admin_action(
            request,
            'PHONE_REVEAL',
            'User',
            rider.id,
            {'phone_masked': True},
            {'phone_revealed': True},
            reason
        )

        return Response({
            'rider_id': rider.id,
            'username': rider.username,
            'phone': phone,
            'revealed_by': request.user.username,
            'reason': reason
        })


class SuperAdminNotifyAllRidersView(APIView):
    """
    POST /api/superadmin/riders/notify-all/
    Broadcast announcement to all approved riders when 0 riders are available.
    """
    permission_classes = [IsSuperAdmin]

    def post(self, request):
        approved_riders = User.objects.filter(
            profile__role__in=['RIDER', 'DELIVERY'],
            profile__is_deleted=False
        ).exclude(rider_profile__approval_status='SUSPENDED')

        message = request.data.get('message', '🔥 High order volume in your area! Log online now to earn peak delivery incentives.')

        count = 0
        for r in approved_riders:
            Notification.objects.create(
                user=r,
                title='⚡ High Customer Demand Alert',
                body=message
            )
            count += 1

        try:
            AdminAlert.objects.create(
                type='NO_RIDER_FOUND',
                severity='INFO',
                message=f'Announcement sent to {count} approved riders: "{message}"',
                status='RESOLVED'
            )
        except Exception:
            pass

        return Response({
            'detail': f'Announcement sent successfully to {count} riders.',
            'notified_count': count
        })
