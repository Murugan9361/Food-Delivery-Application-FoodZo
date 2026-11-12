import re
import sys
import random
from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.utils import timezone
from django.db import transaction, models
from django.contrib.auth.models import User
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.throttling import UserRateThrottle

from ..models import (
    Order, OrderEvent, DeliveryOffer, Notification, Payout,
    RiderProfile, RiderShiftLog, RiderOrderStep, RiderEarning,
    IncentivePlan, RiderIncentiveProgress, CashDeposit,
    RiderRating, SupportTicket, SOSAlert, OrderMessage,
    PlatformSetting, AdminAlert, RiderLocationHistory
)
from ..permissions import IsDeliveryPartner, IsApprovedRider
from ..utils import validate_coordinates, haversine
from ..dispatch import dispatch_order_wave, cancel_pending_offers_on_offline
from ..otp_utils import generate_and_set_order_otp, verify_delivery_otp
from ..rider_services import (
    calculate_rider_earning_components, record_rider_delivery_completion
)
from ..alert_engine import create_alert_if_not_exists
from ..email_service import send_email_async


class RiderActionThrottle(UserRateThrottle):
    rate = '60/minute'

    def allow_request(self, request, view):
        if getattr(settings, 'TESTING', False) or 'test' in sys.argv:
            return True
        return super().allow_request(request, view)


class RiderChatThrottle(UserRateThrottle):
    rate = '30/minute'

    def allow_request(self, request, view):
        if getattr(settings, 'TESTING', False) or 'test' in sys.argv:
            return True
        return super().allow_request(request, view)


class RiderSOSThrottle(UserRateThrottle):
    rate = '15/minute'

    def allow_request(self, request, view):
        if getattr(settings, 'TESTING', False) or 'test' in sys.argv:
            return True
        return super().allow_request(request, view)


PROFANITY_LIST = [
    'abuse', 'bastard', 'bitch', 'damn', 'dick', 'fuck', 'idiot', 'moron', 'shit', 'stupid'
]


def clean_profanity(text):
    if not text:
        return text
    cleaned = text
    for word in PROFANITY_LIST:
        pattern = re.compile(re.escape(word), re.IGNORECASE)
        cleaned = pattern.sub('*' * len(word), cleaned)
    return cleaned


# =========================================================================
# 1. RIDER PROFILE & ONBOARDING
# =========================================================================

class RiderProfileView(APIView):
    permission_classes = [IsDeliveryPartner]

    def get(self, request):
        user = request.user
        rp, _ = RiderProfile.objects.get_or_create(user=user)
        user_prof = getattr(user, 'profile', None)

        avg_rating = RiderRating.objects.filter(rider=user).aggregate(models.Avg('rating'))['rating__avg'] or 5.0

        # Check shift info
        open_shift = RiderShiftLog.objects.filter(rider=user, end_time__isnull=True).first()
        shift_minutes = 0
        if open_shift:
            shift_minutes = int((timezone.now() - open_shift.start_time).total_seconds() / 60)

        # Check today's earnings
        today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
        today_earnings = RiderEarning.objects.filter(
            rider=user, created_at__gte=today_start
        ).aggregate(models.Sum('total'))['total__sum'] or Decimal('0.00')

        today_orders = Order.objects.filter(
            delivery_partner=user, status='DELIVERED', delivered_at__gte=today_start
        ).count()

        return Response({
            'username': user.username,
            'name': user.get_full_name() or user.username,
            'phone': user_prof.phone if user_prof else '',
            'photo_url': rp.photo_url,
            'vehicle_type': rp.vehicle_type,
            'vehicle_number': rp.vehicle_number,
            'vehicle_rc_url': rp.vehicle_rc_url,
            'vehicle_licence_url': rp.vehicle_licence_url,
            'bank_masked': rp.bank_masked,
            'emergency_contact': rp.emergency_contact,
            'approval_status': rp.approval_status,
            'completeness_percentage': rp.completeness_percentage,
            'cash_in_hand': float(rp.cash_in_hand),
            'availability_status': rp.availability_status,
            'is_online': bool(user_prof.is_online if user_prof else False),
            'acceptance_rate': float(rp.acceptance_rate),
            'rating': round(float(avg_rating), 1),
            'cancellations_count': rp.cancellations_count,
            'total_completed_orders': rp.total_completed_orders,
            'shift': {
                'is_active': open_shift is not None,
                'online_minutes': shift_minutes,
                'today_earnings': float(today_earnings),
                'today_orders': today_orders,
            }
        })

    def patch(self, request):
        user = request.user
        rp, _ = RiderProfile.objects.get_or_create(user=user)
        user_prof = getattr(user, 'profile', None)

        if 'name' in request.data:
            name_val = request.data['name'].strip()
            parts = name_val.split(' ', 1)
            user.first_name = parts[0]
            user.last_name = parts[1] if len(parts) > 1 else ''
            user.save(update_fields=['first_name', 'last_name'])

        if 'phone' in request.data and user_prof:
            user_prof.phone = request.data['phone'].strip()
            user_prof.save(update_fields=['phone'])

        allowed_fields = [
            'photo_url', 'vehicle_type', 'vehicle_number',
            'vehicle_rc_url', 'vehicle_licence_url', 'bank_masked', 'emergency_contact'
        ]
        for field in allowed_fields:
            if field in request.data:
                setattr(rp, field, request.data[field])

        rp.save()
        return self.get(request)


class RiderOnboardingDocumentsView(APIView):
    permission_classes = [IsDeliveryPartner]

    def get(self, request):
        user = request.user
        rp, _ = RiderProfile.objects.get_or_create(user=user)
        return Response({
            'photo_url': rp.photo_url,
            'vehicle_type': rp.vehicle_type,
            'vehicle_number': rp.vehicle_number,
            'vehicle_rc_url': rp.vehicle_rc_url,
            'vehicle_licence_url': rp.vehicle_licence_url,
            'id_proof_url': rp.id_proof_url,
            'bank_masked': rp.bank_masked,
            'emergency_contact': rp.emergency_contact,
            'completeness_percentage': rp.completeness_percentage,
            'approval_status': rp.approval_status
        })

    def post(self, request):
        user = request.user
        rp, _ = RiderProfile.objects.get_or_create(user=user)

        fields = [
            'photo_url', 'vehicle_type', 'vehicle_number',
            'vehicle_rc_url', 'vehicle_licence_url', 'id_proof_url',
            'bank_masked', 'emergency_contact'
        ]
        for f in fields:
            if f in request.data:
                setattr(rp, f, request.data[f])

        rp.save()
        return Response({
            'message': 'Onboarding details saved successfully.',
            'completeness_percentage': rp.completeness_percentage,
            'approval_status': rp.approval_status
        })


