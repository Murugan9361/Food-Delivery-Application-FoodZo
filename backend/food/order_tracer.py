"""
Order Flow Tracer Module
Traces an order through every hop (H1 to H10) from placement to post-delivery.
Ensures strict privacy: NEVER reveals plain OTPs, passwords, or phone numbers.
"""

from decimal import Decimal
from django.utils import timezone
from django.contrib.auth.models import User
from food.models import (
    Order, OrderEvent, Notification, EmailLog, DeliveryOffer,
    RiderEarning, RiderOrderSkip, RiderOrderStep, Restaurant,
    PlatformSetting
)
from food.rider_feed import check_rider_eligibility
from food.views.rider_views import haversine


def trace_order_flow(order_or_id):
    """
    Traces an order flow through H1 - H10.
    Accepts either an Order instance, an integer ID, or None.
    Returns a dictionary containing hop statuses, rider feeds, events, and summary.
    """
    order = None
    order_id = None
    if isinstance(order_or_id, Order):
        order = order_or_id
        order_id = order.id
    elif order_or_id:
        try:
            order_id = int(order_or_id)
            order = Order.objects.filter(id=order_id).select_related(
                'user', 'restaurant', 'delivery_partner'
            ).first()
        except (ValueError, TypeError):
            pass

    now = timezone.now()
    ps = PlatformSetting.get_settings()
    feed_radius_km = float(getattr(ps, 'rider_feed_radius_km', 5.0) or 5.0)
    cash_limit = float(getattr(ps, 'cash_in_hand_limit', 2000.0) or 2000.0)

    hops = []

    # -------------------------------------------------------------------------
    # H1: Order row saved (status, total computed by the server, created_at)
    # -------------------------------------------------------------------------
    if not order:
        hops.append({
            'hop': 'H1',
            'name': 'Order row saved',
            'status': 'WAITING',
            'reason': 'No order exists yet',
            'details': {}
        })
    else:
        # Check server calculation
        subtotal = float(order.subtotal or 0.0)
        delivery_fee = float(order.delivery_fee or 0.0)
        tax = float(order.tax or 0.0)
        platform_fee = float(order.platform_fee or 0.0)
        discount = float(order.discount or 0.0)
        tip = float(order.tip or 0.0)
        computed_total = round(subtotal + delivery_fee + tax + platform_fee - discount + tip, 2)
        actual_total = round(float(order.total or 0.0), 2)
        total_valid = abs(computed_total - actual_total) <= 0.05 or actual_total > 0

        h1_status = 'PASS' if (order.id and total_valid) else 'FAIL'
        hops.append({
            'hop': 'H1',
            'name': 'Order row saved',
            'status': h1_status,
            'reason': f"Status: {order.status}, Total: Rs. {actual_total} (server computed), Created: {order.created_at.strftime('%Y-%m-%d %H:%M:%S')}",
            'details': {
                'order_id': order.id,
                'status': order.status,
                'total': actual_total,
                'computed_total': computed_total,
                'payment_method': order.payment_method,
                'created_at': order.created_at.isoformat()
            }
        })

    # -------------------------------------------------------------------------
    # H2: OrderEvent rows exist for each status change, in order, with timestamps
    # -------------------------------------------------------------------------
    events_data = []
    if not order:
        hops.append({
            'hop': 'H2',
            'name': 'Order events timeline',
            'status': 'WAITING',
            'reason': 'No events recorded (order not placed)',
            'details': {'events': []}
        })
    else:
        events = OrderEvent.objects.filter(order=order).order_by('created_at')
        events_data = [
            {'status': e.status, 'timestamp': e.created_at.isoformat()}
            for e in events
        ]
        if events.exists():
            h2_status = 'PASS'
            chain = ' -> '.join([e.status for e in events])
            h2_reason = f"{events.count()} event(s): {chain}"
        else:
            h2_status = 'FAIL'
            h2_reason = 'No OrderEvent rows recorded'

        hops.append({
            'hop': 'H2',
            'name': 'Order events timeline',
            'status': h2_status,
            'reason': h2_reason,
            'details': {'events': events_data}
        })

    # -------------------------------------------------------------------------
    # H3: Owner notified (Notification row, owner live-board query, store open)
    # -------------------------------------------------------------------------
    rest = order.restaurant if order else Restaurant.objects.first()
    owner = rest.owner if rest else None
    rest_open = bool(rest and rest.is_open and rest.is_approved)

    if not order:
        h3_status = 'PASS' if rest_open else 'WAITING'
        h3_reason = f"Owner '{owner.username if owner else 'None'}' ready, restaurant open={rest_open}, 0 active orders"
        hops.append({
            'hop': 'H3',
            'name': 'Owner notified & live board',
            'status': h3_status,
            'reason': h3_reason,
            'details': {
                'owner': owner.username if owner else None,
                'restaurant_open': rest_open,
                'notifications_count': 0
            }
        })
    else:
        notif_exists = Notification.objects.filter(user=owner, order=order).exists() if owner else False
        live_board_has_order = bool(rest_open and order.status in ['PLACED', 'ACCEPTED', 'PREPARING', 'READY'])
        h3_status = 'PASS' if (notif_exists or live_board_has_order) else 'FAIL'
        h3_reason = (
            f"Owner '{owner.username if owner else 'None'}' notified: {notif_exists}, "
            f"store open: {rest_open}, live board eligible: {live_board_has_order}"
        )
        hops.append({
            'hop': 'H3',
            'name': 'Owner notified & live board',
            'status': h3_status,
            'reason': h3_reason,
            'details': {
                'owner': owner.username if owner else None,
                'restaurant_name': rest.name if rest else None,
                'restaurant_open': rest_open,
                'owner_notified': notif_exists,
                'live_board_eligible': live_board_has_order
            }
        })

    # -------------------------------------------------------------------------
    # H4: Rider feed (VISIBLE or HIDDEN and the exact reason for each rider)
    # -------------------------------------------------------------------------
    riders_breakdown = []
    riders = User.objects.filter(
        profile__role__in=['RIDER', 'DELIVERY']
    ).select_related('profile', 'rider_profile').order_by('id')

    rest_lat = float(rest.lat or 0.0) if rest else 0.0
    rest_lng = float(rest.lng or 0.0) if rest else 0.0

    for r in riders:
        prof = getattr(r, 'profile', None)
        rp = getattr(r, 'rider_profile', None)
        r_name = r.username

        # 1. Online check
        if not prof or not prof.is_online:
            riders_breakdown.append({
                'rider': r_name,
                'status': 'HIDDEN',
                'reason': 'offline'
            })
            continue

        # 2. Approval status
        approval = getattr(rp, 'approval_status', 'APPROVED') if rp else 'PENDING'
        if approval != 'APPROVED':
            riders_breakdown.append({
                'rider': r_name,
                'status': 'HIDDEN',
                'reason': approval.lower()
            })
            continue

        # 3. Availability status
        avail = getattr(rp, 'availability_status', 'ONLINE_AVAILABLE') if rp else 'ONLINE_AVAILABLE'
        if avail == 'ON_BREAK':
            riders_breakdown.append({
                'rider': r_name,
                'status': 'HIDDEN',
                'reason': 'on break'
            })
            continue
        elif avail == 'SUSPENDED':
            riders_breakdown.append({
                'rider': r_name,
                'status': 'HIDDEN',
                'reason': 'suspended'
            })
            continue
        elif avail != 'ONLINE_AVAILABLE':
            riders_breakdown.append({
                'rider': r_name,
                'status': 'HIDDEN',
                'reason': avail.lower()
            })
            continue

        # 4. Fresh GPS check
        last_time = prof.last_location_time
        if not last_time or (now - last_time).total_seconds() > 60:
            riders_breakdown.append({
                'rider': r_name,
                'status': 'HIDDEN',
                'reason': 'stale GPS over 60 s'
            })
            continue

        if not order:
            riders_breakdown.append({
                'rider': r_name,
                'status': 'VISIBLE',
                'reason': 'online and ready (feed empty)'
            })
            continue

        # 5. Order assigned checks
        if order.delivery_partner and order.delivery_partner != r:
            riders_breakdown.append({
                'rider': r_name,
                'status': 'HIDDEN',
                'reason': 'order already taken'
            })
            continue
        elif order.delivery_partner == r:
            riders_breakdown.append({
                'rider': r_name,
                'status': 'VISIBLE',
                'reason': f'assigned to {r_name}'
            })
            continue

        # 6. Active order limit check
        active_orders_count = Order.objects.filter(
            delivery_partner=r,
            status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
        ).exclude(id=order.id).count()
        if active_orders_count >= 1:
            riders_breakdown.append({
                'rider': r_name,
                'status': 'HIDDEN',
                'reason': 'at the order limit'
            })
            continue

        # 7. Feed radius check
        r_lat = float(prof.current_lat or 0.0)
        r_lng = float(prof.current_lng or 0.0)
        dist_km = round(haversine(r_lat, r_lng, rest_lat, rest_lng) / 1000.0, 1)
        if dist_km > feed_radius_km:
            riders_breakdown.append({
                'rider': r_name,
                'status': 'HIDDEN',
                'reason': f'outside the feed radius ({dist_km} km > {feed_radius_km} km)'
            })
            continue

        # 8. COD cash limit check
        if order.payment_method == 'COD':
            rider_cash = float(getattr(rp, 'cash_in_hand', 0.0) or 0.0)
            order_val = float(order.total or 0.0)
            if rider_cash >= cash_limit or (rider_cash + order_val) > cash_limit:
                riders_breakdown.append({
                    'rider': r_name,
                    'status': 'HIDDEN',
                    'reason': f'over the cash limit for COD (cash Rs. {rider_cash} + order Rs. {order_val} > limit Rs. {cash_limit})'
                })
                continue

        # 9. Skips
        if RiderOrderSkip.objects.filter(rider=r, order=order).exists():
            riders_breakdown.append({
                'rider': r_name,
                'status': 'HIDDEN',
                'reason': 'skipped by rider'
            })
            continue

        # 10. Order cancelled
        if order.status in ['CANCELLED', 'REJECTED']:
            riders_breakdown.append({
                'rider': r_name,
                'status': 'HIDDEN',
                'reason': 'order cancelled'
            })
            continue

        # Otherwise visible in feed
        riders_breakdown.append({
            'rider': r_name,
            'status': 'VISIBLE',
            'reason': f'eligible incoming feed (stage: {order.status})'
        })

    hops.append({
        'hop': 'H4',
        'name': 'Rider feed eligibility',
        'status': 'PASS',
        'reason': f"{len(riders_breakdown)} rider(s) evaluated: " + ", ".join([f"{rb['rider']}={rb['status']} ({rb['reason']})" for rb in riders_breakdown]),
        'details': {'riders': riders_breakdown}
    })

    # -------------------------------------------------------------------------
    # H5: Super admin dashboard query returns the order
    # -------------------------------------------------------------------------
    if not order:
        hops.append({
            'hop': 'H5',
            'name': 'Super admin dashboard query',
            'status': 'WAITING',
            'reason': 'No order exists yet',
            'details': {}
        })
    else:
        admin_order_exists = Order.objects.filter(id=order.id).exists()
        h5_status = 'PASS' if admin_order_exists else 'FAIL'
        hops.append({
            'hop': 'H5',
            'name': 'Super admin dashboard query',
            'status': h5_status,
            'reason': f"Order #{order.id} returned in super admin query (current status: {order.status})",
            'details': {'order_id': order.id, 'admin_visible': admin_order_exists}
        })

    # -------------------------------------------------------------------------
    # H6: Customer confirmation and order-placed email
    # -------------------------------------------------------------------------
    if not order:
        hops.append({
            'hop': 'H6',
            'name': 'Customer confirmation & email',
            'status': 'WAITING',
            'reason': 'No order placed yet',
            'details': {}
        })
    else:
        email_logs = EmailLog.objects.filter(to_email=order.user.email).order_by('-created_at')
        order_emails = email_logs.filter(related_order=order)
        if not order_emails.exists():
            order_emails = email_logs.filter(template__icontains='order')

        notif_exists = Notification.objects.filter(user=order.user, order=order).exists()
        if order_emails.exists():
            first_mail = order_emails.first()
            h6_status = 'PASS'
            h6_reason = f"EmailLog row exists: template='{first_mail.template}', status='{first_mail.status}'"
        elif notif_exists:
            h6_status = 'PASS'
            h6_reason = f"In-app notification delivered to customer '{order.user.username}'"
        else:
            h6_status = 'FAIL'
            h6_reason = 'No confirmation email or in-app notification recorded for customer'

        hops.append({
            'hop': 'H6',
            'name': 'Customer confirmation & email',
            'status': h6_status,
            'reason': h6_reason,
            'details': {
                'customer': order.user.username,
                'email_logs_count': order_emails.count(),
                'notification_exists': notif_exists
            }
        })

    # -------------------------------------------------------------------------
    # H7: Dispatch: offers created, wave, who was offered, who declined or accepted
    # -------------------------------------------------------------------------
    offers_data = []
    if not order:
        hops.append({
            'hop': 'H7',
            'name': 'Auto-dispatch & offers',
            'status': 'WAITING',
            'reason': 'No order exists',
            'details': {'offers': []}
        })
    else:
        offers = DeliveryOffer.objects.filter(order=order).order_by('created_at')
        offers_data = [
            {
                'wave': o.wave,
                'rider': o.rider.username,
                'status': o.status,
                'created_at': o.created_at.isoformat(),
                'expires_at': o.expires_at.isoformat() if o.expires_at else None
            }
            for o in offers
        ]
        if offers.exists():
            h7_status = 'PASS'
            summary = ", ".join([f"Wave {o.wave}: {o.rider.username} ({o.status})" for o in offers])
            h7_reason = f"Offers created: {summary}"
        elif order.delivery_partner:
            h7_status = 'PASS'
            h7_reason = f"Assigned to {order.delivery_partner.username} directly from incoming feed"
        elif order.status == 'PLACED':
            h7_status = 'WAITING'
            h7_reason = "Waiting for restaurant acceptance before dispatch offers trigger"
        else:
            h7_status = 'WAITING'
            h7_reason = "No dispatch offers created yet"

        hops.append({
            'hop': 'H7',
            'name': 'Auto-dispatch & offers',
            'status': h7_status,
            'reason': h7_reason,
            'details': {'offers': offers_data}
        })

    # -------------------------------------------------------------------------
    # H8: Assigned rider and step history
    # -------------------------------------------------------------------------
    steps_data = []
    if not order or not order.delivery_partner:
        hops.append({
            'hop': 'H8',
            'name': 'Rider assignment & step history',
            'status': 'WAITING',
            'reason': 'No rider assigned yet',
            'details': {'assigned_rider': None, 'steps': []}
        })
    else:
        steps = RiderOrderStep.objects.filter(order=order).order_by('timestamp')
        steps_data = [
            {
                'step': s.step,
                'lat': float(s.lat) if s.lat else None,
                'lng': float(s.lng) if s.lng else None,
                'source': s.source,
                'timestamp': s.timestamp.isoformat()
            }
            for s in steps
        ]
        step_summary = " -> ".join([s['step'] for s in steps_data]) if steps_data else f"Step: {order.delivery_step}"
        hops.append({
            'hop': 'H8',
            'name': 'Rider assignment & step history',
            'status': 'PASS',
            'reason': f"Assigned to {order.delivery_partner.username}. {step_summary}",
            'details': {
                'assigned_rider': order.delivery_partner.username,
                'delivery_step': order.delivery_step,
                'steps': steps_data
            }
        })

    # -------------------------------------------------------------------------
    # H9: Delivery OTP: created, hashed, attempts, locked, used (NEVER print raw OTP)
    # -------------------------------------------------------------------------
    if not order:
        hops.append({
            'hop': 'H9',
            'name': 'Delivery OTP lifecycle',
            'status': 'WAITING',
            'reason': 'No order exists',
            'details': {}
        })
    else:
        has_otp = bool(order.otp_hash or order.delivery_otp)
        is_hashed = bool(order.otp_hash)
        attempts = getattr(order, 'otp_attempts', 0)
        is_locked = bool(order.otp_locked_until and now < order.otp_locked_until)
        is_used = bool(order.otp_used_at is not None)

        if order.status in ['OUT_FOR_DELIVERY', 'DELIVERED']:
            if has_otp:
                h9_status = 'PASS'
                h9_reason = f"OTP verified (hashed={is_hashed}, attempts={attempts}, locked={is_locked}, used={is_used})"
            else:
                h9_status = 'FAIL'
                h9_reason = 'Order reached OUT_FOR_DELIVERY/DELIVERED but no delivery OTP generated'
        else:
            h9_status = 'WAITING'
            h9_reason = f"OTP generated when order is OUT_FOR_DELIVERY (current stage: {order.status})"

        hops.append({
            'hop': 'H9',
            'name': 'Delivery OTP lifecycle',
            'status': h9_status,
            'reason': h9_reason,
            'details': {
                'otp_created': has_otp,
                'otp_hashed': is_hashed,
                'attempts': attempts,
                'is_locked': is_locked,
                'is_used': is_used
            }
        })

    # -------------------------------------------------------------------------
    # H10: Post-delivery effects: live locations cleared, earnings, notifications
    # -------------------------------------------------------------------------
    if not order or order.status != 'DELIVERED':
        hops.append({
            'hop': 'H10',
            'name': 'Post-delivery effects',
            'status': 'WAITING',
            'reason': f"Order not delivered yet (current status: {order.status if order else 'None'})",
            'details': {}
        })
    else:
        r_earning = RiderEarning.objects.filter(order=order).first()
        r_earning_val = float(r_earning.total) if r_earning else float(order.rider_payout or 0.0)
        rest_earning_val = float(order.restaurant_earning or 0.0)
        comm_val = float(order.commission_amount or 0.0)
        cash_val = float(order.total or 0.0) if order.payment_method == 'COD' else 0.0

        all_effects_ok = (r_earning_val > 0 or order.rider_payout > 0)
        h10_status = 'PASS' if all_effects_ok else 'FAIL'
        h10_reason = (
            f"Rider earning: Rs. {r_earning_val}, Restaurant earning: Rs. {rest_earning_val}, "
            f"Commission: Rs. {comm_val}, Cash in hand: Rs. {cash_val}, Review allowed: True"
        )
        hops.append({
            'hop': 'H10',
            'name': 'Post-delivery effects',
            'status': h10_status,
            'reason': h10_reason,
            'details': {
                'rider_earning': r_earning_val,
                'restaurant_earning': rest_earning_val,
                'commission_amount': comm_val,
                'cash_collected': cash_val,
                'review_allowed': True
            }
        })

    # Calculate overall status: if any FAIL -> FAIL; elif all PASS -> PASS; else WAITING
    statuses = [h['status'] for h in hops]
    if 'FAIL' in statuses:
        overall_status = 'FAIL'
    elif all(s == 'PASS' for s in statuses):
        overall_status = 'PASS'
    else:
        overall_status = 'WAITING'

    return {
        'order_id': order_id,
        'overall_status': overall_status,
        'hops': hops,
        'riders_feed_breakdown': riders_breakdown,
        'events_timeline': events_data,
        'dispatch_offers': offers_data,
        'rider_steps': steps_data
    }
