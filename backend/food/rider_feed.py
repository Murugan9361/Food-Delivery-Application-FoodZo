import math
from datetime import datetime, timedelta
from decimal import Decimal
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.core.cache import cache
from django.db import transaction

from food.models import (
    Order, RiderProfile, RiderOrderView, RiderOrderSkip, DeliveryOffer,
    PlatformSetting
)
from food.views.rider_views import haversine, calculate_rider_earning_components


def check_rider_eligibility(rider_user):
    """
    Eligible rider = APPROVED, ONLINE_AVAILABLE (not offline, break, suspended or pending),
    GPS fresh (heartbeat under 60 s), under active order limit.
    Returns (is_eligible, reason_code, reason_message)
    """
    # Role check
    if not hasattr(rider_user, 'profile') or rider_user.profile.role not in ['RIDER', 'DELIVERY']:
        return False, 'NOT_A_RIDER', 'User is not a delivery rider.'

    rp = getattr(rider_user, 'rider_profile', None)
    if not rp:
        return False, 'NO_RIDER_PROFILE', 'Rider profile does not exist.'

    # Approved status
    if rp.approval_status != 'APPROVED':
        return False, 'NOT_APPROVED', f'Rider account status is {rp.approval_status}.'

    # Online status
    if not rider_user.profile.is_online:
        return False, 'OFFLINE', 'Rider is currently offline.'

    # Availability status
    if rp.availability_status == 'ON_BREAK':
        return False, 'ON_BREAK', 'Rider is currently on break.'
    if rp.availability_status == 'SUSPENDED':
        return False, 'SUSPENDED', 'Rider is suspended.'
    if rp.availability_status != 'ONLINE_AVAILABLE':
        return False, 'NOT_AVAILABLE', f'Rider availability is {rp.availability_status}.'

    # Fresh GPS check (heartbeat <= 60 seconds)
    last_time = rider_user.profile.last_location_time
    if not last_time:
        return False, 'STALE_GPS', 'GPS location is missing. Please enable location.'
    now = timezone.now()
    if (now - last_time).total_seconds() > 60:
        return False, 'STALE_GPS', 'GPS location is stale (over 60 seconds old). Please refresh location.'

    # Active order limit check (max 1 active order)
    active_count = Order.objects.filter(
        delivery_partner=rider_user,
        status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
    ).count()
    if active_count >= 1:
        return False, 'AT_ORDER_LIMIT', 'Rider currently has an active order.'

    return True, 'ELIGIBLE', 'Rider is eligible for incoming orders.'


