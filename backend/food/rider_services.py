from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.db import transaction
from django.db.models import Avg

from .models import (
    PlatformSetting, RiderEarning, RiderOrderStep, Order,
    RiderProfile, RiderIncentiveProgress, IncentivePlan,
    Payout, Notification, RiderShiftLog
)
from .utils import haversine


def calculate_rider_earning_components(order, custom_wait_minutes=None, setting=None):
    """
    Computes rider earnings components according to the Swiggy/Zomato style formula:
    Base: Rs. 25
    Distance: Rs. 8 / km (pickup restaurant to drop destination)
    Waiting pay: Rs. 1.50 / min after the first 5 minutes at restaurant (max Rs. 30)
    Peak bonus: +Rs. 10 (lunch 12:00-15:00 and dinner 19:00-22:00 when enabled)
    Rain bonus: +Rs. 15 (admin switch)
    Tip: 100% of order.tip
    """
    ps = setting or PlatformSetting.get_settings()
    now = timezone.localtime(timezone.now())

    base_fare = Decimal(str(getattr(ps, 'rider_base_fare', 25.00) or 25.00))
    rate_per_km = Decimal(str(getattr(ps, 'rider_rate_per_km', 8.00) or 8.00))

    # Distance in km
    dist_m = 2000.0
    if order.restaurant and order.restaurant.lat and order.dest_lat:
        dist_m = haversine(
            float(order.restaurant.lat), float(order.restaurant.lng),
            float(order.dest_lat), float(order.dest_lng)
        )
    dist_km = max(0.5, dist_m / 1000.0)
    distance_fare = Decimal(f"{dist_km * float(rate_per_km):.2f}")

    # Waiting pay
    waiting_rate = Decimal(str(getattr(ps, 'rider_waiting_rate_per_min', 1.50) or 1.50))
    max_wait_pay = Decimal(str(getattr(ps, 'rider_max_waiting_pay', 30.00) or 30.00))

    wait_mins = 0
    if custom_wait_minutes is not None:
        wait_mins = int(custom_wait_minutes)
    elif order.reached_restaurant_at and order.picked_up_at:
        wait_sec = (order.picked_up_at - order.reached_restaurant_at).total_seconds()
        wait_mins = max(0, int(wait_sec / 60))
    elif order.reached_restaurant_at:
        wait_sec = (timezone.now() - order.reached_restaurant_at).total_seconds()
        wait_mins = max(0, int(wait_sec / 60))

    chargeable_mins = max(0, wait_mins - 5)
    waiting_pay = min(Decimal(f"{chargeable_mins * float(waiting_rate):.2f}"), max_wait_pay)

    # Peak bonus (12:00-15:00 or 19:00-22:00)
    peak_bonus = Decimal('0.00')
    if getattr(ps, 'peak_bonus_enabled', True):
        hour = now.hour
        if (12 <= hour < 15) or (19 <= hour < 22):
            peak_bonus = Decimal(str(getattr(ps, 'rider_peak_bonus', 10.00) or 10.00))

    # Rain bonus
    rain_bonus = Decimal('0.00')
    if getattr(ps, 'rain_bonus_enabled', False):
        rain_bonus = Decimal(str(getattr(ps, 'rider_rain_bonus', 15.00) or 15.00))

    tip = Decimal(str(order.tip or 0.00))
    total = base_fare + distance_fare + waiting_pay + peak_bonus + rain_bonus + tip

    return {
        'base_fare': base_fare,
        'distance_km': round(dist_km, 2),
        'distance_fare': distance_fare,
        'wait_minutes': wait_mins,
        'waiting_pay': waiting_pay,
        'peak_bonus': peak_bonus,
        'rain_bonus': rain_bonus,
        'tip': tip,
        'total': total,
    }


def record_rider_delivery_completion(order, rider_user, candidate_cash_collected=None):
    """
    Finalizes rider earning, updates COD cash in hand, logs step, and increments incentive targets.
    """
    comp = calculate_rider_earning_components(order)

    with transaction.atomic():
        # 1. Create or update RiderEarning
        earning, _ = RiderEarning.objects.update_or_create(
            order=order,
            defaults={
                'rider': rider_user,
                'base_fare': comp['base_fare'],
                'distance_fare': comp['distance_fare'],
                'waiting_pay': comp['waiting_pay'],
                'peak_bonus': comp['peak_bonus'],
                'rain_bonus': comp['rain_bonus'],
                'tip': comp['tip'],
                'total': comp['total'],
                'status': 'SETTLED',
            }
        )

        order.rider_payout = comp['total']

        # 2. COD Cash collected tracking
        if order.payment_method == 'COD':
            order_total = Decimal(str(order.total))
            collected = candidate_cash_collected
            if collected is not None:
                try:
                    collected = Decimal(str(collected))
                except Exception:
                    collected = order_total
            else:
                collected = order_total

            order.cod_cash_collected = collected
            if collected != order_total:
                order.cod_mismatch_warning = True
            order.save(update_fields=['rider_payout', 'cod_cash_collected', 'cod_mismatch_warning'])

            # Add to rider cash in hand
            if hasattr(rider_user, 'rider_profile'):
                rp = rider_user.rider_profile
                rp.cash_in_hand = (rp.cash_in_hand or Decimal('0.00')) + order_total
                rp.save(update_fields=['cash_in_hand'])
        else:
            order.save(update_fields=['rider_payout'])

        # 3. Increment RiderProfile stats
        if hasattr(rider_user, 'rider_profile'):
            rp = rider_user.rider_profile
            rp.total_completed_orders += 1
            rp.availability_status = 'ONLINE_AVAILABLE'
            rp.save(update_fields=['total_completed_orders', 'availability_status'])

        # 4. Weekly Incentive Progress
        today = timezone.now().date()
        week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=6)

        active_plans = IncentivePlan.objects.filter(is_active=True)
        for plan in active_plans:
            prog, _ = RiderIncentiveProgress.objects.get_or_create(
                rider=rider_user,
                plan=plan,
                period_start=week_start,
                defaults={'period_end': week_end, 'completed_orders': 0}
            )
            prog.completed_orders += 1
            if prog.completed_orders >= plan.target_orders and not prog.is_reward_paid:
                prog.is_reward_paid = True
                prog.reward_paid_at = timezone.now()
                # Create bonus payout or notification
                Payout.objects.create(
                    payee_type='RIDER',
                    rider=rider_user,
                    period_start=week_start,
                    period_end=week_end,
                    gross=plan.reward,
                    commission=Decimal('0.00'),
                    net=plan.reward,
                    status='SETTLED',
                    reference=f'Incentive Reward: {plan.name}'
                )
                Notification.objects.create(
                    user=rider_user,
                    title='Incentive Target Achieved! 🎯',
                    body=f'Congratulations! You hit {plan.target_orders} deliveries. ₹{plan.reward} incentive bonus paid!',
                )
            prog.save()

        # 5. Update shift log
        open_shift = RiderShiftLog.objects.filter(rider=rider_user, end_time__isnull=True).first()
        if open_shift:
            open_shift.orders_completed += 1
            open_shift.earnings += comp['total']
            open_shift.save(update_fields=['orders_completed', 'earnings'])

    return earning
