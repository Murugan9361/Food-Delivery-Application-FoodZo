from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from .models import AdminAlert, Order, Restaurant, RiderProfile


def create_alert_if_not_exists(alert_type, severity, message, order=None, restaurant=None, rider=None):
    """
    Idempotent alert creation: creates an alert only if no OPEN or ACKNOWLEDGED alert
    exists for the given (type, target).
    """
    qs = AdminAlert.objects.filter(
        type=alert_type,
        status__in=['OPEN', 'ACKNOWLEDGED']
    )
    if order is not None:
        qs = qs.filter(order=order)
    else:
        qs = qs.filter(order__isnull=True)

    if restaurant is not None:
        qs = qs.filter(restaurant=restaurant)
    else:
        qs = qs.filter(restaurant__isnull=True)

    if rider is not None:
        qs = qs.filter(rider=rider)
    else:
        qs = qs.filter(rider__isnull=True)

    if qs.exists():
        return qs.first(), False

    alert = AdminAlert.objects.create(
        type=alert_type,
        severity=severity,
        message=message,
        order=order,
        restaurant=restaurant,
        rider=rider,
        status='OPEN'
    )
    return alert, True


def evaluate_admin_alerts():
    """
    Scan the system for operational anomalies and raise deduplicated alerts.
    """
    now = timezone.now()
    created_count = 0

    # 1. STUCK_ORDER:
    # - PLACED unaccepted over 3 minutes
    stuck_placed = Order.objects.filter(
        status='PLACED',
        created_at__lt=now - timedelta(minutes=3)
    ).select_related('restaurant', 'user')
    for o in stuck_placed:
        minutes = int((now - o.created_at).total_seconds() / 60)
        _, created = create_alert_if_not_exists(
            alert_type='STUCK_ORDER',
            severity='CRITICAL',
            message=f"Order #{o.id} at {o.restaurant.name} has been unaccepted for {minutes}m.",
            order=o,
            restaurant=o.restaurant
        )
        if created:
            created_count += 1

    # - READY with no rider over 10 minutes
    stuck_ready = Order.objects.filter(
        status='READY',
        delivery_partner__isnull=True,
        updated_at__lt=now - timedelta(minutes=10)
    ).select_related('restaurant')
    for o in stuck_ready:
        minutes = int((now - o.updated_at).total_seconds() / 60)
        _, created = create_alert_if_not_exists(
            alert_type='STUCK_ORDER',
            severity='CRITICAL',
            message=f"Order #{o.id} at {o.restaurant.name} is READY with no delivery partner assigned for {minutes}m.",
            order=o,
            restaurant=o.restaurant
        )
        if created:
            created_count += 1

    # 2. NO_RIDER_FOUND:
    # dispatch finished all waves with no taker
    no_rider_orders = Order.objects.filter(
        status__in=['ACCEPTED', 'PREPARING', 'READY'],
        delivery_partner__isnull=True,
        dispatch_wave__gte=3
    ).select_related('restaurant')
    for o in no_rider_orders:
        _, created = create_alert_if_not_exists(
            alert_type='NO_RIDER_FOUND',
            severity='CRITICAL',
            message=f"Order #{o.id} completed all 3 dispatch waves without a rider acceptance.",
            order=o,
            restaurant=o.restaurant
        )
        if created:
            created_count += 1

    # 3. RIDER_OFFLINE_ACTIVE_ORDER:
    # rider offline, stale over 2 minutes, or suspended while holding active order
    active_deliveries = Order.objects.filter(
        status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY'],
        delivery_partner__isnull=False
    ).select_related('delivery_partner', 'delivery_partner__profile', 'restaurant')

    for o in active_deliveries:
        p = o.delivery_partner
        prof = getattr(p, 'profile', None)
        rider_prof = getattr(p, 'rider_profile', None)

        is_offline = prof and not prof.is_online
        is_suspended = rider_prof and rider_prof.approval_status == 'SUSPENDED'
        is_stale = prof and prof.last_location_time and (now - prof.last_location_time) > timedelta(minutes=2)

        if is_offline or is_suspended or is_stale:
            reason = []
            if is_offline:
                reason.append("went offline")
            if is_suspended:
                reason.append("is suspended")
            if is_stale:
                reason.append("location stale >2m")
            reasons_str = ", ".join(reason)

            _, created = create_alert_if_not_exists(
                alert_type='RIDER_OFFLINE_ACTIVE_ORDER',
                severity='CRITICAL',
                message=f"Rider {p.username} holds active Order #{o.id} but {reasons_str}.",
                order=o,
                rider=p
            )
            if created:
                created_count += 1

    # 4. RESTAURANT_NOT_ACCEPTING:
    # order waiting while store is closed or paused
    paused_orders = Order.objects.filter(
        status='PLACED',
        restaurant__is_accepting_orders=False
    ).select_related('restaurant')
    for o in paused_orders:
        _, created = create_alert_if_not_exists(
            alert_type='RESTAURANT_NOT_ACCEPTING',
            severity='WARN',
            message=f"Order #{o.id} is waiting at {o.restaurant.name}, which is currently paused.",
            order=o,
            restaurant=o.restaurant
        )
        if created:
            created_count += 1

    # 5. ORDER_DELAYED:
    # current time is past estimated_minutes + 10 minutes
    active_delayed = Order.objects.filter(
        status__in=['PLACED', 'ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
    ).select_related('restaurant')
    for o in active_delayed:
        est_threshold = o.created_at + timedelta(minutes=o.estimated_minutes + 10)
        if now > est_threshold:
            overdue_mins = int((now - est_threshold).total_seconds() / 60)
            _, created = create_alert_if_not_exists(
                alert_type='ORDER_DELAYED',
                severity='WARN',
                message=f"Order #{o.id} is delayed by {overdue_mins}m beyond total ETA ({o.estimated_minutes}m).",
                order=o,
                restaurant=o.restaurant
            )
            if created:
                created_count += 1

    # 6. RESTAURANT_PENDING:
    pending_restaurants = Restaurant.objects.filter(approval_status='PENDING')
    for r in pending_restaurants:
        _, created = create_alert_if_not_exists(
            alert_type='RESTAURANT_PENDING',
            severity='INFO',
            message=f"New restaurant '{r.name}' is waiting for compliance approval.",
            restaurant=r
        )
        if created:
            created_count += 1

    # 7. RIDER_PENDING:
    pending_riders = RiderProfile.objects.filter(approval_status='PENDING').select_related('user')
    for rp in pending_riders:
        _, created = create_alert_if_not_exists(
            alert_type='RIDER_PENDING',
            severity='INFO',
            message=f"Delivery partner {rp.user.username} is waiting for onboarding verification.",
            rider=rp.user
        )
        if created:
            created_count += 1

    return created_count