def get_eligible_incoming_orders(rider_user, updated_after=None, record_views=True):
    """
    Fetches orders eligible for the rider's incoming live feed:
    - Status: PLACED, ACCEPTED, PREPARING, READY
    - Unassigned (delivery_partner is null)
    - Within RIDER_FEED_RADIUS_KM
    - Under cash-in-hand limit for COD
    - Not skipped by this rider
    - Sorted nearest first
    """
    is_eligible, code, message = check_rider_eligibility(rider_user)
    if not is_eligible:
        return {
            'is_eligible': False,
            'reason_code': code,
            'reason_message': message,
            'orders': [],
            'removed': [],
            'newly_seen_ids': [],
            'has_new_orders': False,
            'total_eligible_count': 0
        }

    now = timezone.now()
    ps = PlatformSetting.objects.first() or PlatformSetting.get_settings()
    feed_radius_km = float(getattr(ps, 'rider_feed_radius_km', 5.0) or 5.0)
    cash_limit = float(getattr(ps, 'cash_in_hand_limit', 2000.0) or 2000.0)

    rp = getattr(rider_user, 'rider_profile', None)
    rider_cash = float(getattr(rp, 'cash_in_hand', 0.0) or 0.0)

    r_lat = float(rider_user.profile.current_lat or 0.0)
    r_lng = float(rider_user.profile.current_lng or 0.0)

    # Candidate orders
    candidate_qs = Order.objects.filter(
        delivery_partner__isnull=True,
        status__in=['PLACED', 'ACCEPTED', 'PREPARING', 'READY']
    ).exclude(
        status__in=['CANCELLED', 'REJECTED']
    ).exclude(
        rider_skips__rider=rider_user
    ).select_related(
        'restaurant', 'user'
    ).prefetch_related(
        'items'
    )

    all_eligible = []
    current_eligible_ids = set()
    newly_seen_ids = []

    # First pass: identify eligible candidates by distance & COD
    filtered_orders = []
    for o in candidate_qs:
        rest = o.restaurant
        rest_lat = float(rest.lat or 0.0)
        rest_lng = float(rest.lng or 0.0)

        pickup_dist = round(haversine(r_lat, r_lng, rest_lat, rest_lng) / 1000.0, 1)
        if pickup_dist > feed_radius_km:
            continue

        if o.payment_method == 'COD':
            order_total = float(o.total or 0.0)
            if rider_cash >= cash_limit or (rider_cash + order_total) > cash_limit:
                continue

        current_eligible_ids.add(o.id)
        filtered_orders.append((o, pickup_dist, rest, rest_lat, rest_lng))

    # Bulk view tracking
    if record_views and current_eligible_ids:
        existing_view_ids = set(RiderOrderView.objects.filter(
            rider=rider_user, order_id__in=current_eligible_ids
        ).values_list('order_id', flat=True))
        to_create_ids = [oid for oid in current_eligible_ids if oid not in existing_view_ids]
        if to_create_ids:
            RiderOrderView.objects.bulk_create([
                RiderOrderView(order_id=oid, rider=rider_user, first_seen_at=now)
                for oid in to_create_ids
            ], ignore_conflicts=True)
            newly_seen_ids = to_create_ids

    # Bulk pending offers lookup
    active_offer_order_ids = set()
    if current_eligible_ids:
        active_offer_order_ids = set(DeliveryOffer.objects.filter(
            order_id__in=current_eligible_ids,
            rider=rider_user,
            status='PENDING',
            expires_at__gt=now
        ).values_list('order_id', flat=True))

    for o, pickup_dist, rest, rest_lat, rest_lng in filtered_orders:
        # Drop distance
        dest_lat = float(o.dest_lat or rest_lat)
        dest_lng = float(o.dest_lng or rest_lng)
        drop_dist = round(haversine(rest_lat, rest_lng, dest_lat, dest_lng) / 1000.0, 1)

        # Masked drop area (privacy: NEVER exact address, name or phone)
        parts = [p.strip() for p in o.address.split(',') if p.strip()]
        non_num_parts = [p for p in parts if not p.isdigit() and len(p) > 2]
        if len(non_num_parts) >= 2:
            area_name = f"{non_num_parts[1]}"
        elif non_num_parts:
            area_name = non_num_parts[0]
        else:
            area_name = parts[0] if parts else 'Local Area'

        # Earning calculation (pass cached setting)
        comp = calculate_rider_earning_components(o, setting=ps)
        estimated_payout = float(comp['total'])

        # Stage mapping
        if o.status == 'PLACED':
            stage = 'WAITING_FOR_RESTAURANT'
            can_accept = False
        elif o.status == 'ACCEPTED':
            stage = 'ACCEPTED'
            can_accept = True
        elif o.status == 'PREPARING':
            stage = 'PREPARING'
            can_accept = True
        elif o.status == 'READY':
            stage = 'READY'
            can_accept = True
        else:
            stage = o.status
            can_accept = False

        # Ready in minutes
        ready_in_minutes = None
        if o.status == 'READY':
            ready_in_minutes = 0
        elif o.status in ['ACCEPTED', 'PREPARING']:
            prep = getattr(o, 'prep_time_min', None) or rest.prep_time_min or 15
            ref_time = o.accepted_at or o.created_at
            elapsed = int((now - ref_time).total_seconds() / 60)
            ready_in_minutes = max(0, prep - elapsed)

        # Short code
        short_code = f"FDZ-{o.id:04d}"

        # ETA to pickup in minutes
        pickup_eta_mins = max(1, int(pickup_dist * 3))

        has_direct_offer = (o.id in active_offer_order_ids)

        all_eligible.append({
            'order_id': o.id,
            'id': o.id,
            'short_code': short_code,
            'restaurant_name': rest.name,
            'restaurant_logo': getattr(rest, 'image_url', '') or getattr(rest, 'banner_url', '') or '',
            'restaurant_address': rest.address,
            'restaurant_area': rest.address.split(',')[0].strip() if ',' in rest.address else rest.address[:20],
            'pickup_distance_km': pickup_dist,
            'pickup_eta_minutes': pickup_eta_mins,
            'drop_distance_km': drop_dist,
            'drop_area': area_name,
            'estimated_payout': estimated_payout,
            'base_fare': float(comp['base_fare']),
            'distance_fare': float(comp['distance_fare']),
            'items_count': o.items.count() if hasattr(o, 'items') else 1,
            'payment_type': o.payment_method,
            'is_cod': o.payment_method == 'COD',
            'cod_cash_amount': float(o.total) if o.payment_method == 'COD' else 0.0,
            'order_status': stage,
            'stage': stage,
            'ready_in_minutes': ready_in_minutes,
            'can_accept': can_accept,
            'has_direct_offer': has_direct_offer,
            'placed_at': o.created_at.isoformat(),
            'updated_at': o.updated_at.isoformat() if o.updated_at else o.created_at.isoformat(),
            '_updated_at_dt': o.updated_at or o.created_at
        })

    # Sort nearest first
    all_eligible.sort(key=lambda x: x['pickup_distance_km'])

    # Calculate removed orders (orders seen previously by this rider that are no longer eligible)
    previously_seen_ids = set(
        RiderOrderView.objects.filter(rider=rider_user).values_list('order_id', flat=True)
    )
    removed_ids = list(previously_seen_ids - current_eligible_ids)

    # If updated_after is specified, return only changed orders
    result_orders = all_eligible
    if updated_after:
        parsed_dt = parse_datetime(updated_after)
        if parsed_dt:
            if timezone.is_naive(parsed_dt):
                parsed_dt = timezone.make_aware(parsed_dt)
            result_orders = [o for o in all_eligible if o['_updated_at_dt'] > parsed_dt]

    # Clean internal datetime field before returning
    for o in result_orders:
        o.pop('_updated_at_dt', None)

    return {
        'is_eligible': True,
        'reason_code': 'OK',
        'reason_message': 'Feed loaded successfully.',
        'orders': result_orders,
        'removed': removed_ids,
        'newly_seen_ids': newly_seen_ids,
        'has_new_orders': bool(newly_seen_ids),
        'total_eligible_count': len(all_eligible)
    }
