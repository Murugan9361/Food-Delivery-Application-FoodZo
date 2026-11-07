import sys
import csv
from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.db import transaction, models
from django.db.models import Count, Sum, Avg, Q, F
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.core.cache import cache
from django.http import HttpResponse
from django.contrib.auth.models import User
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.pagination import PageNumberPagination

from ..models import (
    UserProfile, Restaurant, MenuItem, MenuCategory, Order, OrderEvent,
    OrderItem, Review, Notification, SupportTicket, DeliveryOffer,
    RiderProfile, CustomerProfile, AuditLog, AdminAlert, Payout,
    PlatformSetting, Announcement, RiderLocationHistory, Coupon, Wallet
)
from ..permissions import IsSuperAdmin
from ..throttling import SuperAdminWriteThrottle
from ..audit import log_admin_action
from ..alert_engine import evaluate_admin_alerts, create_alert_if_not_exists
from ..dispatch import dispatch_order_wave
from ..utils import haversine, validate_coordinates
from ..serializers import MenuCategorySerializer, OwnerMenuItemSerializer


def mask_phone(phone):
    """Mask phone number into 98******10 format."""
    if not phone or len(phone) < 4:
        return '***'
    clean = str(phone).strip()
    if len(clean) <= 4:
        return clean[0] + '*' * (len(clean) - 2) + clean[-1]
    return clean[:2] + '*' * (len(clean) - 4) + clean[-2:]


def require_reason(request):
    """Ensure non-empty reason string in request.data."""
    reason = str(request.data.get('reason', '')).strip()
    if not reason:
        return None, Response({'detail': 'A non-empty reason is required for this action.'}, status=status.HTTP_400_BAD_REQUEST)
    return reason, None


class StandardPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100


# =====================================================
# 1. DASHBOARD
# =====================================================

class SuperAdminDashboardView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        time_range = request.query_params.get('range', 'today')
        no_cache = request.query_params.get('no_cache') == '1' or getattr(settings, 'TESTING', False) or 'test' in sys.argv
        cache_key = f'superadmin_dashboard_{time_range}'
        if not no_cache:
            cached = cache.get(cache_key)
            if cached:
                return Response(cached)

        now = timezone.now()
        if time_range == '7d':
            start_date = now - timedelta(days=7)
        elif time_range == '30d':
            start_date = now - timedelta(days=30)
        else:
            # today
            start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)

        # Run alert check lazily
        evaluate_admin_alerts()

        orders_qs = Order.objects.filter(created_at__gte=start_date)
        total_orders = orders_qs.count()
        gmv = orders_qs.exclude(status='CANCELLED').aggregate(total=Sum('total'))['total'] or Decimal('0.00')
        platform_revenue = orders_qs.exclude(status='CANCELLED').aggregate(
            fee=Sum(F('commission_amount') + F('platform_fee'))
        )['fee'] or Decimal('0.00')

        aov = round(gmv / total_orders, 2) if total_orders > 0 else Decimal('0.00')

        active_orders = Order.objects.filter(
            status__in=['PLACED', 'ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
        ).count()

        online_riders = UserProfile.objects.filter(role='DELIVERY', is_online=True).count()
        open_restaurants = Restaurant.objects.filter(
            approval_status='APPROVED', is_open=True, is_accepting_orders=True
        ).count()

        pending_restaurants = Restaurant.objects.filter(approval_status='PENDING').count()
        pending_riders = RiderProfile.objects.filter(approval_status='PENDING').count()
        pending_approvals = pending_restaurants + pending_riders

        open_alerts = AdminAlert.objects.filter(status='OPEN').count()

        cancelled_count = orders_qs.filter(status='CANCELLED').count()
        cancellation_rate = round((cancelled_count / total_orders * 100), 1) if total_orders > 0 else 0.0

        delivered_orders = orders_qs.filter(status='DELIVERED', accepted_at__isnull=False, delivered_at__isnull=False)
        avg_del_time = 0
        if delivered_orders.exists():
            times = [(o.delivered_at - o.accepted_at).total_seconds() / 60 for o in delivered_orders[:50]]
            avg_del_time = round(sum(times) / len(times), 1) if times else 32.0
        else:
            avg_del_time = 32.0

        status_breakdown = dict(
            orders_qs.values('status').annotate(c=Count('id')).values_list('status', 'c')
        )

        # Orders by hour
        orders_by_hour = [0] * 24
        for o in orders_qs.only('created_at'):
            h = timezone.localtime(o.created_at).hour
            orders_by_hour[h] += 1
        orders_by_hour_list = [{'hour': h, 'orders': orders_by_hour[h]} for h in range(24)]

        # Top 5 Restaurants
        top_restaurants_qs = Restaurant.objects.annotate(
            orders_count=Count('orders', filter=Q(orders__created_at__gte=start_date)),
            revenue=Sum('orders__total', filter=Q(orders__created_at__gte=start_date, orders__status='DELIVERED'))
        ).order_by('-orders_count')[:5]

        top_restaurants = [
            {
                'id': r.id,
                'name': r.name,
                'cuisine': r.cuisine,
                'orders_count': r.orders_count,
                'revenue': float(r.revenue or 0),
                'rating': float(r.avg_rating)
            }
            for r in top_restaurants_qs
        ]

        # Top 5 Riders
        top_riders_qs = User.objects.filter(profile__role__in=['RIDER', 'DELIVERY']).annotate(
            deliveries_count=Count('deliveries', filter=Q(deliveries__created_at__gte=start_date, deliveries__status='DELIVERED'))
        ).select_related('profile').order_by('-deliveries_count')[:5]

        top_riders = [
            {
                'id': u.id,
                'name': u.profile.full_name or u.username,
                'deliveries_count': u.deliveries_count,
                'phone': mask_phone(u.profile.phone),
                'is_online': u.profile.is_online
            }
            for u in top_riders_qs
        ]

        data = {
            'range': time_range,
            'kpis': {
                'orders': total_orders,
                'total_orders': total_orders,
                'gmv': float(gmv),
                'platform_revenue': float(platform_revenue),
                'average_order_value': float(aov),
                'active_orders': active_orders,
                'online_riders': online_riders,
                'open_restaurants': open_restaurants,
                'pending_approvals': pending_approvals,
                'open_alerts': open_alerts,
                'cancellation_rate': cancellation_rate,
                'average_delivery_time_mins': avg_del_time,
            },
            'status_breakdown': status_breakdown,
            'orders_by_hour': orders_by_hour_list,
            'top_restaurants': top_restaurants,
            'top_riders': top_riders,
        }

        cache.set(cache_key, data, 30)
        return Response(data)


# =====================================================
# 2. LIVE MAP & TRAILS
# =====================================================

class SuperAdminMapView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        updated_after = request.query_params.get('updated_after')
        status_filter = request.query_params.get('status')
        resto_filter = request.query_params.get('restaurant')
        rider_filter = request.query_params.get('rider')

        now = timezone.now()

        # Restaurants
        r_qs = Restaurant.objects.all().select_related('owner')
        if resto_filter:
            r_qs = r_qs.filter(name__icontains=resto_filter)

        restaurants = []
        for r in r_qs:
            active_count = Order.objects.filter(
                restaurant=r,
                status__in=['PLACED', 'ACCEPTED', 'PREPARING', 'READY']
            ).count()
            restaurants.append({
                'id': r.id,
                'name': r.name,
                'lat': float(r.lat),
                'lng': float(r.lng),
                'status': r.approval_status,
                'is_open': r.is_open,
                'is_accepting_orders': r.is_accepting_orders,
                'active_orders_count': active_count,
            })

        # Riders
        rider_users = User.objects.filter(profile__role__in=['RIDER', 'DELIVERY']).select_related('profile', 'rider_profile')
        if rider_filter:
            rider_users = rider_users.filter(username__icontains=rider_filter)

        riders = []
        for u in rider_users:
            prof = u.profile
            rp = getattr(u, 'rider_profile', None)

            # Check active order
            active_order = Order.objects.filter(
                delivery_partner=u,
                status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
            ).first()

            is_stale = False
            if prof.last_location_time:
                is_stale = (now - prof.last_location_time).total_seconds() > 60

            latest_history = RiderLocationHistory.objects.filter(rider=u).first()
            heading = float(latest_history.heading) if latest_history else 0.0

            riders.append({
                'id': u.id,
                'username': u.username,
                'name': prof.full_name or u.username,
                'lat': float(prof.current_lat or 13.0827),
                'lng': float(prof.current_lng or 80.2707),
                'heading': heading,
                'is_online': prof.is_online,
                'is_busy': active_order is not None,
                'is_stale': is_stale,
                'active_order_id': active_order.id if active_order else None,
                'approval_status': rp.approval_status if rp else 'APPROVED',
            })

        # Active Orders
        orders_qs = Order.objects.filter(
            status__in=['PLACED', 'ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
        ).select_related('restaurant', 'delivery_partner', 'user')

        if updated_after:
            dt = parse_datetime(updated_after.replace(' ', '+'))
            if dt:
                orders_qs = orders_qs.filter(updated_at__gte=dt)

        if status_filter:
            orders_qs = orders_qs.filter(status=status_filter)

        orders = []
        for o in orders_qs:
            age_min = int((now - o.created_at).total_seconds() / 60)
            orders.append({
                'id': o.id,
                'status': o.status,
                'restaurant_id': o.restaurant_id,
                'restaurant_name': o.restaurant.name,
                'restaurant_lat': float(o.restaurant.lat),
                'restaurant_lng': float(o.restaurant.lng),
                'rider_id': o.delivery_partner_id,
                'rider_name': o.delivery_partner.username if o.delivery_partner else None,
                'dest_lat': float(o.dest_lat),
                'dest_lng': float(o.dest_lng),
                'delivery_address': o.address,
                'age_minutes': age_min,
                'total': float(o.total),
            })

        return Response({
            'restaurants': restaurants,
            'riders': riders,
            'orders': orders,
            'active_orders': orders,
            'timestamp': now.isoformat(),
        })


class SuperAdminRiderTrailView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request, pk):
        try:
            rider = User.objects.get(pk=pk, profile__role__in=['RIDER', 'DELIVERY'])
        except User.DoesNotExist:
            return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

        cutoff = timezone.now() - timedelta(minutes=30)
        history = RiderLocationHistory.objects.filter(
            rider=rider,
            created_at__gte=cutoff
        ).order_by('created_at')

        points = [
            {
                'lat': float(h.lat),
                'lng': float(h.lng),
                'heading': float(h.heading),
                'timestamp': h.created_at.isoformat()
            }
            for h in history
        ]
        return Response({'rider_id': rider.id, 'points': points})


# =====================================================
# 3. RESTAURANTS MANAGEMENT
# =====================================================

class SuperAdminRestaurantListView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = Restaurant.objects.all().select_related('owner')

        q = request.query_params.get('search')
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(cuisine__icontains=q) | Q(address__icontains=q))

        approval = request.query_params.get('status')
        if approval:
            qs = qs.filter(approval_status=approval.upper())

        cuisine = request.query_params.get('cuisine')
        if cuisine:
            qs = qs.filter(cuisine__icontains=cuisine)

        sort = request.query_params.get('sort', '-id')
        qs = qs.order_by(sort)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)

        results = [
            {
                'id': r.id,
                'name': r.name,
                'owner': r.owner.username if r.owner else None,
                'cuisine': r.cuisine,
                'address': r.address,
                'lat': float(r.lat),
                'lng': float(r.lng),
                'approval_status': r.approval_status,
                'is_open': r.is_open,
                'is_accepting_orders': r.is_accepting_orders,
                'commission_percent': float(r.commission_percent),
                'delivery_radius_km': float(r.delivery_radius_km),
                'avg_rating': float(r.avg_rating),
                'rating_count': r.rating_count,
            }
            for r in page
        ]
        return paginator.get_paginated_response(results)


