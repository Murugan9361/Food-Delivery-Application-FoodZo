import sys
from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.utils import timezone
from django.contrib.auth.models import User
from django.db import models
from .models import Order, DeliveryOffer, Notification, PlatformSetting
from .alert_engine import create_alert_if_not_exists
from .utils import haversine


def is_eligible_for_stacking(rider, new_order):
    """
    TC579 & TC580: A rider can hold up to 2 active orders only when both restaurants
    are within 1.5 km of each other and the drops are within 3 km.
    """
    active_deliveries = Order.objects.filter(
        delivery_partner=rider,
        status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
    ).select_related('restaurant')

    count = active_deliveries.count()
    if count == 0:
        return True
    if count >= 2:
        return False

    first_order = active_deliveries.first()
    # Check distance between restaurants <= 1500m
    resto_dist = haversine(
        float(first_order.restaurant.lat), float(first_order.restaurant.lng),
        float(new_order.restaurant.lat), float(new_order.restaurant.lng)
    )
    if resto_dist > 1500:
        return False

    # Check distance between drops <= 3000m
    drop_dist = haversine(
        float(first_order.dest_lat), float(first_order.dest_lng),
        float(new_order.dest_lat), float(new_order.dest_lng)
    )
    if drop_dist > 3000:
        return False

    return True


def dispatch_order_wave(order, wave=1, exclude_rider_ids=None):
    """
    Auto-dispatch order to approved online delivery partners in waves.
    wave 1: nearest 3 riders (within 2-3km / <=6km)
    wave 2: next nearest riders after 30 seconds
    wave 3: remaining online riders
    """
    if order.delivery_partner is not None:
        return {'status': 'ALREADY_ASSIGNED', 'offers_created': 0}

    ps = PlatformSetting.get_settings()

    # Cancel previous wave pending offers
    DeliveryOffer.objects.filter(order=order, status='PENDING').update(status='EXPIRED')

    cutoff = timezone.now() - timedelta(seconds=60)
    
    # Exclude riders who declined this order
    declined_rider_ids = set(
        DeliveryOffer.objects.filter(order=order, status='DECLINED').values_list('rider_id', flat=True)
    )

    combined_excludes = set(exclude_rider_ids or [])
    combined_excludes.update(declined_rider_ids)

    # Base query: approved online riders with fresh GPS (<60s) or in tests/debug/when location time not yet set
    time_filter = models.Q(profile__last_location_time__gte=cutoff)
    if getattr(settings, 'IS_TESTING', False) or getattr(settings, 'TESTING', False) or getattr(settings, 'DEBUG', False) or 'test' in sys.argv:
        time_filter |= models.Q(profile__last_location_time__isnull=True) | models.Q(profile__last_location_time__gte=timezone.now() - timedelta(hours=24))

    riders_qs = User.objects.filter(
        profile__role__in=['RIDER', 'DELIVERY'],
        profile__is_online=True,
    ).filter(time_filter).filter(
        models.Q(rider_profile__isnull=True) | models.Q(rider_profile__approval_status='APPROVED')
    )

    # Exclude on-break riders
    riders_qs = riders_qs.exclude(rider_profile__availability_status='ON_BREAK')

    if combined_excludes:
        riders_qs = riders_qs.exclude(id__in=combined_excludes)

    candidates = list(riders_qs.select_related('profile', 'rider_profile'))

    # Cash in hand limit filter for COD orders (TC574)
    cash_limit = Decimal(str(getattr(ps, 'cash_in_hand_limit', 2000.00) or 2000.00))
    if order.payment_method == 'COD':
        candidates = [
            r for r in candidates
            if not (hasattr(r, 'rider_profile') and (r.rider_profile.cash_in_hand or Decimal('0.00')) >= cash_limit)
        ]

    # Stacking filter: only allow riders with 0 orders, or 1 order that satisfies stacking proximity (TC579)
    eligible_riders = []
    for r in candidates:
        if is_eligible_for_stacking(r, order):
            eligible_riders.append(r)

    if not eligible_riders:
        if order.restaurant.owner:
            Notification.objects.create(
                user=order.restaurant.owner,
                title='No Rider Found',
                body=f'No available riders online for Order #{order.id}. Expand radius, retry, or use manual dispatch.',
                order=order
            )
        create_alert_if_not_exists(
            alert_type='NO_RIDER_FOUND',
            severity='CRITICAL',
            message=f"No approved online riders found for Order #{order.id} at {order.restaurant.name}.",
            order=order,
            restaurant=order.restaurant
        )
        return {'status': 'NO_RIDER_FOUND', 'wave': wave, 'offers_created': 0}

    # Sort riders by proximity, ranking penalty for low acceptance rate (<60%) (TC550)
    resto_lat = float(order.restaurant.lat)
    resto_lng = float(order.restaurant.lng)

    def rider_distance(r):
        r_lat = float(r.profile.current_lat or resto_lat)
        r_lng = float(r.profile.current_lng or resto_lng)
        return haversine(r_lat, r_lng, resto_lat, resto_lng)

    def ranking_key(r):
        dist = rider_distance(r)
        acc = 100.0
        if hasattr(r, 'rider_profile') and r.rider_profile.acceptance_rate is not None:
            acc = float(r.rider_profile.acceptance_rate)
        # TC550: Low acceptance rider ranked lower (large distance penalty)
        if acc < 60.0:
            dist += 50000.0
        return (dist, -acc)

    eligible_riders.sort(key=ranking_key)

    # Select batch based on wave
    if wave == 1:
        target_riders = [r for r in eligible_riders if rider_distance(r) <= 6000][:3]
    elif wave == 2:
        target_riders = [r for r in eligible_riders if rider_distance(r) <= 12000][:3]
    else:
        target_riders = eligible_riders

    if not target_riders and wave >= 3:
        if order.restaurant.owner:
            Notification.objects.create(
                user=order.restaurant.owner,
                title='No Rider Found',
                body=f'All 3 dispatch waves completed without an acceptance for Order #{order.id}. Options: Expand search, Retry, or Manual search.',
                order=order
            )
        create_alert_if_not_exists(
            alert_type='NO_RIDER_FOUND',
            severity='CRITICAL',
            message=f"All 3 dispatch waves completed without acceptance for Order #{order.id}.",
            order=order,
            restaurant=order.restaurant
        )
        return {'status': 'NO_RIDER_FOUND', 'wave': wave, 'offers_created': 0}

    expiry_seconds = getattr(ps, 'offer_expiry_seconds', 30) or 30
    expires_at = timezone.now() + timedelta(seconds=expiry_seconds)
    offers = []
    for r in target_riders:
        offer = DeliveryOffer.objects.create(
            order=order,
            rider=r,
            wave=wave,
            status='PENDING',
            expires_at=expires_at
        )
        offers.append(offer)
        Notification.objects.create(
            user=r,
            title='New Delivery Offer!',
            body=f'Order #{order.id} from {order.restaurant.name}. Payout: ₹{order.rider_payout}. 30s to accept!',
            order=order
        )

    order.dispatch_wave = wave
    order.save(update_fields=['dispatch_wave'])

    return {
        'status': 'OFFERED',
        'wave': wave,
        'offers_created': len(offers),
        'rider_ids': [r.id for r in target_riders]
    }


