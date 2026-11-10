import math
from datetime import timedelta
from decimal import Decimal
from django.utils import timezone
from django.contrib.auth.models import User
from django.db import models
from .models import Order, RiderBoard, Notification, PlatformSetting, AdminAlert
from .utils import haversine


def get_masked_phone(phone):
    if not phone:
        return ""
    clean = str(phone).strip()
    if len(clean) >= 4:
        return f"{clean[:2]}{'*' * (len(clean) - 4)}{clean[-2:]}"
    return "****"


def evaluate_rider_eligibility(rider, order, dist_meters, active_orders_count, cash_limit):
    """
    Evaluates whether a rider is eligible for an order.
    Returns: (is_eligible, status_badge, ineligibility_reason, cash_warning)
    """
    profile = getattr(rider, 'profile', None)
    rp = getattr(rider, 'rider_profile', None)

    is_approved = (rp and rp.approval_status == 'APPROVED') or (profile and profile.role in ['RIDER', 'DELIVERY'])
    approval_status = rp.approval_status if rp else 'APPROVED'
    is_active = rider.is_active
    is_online = bool(profile and profile.is_online)
    last_loc = profile.last_location_time if profile else None
    cutoff_60s = timezone.now() - timedelta(seconds=60)
    is_gps_fresh = bool(last_loc and last_loc >= cutoff_60s)
    on_break = bool(rp and rp.availability_status == 'ON_BREAK')
    cash_in_hand = Decimal(str(rp.cash_in_hand if rp and rp.cash_in_hand else '0.00'))
    cash_warning = cash_in_hand >= cash_limit

    # Determine badge
    if not is_active or approval_status == 'SUSPENDED':
        badge = 'SUSPENDED'
    elif approval_status == 'PENDING':
        badge = 'PENDING'
    elif not is_online:
        badge = 'OFFLINE'
    elif on_break:
        badge = 'ON_BREAK'
    elif not is_gps_fresh:
        badge = 'STALE'
    elif active_orders_count > 0:
        badge = 'ONLINE-BUSY'
    else:
        badge = 'ONLINE-AVAILABLE'

    # Determine eligibility and reason
    if badge == 'SUSPENDED':
        return False, badge, 'Suspended', cash_warning
    if badge == 'PENDING':
        return False, badge, 'Pending approval', cash_warning
    if badge == 'OFFLINE':
        return False, badge, 'Offline', cash_warning
    if badge == 'ON_BREAK':
        return False, badge, 'On break', cash_warning
    if badge == 'STALE':
        return False, badge, 'GPS stale', cash_warning
    if active_orders_count >= 3:
        return False, badge, 'On another order', cash_warning
    if order.payment_method == 'COD' and cash_warning:
        return False, badge, 'Cash limit reached', cash_warning

    # Stacking check for 1-2 active orders
    if active_orders_count > 0:
        # Check stacking proximity
        from .dispatch import is_eligible_for_stacking
        if not is_eligible_for_stacking(rider, order):
            return False, badge, 'On another order', cash_warning

    return True, badge, None, cash_warning