class SuperAdminRestaurantDetailView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request, pk):
        try:
            r = Restaurant.objects.select_related('owner').get(pk=pk)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        # Performance KPIs
        orders_all = Order.objects.filter(restaurant=r)
        total_orders = orders_all.count()
        accepted_orders = orders_all.exclude(status__in=['PLACED', 'REJECTED', 'CANCELLED']).count()
        cancelled_orders = orders_all.filter(status='CANCELLED').count()

        acceptance_rate = round((accepted_orders / total_orders * 100), 1) if total_orders > 0 else 100.0
        cancellation_rate = round((cancelled_orders / total_orders * 100), 1) if total_orders > 0 else 0.0

        revenue = orders_all.filter(status='DELIVERED').aggregate(s=Sum('total'))['s'] or Decimal('0.00')

        prep_times = [o.prep_time_min for o in orders_all.filter(prep_time_min__isnull=False)[:30]]
        avg_prep = round(sum(prep_times) / len(prep_times), 1) if prep_times else r.prep_time_min

        menu_count = MenuItem.objects.filter(restaurant=r).count()
        category_count = MenuCategory.objects.filter(restaurant=r).count()

        return Response({
            'id': r.id,
            'name': r.name,
            'owner': r.owner.username if r.owner else None,
            'cuisine': r.cuisine,
            'cuisines': r.cuisines,
            'address': r.address,
            'lat': float(r.lat),
            'lng': float(r.lng),
            'approval_status': r.approval_status,
            'status_reason': r.status_reason,
            'status_changed_at': r.status_changed_at.isoformat() if r.status_changed_at else None,
            'is_open': r.is_open,
            'is_accepting_orders': r.is_accepting_orders,
            'delivery_radius_km': float(r.delivery_radius_km),
            'commission_percent': float(r.commission_percent),
            'avg_rating': float(r.avg_rating),
            'rating_count': r.rating_count,
            'opening_time': r.opening_time.strftime('%H:%M') if r.opening_time else None,
            'closing_time': r.closing_time.strftime('%H:%M') if r.closing_time else None,
            'menu_count': menu_count,
            'category_count': category_count,
            'kpis': {
                'total_orders': total_orders,
                'revenue': float(revenue),
                'acceptance_rate': acceptance_rate,
                'cancellation_rate': cancellation_rate,
                'avg_prep_time_mins': avg_prep,
            }
        })


class SuperAdminRestaurantOrdersView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request, pk):
        try:
            r = Restaurant.objects.get(pk=pk)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        orders = Order.objects.filter(restaurant=r).select_related('user', 'delivery_partner').order_by('-created_at')[:50]
        results = [
            {
                'id': o.id,
                'customer': o.user.username,
                'status': o.status,
                'total': float(o.total),
                'rider': o.delivery_partner.username if o.delivery_partner else None,
                'created_at': o.created_at.isoformat(),
            }
            for o in orders
        ]
        return Response(results)


class SuperAdminRestaurantMenuView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request, pk):
        try:
            r = Restaurant.objects.get(pk=pk)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        categories = MenuCategory.objects.filter(restaurant=r).prefetch_related('items')
        data = [
            {
                'id': cat.id,
                'name': cat.name,
                'sort_order': cat.sort_order,
                'items': [
                    {
                        'id': item.id,
                        'name': item.name,
                        'price': float(item.price),
                        'food_type': item.food_type,
                        'is_available': item.is_available,
                    }
                    for item in cat.items.all()
                ]
            }
            for cat in categories
        ]
        return Response(data)


class SuperAdminRestaurantApproveView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        try:
            r = Restaurant.objects.get(pk=pk)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'approval_status': r.approval_status}
        r.approval_status = 'APPROVED'
        r.is_approved = True
        r.status_reason = 'Approved by Super Admin'
        r.status_changed_by = request.user
        r.status_changed_at = timezone.now()
        r.save()

        if r.owner:
            Notification.objects.create(
                user=r.owner,
                title="Restaurant Approved!",
                body=f"Congratulations! Your restaurant '{r.name}' has been approved by platform compliance."
            )

        log_admin_action(request, 'RESTAURANT_APPROVE', 'Restaurant', r.id, before, {'approval_status': 'APPROVED'}, 'Approved')
        return Response({'detail': f"Restaurant '{r.name}' has been approved.", 'approval_status': 'APPROVED'})


class SuperAdminRestaurantRejectView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            r = Restaurant.objects.get(pk=pk)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'approval_status': r.approval_status}
        r.approval_status = 'REJECTED'
        r.is_approved = False
        r.is_accepting_orders = False
        r.status_reason = reason
        r.status_changed_by = request.user
        r.status_changed_at = timezone.now()
        r.save()

        if r.owner:
            Notification.objects.create(
                user=r.owner,
                title="Restaurant Application Rejected",
                body=f"Your restaurant '{r.name}' was rejected: {reason}"
            )

        log_admin_action(request, 'RESTAURANT_REJECT', 'Restaurant', r.id, before, {'approval_status': 'REJECTED'}, reason)
        return Response({'detail': f"Restaurant '{r.name}' has been rejected.", 'approval_status': 'REJECTED'})


class SuperAdminRestaurantSuspendView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            r = Restaurant.objects.get(pk=pk)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'approval_status': r.approval_status, 'is_accepting_orders': r.is_accepting_orders}
        r.approval_status = 'SUSPENDED'
        r.is_approved = False
        r.is_accepting_orders = False
        r.status_reason = reason
        r.status_changed_by = request.user
        r.status_changed_at = timezone.now()
        r.save()

        if r.owner:
            Notification.objects.create(
                user=r.owner,
                title="Restaurant Suspended",
                body=f"Your restaurant '{r.name}' has been suspended: {reason}. New orders are blocked."
            )

        log_admin_action(request, 'RESTAURANT_SUSPEND', 'Restaurant', r.id, before, {'approval_status': 'SUSPENDED'}, reason)
        return Response({'detail': f"Restaurant '{r.name}' has been suspended. New orders blocked.", 'approval_status': 'SUSPENDED'})


class SuperAdminRestaurantReactivateView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        try:
            r = Restaurant.objects.get(pk=pk)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'approval_status': r.approval_status}
        r.approval_status = 'APPROVED'
        r.is_approved = True
        r.is_accepting_orders = True
        r.status_reason = 'Reactivated by Super Admin'
        r.status_changed_by = request.user
        r.status_changed_at = timezone.now()
        r.save()

        if r.owner:
            Notification.objects.create(
                user=r.owner,
                title="Restaurant Reactivated",
                body=f"Your restaurant '{r.name}' is now active and accepting orders."
            )

        log_admin_action(request, 'RESTAURANT_REACTIVATE', 'Restaurant', r.id, before, {'approval_status': 'APPROVED'}, 'Reactivated')
        return Response({'detail': f"Restaurant '{r.name}' has been reactivated.", 'approval_status': 'APPROVED'})


class SuperAdminRestaurantForceCloseView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            r = Restaurant.objects.get(pk=pk)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'is_accepting_orders': r.is_accepting_orders}
        r.is_accepting_orders = False
        r.save()

        log_admin_action(request, 'RESTAURANT_FORCE_CLOSE', 'Restaurant', r.id, before, {'is_accepting_orders': False}, reason)
        return Response({'detail': f"Restaurant '{r.name}' orders paused by admin.", 'is_accepting_orders': False})


class SuperAdminRestaurantForceOpenView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            r = Restaurant.objects.get(pk=pk)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'is_accepting_orders': r.is_accepting_orders}
        r.is_accepting_orders = True
        r.save()

        log_admin_action(request, 'RESTAURANT_FORCE_OPEN', 'Restaurant', r.id, before, {'is_accepting_orders': True}, reason)
        return Response({'detail': f"Restaurant '{r.name}' resumed order acceptance.", 'is_accepting_orders': True})