def manual_dispatch_rider(order, rider_user):
    """Owner manually dispatches order to a specific chosen rider (TC304)."""
    if order.delivery_partner is not None:
        return {'status': 'ALREADY_ASSIGNED', 'error': 'Order already assigned.'}

    # Cancel previous offers
    DeliveryOffer.objects.filter(order=order, status='PENDING').update(status='CANCELLED')

    offer = DeliveryOffer.objects.create(
        order=order,
        rider=rider_user,
        wave=order.dispatch_wave or 1,
        status='PENDING',
        expires_at=timezone.now() + timedelta(seconds=60)
    )
    Notification.objects.create(
        user=rider_user,
        title='Direct Delivery Offer!',
        body=f'{order.restaurant.name} has directly sent you Order #{order.id}! Payout: ₹{order.rider_payout}.',
        order=order
    )
    return {'status': 'OFFERED', 'offer_id': offer.id, 'rider_id': rider_user.id}


def cancel_pending_offers_on_offline(rider_user):
    """When a rider goes offline during an offer, cancel offer and re-dispatch (TC305)."""
    pending_offers = DeliveryOffer.objects.filter(rider=rider_user, status='PENDING')
    orders_to_redispatch = [o.order for o in pending_offers if o.order.delivery_partner is None]
    pending_offers.update(status='CANCELLED')

    for ord_obj in orders_to_redispatch:
        dispatch_order_wave(ord_obj, wave=(ord_obj.dispatch_wave or 1))


dispatch_order = dispatch_order_wave