def build_rider_board_data(order, scope='nearby', radius_km=5.0, around='restaurant', q=None, is_owner=False):
    """
    Builds the riders list for an order with bounding box prefiltering and haversine calculations.
    Returns: dict with order info, dispatch summary, and riders list sorted (eligible first, nearest first).
    """
    ps = PlatformSetting.get_settings()
    cash_limit = Decimal(str(getattr(ps, 'cash_in_hand_limit', 2000.00) or 2000.00))

    resto_lat = float(order.restaurant.lat)
    resto_lng = float(order.restaurant.lng)
    dest_lat = float(order.dest_lat) if order.dest_lat else resto_lat
    dest_lng = float(order.dest_lng) if order.dest_lng else resto_lng

    radius_m = float(radius_km) * 1000.0

    # Base rider query: prefetch and annotate to prevent N+1
    active_statuses = ['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
    riders_qs = User.objects.filter(
        profile__role__in=['RIDER', 'DELIVERY'],
        profile__is_deleted=False
    ).select_related('profile', 'rider_profile').prefetch_related(
        models.Prefetch(
            'deliveries',
            queryset=Order.objects.filter(status__in=active_statuses).select_related('restaurant'),
            to_attr='active_orders_list'
        )
    )

    if q:
        q_clean = str(q).strip()
        riders_qs = riders_qs.filter(
            models.Q(username__icontains=q_clean) |
            models.Q(profile__full_name__icontains=q_clean) |
            models.Q(rider_profile__vehicle_type__icontains=q_clean) |
            models.Q(rider_profile__vehicle_number__icontains=q_clean)
        )

    # If nearby scope, compute bounding box to prefilter in DB
    if scope == 'nearby':
        max_rad_deg = (radius_km * 1.5) / 111.0  # slight buffer for bounding box
        min_lat = min(resto_lat, dest_lat) - max_rad_deg
        max_lat = max(resto_lat, dest_lat) + max_rad_deg
        min_lng = min(resto_lng, dest_lng) - (max_rad_deg / max(0.1, math.cos(math.radians(resto_lat))))
        max_lng = max(resto_lng, dest_lng) + (max_rad_deg / max(0.1, math.cos(math.radians(resto_lat))))

        riders_qs = riders_qs.filter(
            profile__current_lat__gte=Decimal(str(min_lat)),
            profile__current_lat__lte=Decimal(str(max_lat)),
            profile__current_lng__gte=Decimal(str(min_lng)),
            profile__current_lng__lte=Decimal(str(max_lng)),
        )

    riders_list = list(riders_qs)

    # Active offers for this order to build live dispatch status strip
    offers = list(order.delivery_offers.select_related('rider').order_by('-created_at'))
    offer_by_rider = {o.rider_id: o for o in offers}

    dispatch_strip = {
        'total_offers': len(offers),
        'offered_count': sum(1 for o in offers if o.status == 'PENDING'),
        'accepted_rider_id': next((o.rider_id for o in offers if o.status == 'ACCEPTED'), None),
        'declined_count': sum(1 for o in offers if o.status == 'REJECTED'),
        'expired_count': sum(1 for o in offers if o.status == 'EXPIRED'),
    }

    results = []
    for rider in riders_list:
        prof = getattr(rider, 'profile', None)
        rp = getattr(rider, 'rider_profile', None)

        r_lat = float(prof.current_lat) if prof and prof.current_lat else resto_lat
        r_lng = float(prof.current_lng) if prof and prof.current_lng else resto_lng

        dist_resto = haversine(r_lat, r_lng, resto_lat, resto_lng)
        dist_cust = haversine(r_lat, r_lng, dest_lat, dest_lng)

        # Distance filter based on "around"
        ref_dist = dist_resto
        if around == 'customer':
            ref_dist = dist_cust
        elif around == 'both':
            ref_dist = min(dist_resto, dist_cust)

        if scope == 'nearby' and ref_dist > radius_m:
            continue

        active_orders = getattr(rider, 'active_orders_list', [])
        active_count = len(active_orders)

        is_eligible, badge, ineligibility_reason, cash_warning = evaluate_rider_eligibility(
            rider, order, dist_resto, active_count, cash_limit
        )

        eta_min = max(1, int(round((dist_resto / 1000.0) * 3)))
        raw_ar = getattr(rp, 'acceptance_rate', 100.0)
        acceptance_rate = float(raw_ar) if raw_ar is not None else 100.0
        rating = float(getattr(rp, 'rating', None) or getattr(prof, 'rating', None) or 5.0)

        offer_for_rider = offer_by_rider.get(rider.id)

        rider_row = {
            'id': rider.id,
            'name': (prof.full_name if prof and prof.full_name else rider.username) if not is_owner else (prof.full_name.split()[0] if prof and prof.full_name else rider.username),
            'photo_url': getattr(prof, 'photo_url', None) or getattr(rp, 'photo_url', '') or '',
            'rating': rating,
            'vehicle_type': rp.vehicle_type if rp else 'Bike',
            'status_badge': badge,
            'distance_to_restaurant_km': round(dist_resto / 1000.0, 2),
            'distance_to_customer_km': round(dist_cust / 1000.0, 2),
            'eta_minutes': eta_min,
            'is_eligible': is_eligible,
            'ineligibility_reason': ineligibility_reason,
            'active_orders_count': active_count,
            'acceptance_rate': acceptance_rate,
            'last_seen': prof.last_location_time.isoformat() if (prof and prof.last_location_time) else None,
            'cash_warning': cash_warning,
            'current_offer_status': offer_for_rider.status if offer_for_rider else None,
        }

        if not is_owner:
            # Super admin full fields
            rider_row['phone_masked'] = get_masked_phone(prof.phone if prof else '')
            rider_row['phone'] = prof.phone if prof else ''
            rider_row['vehicle_number'] = rp.vehicle_number if rp else ''
            rider_row['lat'] = float(r_lat)
            rider_row['lng'] = float(r_lng)
            rider_row['cash_in_hand'] = float(rp.cash_in_hand or 0) if rp else 0.0

        results.append(rider_row)

    # Sort: Eligible riders first, then by nearest distance to restaurant
    results.sort(key=lambda r: (not r['is_eligible'], r['distance_to_restaurant_km']))

    return {
        'order_id': order.id,
        'order_status': order.status,
        'assigned_rider_id': order.delivery_partner_id,
        'restaurant': {
            'id': order.restaurant_id,
            'name': order.restaurant.name,
            'lat': resto_lat,
            'lng': resto_lng,
            'address': order.restaurant.address,
        },
        'customer': {
            'lat': dest_lat,
            'lng': dest_lng,
            'address': order.address,
        },
        'dispatch_strip': dispatch_strip,
        'scope': scope,
        'radius_km': radius_km,
        'around': around,
        'riders_count': len(results),
        'eligible_count': sum(1 for r in results if r['is_eligible']),
        'riders': results,
    }


def create_or_update_rider_board(order):
    """
    Creates or updates the RiderBoard snapshot for an order and notifies superadmin & owner.
    """
    board_data = build_rider_board_data(order, scope='all', radius_km=15.0)
    rb, _ = RiderBoard.objects.update_or_create(
        order=order,
        defaults={'snapshot': board_data}
    )

    # Notify super admins
    sa_users = User.objects.filter(profile__role='SUPER_ADMIN', is_active=True)
    for sa in sa_users:
        Notification.objects.create(
            user=sa,
            title='New Order Placed - Riders Board Ready',
            body=f'Order #{order.id} from {order.restaurant.name} placed. Rider board snapshot is ready.',
            order=order
        )

    # Notify restaurant owner
    if order.restaurant and order.restaurant.owner:
        Notification.objects.create(
            user=order.restaurant.owner,
            title=f'New Order #{order.id}',
            body=f'New order #{order.id} placed at {order.restaurant.name}. Review available delivery partners.',
            order=order
        )

    return rb