class SuperAdminRestaurantCommissionView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        return self.patch(request, pk)

    def patch(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            raw_val = request.data.get('percent') or request.data.get('commission_percent', '')
            percent = Decimal(str(raw_val))
            if not (Decimal('0.0') <= percent <= Decimal('40.0')):
                return Response({'detail': 'Commission percentage must be between 0 and 40%.'}, status=status.HTTP_400_BAD_REQUEST)
        except Exception:
            return Response({'detail': 'Invalid commission percentage value.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            r = Restaurant.objects.get(pk=pk)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'commission_percent': float(r.commission_percent)}
        r.commission_percent = percent
        r.save()

        log_admin_action(request, 'RESTAURANT_COMMISSION_UPDATE', 'Restaurant', r.id, before, {'commission_percent': float(percent)}, reason)
        return Response({'detail': f"Updated commission to {percent}% for '{r.name}'.", 'commission_percent': float(percent)})


# =====================================================
# 4. RIDERS MANAGEMENT
# =====================================================

class SuperAdminRiderListView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = User.objects.filter(profile__role__in=['RIDER', 'DELIVERY']).select_related('profile', 'rider_profile')

        q = request.query_params.get('search')
        if q:
            qs = qs.filter(Q(username__icontains=q) | Q(profile__full_name__icontains=q))

        approval = request.query_params.get('approval_status')
        if approval:
            qs = qs.filter(rider_profile__approval_status=approval.upper())

        online = request.query_params.get('online')
        if online is not None:
            is_on = online.lower() in ['true', '1', 'yes']
            qs = qs.filter(profile__is_online=is_on)

        busy = request.query_params.get('busy')
        if busy is not None:
            is_busy = busy.lower() in ['true', '1', 'yes']
            active_ids = Order.objects.filter(
                status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY'],
                delivery_partner__isnull=False
            ).values_list('delivery_partner_id', flat=True)
            if is_busy:
                qs = qs.filter(id__in=active_ids)
            else:
                qs = qs.exclude(id__in=active_ids)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)

        results = []
        for u in page:
            rp, _ = RiderProfile.objects.get_or_create(user=u)
            prof = u.profile
            results.append({
                'id': u.id,
                'username': u.username,
                'full_name': prof.full_name or u.username,
                'phone': mask_phone(prof.phone),
                'approval_status': rp.approval_status,
                'vehicle_type': rp.vehicle_type,
                'vehicle_number': rp.vehicle_number,
                'is_online': prof.is_online,
                'lat': float(prof.current_lat or 13.0827),
                'lng': float(prof.current_lng or 80.2707),
                'joined_at': rp.joined_at.isoformat() if rp.joined_at else None,
            })
        return paginator.get_paginated_response(results)


class SuperAdminRiderDetailView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request, pk):
        try:
            u = User.objects.select_related('profile', 'rider_profile').get(pk=pk, profile__role__in=['RIDER', 'DELIVERY'])
        except User.DoesNotExist:
            return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

        rp, _ = RiderProfile.objects.get_or_create(user=u)
        prof = u.profile

        deliveries = Order.objects.filter(delivery_partner=u)
        total_delivered = deliveries.filter(status='DELIVERED').count()
        earnings = deliveries.filter(status='DELIVERED').aggregate(s=Sum('rider_payout'))['s'] or Decimal('0.00')

        # Calculate average delivery time
        completed = deliveries.filter(status='DELIVERED', accepted_at__isnull=False, delivered_at__isnull=False)
        durations = [(o.delivered_at - o.accepted_at).total_seconds() / 60 for o in completed[:30]]
        avg_del_time = round(sum(durations) / len(durations), 1) if durations else 25.0

        # Acceptance rate from offers
        total_offers = DeliveryOffer.objects.filter(rider=u).count()
        accepted_offers = DeliveryOffer.objects.filter(rider=u, status='ACCEPTED').count()
        acceptance_rate = round((accepted_offers / total_offers * 100), 1) if total_offers > 0 else 100.0

        active_order = Order.objects.filter(
            delivery_partner=u,
            status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
        ).first()

        reviews = Review.objects.filter(order__delivery_partner=u, rider_rating__isnull=False)
        avg_rating = round(reviews.aggregate(r=Avg('rider_rating'))['r'] or 4.8, 1)

        return Response({
            'id': u.id,
            'username': u.username,
            'full_name': prof.full_name or u.username,
            'phone': mask_phone(prof.phone),
            'approval_status': rp.approval_status,
            'status_reason': rp.status_reason,
            'vehicle_type': rp.vehicle_type,
            'vehicle_number': rp.vehicle_number,
            'is_online': prof.is_online,
            'joined_at': rp.joined_at.isoformat() if rp.joined_at else None,
            'rating': avg_rating,
            'kpis': {
                'total_deliveries': total_delivered,
                'total_earnings': float(earnings),
                'avg_delivery_time_mins': avg_del_time,
                'acceptance_rate': acceptance_rate,
            },
            'active_order': {
                'id': active_order.id,
                'status': active_order.status,
                'restaurant': active_order.restaurant.name
            } if active_order else None
        })


class SuperAdminRiderApproveView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        try:
            u = User.objects.get(pk=pk, profile__role__in=['RIDER', 'DELIVERY'])
        except User.DoesNotExist:
            return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

        rp, _ = RiderProfile.objects.get_or_create(user=u)
        before = {'approval_status': rp.approval_status}
        rp.approval_status = 'APPROVED'
        rp.status_reason = 'Approved by Super Admin'
        rp.status_changed_by = request.user
        rp.status_changed_at = timezone.now()
        rp.save()

        Notification.objects.create(
            user=u,
            title="Account Approved!",
            body="Your delivery partner profile has been approved. You can now toggle online and accept orders."
        )

        log_admin_action(request, 'RIDER_APPROVE', 'Rider', u.id, before, {'approval_status': 'APPROVED'}, 'Approved')
        return Response({'detail': f"Rider '{u.username}' approved.", 'approval_status': 'APPROVED'})


class SuperAdminRiderRejectView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            u = User.objects.get(pk=pk, profile__role__in=['RIDER', 'DELIVERY'])
        except User.DoesNotExist:
            return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

        rp, _ = RiderProfile.objects.get_or_create(user=u)
        before = {'approval_status': rp.approval_status}
        rp.approval_status = 'REJECTED'
        rp.status_reason = reason
        rp.status_changed_by = request.user
        rp.status_changed_at = timezone.now()
        rp.save()

        u.profile.is_online = False
        u.profile.save()

        DeliveryOffer.objects.filter(rider=u, status='PENDING').update(status='CANCELLED')

        Notification.objects.create(
            user=u,
            title="Application Rejected",
            body=f"Your delivery partner profile was rejected: {reason}"
        )

        log_admin_action(request, 'RIDER_REJECT', 'Rider', u.id, before, {'approval_status': 'REJECTED'}, reason)
        return Response({'detail': f"Rider '{u.username}' rejected.", 'approval_status': 'REJECTED'})


class SuperAdminRiderSuspendView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            u = User.objects.get(pk=pk, profile__role__in=['RIDER', 'DELIVERY'])
        except User.DoesNotExist:
            return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

        rp, _ = RiderProfile.objects.get_or_create(user=u)
        before = {'approval_status': rp.approval_status, 'is_online': u.profile.is_online}
        rp.approval_status = 'SUSPENDED'
        rp.status_reason = reason
        rp.status_changed_by = request.user
        rp.status_changed_at = timezone.now()
        rp.save()

        u.profile.is_online = False
        u.profile.save()

        # Cancel pending offers
        DeliveryOffer.objects.filter(rider=u, status='PENDING').update(status='CANCELLED')

        # Flag active order with alert if exists
        active_order = Order.objects.filter(
            delivery_partner=u,
            status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
        ).first()

        if active_order:
            create_alert_if_not_exists(
                alert_type='RIDER_OFFLINE_ACTIVE_ORDER',
                severity='CRITICAL',
                message=f"Rider {u.username} suspended while assigned to active Order #{active_order.id}. Reassignment needed.",
                order=active_order,
                rider=u
            )

        log_admin_action(request, 'RIDER_SUSPEND', 'Rider', u.id, before, {'approval_status': 'SUSPENDED'}, reason)
        return Response({'detail': f"Rider '{u.username}' suspended. Pending offers cancelled.", 'approval_status': 'SUSPENDED'})


class SuperAdminRiderReactivateView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        try:
            u = User.objects.get(pk=pk, profile__role__in=['RIDER', 'DELIVERY'])
        except User.DoesNotExist:
            return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

        rp, _ = RiderProfile.objects.get_or_create(user=u)
        before = {'approval_status': rp.approval_status}
        rp.approval_status = 'APPROVED'
        rp.status_reason = 'Reactivated by Super Admin'
        rp.status_changed_by = request.user
        rp.status_changed_at = timezone.now()
        rp.save()

        Notification.objects.create(
            user=u,
            title="Profile Reactivated",
            body="Your delivery partner account has been reactivated."
        )

        log_admin_action(request, 'RIDER_REACTIVATE', 'Rider', u.id, before, {'approval_status': 'APPROVED'}, 'Reactivated')
        return Response({'detail': f"Rider '{u.username}' reactivated.", 'approval_status': 'APPROVED'})


class SuperAdminRiderForceOfflineView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            u = User.objects.get(pk=pk, profile__role__in=['RIDER', 'DELIVERY'])
        except User.DoesNotExist:
            return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'is_online': u.profile.is_online}
        u.profile.is_online = False
        u.profile.save()

        DeliveryOffer.objects.filter(rider=u, status='PENDING').update(status='CANCELLED')

        active_order = Order.objects.filter(
            delivery_partner=u,
            status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
        ).first()
        if active_order:
            create_alert_if_not_exists(
                alert_type='RIDER_OFFLINE_ACTIVE_ORDER',
                severity='CRITICAL',
                message=f"Rider {u.username} forced offline with active Order #{active_order.id}.",
                order=active_order,
                rider=u
            )

        log_admin_action(request, 'RIDER_FORCE_OFFLINE', 'Rider', u.id, before, {'is_online': False}, reason)
        return Response({'detail': f"Rider '{u.username}' switched offline.", 'is_online': False})


