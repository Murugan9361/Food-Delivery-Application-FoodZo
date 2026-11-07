from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from django.db import models
from .models import Order, DeliveryOffer, Notification, PlatformSetting
from .alert_engine import create_alert_if_not_exists
from .utils import haversine


def dispatch_order_wave(order, wave=1, exclude_rider_ids=None):
    """
    Auto-dispatch order to approved online delivery partners in waves.
    wave 1: nearest 3 riders (within 2-3km)
    wave 2: next nearest riders after 30 seconds
    wave 3: remaining online riders
    """
    if order.delivery_partner is not None:
        return {'status': 'ALREADY_ASSIGNED', 'offers_created': 0}

    ps = PlatformSetting.get_settings()

    # Cancel previous wave pending offers
    DeliveryOffer.objects.filter(order=order, status='PENDING').update(status='EXPIRED')

    # Find online approved riders only
    riders_qs = User.objects.filter(
        profile__role__in=['RIDER', 'DELIVERY'],
        profile__is_online=True,
    ).filter(
        models.Q(rider_profile__isnull=True) | models.Q(rider_profile__approval_status='APPROVED')
    ).exclude(
        deliveries__status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
    )

    if exclude_rider_ids:
        riders_qs = riders_qs.exclude(id__in=exclude_rider_ids)

    riders = list(riders_qs.select_related('profile', 'rider_profile'))

    if not riders:
        # Fallback to any online approved delivery partner
        fallback_qs = User.objects.filter(
            profile__role__in=['RIDER', 'DELIVERY'],
            profile__is_online=True,
        ).filter(
            models.Q(rider_profile__isnull=True) | models.Q(rider_profile__approval_status='APPROVED')
        )
        if exclude_rider_ids:
            fallback_qs = fallback_qs.exclude(id__in=exclude_rider_ids)
        riders = list(fallback_qs.select_related('profile', 'rider_profile'))

    if not riders:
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

    # Sort riders by proximity to restaurant
    resto_lat = float(order.restaurant.lat)
    resto_lng = float(order.restaurant.lng)

    def rider_distance(r):
        r_lat = float(r.profile.current_lat or resto_lat)
        r_lng = float(r.profile.current_lng or resto_lng)
        return haversine(r_lat, r_lng, resto_lat, resto_lng)

    riders.sort(key=rider_distance)

    # Select batch based on wave
    if wave == 1:
        target_riders = riders[:3]
    elif wave == 2:
        target_riders = riders[3:6] if len(riders) > 3 else riders[:3]
    else:
        target_riders = riders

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