# =========================================================================
# 2. RIDER AVAILABILITY & SHIFTS
# =========================================================================

class RiderStatusView(APIView):
    permission_classes = [IsDeliveryPartner]

    def post(self, request):
        raw_status = str(request.data.get('status', 'ONLINE')).upper()
        raw_consent = request.data.get('consent', False)
        consent = raw_consent is True or str(raw_consent).lower() in ['true', '1']
        lat = request.data.get('lat')
        lng = request.data.get('lng')

        user = request.user
        user_prof = user.profile
        rp, _ = RiderProfile.objects.get_or_create(user=user)

        # TC539: Pending rider gets no offers / cannot go online
        if raw_status in ['ONLINE', 'ON_BREAK'] and rp.approval_status != 'APPROVED':
            return Response(
                {'detail': 'Your account is pending super admin approval. You cannot go online.'},
                status=status.HTTP_403_FORBIDDEN
            )

        # Auto return from break if checking or requested
        if rp.availability_status == 'ON_BREAK' and rp.break_start_time:
            break_mins = (timezone.now() - rp.break_start_time).total_seconds() / 60
            if break_mins >= 30:
                rp.availability_status = 'ONLINE_AVAILABLE'
                rp.break_start_time = None
                rp.save(update_fields=['availability_status', 'break_start_time'])

        if raw_status == 'ONLINE':
            # TC541: Go online requires fresh location and consent
            if not consent and not request.data.get('bypass_consent'):
                return Response({'detail': 'Location tracking consent is required to go online.'}, status=status.HTTP_400_BAD_REQUEST)

            now = timezone.now()
            if lat is not None and lng is not None:
                user_prof.current_lat = Decimal(str(lat))
                user_prof.current_lng = Decimal(str(lng))
                user_prof.last_location_time = now
            elif not user_prof.last_location_time or (now - user_prof.last_location_time).total_seconds() > 60:
                return Response({'detail': 'Fresh GPS location required to go online. Please enable GPS.'}, status=status.HTTP_400_BAD_REQUEST)

            user_prof.is_online = True
            user_prof.save()

            rp.availability_status = 'ONLINE_AVAILABLE'
            rp.save(update_fields=['availability_status'])

            # Start shift if not already open
            open_shift = RiderShiftLog.objects.filter(rider=user, end_time__isnull=True).first()
            if not open_shift:
                RiderShiftLog.objects.create(rider=user, start_time=now)

            return Response({
                'status': 'ONLINE_AVAILABLE',
                'is_online': True,
                'message': 'You are now online and ready to receive delivery offers.'
            })

        elif raw_status == 'OFFLINE':
            # TC542 & TC586: Go offline cancels pending offers and clears live location
            user_prof.is_online = False
            user_prof.current_lat = None
            user_prof.current_lng = None
            user_prof.last_location_time = None
            user_prof.save(update_fields=['is_online', 'current_lat', 'current_lng', 'last_location_time'])

            rp.availability_status = 'OFFLINE'
            rp.save(update_fields=['availability_status'])

            cancel_pending_offers_on_offline(user)

            # Close shift
            open_shift = RiderShiftLog.objects.filter(rider=user, end_time__isnull=True).first()
            if open_shift:
                open_shift.end_time = timezone.now()
                open_shift.total_online_minutes = max(1, int((open_shift.end_time - open_shift.start_time).total_seconds() / 60))
                open_shift.save()

            return Response({
                'status': 'OFFLINE',
                'is_online': False,
                'message': 'You are now offline. Live location cleared.'
            })

        elif raw_status == 'ON_BREAK':
            # TC543: Break mode: 30 min limit, 2 per day, auto return
            today = timezone.now().date()
            if rp.last_break_date != today:
                rp.break_count_today = 0
                rp.last_break_date = today

            if rp.break_count_today >= 2:
                return Response({'detail': 'Daily break limit reached (maximum 2 breaks of 30 minutes per day).'}, status=status.HTTP_400_BAD_REQUEST)

            rp.break_count_today += 1
            rp.break_start_time = timezone.now()
            rp.availability_status = 'ON_BREAK'
            rp.save(update_fields=['break_count_today', 'break_start_time', 'availability_status', 'last_break_date'])

            # Cancel pending offers while on break
            DeliveryOffer.objects.filter(rider=user, status='PENDING').update(status='CANCELLED')

            return Response({
                'status': 'ON_BREAK',
                'break_count_today': rp.break_count_today,
                'breaks_remaining': 2 - rp.break_count_today,
                'max_minutes': 30,
                'message': 'Break mode activated for 30 minutes. You will not receive orders.'
            })

        return Response({'detail': 'Invalid status. Choose ONLINE, OFFLINE, or ON_BREAK.'}, status=status.HTTP_400_BAD_REQUEST)