class SuperAdminRevealPhoneView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, target_type, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            u = User.objects.select_related('profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        full_phone = u.profile.phone or 'N/A'
        log_admin_action(
            request,
            action=f'{target_type.upper()}_PHONE_REVEAL',
            target_type=target_type.capitalize(),
            target_id=u.id,
            before={'phone': mask_phone(full_phone)},
            after={'phone': full_phone},
            reason=reason
        )
        return Response({'phone': full_phone})


# =====================================================
# 5. ORDERS INTERVENTION
# =====================================================

class SuperAdminOrderListView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = Order.objects.all().select_related('restaurant', 'delivery_partner', 'user').order_by('-created_at')

        q_id = request.query_params.get('search')
        if q_id:
            qs = qs.filter(id__icontains=q_id)

        status_param = request.query_params.get('status')
        if status_param:
            qs = qs.filter(status=status_param.upper())

        restaurant_id = request.query_params.get('restaurant')
        if restaurant_id:
            qs = qs.filter(restaurant_id=restaurant_id)

        rider_id = request.query_params.get('rider')
        if rider_id:
            qs = qs.filter(delivery_partner_id=rider_id)

        customer = request.query_params.get('customer')
        if customer:
            qs = qs.filter(user__username__icontains=customer)

        stuck = request.query_params.get('stuck')
        if stuck in ['1', 'true', 'yes']:
            cutoff_placed = timezone.now() - timedelta(minutes=3)
            cutoff_ready = timezone.now() - timedelta(minutes=10)
            qs = qs.filter(
                Q(status='PLACED', created_at__lt=cutoff_placed) |
                Q(status='READY', delivery_partner__isnull=True, updated_at__lt=cutoff_ready)
            )

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)

        results = []
        now = timezone.now()
        for o in page:
            age_min = int((now - o.created_at).total_seconds() / 60)
            is_stuck = (o.status == 'PLACED' and age_min >= 3) or (o.status == 'READY' and not o.delivery_partner and age_min >= 10)
            results.append({
                'id': o.id,
                'status': o.status,
                'customer': o.user.username,
                'customer_phone': mask_phone(o.phone),
                'restaurant_id': o.restaurant_id,
                'restaurant': o.restaurant.name,
                'rider_id': o.delivery_partner_id,
                'rider': o.delivery_partner.username if o.delivery_partner else None,
                'total': float(o.total),
                'created_at': o.created_at.isoformat(),
                'age_minutes': age_min,
                'is_stuck': is_stuck,
            })
        return paginator.get_paginated_response(results)


class SuperAdminOrderDetailView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request, pk):
        try:
            o = Order.objects.select_related('restaurant', 'delivery_partner', 'user').prefetch_related('items__menu_item', 'events', 'delivery_offers').get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        items = [
            {
                'id': it.id,
                'name': it.menu_item.name,
                'quantity': it.quantity,
                'price': float(it.price),
                'variant_name': it.variant_name,
                'addons': it.addons,
            }
            for it in o.items.all()
        ]

        timeline = [
            {'status': ev.status, 'timestamp': ev.created_at.isoformat()}
            for ev in o.events.all().order_by('created_at')
        ]

        offers = [
            {
                'id': off.id,
                'rider': off.rider.username,
                'wave': off.wave,
                'status': off.status,
                'created_at': off.created_at.isoformat(),
            }
            for off in o.delivery_offers.all().order_by('-created_at')
        ]

        return Response({
            'id': o.id,
            'status': o.status,
            'customer_id': o.user.id,
            'customer_name': o.user.profile.full_name or o.user.username,
            'customer_phone': mask_phone(o.phone),
            'restaurant_id': o.restaurant.id,
            'restaurant_name': o.restaurant.name,
            'restaurant_address': o.restaurant.address,
            'restaurant_lat': float(o.restaurant.lat),
            'restaurant_lng': float(o.restaurant.lng),
            'rider_id': o.delivery_partner.id if o.delivery_partner else None,
            'rider_name': o.delivery_partner.username if o.delivery_partner else None,
            'rider_phone': mask_phone(o.delivery_partner.profile.phone) if o.delivery_partner else None,
            'partner_lat': float(o.partner_lat) if o.partner_lat else None,
            'partner_lng': float(o.partner_lng) if o.partner_lng else None,
            'dest_lat': float(o.dest_lat),
            'dest_lng': float(o.dest_lng),
            'delivery_address': o.address,
            'bill': {
                'subtotal': float(o.subtotal),
                'delivery_fee': float(o.delivery_fee),
                'tax': float(o.tax),
                'platform_fee': float(o.platform_fee),
                'discount': float(o.discount),
                'tip': float(o.tip),
                'total': float(o.total),
            },
            'items': items,
            'timeline': timeline,
            'events': timeline,
            'offers': offers,
            'created_at': o.created_at.isoformat(),
        })


class SuperAdminOrderReassignView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        rider_id = request.data.get('rider_id')
        if not rider_id:
            return Response({'detail': 'rider_id is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            o = Order.objects.select_related('restaurant', 'delivery_partner').get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if o.status in ['DELIVERED', 'CANCELLED', 'REJECTED']:
            return Response({'detail': f'Cannot reassign an order in {o.status} state.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            new_rider = User.objects.select_related('profile', 'rider_profile').get(
                pk=rider_id,
                profile__role__in=['RIDER', 'DELIVERY'],
                profile__is_online=True
            )
            if hasattr(new_rider, 'rider_profile') and new_rider.rider_profile.approval_status != 'APPROVED':
                return Response({'detail': 'Chosen rider is not approved.'}, status=status.HTTP_400_BAD_REQUEST)
        except User.DoesNotExist:
            return Response({'detail': 'Chosen rider is not online or does not exist.'}, status=status.HTTP_400_BAD_REQUEST)

        cutoff = timezone.now() - timedelta(seconds=60)
        if not new_rider.profile.last_location_time or new_rider.profile.last_location_time < cutoff:
            return Response({'detail': 'Chosen rider has stale location or is not active.'}, status=status.HTTP_400_BAD_REQUEST)

        active_count = Order.objects.filter(
            delivery_partner=new_rider,
            status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
        ).count()
        if active_count >= 3:
            return Response({'detail': 'Chosen rider has reached the maximum of 3 active orders.'}, status=status.HTTP_400_BAD_REQUEST)

        before = {'delivery_partner_id': o.delivery_partner_id, 'status': o.status}

        with transaction.atomic():
            # Cancel previous pending offers
            DeliveryOffer.objects.filter(order=o, status='PENDING').update(status='CANCELLED')

            # Notify old rider if existed
            if o.delivery_partner:
                Notification.objects.create(
                    user=o.delivery_partner,
                    title="Order Reassigned",
                    body=f"Order #{o.id} was reassigned to another rider by admin: {reason}",
                    order=o
                )

            # Assign new rider
            o.delivery_partner = new_rider
            o.partner_lat = new_rider.profile.current_lat
            o.partner_lng = new_rider.profile.current_lng
            o.location_updated_at = timezone.now()

            # If already picked up, issue new delivery OTP
            if o.status == 'OUT_FOR_DELIVERY':
                from ..otp_utils import generate_and_set_order_otp
                generate_and_set_order_otp(o)

            o.save()

            DeliveryOffer.objects.create(
                order=o,
                rider=new_rider,
                status='ACCEPTED',
                wave=o.dispatch_wave or 1
            )

            # Notify new rider, owner, customer
            Notification.objects.create(
                user=new_rider,
                title="Order Assigned by Admin",
                body=f"You have been assigned Order #{o.id} from {o.restaurant.name}. Pickup promptly!",
                order=o
            )
            if o.restaurant.owner:
                Notification.objects.create(
                    user=o.restaurant.owner,
                    title="Rider Reassigned",
                    body=f"Order #{o.id} has been reassigned to {new_rider.username} by platform admin.",
                    order=o
                )
            Notification.objects.create(
                user=o.user,
                title="Delivery Partner Updated",
                body=f"Your delivery partner for Order #{o.id} is now {new_rider.profile.full_name or new_rider.username}.",
                order=o
            )

            # Resolve any rider offline alerts
            AdminAlert.objects.filter(
                order=o,
                type__in=['RIDER_OFFLINE_ACTIVE_ORDER', 'NO_RIDER_FOUND'],
                status__in=['OPEN', 'ACKNOWLEDGED']
            ).update(status='RESOLVED', resolved_by=request.user, resolved_at=timezone.now())

        log_admin_action(request, 'ORDER_REASSIGN_RIDER', 'Order', o.id, before, {'delivery_partner_id': new_rider.id}, reason)
        return Response({'detail': f"Order #{o.id} reassigned to {new_rider.username} successfully."})


class SuperAdminOrderCancelView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            o = Order.objects.select_related('user', 'restaurant', 'delivery_partner').get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if o.status in ['DELIVERED', 'CANCELLED']:
            return Response({'detail': f"Order is already {o.status}."}, status=status.HTTP_400_BAD_REQUEST)

        before = {'status': o.status}
        with transaction.atomic():
            o.status = 'CANCELLED'
            o.rejection_reason = f"Cancelled by admin: {reason}"
            o.save()
            OrderEvent.objects.create(order=o, status='CANCELLED')

            DeliveryOffer.objects.filter(order=o, status='PENDING').update(status='CANCELLED')

            # Refund to wallet
            refund_amount = o.total
            wallet, _ = Wallet.objects.get_or_create(user=o.user)
            wallet.credit(
                refund_amount,
                description=f"Full refund for Order #{o.id} cancelled by admin"
            )

            # Notify parties
            Notification.objects.create(
                user=o.user,
                title="Order Cancelled & Refunded",
                body=f"Order #{o.id} has been cancelled by platform support. ₹{refund_amount} has been refunded to your FoodZo wallet.",
                order=o
            )
            if o.restaurant.owner:
                Notification.objects.create(
                    user=o.restaurant.owner,
                    title="Order Cancelled",
                    body=f"Order #{o.id} was cancelled by platform admin: {reason}",
                    order=o
                )
            if o.delivery_partner:
                Notification.objects.create(
                    user=o.delivery_partner,
                    title="Order Cancelled",
                    body=f"Order #{o.id} was cancelled by platform admin. Stand by for new offers.",
                    order=o
                )

        log_admin_action(request, 'ORDER_CANCEL', 'Order', o.id, before, {'status': 'CANCELLED'}, reason)
        return Response({'detail': f"Order #{o.id} cancelled and ₹{refund_amount} refunded to customer wallet.", 'status': 'CANCELLED'})


class SuperAdminOrderForceStatusView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        new_status = request.data.get('status', '').upper()
        try:
            o = Order.objects.get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        # Enforce valid forward transitions
        valid_transitions = {
            'PLACED': ['ACCEPTED', 'CANCELLED'],
            'ACCEPTED': ['PREPARING', 'CANCELLED'],
            'PREPARING': ['READY', 'CANCELLED'],
            'READY': ['OUT_FOR_DELIVERY', 'CANCELLED'],
            'OUT_FOR_DELIVERY': ['DELIVERED', 'CANCELLED'],
        }
        allowed = valid_transitions.get(o.status, [])
        if new_status not in allowed:
            return Response({
                'detail': f"Invalid forward transition from {o.status} to {new_status}. Allowed: {allowed}"
            }, status=status.HTTP_400_BAD_REQUEST)

        # Never skip delivered rules without OTP verification if not supplied
        if new_status == 'DELIVERED':
            otp = str(request.data.get('delivery_otp', '')).strip()
            if o.delivery_otp and otp != o.delivery_otp:
                return Response({'detail': 'Valid customer delivery OTP is required to mark DELIVERED.'}, status=status.HTTP_400_BAD_REQUEST)
            o.delivered_at = timezone.now()
            o.partner_lat = None
            o.partner_lng = None

        before = {'status': o.status}
        o.status = new_status
        o.save()
        OrderEvent.objects.create(order=o, status=new_status)

        log_admin_action(request, 'ORDER_FORCE_STATUS', 'Order', o.id, before, {'status': new_status}, reason)
        return Response({'detail': f"Order #{o.id} transitioned to {new_status}.", 'status': new_status})


class SuperAdminOrderForceCompleteView(APIView):
    """
    POST /api/superadmin/orders/<pk>/force-complete/ {reason}
    Super Admin override: completes order without OTP, writes an immutable AuditLog
    flagged otp_bypassed=True, and sends an alert notification to the restaurant owner.
    """
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, error_response = require_reason(request)
        if error_response:
            return error_response

        try:
            order = Order.objects.select_related('restaurant', 'delivery_partner', 'user').get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        old_status = order.status
        from .delivery_views import complete_order_delivery
        complete_order_delivery(order, order.delivery_partner, is_otp_bypassed=True)

        # TC414 & TC443: Write audit log flagged otp_bypassed
        log_admin_action(
            request=request,
            action='FORCE_COMPLETE_ORDER',
            target_type='ORDER',
            target_id=order.id,
            before={'status': old_status},
            after={'status': 'DELIVERED', 'otp_bypassed': True},
            reason=reason
        )

        return Response({
            'detail': f'Order #{order.id} force-completed successfully by Super Admin.',
            'status': 'DELIVERED',
            'otp_bypassed': True,
        })



class SuperAdminOrderDispatchView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            o = Order.objects.get(pk=pk)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        wave = int(request.data.get('wave', (o.dispatch_wave or 0) + 1))
        result = dispatch_order_wave(o, wave=wave)

        log_admin_action(request, 'ORDER_MANUAL_DISPATCH', 'Order', o.id, {'dispatch_wave': o.dispatch_wave}, result, reason)
        return Response(result)


# =====================================================
# 6. CUSTOMERS MANAGEMENT
# =====================================================

class SuperAdminCustomerListView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = User.objects.filter(profile__role='CUSTOMER').select_related('profile', 'customer_profile').order_by('-id')

        q = request.query_params.get('search')
        if q:
            qs = qs.filter(Q(username__icontains=q) | Q(profile__full_name__icontains=q) | Q(email__icontains=q))

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)

        results = []
        for u in page:
            cp, _ = CustomerProfile.objects.get_or_create(user=u)
            results.append({
                'id': u.id,
                'username': u.username,
                'email': u.email,
                'full_name': u.profile.full_name or u.username,
                'phone': mask_phone(u.profile.phone),
                'is_blocked': cp.is_blocked,
                'blocked_reason': cp.blocked_reason,
                'date_joined': u.date_joined.isoformat(),
            })
        return paginator.get_paginated_response(results)


class SuperAdminCustomerDetailView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request, pk):
        try:
            u = User.objects.select_related('profile', 'customer_profile', 'wallet').get(pk=pk, profile__role='CUSTOMER')
        except User.DoesNotExist:
            return Response({'detail': 'Customer not found.'}, status=status.HTTP_404_NOT_FOUND)

        cp, _ = CustomerProfile.objects.get_or_create(user=u)
        wallet = getattr(u, 'wallet', None)

        orders = Order.objects.filter(user=u).order_by('-created_at')[:30]
        total_orders = orders.count()
        total_spent = orders.filter(status='DELIVERED').aggregate(s=Sum('total'))['s'] or Decimal('0.00')

        return Response({
            'id': u.id,
            'username': u.username,
            'email': u.email,
            'full_name': u.profile.full_name or u.username,
            'phone': mask_phone(u.profile.phone),
            'is_blocked': cp.is_blocked,
            'blocked_reason': cp.blocked_reason,
            'wallet_balance': float(wallet.balance) if wallet else 0.0,
            'total_orders': total_orders,
            'total_spent': float(total_spent),
            'recent_orders': [
                {
                    'id': o.id,
                    'restaurant': o.restaurant.name,
                    'status': o.status,
                    'total': float(o.total),
                    'created_at': o.created_at.isoformat(),
                }
                for o in orders[:10]
            ]
        })


class SuperAdminCustomerBlockView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            u = User.objects.get(pk=pk, profile__role='CUSTOMER')
        except User.DoesNotExist:
            return Response({'detail': 'Customer not found.'}, status=status.HTTP_404_NOT_FOUND)

        cp, _ = CustomerProfile.objects.get_or_create(user=u)
        before = {'is_blocked': cp.is_blocked}
        cp.is_blocked = True
        cp.blocked_reason = reason
        cp.save()

        log_admin_action(request, 'CUSTOMER_BLOCK', 'Customer', u.id, before, {'is_blocked': True}, reason)
        return Response({'detail': f"Customer '{u.username}' has been blocked.", 'is_blocked': True})


class SuperAdminCustomerUnblockView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        try:
            u = User.objects.get(pk=pk, profile__role='CUSTOMER')
        except User.DoesNotExist:
            return Response({'detail': 'Customer not found.'}, status=status.HTTP_404_NOT_FOUND)

        cp, _ = CustomerProfile.objects.get_or_create(user=u)
        before = {'is_blocked': cp.is_blocked}
        cp.is_blocked = False
        cp.blocked_reason = ''
        cp.save()

        log_admin_action(request, 'CUSTOMER_UNBLOCK', 'Customer', u.id, before, {'is_blocked': False}, 'Unblocked')
        return Response({'detail': f"Customer '{u.username}' has been unblocked.", 'is_blocked': False})


# =====================================================
# 7. PLATFORM: COUPONS, REVIEWS, SETTLEMENTS, SETTINGS
# =====================================================

class SuperAdminCouponView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def get(self, request):
        coupons = Coupon.objects.filter(restaurant__isnull=True).order_by('-id')
        data = [
            {
                'id': c.id,
                'code': c.code,
                'title': c.title,
                'description': c.description,
                'discount_type': c.discount_type,
                'value': float(c.value),
                'min_order': float(c.min_order),
                'max_discount': float(c.max_discount) if c.max_discount else None,
                'is_active': c.is_active,
            }
            for c in coupons
        ]
        return Response(data)

    def post(self, request):
        code = str(request.data.get('code', '')).strip().upper()
        if not code:
            return Response({'detail': 'Coupon code is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if Coupon.objects.filter(code=code).exists():
            return Response({'detail': 'Coupon code already exists.'}, status=status.HTTP_400_BAD_REQUEST)

        coupon = Coupon.objects.create(
            restaurant=None,
            code=code,
            title=request.data.get('title', ''),
            description=request.data.get('description', ''),
            discount_type=request.data.get('discount_type', 'PERCENT'),
            value=Decimal(str(request.data.get('value', '10.00'))),
            min_order=Decimal(str(request.data.get('min_order', '0.00'))),
            max_discount=Decimal(str(request.data.get('max_discount'))) if request.data.get('max_discount') else None,
            is_active=bool(request.data.get('is_active', True))
        )
        log_admin_action(request, 'COUPON_CREATE', 'Coupon', coupon.id, {}, {'code': code}, 'Platform coupon created')
        return Response({'detail': f"Coupon '{code}' created.", 'id': coupon.id}, status=status.HTTP_201_CREATED)


class SuperAdminCouponDetailView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def patch(self, request, pk):
        try:
            coupon = Coupon.objects.get(pk=pk, restaurant__isnull=True)
        except Coupon.DoesNotExist:
            return Response({'detail': 'Coupon not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'is_active': coupon.is_active, 'value': float(coupon.value)}
        if 'is_active' in request.data:
            coupon.is_active = bool(request.data['is_active'])
        if 'value' in request.data:
            coupon.value = Decimal(str(request.data['value']))
        coupon.save()

        log_admin_action(request, 'COUPON_UPDATE', 'Coupon', coupon.id, before, {'is_active': coupon.is_active}, 'Updated')
        return Response({'detail': f"Coupon '{coupon.code}' updated."})

    def delete(self, request, pk):
        try:
            coupon = Coupon.objects.get(pk=pk, restaurant__isnull=True)
        except Coupon.DoesNotExist:
            return Response({'detail': 'Coupon not found.'}, status=status.HTTP_404_NOT_FOUND)

        code = coupon.code
        coupon.delete()
        log_admin_action(request, 'COUPON_DELETE', 'Coupon', pk, {'code': code}, {}, 'Deleted')
        return Response({'detail': f"Coupon '{code}' deleted."})


class SuperAdminReviewListView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = Review.objects.all().select_related('restaurant', 'user', 'order').order_by('-created_at')

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)

        results = [
            {
                'id': r.id,
                'order_id': r.order_id,
                'restaurant': r.restaurant.name,
                'user': r.user.username,
                'restaurant_rating': r.restaurant_rating,
                'rider_rating': r.rider_rating,
                'comment': r.comment,
                'is_hidden': r.is_hidden,
                'hidden_reason': r.hidden_reason,
                'created_at': r.created_at.isoformat(),
            }
            for r in page
        ]
        return paginator.get_paginated_response(results)


class SuperAdminReviewHideView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            r = Review.objects.get(pk=pk)
        except Review.DoesNotExist:
            return Response({'detail': 'Review not found.'}, status=status.HTTP_404_NOT_FOUND)

        r.is_hidden = True
        r.hidden_reason = reason
        r.save()

        log_admin_action(request, 'REVIEW_HIDE', 'Review', r.id, {'is_hidden': False}, {'is_hidden': True}, reason)
        return Response({'detail': f"Review #{r.id} is now hidden.", 'is_hidden': True})


class SuperAdminReviewRestoreView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        try:
            r = Review.objects.get(pk=pk)
        except Review.DoesNotExist:
            return Response({'detail': 'Review not found.'}, status=status.HTTP_404_NOT_FOUND)

        r.is_hidden = False
        r.hidden_reason = ''
        r.save()

        log_admin_action(request, 'REVIEW_RESTORE', 'Review', r.id, {'is_hidden': True}, {'is_hidden': False}, 'Restored')
        return Response({'detail': f"Review #{r.id} restored.", 'is_hidden': False})


class SuperAdminPayoutListView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = Payout.objects.all().select_related('restaurant', 'rider').order_by('-created_at')

        payee_type = request.query_params.get('payee_type')
        if payee_type:
            qs = qs.filter(payee_type=payee_type.upper())

        status_param = request.query_params.get('status')
        if status_param:
            qs = qs.filter(status=status_param.upper())

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)

        results = [
            {
                'id': p.id,
                'payee_type': p.payee_type,
                'payee_name': p.restaurant.name if p.restaurant else (p.rider.username if p.rider else 'N/A'),
                'period_start': p.period_start.isoformat(),
                'period_end': p.period_end.isoformat(),
                'gross': float(p.gross),
                'commission': float(p.commission),
                'net': float(p.net),
                'status': p.status,
                'paid_at': p.paid_at.isoformat() if p.paid_at else None,
                'reference': p.reference,
            }
            for p in page
        ]
        return paginator.get_paginated_response(results)


class SuperAdminPayoutGenerateView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request):
        now = timezone.now().date()
        period = request.data.get('period', 'weekly')
        days = 30 if period == 'monthly' else 7
        period_start = now - timedelta(days=days)

        created_payouts = []

        # Generate for restaurants
        for resto in Restaurant.objects.filter(approval_status='APPROVED'):
            orders = Order.objects.filter(
                restaurant=resto,
                status='DELIVERED',
                created_at__date__gte=period_start,
                created_at__date__lte=now
            )
            if orders.exists():
                gross = orders.aggregate(s=Sum('total'))['s'] or Decimal('0.00')
                comm = orders.aggregate(s=Sum('commission_amount'))['s'] or (gross * (resto.commission_percent / Decimal('100.00')))
                net = gross - comm
                payout = Payout.objects.create(
                    payee_type='RESTAURANT',
                    restaurant=resto,
                    period_start=period_start,
                    period_end=now,
                    gross=round(gross, 2),
                    commission=round(comm, 2),
                    net=round(net, 2),
                    status='PENDING'
                )
                created_payouts.append(payout.id)

        # Generate for riders
        for rider in User.objects.filter(profile__role__in=['RIDER', 'DELIVERY']):
            deliveries = Order.objects.filter(
                delivery_partner=rider,
                status='DELIVERED',
                created_at__date__gte=period_start,
                created_at__date__lte=now
            )
            if deliveries.exists():
                gross = deliveries.aggregate(s=Sum('rider_payout'))['s'] or Decimal('0.00')
                payout = Payout.objects.create(
                    payee_type='RIDER',
                    rider=rider,
                    period_start=period_start,
                    period_end=now,
                    gross=round(gross, 2),
                    commission=Decimal('0.00'),
                    net=round(gross, 2),
                    status='PENDING'
                )
                created_payouts.append(payout.id)

        log_admin_action(request, 'PAYOUTS_GENERATE', 'Payout', len(created_payouts), {}, {'count': len(created_payouts)}, f'Generated {period} payouts')
        return Response({'detail': f"Generated {len(created_payouts)} payout records for {period} period.", 'count': len(created_payouts)})


class SuperAdminPayoutMarkPaidView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        ref = request.data.get('reference', '').strip()
        if not ref:
            return Response({'detail': 'Payment transaction reference is required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            p = Payout.objects.get(pk=pk)
        except Payout.DoesNotExist:
            return Response({'detail': 'Payout not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'status': p.status}
        p.status = 'PAID'
        p.paid_at = timezone.now()
        p.reference = ref
        p.save()

        log_admin_action(request, 'PAYOUT_MARK_PAID', 'Payout', p.id, before, {'status': 'PAID', 'reference': ref}, f"Paid with ref {ref}")
        return Response({'detail': f"Payout #{p.id} marked as PAID.", 'status': 'PAID', 'reference': ref})


class SuperAdminSettingsView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        ps = PlatformSetting.get_settings()
        return Response({
            'delivery_fee_base': float(ps.delivery_fee_base),
            'delivery_fee_per_km': float(ps.delivery_fee_per_km),
            'delivery_fee_cap': float(ps.delivery_fee_cap),
            'free_delivery_above': float(ps.free_delivery_above),
            'platform_fee': float(ps.platform_fee),
            'tax_percent': float(ps.tax_percent),
            'default_commission_percent': float(ps.default_commission_percent),
            'default_dispatch_radius_km': float(ps.default_dispatch_radius_km),
            'offer_expiry_seconds': ps.offer_expiry_seconds,
            'auto_cancel_minutes': ps.auto_cancel_minutes,
        })

    def patch(self, request):
        ps = PlatformSetting.get_settings()
        before = {
            'platform_fee': float(ps.platform_fee),
            'default_commission_percent': float(ps.default_commission_percent),
        }

        # Validations: no negative values, commission 0-40, radius 1-25
        try:
            for k in ['delivery_fee_base', 'delivery_fee_per_km', 'delivery_fee_cap', 'free_delivery_above', 'platform_fee', 'tax_percent']:
                if k in request.data:
                    v = Decimal(str(request.data[k]))
                    if v < 0:
                        return Response({'detail': f"{k} cannot be negative."}, status=status.HTTP_400_BAD_REQUEST)
                    setattr(ps, k, v)

            if 'default_commission_percent' in request.data:
                comm = Decimal(str(request.data['default_commission_percent']))
                if not (0 <= comm <= 40):
                    return Response({'detail': "default_commission_percent must be between 0 and 40%."}, status=status.HTTP_400_BAD_REQUEST)
                ps.default_commission_percent = comm

            if 'default_dispatch_radius_km' in request.data:
                rad = Decimal(str(request.data['default_dispatch_radius_km']))
                if not (1 <= rad <= 25):
                    return Response({'detail': "default_dispatch_radius_km must be between 1 and 25 km."}, status=status.HTTP_400_BAD_REQUEST)
                ps.default_dispatch_radius_km = rad

            if 'offer_expiry_seconds' in request.data:
                exp = int(request.data['offer_expiry_seconds'])
                if exp <= 0:
                    return Response({'detail': "offer_expiry_seconds must be positive."}, status=status.HTTP_400_BAD_REQUEST)
                ps.offer_expiry_seconds = exp

            if 'auto_cancel_minutes' in request.data:
                ac = int(request.data['auto_cancel_minutes'])
                if ac <= 0:
                    return Response({'detail': "auto_cancel_minutes must be positive."}, status=status.HTTP_400_BAD_REQUEST)
                ps.auto_cancel_minutes = ac

            ps.save()
        except (ValueError, TypeError) as e:
            return Response({'detail': f"Invalid settings format: {e}"}, status=status.HTTP_400_BAD_REQUEST)

        log_admin_action(request, 'PLATFORM_SETTINGS_UPDATE', 'PlatformSetting', 1, before, {'platform_fee': float(ps.platform_fee)}, 'Updated platform settings')
        return Response({'detail': 'Platform settings updated successfully.'})


class SuperAdminAnnouncementView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request):
        title = request.data.get('title', '').strip()
        body = request.data.get('body', '').strip()
        audience = request.data.get('audience', 'ALL').upper()

        if not title or not body:
            return Response({'detail': 'Title and body are required.'}, status=status.HTTP_400_BAD_REQUEST)

        ann = Announcement.objects.create(
            title=title,
            body=body,
            audience=audience,
            created_by=request.user
        )

        # Target users
        users_qs = User.objects.all()
        if audience == 'OWNERS':
            users_qs = users_qs.filter(profile__role='RESTAURANT_OWNER')
        elif audience == 'RIDERS':
            users_qs = users_qs.filter(profile__role__in=['RIDER', 'DELIVERY'])
        elif audience == 'CUSTOMERS':
            users_qs = users_qs.filter(profile__role='CUSTOMER')

        notifications = [
            Notification(user=u, title=f"Announcement: {title}", body=body)
            for u in users_qs[:200]
        ]
        Notification.objects.bulk_create(notifications)

        log_admin_action(request, 'ANNOUNCEMENT_CREATE', 'Announcement', ann.id, {}, {'audience': audience}, f"Broadcast to {audience}")
        return Response({'detail': f"Announcement broadcasted to {audience} ({len(notifications)} users).", 'id': ann.id})


class SuperAdminSupportTicketView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = SupportTicket.objects.all().select_related('user', 'order', 'assigned_to').order_by('-created_at')
        status_param = request.query_params.get('status')
        if status_param:
            qs = qs.filter(status=status_param.upper())

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)

        results = [
            {
                'id': t.id,
                'user': t.user.username,
                'order_id': t.order_id,
                'issue_type': t.issue_type,
                'message': t.message,
                'status': t.status,
                'admin_reply': t.admin_reply,
                'assigned_to': t.assigned_to.username if t.assigned_to else None,
                'created_at': t.created_at.isoformat(),
            }
            for t in page
        ]
        return paginator.get_paginated_response(results)

    def patch(self, request, pk):
        try:
            t = SupportTicket.objects.get(pk=pk)
        except SupportTicket.DoesNotExist:
            return Response({'detail': 'Ticket not found.'}, status=status.HTTP_404_NOT_FOUND)

        if 'status' in request.data:
            t.status = request.data['status'].upper()
            if t.status == 'RESOLVED':
                t.resolved_at = timezone.now()
        if 'admin_reply' in request.data:
            t.admin_reply = request.data['admin_reply']
            Notification.objects.create(
                user=t.user,
                title=f"Support Response: Ticket #{t.id}",
                body=t.admin_reply
            )
        if 'assigned_to' in request.data:
            admin_user = User.objects.filter(username=request.data['assigned_to']).first()
            if admin_user:
                t.assigned_to = admin_user
        t.save()

        log_admin_action(request, 'SUPPORT_TICKET_UPDATE', 'SupportTicket', t.id, {}, {'status': t.status}, 'Updated ticket')
        return Response({'detail': f"Ticket #{t.id} updated.", 'status': t.status})


# =====================================================
# 8. ALERTS
# =====================================================

class SuperAdminAlertListView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        # Trigger lazy alert engine
        evaluate_admin_alerts()

        qs = AdminAlert.objects.all().select_related('order', 'restaurant', 'rider', 'acknowledged_by', 'resolved_by').order_by('-created_at')

        status_param = request.query_params.get('status')
        if status_param:
            qs = qs.filter(status=status_param.upper())

        severity = request.query_params.get('severity')
        if severity:
            qs = qs.filter(severity=severity.upper())

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)

        results = [
            {
                'id': a.id,
                'type': a.type,
                'severity': a.severity,
                'message': a.message,
                'status': a.status,
                'order_id': a.order_id,
                'restaurant_id': a.restaurant_id,
                'restaurant_name': a.restaurant.name if a.restaurant else None,
                'rider_id': a.rider_id,
                'rider_name': a.rider.username if a.rider else None,
                'created_at': a.created_at.isoformat(),
                'acknowledged_by': a.acknowledged_by.username if a.acknowledged_by else None,
                'resolved_by': a.resolved_by.username if a.resolved_by else None,
            }
            for a in page
        ]
        return paginator.get_paginated_response(results)


class SuperAdminAlertAcknowledgeView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        try:
            a = AdminAlert.objects.get(pk=pk)
        except AdminAlert.DoesNotExist:
            return Response({'detail': 'Alert not found.'}, status=status.HTTP_404_NOT_FOUND)

        a.status = 'ACKNOWLEDGED'
        a.acknowledged_by = request.user
        a.save()

        log_admin_action(request, 'ALERT_ACKNOWLEDGE', 'AdminAlert', a.id, {'status': 'OPEN'}, {'status': 'ACKNOWLEDGED'}, 'Acknowledged alert')
        return Response({'detail': f"Alert #{a.id} acknowledged.", 'status': 'ACKNOWLEDGED'})


class SuperAdminAlertResolveView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        try:
            a = AdminAlert.objects.get(pk=pk)
        except AdminAlert.DoesNotExist:
            return Response({'detail': 'Alert not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'status': a.status}
        a.status = 'RESOLVED'
        a.resolved_by = request.user
        a.resolved_at = timezone.now()
        a.save()

        log_admin_action(request, 'ALERT_RESOLVE', 'AdminAlert', a.id, before, {'status': 'RESOLVED'}, 'Resolved alert')
        return Response({'detail': f"Alert #{a.id} resolved.", 'status': 'RESOLVED'})


# =====================================================
# 9. AUDIT LOG & EXPORTS
# =====================================================

class SuperAdminAuditLogView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = AuditLog.objects.all().select_related('actor').order_by('-created_at')

        actor = request.query_params.get('actor')
        if actor:
            qs = qs.filter(actor__username__icontains=actor)

        action = request.query_params.get('action')
        if action:
            qs = qs.filter(action__icontains=action)

        target = request.query_params.get('target')
        if target:
            qs = qs.filter(target_type__icontains=target)

        start = request.query_params.get('start')
        if start:
            d = parse_date(start)
            if d: qs = qs.filter(created_at__date__gte=d)

        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)

        results = [
            {
                'id': log.id,
                'actor': log.actor.username if log.actor else 'System',
                'action': log.action,
                'target_type': log.target_type,
                'target_id': log.target_id,
                'before': log.before,
                'after': log.after,
                'reason': log.reason,
                'ip': log.ip,
                'created_at': log.created_at.isoformat(),
            }
            for log in page
        ]
        return paginator.get_paginated_response(results)


class SuperAdminExportOrdersView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        start = request.query_params.get('start')
        end = request.query_params.get('end')

        qs = Order.objects.all().select_related('restaurant', 'user', 'delivery_partner').order_by('-created_at')
        if start:
            d = parse_date(start)
            if d: qs = qs.filter(created_at__date__gte=d)
        if end:
            d = parse_date(end)
            if d: qs = qs.filter(created_at__date__lte=d)

        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="orders_export.csv"'

        writer = csv.writer(response)
        writer.writerow(['Order ID', 'Date', 'Customer', 'Restaurant', 'Rider', 'Status', 'Total', 'Commission', 'Payout'])

        for o in qs[:2000]:
            writer.writerow([
                o.id,
                o.created_at.strftime('%Y-%m-%d %H:%M'),
                o.user.username,
                o.restaurant.name,
                o.delivery_partner.username if o.delivery_partner else 'None',
                o.status,
                float(o.total),
                float(o.commission_amount),
                float(o.rider_payout),
            ])
        return response


class SuperAdminExportPayoutsView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = Payout.objects.all().select_related('restaurant', 'rider').order_by('-created_at')
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="payouts_export.csv"'

        writer = csv.writer(response)
        writer.writerow(['Payout ID', 'Payee Type', 'Payee Name', 'Period Start', 'Period End', 'Gross', 'Commission', 'Net', 'Status', 'Reference'])

        for p in qs[:2000]:
            writer.writerow([
                p.id,
                p.payee_type,
                p.restaurant.name if p.restaurant else (p.rider.username if p.rider else 'N/A'),
                p.period_start,
                p.period_end,
                float(p.gross),
                float(p.commission),
                float(p.net),
                p.status,
                p.reference or 'None',
            ])
        return response


class SuperAdminExportAuditView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = AuditLog.objects.all().select_related('actor').order_by('-created_at')
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="audit_export.csv"'

        writer = csv.writer(response)
        writer.writerow(['Log ID', 'Timestamp', 'Actor', 'Action', 'Target Type', 'Target ID', 'Reason', 'IP'])

        for log in qs[:2000]:
            writer.writerow([
                log.id,
                log.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                log.actor.username if log.actor else 'System',
                log.action,
                log.target_type,
                log.target_id,
                log.reason,
                log.ip,
            ])
        return response


# =====================================================
# 10. ROLE CHANGE & ADMIN HARDENING
# =====================================================

class SuperAdminUserRoleView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        # TC396: Role change only possible by a Django superuser
        if not request.user.is_superuser:
            return Response({'detail': 'Role changes are strictly restricted to Django superusers.'}, status=status.HTTP_403_FORBIDDEN)

        new_role = request.data.get('role', '').upper()
        valid_roles = [c[0] for c in UserProfile.ROLE_CHOICES]
        if new_role not in valid_roles:
            return Response({'detail': f"Invalid role '{new_role}'. Allowed: {valid_roles}"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            u = User.objects.select_related('profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'role': u.profile.role}
        u.profile.role = new_role
        u.profile.save()

        log_admin_action(request, 'USER_ROLE_CHANGE', 'User', u.id, before, {'role': new_role}, f"Superuser changed role to {new_role}")
        return Response({'detail': f"Role for user '{u.username}' updated to {new_role}.", 'role': new_role})


class SuperAdminDeleteAdminView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def delete(self, request, pk):
        try:
            target = User.objects.select_related('profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'Admin user not found.'}, status=status.HTTP_404_NOT_FOUND)

        # TC394: Admin cannot delete another admin or the last admin
        if target.profile.role in ['ADMIN', 'SUPER_ADMIN']:
            if target.id == request.user.id:
                return Response({'detail': 'You cannot delete your own admin account.'}, status=status.HTTP_400_BAD_REQUEST)

            admin_count = User.objects.filter(profile__role__in=['ADMIN', 'SUPER_ADMIN']).count()
            if admin_count <= 1:
                return Response({'detail': 'Cannot delete the last remaining platform administrator.'}, status=status.HTTP_400_BAD_REQUEST)

            return Response({'detail': 'Super admins cannot delete other administrators via this endpoint.'}, status=status.HTTP_400_BAD_REQUEST)

        target.delete()
        return Response({'detail': f"User #{pk} deleted."})


# ------------------------------------------------------------------
# SUPER ADMIN PRODUCT CRUD (Any Restaurant, Audited)
# ------------------------------------------------------------------
class SuperAdminRestaurantCategoryListView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def get(self, request, restaurant_id):
        try:
            restaurant = Restaurant.objects.get(pk=restaurant_id)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)
        cats = MenuCategory.objects.filter(restaurant=restaurant).order_by('sort_order', 'id')
        return Response(MenuCategorySerializer(cats, many=True).data)

    def post(self, request, restaurant_id):
        reason, err = require_reason(request)
        if err: return err

        try:
            restaurant = Restaurant.objects.get(pk=restaurant_id)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        name = request.data.get('name', '').strip()
        if not name:
            return Response({'name': 'Category name is required.'}, status=status.HTTP_400_BAD_REQUEST)

        cat = MenuCategory.objects.create(restaurant=restaurant, name=name)
        log_admin_action(request, 'CATEGORY_CREATE', 'MenuCategory', cat.id, {}, {'name': name, 'restaurant_id': restaurant_id}, reason)
        return Response(MenuCategorySerializer(cat).data, status=status.HTTP_201_CREATED)


class SuperAdminRestaurantCategoryDetailView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def patch(self, request, restaurant_id, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            cat = MenuCategory.objects.get(pk=pk, restaurant_id=restaurant_id)
        except MenuCategory.DoesNotExist:
            return Response({'detail': 'Category not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'name': cat.name, 'sort_order': cat.sort_order}
        name = request.data.get('name', cat.name).strip()
        sort_order = request.data.get('sort_order', cat.sort_order)
        cat.name = name
        cat.sort_order = sort_order
        cat.save(update_fields=['name', 'sort_order'])
        after = {'name': cat.name, 'sort_order': cat.sort_order}

        log_admin_action(request, 'CATEGORY_UPDATE', 'MenuCategory', cat.id, before, after, reason)
        return Response(MenuCategorySerializer(cat).data)

    def delete(self, request, restaurant_id, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            cat = MenuCategory.objects.get(pk=pk, restaurant_id=restaurant_id)
        except MenuCategory.DoesNotExist:
            return Response({'detail': 'Category not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'name': cat.name, 'restaurant_id': restaurant_id}
        cat.items.update(menu_category=None)
        cat.delete()
        log_admin_action(request, 'CATEGORY_DELETE', 'MenuCategory', pk, before, {}, reason)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SuperAdminRestaurantItemListView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def get(self, request, restaurant_id):
        try:
            restaurant = Restaurant.objects.get(pk=restaurant_id)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)
        items = MenuItem.objects.filter(restaurant=restaurant).select_related('menu_category').prefetch_related('variants', 'addon_groups__addons')
        return Response(OwnerMenuItemSerializer(items, many=True, context={'request': request}).data)

    def post(self, request, restaurant_id):
        reason, err = require_reason(request)
        if err: return err

        try:
            restaurant = Restaurant.objects.get(pk=restaurant_id)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        serializer = OwnerMenuItemSerializer(data=request.data, context={'request': request, 'restaurant': restaurant})
        if serializer.is_valid():
            item = serializer.save(restaurant=restaurant)
            variants = request.data.get('variants', [])
            if isinstance(variants, list):
                for v in variants:
                    if isinstance(v, dict) and 'name' in v and 'price' in v:
                        ItemVariant.objects.create(menu_item=item, name=v['name'], price=v['price'])
            log_admin_action(request, 'ITEM_CREATE', 'MenuItem', item.id, {}, {'name': item.name, 'restaurant_id': restaurant_id, 'price': float(item.price)}, reason)
            return Response(OwnerMenuItemSerializer(item, context={'request': request}).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SuperAdminRestaurantItemDetailView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def get(self, request, restaurant_id, pk):
        try:
            item = MenuItem.objects.get(pk=pk, restaurant_id=restaurant_id)
        except MenuItem.DoesNotExist:
            return Response({'detail': 'Item not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(OwnerMenuItemSerializer(item, context={'request': request}).data)

    def patch(self, request, restaurant_id, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            item = MenuItem.objects.get(pk=pk, restaurant_id=restaurant_id)
        except MenuItem.DoesNotExist:
            return Response({'detail': 'Item not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'name': item.name, 'price': float(item.price), 'is_available': item.is_available, 'image_url': item.image_url}
        s = OwnerMenuItemSerializer(item, data=request.data, partial=True, context={'request': request, 'restaurant': item.restaurant})
        if s.is_valid():
            s.save()
            after = {'name': item.name, 'price': float(item.price), 'is_available': item.is_available, 'image_url': item.image_url}
            log_admin_action(request, 'ITEM_UPDATE', 'MenuItem', item.id, before, after, reason)
            return Response(s.data)
        return Response(s.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, restaurant_id, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            item = MenuItem.objects.get(pk=pk, restaurant_id=restaurant_id)
        except MenuItem.DoesNotExist:
            return Response({'detail': 'Item not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'name': item.name, 'restaurant_id': restaurant_id}
        item.delete()
        log_admin_action(request, 'ITEM_DELETE', 'MenuItem', pk, before, {}, reason)
        return Response(status=status.HTTP_204_NO_CONTENT)


class SuperAdminRestaurantItemToggleView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, restaurant_id, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            item = MenuItem.objects.get(pk=pk, restaurant_id=restaurant_id)
        except MenuItem.DoesNotExist:
            return Response({'detail': 'Item not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'is_available': item.is_available}
        item.is_available = not item.is_available
        item.save(update_fields=['is_available'])
        after = {'is_available': item.is_available}

        log_admin_action(request, 'ITEM_TOGGLE_AVAILABILITY', 'MenuItem', item.id, before, after, reason)
        return Response({'id': item.id, 'is_available': item.is_available})


# ------------------------------------------------------------------
# NEARBY ACTIVE RIDERS & PHONE REVEAL
# ------------------------------------------------------------------
class SuperAdminNearbyRidersView(APIView):
    permission_classes = [IsSuperAdmin]

    def get(self, request, pk=None, restaurant_pk=None):
        radius = float(request.query_params.get('radius', 5.0))
        radius = max(1.0, min(10.0, radius))
        around = request.query_params.get('around', 'restaurant').lower()

        target_coords = []
        restaurant_coords = None
        customer_coords = None

        if pk:
            try:
                order = Order.objects.select_related('restaurant').get(pk=pk)
                restaurant_coords = (float(order.restaurant.lat), float(order.restaurant.lng))
                if order.dest_lat and order.dest_lng:
                    customer_coords = (float(order.dest_lat), float(order.dest_lng))
                else:
                    customer_coords = restaurant_coords
            except Order.DoesNotExist:
                return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)
        elif restaurant_pk:
            try:
                restaurant = Restaurant.objects.get(pk=restaurant_pk)
                restaurant_coords = (float(restaurant.lat), float(restaurant.lng))
                customer_coords = restaurant_coords
            except Restaurant.DoesNotExist:
                return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        if around == 'customer' and customer_coords:
            target_coords = [customer_coords]
        elif around == 'both' and restaurant_coords and customer_coords:
            target_coords = [restaurant_coords, customer_coords]
        else:
            target_coords = [restaurant_coords] if restaurant_coords else []

        cutoff = timezone.now() - timedelta(seconds=60)
        riders_qs = User.objects.filter(
            profile__role__in=['RIDER', 'DELIVERY'],
            profile__is_online=True,
            profile__last_location_time__gte=cutoff,
            rider_profile__approval_status='APPROVED'
        ).select_related('profile', 'rider_profile')

        results = []
        for rider in riders_qs:
            lat = rider.profile.current_lat
            lng = rider.profile.current_lng
            if lat is None or lng is None:
                continue

            active_orders_count = Order.objects.filter(
                delivery_partner=rider,
                status__in=['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
            ).count()
            if active_orders_count >= 3:
                continue

            r_lat, r_lng = float(lat), float(lng)
            distances = []
            for t_lat, t_lng in target_coords:
                dist_meters = haversine(t_lat, t_lng, r_lat, r_lng)
                distances.append(dist_meters / 1000.0)

            min_dist_km = min(distances) if distances else 0.0
            if min_dist_km <= radius:
                raw_phone = rider.profile.phone or ''
                masked_phone = raw_phone[:5] + '****' + raw_phone[-1:] if len(raw_phone) >= 6 else '***-***'
                seconds_ago = int((timezone.now() - rider.profile.last_location_time).total_seconds())
                eta_minutes = max(3, int(min_dist_km * 3 + 4))

                results.append({
                    'id': rider.id,
                    'username': rider.username,
                    'full_name': rider.profile.full_name or rider.username,
                    'phone': masked_phone,
                    'is_phone_masked': True,
                    'lat': r_lat,
                    'lng': r_lng,
                    'distance_km': round(min_dist_km, 2),
                    'eta_minutes': eta_minutes,
                    'active_orders_count': active_orders_count,
                    'last_seen_seconds_ago': seconds_ago,
                    'vehicle_type': rider.rider_profile.vehicle_type if hasattr(rider, 'rider_profile') else 'Bike'
                })

        results.sort(key=lambda x: x['distance_km'])

        return Response({
            'radius_km': radius,
            'around': around,
            'restaurant_coords': restaurant_coords,
            'customer_coords': customer_coords,
            'count': len(results),
            'riders': results
        })


class SuperAdminRevealRiderPhoneView(APIView):
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err: return err

        try:
            rider = User.objects.select_related('profile').get(pk=pk, profile__role__in=['RIDER', 'DELIVERY'])
        except User.DoesNotExist:
            return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

        phone = rider.profile.phone
        log_admin_action(request, 'RIDER_PHONE_REVEAL', 'Rider', rider.id, {}, {'phone_revealed': True}, reason)
        return Response({'rider_id': rider.id, 'phone': phone})