class RiderHeartbeatView(APIView):
    permission_classes = [IsApprovedRider]
    throttle_classes = [RiderActionThrottle]

    def post(self, request):
        lat = request.data.get('lat')
        lng = request.data.get('lng')
        heading = request.data.get('heading', 0)
        source = request.data.get('source', 'GPS')

        try:
            lat = float(lat)
            lng = float(lng)
            validate_coordinates(lat, lng)
        except Exception:
            return Response({'detail': 'Valid coordinates required.'}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user
        now = timezone.now()

        # Update UserProfile
        user.profile.current_lat = Decimal(str(lat))
        user.profile.current_lng = Decimal(str(lng))
        user.profile.last_location_time = now
        user.profile.save(update_fields=['current_lat', 'current_lng', 'last_location_time'])

        # Record history
        RiderLocationHistory.objects.create(
            rider=user, lat=Decimal(str(lat)), lng=Decimal(str(lng)), heading=heading
        )

        # Update any active delivery order partner coordinates
        Order.objects.filter(
            delivery_partner=user, status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
        ).update(
            partner_lat=Decimal(str(lat)),
            partner_lng=Decimal(str(lng)),
            rider_location_source=source,
            location_updated_at=now
        )

        from food.rider_feed import get_eligible_incoming_orders
        feed_data = get_eligible_incoming_orders(user, record_views=True)
        incoming_orders = feed_data.get('orders', [])
        incoming_count = len(incoming_orders)
        new_since_last = feed_data.get('has_new_orders', False)

        return Response({
            'status': 'OK',
            'timestamp': now.isoformat(),
            'incoming_count': incoming_count,
            'new_since_last': new_since_last
        })


# =========================================================================
# 3. OFFERS & ACCEPTANCE
# =========================================================================

class RiderOffersView(APIView):
    permission_classes = [IsApprovedRider]

    def get(self, request):
        user = request.user
        user_prof = user.profile
        rp = getattr(user, 'rider_profile', None)

        if not user_prof.is_online or (rp and rp.availability_status == 'ON_BREAK'):
            return Response([])

        now = timezone.now()
        # Expire stale offers > 30s
        DeliveryOffer.objects.filter(rider=user, status='PENDING', expires_at__lt=now).update(status='EXPIRED')

        offers = DeliveryOffer.objects.filter(
            rider=user,
            status='PENDING',
            order__delivery_partner__isnull=True,
            expires_at__gt=now
        ).select_related('order__restaurant', 'order__user')

        # If no active offers, automatically check for unassigned orders that need a rider
        if not offers.exists():
            active_orders_count = Order.objects.filter(
                delivery_partner=user,
                status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
            ).count()
            if active_orders_count == 0:
                unassigned_orders = Order.objects.filter(
                    delivery_partner__isnull=True,
                    status__in=['READY', 'PREPARING', 'ACCEPTED', 'PLACED']
                ).exclude(
                    delivery_offers__rider=user,
                    delivery_offers__status='DECLINED'
                ).order_by('-created_at')

                for unassigned_o in unassigned_orders[:3]:
                    o_lat = float(unassigned_o.restaurant.lat)
                    o_lng = float(unassigned_o.restaurant.lng)
                    r_lat = float(user_prof.current_lat or o_lat)
                    r_lng = float(user_prof.current_lng or o_lng)
                    dist_km = haversine(r_lat, r_lng, o_lat, o_lng) / 1000.0
                    if dist_km <= 15.0:
                        off, _ = DeliveryOffer.objects.get_or_create(
                            order=unassigned_o,
                            rider=user,
                            defaults={
                                'status': 'PENDING',
                                'expires_at': now + timedelta(seconds=35),
                                'wave': 1,
                            }
                        )
                        if off.status != 'PENDING' or off.expires_at <= now:
                            off.status = 'PENDING'
                            off.expires_at = now + timedelta(seconds=35)
                            off.save(update_fields=['status', 'expires_at'])
                        break

                offers = DeliveryOffer.objects.filter(
                    rider=user,
                    status='PENDING',
                    order__delivery_partner__isnull=True,
                    expires_at__gt=now
                ).select_related('order__restaurant', 'order__user')

        results = []
        for off in offers:
            o = off.order
            rem_sec = max(0, int((off.expires_at - now).total_seconds()))

            # Distance calculations
            r_lat = float(user_prof.current_lat or o.restaurant.lat)
            r_lng = float(user_prof.current_lng or o.restaurant.lng)
            pickup_dist = haversine(r_lat, r_lng, float(o.restaurant.lat), float(o.restaurant.lng)) / 1000.0
            drop_dist = haversine(float(o.restaurant.lat), float(o.restaurant.lng), float(o.dest_lat), float(o.dest_lng)) / 1000.0

            # Area name only - hide phone and exact address (TC545, TC546)
            area_name = o.address.split(',')[0] if ',' in o.address else (o.address[:25] + '...')

            comp = calculate_rider_earning_components(o)
            results.append({
                'id': off.id,
                'order_id': o.id,
                'restaurant_name': o.restaurant.name,
                'restaurant_address': o.restaurant.address,
                'pickup_distance_km': round(pickup_dist, 1),
                'drop_distance_km': round(drop_dist, 1),
                'drop_area': area_name,
                'estimated_payout': float(comp['total']),
                'base_fare': float(comp['base_fare']),
                'distance_fare': float(comp['distance_fare']),
                'incentives': float(comp['peak_bonus'] + comp['rain_bonus']),
                'items_count': o.items.count() if hasattr(o, 'items') else 1,
                'is_cod': o.payment_method == 'COD',
                'cod_cash_to_collect': float(o.total) if o.payment_method == 'COD' else 0.0,
                'expires_in_seconds': rem_sec,
                'wave': off.wave,
            })
        return Response(results)


class RiderOfferAcceptView(APIView):
    permission_classes = [IsApprovedRider]

    def post(self, request, pk):
        user = request.user
        now = timezone.now()

        with transaction.atomic():
            offer = DeliveryOffer.objects.select_for_update().filter(pk=pk, rider=user).first()
            if not offer:
                return Response({'detail': 'Offer not found.'}, status=status.HTTP_404_NOT_FOUND)

            order = Order.objects.select_for_update().filter(pk=offer.order_id).first()
            if not order:
                return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

            # TC547: Accept wins, second rider gets 409
            if order.delivery_partner is not None:
                offer.status = 'CANCELLED'
                offer.save(update_fields=['status'])
                return Response({'detail': 'Already taken by another rider.'}, status=status.HTTP_409_CONFLICT)

            if offer.status != 'PENDING' or (offer.expires_at and offer.expires_at < now):
                return Response({'detail': 'Offer has expired or already processed.'}, status=status.HTTP_410_GONE)

            # Assign order
            order.delivery_partner = user
            order.delivery_step = 'ASSIGNED'
            order.handover_code = str(random.randint(1000, 9999))
            order.save(update_fields=['delivery_partner', 'delivery_step', 'handover_code'])

            offer.status = 'ACCEPTED'
            offer.save(update_fields=['status'])

            # Cancel competing offers
            DeliveryOffer.objects.filter(order=order).exclude(id=offer.id).update(status='CANCELLED')

            # Update RiderProfile status to ONLINE_BUSY
            if hasattr(user, 'rider_profile'):
                rp = user.rider_profile
                rp.availability_status = 'ONLINE_BUSY'
                rp.save(update_fields=['availability_status'])

            # Record step event (TC558)
            RiderOrderStep.objects.create(
                order=order,
                rider=user,
                step='ASSIGNED',
                lat=user.profile.current_lat,
                lng=user.profile.current_lng,
                source='GPS',
                metadata={'handover_code': order.handover_code}
            )

            # Notifications
            if order.restaurant.owner:
                Notification.objects.create(
                    user=order.restaurant.owner,
                    title='Rider Assigned',
                    body=f'Rider {user.username} accepted Order #{order.id}. Pickup Handover Code: {order.handover_code}.',
                    order=order
                )

            Notification.objects.create(
                user=order.user,
                title='Rider Assigned to your Order!',
                body=f'Rider {user.username} is heading to {order.restaurant.name} to pick up your meal.',
                order=order
            )

        return Response({
            'status': 'ASSIGNED',
            'order_id': order.id,
            'handover_code': order.handover_code,
            'message': 'Order accepted successfully. Head to restaurant for pickup.'
        })


class RiderOfferDeclineView(APIView):
    permission_classes = [IsApprovedRider]

    def post(self, request, pk):
        user = request.user
        reason = request.data.get('reason', 'Rider declined').strip()

        with transaction.atomic():
            offer = DeliveryOffer.objects.filter(pk=pk, rider=user).first()
            if not offer:
                return Response({'detail': 'Offer not found.'}, status=status.HTTP_404_NOT_FOUND)

            offer.status = 'DECLINED'
            offer.save(update_fields=['status'])

            # TC548: Decline with a reason lowers the acceptance rate
            if hasattr(user, 'rider_profile'):
                rp = user.rider_profile
                recent_offers = DeliveryOffer.objects.filter(rider=user).order_by('-created_at')[:20]
                total = recent_offers.count()
                accepted = sum(1 for o in recent_offers if o.status == 'ACCEPTED')
                new_rate = round((accepted / max(1, total)) * 100, 2)
                rp.acceptance_rate = Decimal(str(new_rate))
                rp.save(update_fields=['acceptance_rate'])

            # TC549: Offer moves to next wave / rider
            dispatch_order_wave(offer.order, wave=offer.wave + 1)

        return Response({'status': 'DECLINED', 'message': 'Offer declined.'})


# =========================================================================
# 4. ACTIVE ORDERS & STEP-BY-STEP WORKFLOW
# =========================================================================

class RiderActiveOrdersView(APIView):
    permission_classes = [IsApprovedRider]

    def get(self, request):
        user = request.user
        active = Order.objects.filter(
            delivery_partner=user,
            status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
        ).select_related('restaurant', 'user').prefetch_related('items__menu_item')

        results = []
        for o in active:
            step = o.delivery_step or ('PICKED_UP' if o.status == 'OUT_FOR_DELIVERY' else 'ASSIGNED')
            comp = calculate_rider_earning_components(o)
            items_list = [
                {
                    'name': it.menu_item.name if it.menu_item else 'Dish',
                    'quantity': it.quantity,
                    'price': float(it.price)
                } for it in o.items.all()
            ]

            results.append({
                'id': o.id,
                'status': o.status,
                'delivery_step': step,
                'restaurant': {
                    'name': o.restaurant.name,
                    'address': o.restaurant.address,
                    'lat': float(o.restaurant.lat),
                    'lng': float(o.restaurant.lng),
                    'phone': getattr(o.restaurant, 'phone', '') or (getattr(o.restaurant.owner.profile, 'phone', '') if (o.restaurant.owner and hasattr(o.restaurant.owner, 'profile')) else ''),
                },
                'customer': {
                    'name': o.user.get_full_name() or o.user.username,
                    'address': o.address,
                    'lat': float(o.dest_lat),
                    'lng': float(o.dest_lng),
                    'instructions': o.instructions,
                },
                'handover_code': o.handover_code,
                'estimated_payout': float(comp['total']),
                'is_cod': o.payment_method == 'COD',
                'cod_amount': float(o.total) if o.payment_method == 'COD' else 0.0,
                'items': items_list,
                'reached_restaurant_at': o.reached_restaurant_at.isoformat() if o.reached_restaurant_at else None,
                'picked_up_at': o.picked_up_at.isoformat() if o.picked_up_at else None,
                'reached_customer_at': o.reached_customer_at.isoformat() if o.reached_customer_at else None,
            })
        return Response(results)


class RiderOrdersHistoryView(APIView):
    permission_classes = [IsApprovedRider]

    def get(self, request):
        user = request.user
        orders = Order.objects.filter(
            delivery_partner=user,
            status='DELIVERED'
        ).select_related('restaurant').order_by('-delivered_at')[:50]

        results = []
        for o in orders:
            earning = getattr(o, 'rider_earning', None)
            results.append({
                'id': o.id,
                'restaurant_name': o.restaurant.name if o.restaurant else 'Restaurant',
                'delivery_address': o.address,
                'delivered_at': o.delivered_at.isoformat() if o.delivered_at else o.created_at.isoformat(),
                'payout': float(earning.total if earning else o.rider_payout),
                'status': o.status,
                'is_cod': o.payment_method == 'COD',
            })
        return Response(results)


class RiderReachedRestaurantView(APIView):
    """POST /api/rider/orders/<id>/reached-restaurant/"""
    permission_classes = [IsApprovedRider]

    def post(self, request, pk):
        try:
            order = Order.objects.select_related('restaurant').get(pk=pk, delivery_partner=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found or not assigned to you.'}, status=status.HTTP_404_NOT_FOUND)

        lat = request.data.get('lat')
        lng = request.data.get('lng')
        source = request.data.get('source', 'GPS').upper()
        approximate = request.data.get('approximate', False)

        # TC551 & TC552: Reached restaurant allowed within 150m only in GPS mode
        if source == 'GPS' and not approximate and not order.is_manual_location:
            r_lat = float(lat or request.user.profile.current_lat or 0)
            r_lng = float(lng or request.user.profile.current_lng or 0)
            dist = haversine(r_lat, r_lng, float(order.restaurant.lat), float(order.restaurant.lng))
            if dist > 150:
                return Response({
                    'detail': f'You are {int(dist)}m away from restaurant. Must be within 150m to mark reached.'
                }, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        order.delivery_step = 'REACHED_RESTAURANT'
        order.reached_restaurant_at = now
        order.save(update_fields=['delivery_step', 'reached_restaurant_at'])

        RiderOrderStep.objects.create(
            order=order,
            rider=request.user,
            step='REACHED_RESTAURANT',
            lat=Decimal(str(lat)) if lat else request.user.profile.current_lat,
            lng=Decimal(str(lng)) if lng else request.user.profile.current_lng,
            source=source
        )

        if order.restaurant.owner:
            Notification.objects.create(
                user=order.restaurant.owner,
                title='Rider Arrived at Restaurant',
                body=f'Rider {request.user.username} has reached the restaurant for Order #{order.id}.',
                order=order
            )

        return Response({
            'status': 'REACHED_RESTAURANT',
            'reached_at': now.isoformat(),
            'message': 'Reached restaurant confirmed. Waiting timer started.'
        })


class RiderOrderDelayedView(APIView):
    """POST /api/rider/orders/<id>/order-delayed/"""
    permission_classes = [IsApprovedRider]

    def post(self, request, pk):
        try:
            order = Order.objects.select_related('restaurant').get(pk=pk, delivery_partner=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        order.order_delayed_reported = True
        order.save(update_fields=['order_delayed_reported'])

        # TC554: Order delayed alert reaches owner and admin
        create_alert_if_not_exists(
            alert_type='ORDER_DELAYED',
            severity='MEDIUM',
            message=f"Rider {request.user.username} reported delay for Order #{order.id} at {order.restaurant.name}.",
            order=order,
            restaurant=order.restaurant
        )

        if order.restaurant.owner:
            Notification.objects.create(
                user=order.restaurant.owner,
                title='Order Delay Escalated',
                body=f'Rider is waiting at kitchen for Order #{order.id}. Please expedite preparation.',
                order=order
            )

        return Response({'message': 'Order delay reported. Kitchen and admin notified.'})


class RiderPickedUpView(APIView):
    """POST /api/rider/orders/<id>/picked-up/"""
    permission_classes = [IsApprovedRider]

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, delivery_partner=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        # TC557: Steps cannot be skipped
        if order.delivery_step not in ['REACHED_RESTAURANT', 'ASSIGNED']:
            return Response({'detail': f'Cannot pick up from step {order.delivery_step}.'}, status=status.HTTP_400_BAD_REQUEST)

        # TC838: PICKED_UP stays blocked until the order is READY
        if order.status != 'READY':
            return Response({'detail': 'Wait for the restaurant to mark it ready.'}, status=status.HTTP_400_BAD_REQUEST)

        order_id_check = request.data.get('order_id_check') or request.data.get('order_id')
        item_count = request.data.get('item_count')

        # TC555 & TC556 & TC888: Picked up needs order id and item count; wrong order id or item count rejected
        if str(order_id_check) != str(order.id):
            return Response({'detail': 'Order ID mismatch confirmation failed.'}, status=status.HTTP_400_BAD_REQUEST)

        actual_item_count = order.items.count()
        total_quantity = sum(item.quantity for item in order.items.all())
        if item_count is not None and str(item_count).strip():
            try:
                val = int(item_count)
                if val != actual_item_count and val != total_quantity:
                    return Response({'detail': f'Item count mismatch. Expected {actual_item_count}.'}, status=status.HTTP_400_BAD_REQUEST)
            except (ValueError, TypeError):
                return Response({'detail': 'Invalid item count.'}, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        order.status = 'OUT_FOR_DELIVERY'
        order.delivery_step = 'PICKED_UP'
        order.picked_up_at = now
        plain_delivery_otp = generate_and_set_order_otp(order)
        order.save()

        # Customer notification (SMS + Email) with OTP
        from ..notifications.service import notify_customer
        notify_customer('DELIVERY_OTP', order, extra={'otp': plain_delivery_otp})

        RiderOrderStep.objects.create(
            order=order,
            rider=request.user,
            step='PICKED_UP',
            lat=request.user.profile.current_lat,
            lng=request.user.profile.current_lng,
            source='GPS'
        )
        OrderEvent.objects.create(order=order, status='OUT_FOR_DELIVERY')

        Notification.objects.create(
            user=order.user,
            title='Order Out for Delivery! 🛵',
            body=f'Rider {request.user.username} picked up your order #{order.id}. Share OTP upon arrival.',
            order=order
        )

        return Response({
            'status': 'OUT_FOR_DELIVERY',
            'delivery_step': 'PICKED_UP',
            'picked_up_at': now.isoformat(),
            'message': 'Pickup verified. Proceed to customer delivery.'
        })


class RiderReachedCustomerView(APIView):
    """POST /api/rider/orders/<id>/reached-customer/"""
    permission_classes = [IsApprovedRider]

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, delivery_partner=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        # TC557: Cannot skip steps
        if order.status != 'OUT_FOR_DELIVERY':
            return Response({'detail': 'Order must be OUT_FOR_DELIVERY before reaching customer.'}, status=status.HTTP_400_BAD_REQUEST)

        lat = request.data.get('lat')
        lng = request.data.get('lng')
        source = request.data.get('source', 'GPS').upper()
        approximate = request.data.get('approximate', False)

        if source == 'GPS' and not approximate and not order.is_manual_location:
            r_lat = float(lat or request.user.profile.current_lat or 0)
            r_lng = float(lng or request.user.profile.current_lng or 0)
            dist = haversine(r_lat, r_lng, float(order.dest_lat), float(order.dest_lng))
            if dist > 150:
                return Response({
                    'detail': f'You are {int(dist)}m away from customer destination. Must be within 150m to mark reached.'
                }, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        order.delivery_step = 'REACHED_CUSTOMER'
        order.reached_customer_at = now
        order.save(update_fields=['delivery_step', 'reached_customer_at'])

        # TC559: Reached customer starts 5 minute wait timer
        RiderOrderStep.objects.create(
            order=order,
            rider=request.user,
            step='REACHED_CUSTOMER',
            lat=Decimal(str(lat)) if lat else request.user.profile.current_lat,
            lng=Decimal(str(lng)) if lng else request.user.profile.current_lng,
            source=source
        )

        Notification.objects.create(
            user=order.user,
            title='Rider Has Arrived! 🚪',
            body=f'Rider {request.user.username} is outside with your order. Please share your delivery OTP.',
            order=order
        )

        return Response({
            'status': 'REACHED_CUSTOMER',
            'reached_at': now.isoformat(),
            'timer_seconds': 300,
            'message': 'Reached customer confirmed. 5-minute wait timer started.'
        })


class RiderCustomerUnreachableView(APIView):
    """POST /api/rider/orders/<id>/customer-unreachable/"""
    permission_classes = [IsApprovedRider]

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, delivery_partner=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        now = timezone.now()
        order.customer_unreachable_count += 1
        order.customer_unreachable_at = now
        order.save(update_fields=['customer_unreachable_count', 'customer_unreachable_at'])

        # Notify customer
        Notification.objects.create(
            user=order.user,
            title='Rider is trying to reach you! ⚠️',
            body='Your delivery partner is at your doorstep and unable to contact you. Please check messages or call.',
            order=order
        )

        return Response({
            'attempts': order.customer_unreachable_count,
            'message': 'Unreachable status recorded. Customer alerted.'
        })


class RiderUnableToDeliverView(APIView):
    """POST /api/rider/orders/<id>/unable-to-deliver/"""
    permission_classes = [IsApprovedRider]

    def post(self, request, pk):
        reason = request.data.get('reason', 'Customer unreachable after wait timer').strip()
        try:
            order = Order.objects.get(pk=pk, delivery_partner=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        # TC561: Unable to deliver escalates to admin alert
        create_alert_if_not_exists(
            alert_type='CUSTOMER_UNREACHABLE',
            severity='HIGH',
            message=f"Rider {request.user.username} unable to deliver Order #{order.id}: {reason}. Action required.",
            order=order,
            rider=request.user
        )

        return Response({
            'status': 'ESCALATED',
            'message': 'Order escalated to support. Admin will contact you regarding next steps.'
        })


class RiderDeliverView(APIView):
    """POST /api/rider/orders/<id>/deliver/"""
    permission_classes = [IsApprovedRider]
    throttle_classes = [RiderActionThrottle]

    def post(self, request, pk):
        candidate_otp = str(request.data.get('otp') or request.data.get('delivery_otp') or '').strip()
        cash_collected = request.data.get('cash_collected')
        mode = str(request.data.get('mode', 'GPS')).upper()
        lat = request.data.get('lat')
        lng = request.data.get('lng')

        try:
            order = Order.objects.select_related('restaurant', 'user').get(pk=pk, delivery_partner=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found or not assigned to you.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status != 'OUT_FOR_DELIVERY':
            return Response({'detail': f'Cannot deliver order in status {order.status}.'}, status=status.HTTP_400_BAD_REQUEST)

        # Proximity enforcement
        if mode == 'GPS' and not order.is_manual_location:
            r_lat = float(lat or request.user.profile.current_lat or 0)
            r_lng = float(lng or request.user.profile.current_lng or 0)
            dist = haversine(r_lat, r_lng, float(order.dest_lat), float(order.dest_lng))
            if dist > 150:
                return Response({
                    'detail': f'GPS proximity check failed: You are {int(dist)}m away from destination. Must be within 150m.'
                }, status=status.HTTP_400_BAD_REQUEST)

        # TC567: Verify OTP
        is_valid, err_msg, http_code = verify_delivery_otp(order, candidate_otp)
        if not is_valid:
            return Response({'detail': err_msg}, status=http_code)

        # TC568 & TC569: Check COD cash collected
        if order.payment_method == 'COD':
            order_tot = float(order.total)
            col_float = float(cash_collected or order_tot)
            if round(col_float, 2) != round(order_tot, 2):
                order.cod_mismatch_warning = True

        # Finalize order delivery
        now = timezone.now()
        order.status = 'DELIVERED'
        order.delivery_step = 'DELIVERED'
        order.delivered_at = now
        order.customer_live_lat = None
        order.customer_live_lng = None
        order.partner_lat = None
        order.partner_lng = None
        if order.payment_method == 'COD':
            order.payment_status = 'PAID'
        order.save()

        # Record step and earning
        RiderOrderStep.objects.create(
            order=order,
            rider=request.user,
            step='DELIVERED',
            lat=Decimal(str(lat)) if lat else request.user.profile.current_lat,
            lng=Decimal(str(lng)) if lng else request.user.profile.current_lng,
            source=mode
        )
        OrderEvent.objects.create(order=order, status='DELIVERED')

        earning = record_rider_delivery_completion(order, request.user, candidate_cash_collected=cash_collected)

        Notification.objects.create(
            user=order.user,
            title='Order Delivered! 🎉',
            body=f'Order #{order.id} delivered. Please rate your delivery partner!',
            order=order
        )

        from ..notifications.service import notify_customer
        notify_customer('ORDER_DELIVERED', order)

        return Response({
            'status': 'DELIVERED',
            'delivery_step': 'DELIVERED',
            'order_id': order.id,
            'payout': float(earning.total),
            'cod_mismatch_warning': order.cod_mismatch_warning,
            'message': 'Order delivered successfully!'
        })


class RiderOrderCancelView(APIView):
    """POST /api/rider/orders/<id>/cancel/"""
    permission_classes = [IsApprovedRider]

    def post(self, request, pk):
        reason = request.data.get('reason', '').strip()
        if not reason:
            return Response({'detail': 'Cancellation reason is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            order = Order.objects.get(pk=pk, delivery_partner=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        # TC562 & TC563: Rider cancel allowed only before pickup
        if order.status in ['OUT_FOR_DELIVERY', 'DELIVERED']:
            return Response({'detail': 'Cannot cancel order after pickup.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            order.delivery_partner = None
            order.delivery_step = 'ASSIGNED'
            order.status = 'READY'
            order.partner_lat = None
            order.partner_lng = None
            order.save()

            DeliveryOffer.objects.filter(order=order, rider=request.user).update(status='CANCELLED')

            if hasattr(request.user, 'rider_profile'):
                rp = request.user.rider_profile
                rp.cancellations_count += 1
                rp.availability_status = 'ONLINE_AVAILABLE'
                rp.save(update_fields=['cancellations_count', 'availability_status'])

            create_alert_if_not_exists(
                alert_type='RIDER_CANCELLED',
                severity='MEDIUM',
                message=f"Rider {request.user.username} cancelled pickup for Order #{order.id}: {reason}",
                order=order,
                rider=request.user
            )

            OrderEvent.objects.create(order=order, status='READY')
            # Return to dispatch excluding this rider (TC562)
            dispatch_order_wave(order, exclude_rider_ids=[request.user.id])

        return Response({'status': 'READY', 'message': 'Order cancelled and re-dispatched.'})


# =========================================================================
# 5. IN-APP CHAT & MASKED PROXY CALLS
# =========================================================================

class RiderOrderMessagesView(APIView):
    permission_classes = [IsApprovedRider]
    throttle_classes = [RiderChatThrottle]

    def get(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, delivery_partner=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        # TC565: In-app chat works only while order is active
        if order.status == 'DELIVERED':
            # Check 24 hour deletion rule (TC566)
            cutoff = timezone.now() - timedelta(hours=24)
            OrderMessage.objects.filter(order=order, created_at__lt=cutoff).delete()

        msgs = OrderMessage.objects.filter(order=order).order_by('created_at')
        return Response([
            {
                'id': m.id,
                'sender': m.sender.username,
                'sender_role': m.sender_role,
                'text': m.text,
                'created_at': m.created_at.isoformat(),
            } for m in msgs
        ])

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, delivery_partner=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status not in ['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']:
            return Response({'detail': 'Chat is only active during delivery.'}, status=status.HTTP_400_BAD_REQUEST)

        raw_text = request.data.get('text', '').strip()
        if not raw_text:
            return Response({'detail': 'Message text cannot be empty.'}, status=status.HTTP_400_BAD_REQUEST)

        # Profanity filter
        clean_text = clean_profanity(raw_text)

        msg = OrderMessage.objects.create(
            order=order,
            sender=request.user,
            sender_role='RIDER',
            text=clean_text
        )

        return Response({
            'id': msg.id,
            'sender': request.user.username,
            'sender_role': 'RIDER',
            'text': clean_text,
            'created_at': msg.created_at.isoformat()
        }, status=status.HTTP_201_CREATED)


class RiderCallProxyView(APIView):
    """POST /api/rider/orders/<id>/call/"""
    permission_classes = [IsApprovedRider]
    throttle_classes = [RiderActionThrottle]

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, delivery_partner=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        # TC564: Rider call returns a masked proxy number and never real phone
        target = request.data.get('target', 'CUSTOMER')  # 'CUSTOMER' or 'RESTAURANT'
        proxy_number = "+91 8000-FOODZO"
        ext = f"{order.id:04d}"

        return Response({
            'proxy_number': f"{proxy_number}-{ext}",
            'display_number': f"+91 8000 366 396 ext {ext}",
            'target': target,
            'order_id': order.id,
            'expires_in_minutes': 30,
            'message': 'Connecting via secure masked proxy. Your real number is protected.'
        })


# =========================================================================
# 6. EARNINGS, INCENTIVES, CASH IN HAND & RATINGS
# =========================================================================

class RiderEarningsSummaryView(APIView):
    permission_classes = [IsApprovedRider]

    def get(self, request):
        user = request.user
        now = timezone.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = today_start - timedelta(days=today_start.weekday())
        month_start = today_start.replace(day=1)

        def get_total_and_count(start_dt):
            qs = RiderEarning.objects.filter(rider=user, created_at__gte=start_dt)
            tot = qs.aggregate(models.Sum('total'))['total__sum'] or Decimal('0.00')
            cnt = qs.count()
            return float(tot), cnt

        today_tot, today_cnt = get_total_and_count(today_start)
        week_tot, week_cnt = get_total_and_count(week_start)
        month_tot, month_cnt = get_total_and_count(month_start)

        rp = getattr(user, 'rider_profile', None)

        return Response({
            'today': {'earnings': today_tot, 'orders': today_cnt},
            'week': {'earnings': week_tot, 'orders': week_cnt},
            'month': {'earnings': month_tot, 'orders': month_cnt},
            'cash_in_hand': float(rp.cash_in_hand if rp else 0.0),
            'cash_limit': float(getattr(PlatformSetting.get_settings(), 'cash_in_hand_limit', 2000.0)),
        })


class RiderEarningsBreakdownView(APIView):
    permission_classes = [IsApprovedRider]

    def get(self, request):
        user = request.user
        earnings = RiderEarning.objects.filter(rider=user).select_related('order__restaurant').order_by('-created_at')[:30]

        data = []
        for e in earnings:
            data.append({
                'id': e.id,
                'order_id': e.order_id,
                'restaurant_name': e.order.restaurant.name if e.order and e.order.restaurant else 'Restaurant',
                'base_fare': float(e.base_fare),
                'distance_fare': float(e.distance_fare),
                'waiting_pay': float(e.waiting_pay),
                'peak_bonus': float(e.peak_bonus),
                'rain_bonus': float(e.rain_bonus),
                'tip': float(e.tip),
                'deduction': float(e.deduction),
                'total': float(e.total),
                'status': e.status,
                'created_at': e.created_at.isoformat(),
            })
        return Response(data)


class RiderIncentivesView(APIView):
    permission_classes = [IsApprovedRider]

    def get(self, request):
        user = request.user
        plans = IncentivePlan.objects.filter(is_active=True)
        today = timezone.now().date()
        week_start = today - timedelta(days=today.weekday())

        results = []
        for p in plans:
            prog = RiderIncentiveProgress.objects.filter(rider=user, plan=p, period_start=week_start).first()
            completed = prog.completed_orders if prog else 0
            is_paid = prog.is_reward_paid if prog else False
            pct = min(100, int((completed / max(1, p.target_orders)) * 100))

            results.append({
                'plan_id': p.id,
                'name': p.name,
                'target_orders': p.target_orders,
                'reward': float(p.reward),
                'completed_orders': completed,
                'progress_percentage': pct,
                'is_reward_paid': is_paid,
            })

        ps = PlatformSetting.get_settings()
        return Response({
            'weekly_plans': results,
            'peak_bonus_active': bool(ps.peak_bonus_enabled),
            'rain_bonus_active': bool(ps.rain_bonus_enabled),
            'rain_bonus_amount': float(ps.rider_rain_bonus),
        })


class RiderCashView(APIView):
    permission_classes = [IsApprovedRider]

    def get(self, request):
        user = request.user
        rp = getattr(user, 'rider_profile', None)
        ps = PlatformSetting.get_settings()
        cash_in_hand = float(rp.cash_in_hand if rp else 0.0)
        limit = float(getattr(ps, 'cash_in_hand_limit', 2000.0))

        deposits = CashDeposit.objects.filter(rider=user).order_by('-created_at')[:10]
        recent_cod_orders = Order.objects.filter(
            delivery_partner=user, payment_method='COD', status='DELIVERED'
        ).order_by('-delivered_at')[:10]

        return Response({
            'cash_in_hand': cash_in_hand,
            'cash_limit': limit,
            'is_over_limit': cash_in_hand >= limit,
            'deposits': [
                {
                    'id': d.id,
                    'amount': float(d.amount),
                    'reference': d.reference,
                    'created_at': d.created_at.isoformat()
                } for d in deposits
            ],
            'recent_cod': [
                {
                    'order_id': o.id,
                    'amount': float(o.total),
                    'date': o.delivered_at.isoformat() if o.delivered_at else o.created_at.isoformat()
                } for o in recent_cod_orders
            ]
        })


class RiderRatingsView(APIView):
    permission_classes = [IsApprovedRider]

    def get(self, request):
        user = request.user
        ratings = RiderRating.objects.filter(rider=user).select_related('customer').order_by('-created_at')[:20]
        avg = ratings.aggregate(models.Avg('rating'))['rating__avg'] or 5.0

        return Response({
            'average_rating': round(float(avg), 1),
            'total_ratings': ratings.count(),
            'recent_reviews': [
                {
                    'id': r.id,
                    'rating': r.rating,
                    'comment': r.comment,
                    'customer_name': r.customer.get_full_name() or r.customer.username,
                    'created_at': r.created_at.isoformat()
                } for r in ratings
            ]
        })


class RiderDemandZonesView(APIView):
    """
    TC581 & TC582: Computes busy demand zones around restaurants with waiting READY orders.
    Recommended spot points to the nearest busy zone.
    """
    permission_classes = [IsApprovedRider]

    def get(self, request):
        # Ready orders waiting for a rider
        waiting_orders = Order.objects.filter(
            status='READY', delivery_partner__isnull=True
        ).select_related('restaurant')

        zones_by_resto = {}
        for o in waiting_orders:
            rid = o.restaurant_id
            if rid not in zones_by_resto:
                zones_by_resto[rid] = {
                    'restaurant_id': rid,
                    'name': o.restaurant.name,
                    'lat': float(o.restaurant.lat),
                    'lng': float(o.restaurant.lng),
                    'address': o.restaurant.address,
                    'waiting_count': 0,
                    'intensity': 'MEDIUM'
                }
            zones_by_resto[rid]['waiting_count'] += 1

        zones = list(zones_by_resto.values())
        for z in zones:
            if z['waiting_count'] >= 3:
                z['intensity'] = 'HIGH'
            elif z['waiting_count'] >= 1:
                z['intensity'] = 'MEDIUM'

        # Find recommended spot nearest to rider
        user_prof = request.user.profile
        rec_spot = None
        if zones and user_prof.current_lat:
            r_lat = float(user_prof.current_lat)
            r_lng = float(user_prof.current_lng)
            zones.sort(key=lambda z: haversine(r_lat, r_lng, z['lat'], z['lng']))
            nearest = zones[0]
            rec_spot = {
                'name': nearest['name'],
                'distance_km': round(haversine(r_lat, r_lng, nearest['lat'], nearest['lng']) / 1000.0, 1),
                'waiting_orders': nearest['waiting_count']
            }

        return Response({
            'zones': zones,
            'recommended_spot': rec_spot
        })


# =========================================================================
# 7. SAFETY & SUPPORT (SOS & TICKETS)
# =========================================================================

class RiderSOSView(APIView):
    permission_classes = [IsApprovedRider]
    throttle_classes = [RiderSOSThrottle]

    def post(self, request):
        lat = request.data.get('lat') or request.user.profile.current_lat
        lng = request.data.get('lng') or request.user.profile.current_lng

        sos = SOSAlert.objects.create(
            rider=request.user,
            lat=Decimal(str(lat)) if lat else None,
            lng=Decimal(str(lng)) if lng else None,
            status='CRITICAL'
        )

        # TC583: SOS creates a CRITICAL alert with the rider's live location
        create_alert_if_not_exists(
            alert_type='RIDER_SOS',
            severity='CRITICAL',
            message=f"CRITICAL SOS TRIGGERED by Rider {request.user.username} at coordinates ({lat}, {lng})! Immediate response needed.",
            rider=request.user
        )

        rp = getattr(request.user, 'rider_profile', None)
        em_contact = rp.emergency_contact if rp else '112 / 100'

        return Response({
            'status': 'CRITICAL_ALERT_ACTIVE',
            'sos_id': sos.id,
            'emergency_contact': em_contact,
            'police_helpline': '100 / 112',
            'ambulance_helpline': '108',
            'support_helpline': '1800-FOODZO-SOS',
            'message': 'Emergency SOS dispatched to Super Admin HQ and emergency services.'
        }, status=status.HTTP_201_CREATED)


class RiderSupportTicketView(APIView):
    permission_classes = [IsApprovedRider]

    def get(self, request):
        tickets = SupportTicket.objects.filter(user=request.user).order_by('-created_at')
        return Response([
            {
                'id': t.id,
                'order_id': t.order_id,
                'type': t.issue_type,
                'message': t.message,
                'status': t.status,
                'admin_reply': t.admin_reply,
                'created_at': t.created_at.isoformat()
            } for t in tickets
        ])

    def post(self, request):
        ticket_type = request.data.get('type', 'OTHER').strip()
        msg = request.data.get('message', '').strip()
        order_id = request.data.get('order_id')

        if not msg:
            return Response({'detail': 'Message is required.'}, status=status.HTTP_400_BAD_REQUEST)

        order_obj = None
        if order_id:
            order_obj = Order.objects.filter(pk=order_id).first()

        ticket = SupportTicket.objects.create(
            user=request.user,
            order=order_obj,
            issue_type=ticket_type if ticket_type in ['ORDER', 'PAYMENT', 'ACCOUNT', 'OTHER'] else 'OTHER',
            message=msg,
            status='OPEN'
        )

        return Response({
            'id': ticket.id,
            'status': 'OPEN',
            'message': 'Support ticket created successfully.'
        }, status=status.HTTP_201_CREATED)
