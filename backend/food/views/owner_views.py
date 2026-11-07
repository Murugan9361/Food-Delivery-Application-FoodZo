"""
Owner API Views - all endpoints derive restaurant from request.user.
Never trust restaurant_id from client for owner operations.
"""
import csv
import io
from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum, Count, Avg, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import (
    Restaurant, MenuCategory, MenuItem, ItemVariant, AddonGroup, Addon,
    Order, OrderEvent, OrderItem, Review, Coupon, Notification
)
from ..permissions import IsApprovedRestaurantOwner, IsRestaurantOwner
from ..serializers import (
    OwnerRestaurantSerializer, MenuCategorySerializer, OwnerMenuItemSerializer,
    OwnerOrderSerializer, OwnerCouponSerializer, OwnerReviewSerializer
)


def get_owner_restaurant(user):
    """Safe helper: get restaurant owned by this user, raise if not found."""
    try:
        return Restaurant.objects.get(owner=user)
    except Restaurant.DoesNotExist:
        return None


# ------------------------------------------------------------------
# Restaurant Profile
# ------------------------------------------------------------------
class OwnerRestaurantView(APIView):
    permission_classes = [IsRestaurantOwner]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        r = get_owner_restaurant(request.user)
        if not r:
            return Response({'detail': 'No restaurant found.'}, status=404)
        return Response(OwnerRestaurantSerializer(r, context={'request': request}).data)

    def patch(self, request):
        r = get_owner_restaurant(request.user)
        if not r:
            return Response({'detail': 'No restaurant found.'}, status=404)
        if not r.is_approved:
            return Response({'detail': 'Your restaurant is pending approval.'}, status=403)
        serializer = OwnerRestaurantSerializer(r, data=request.data, partial=True,
                                               context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=400)


class OwnerRestaurantStatusView(APIView):
    """GET pending status - for unapproved owners."""
    permission_classes = [IsRestaurantOwner]

    def get(self, request):
        r = get_owner_restaurant(request.user)
        if not r:
            return Response({'detail': 'No restaurant registered.'}, status=404)
        return Response({
            'name': r.name,
            'is_approved': r.is_approved,
            'is_accepting_orders': r.is_accepting_orders,
        })


class OwnerToggleOpenView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request):
        r = get_owner_restaurant(request.user)
        r.is_accepting_orders = not r.is_accepting_orders
        r.save(update_fields=['is_accepting_orders'])
        return Response({'is_accepting_orders': r.is_accepting_orders})


# ------------------------------------------------------------------
# Categories
# ------------------------------------------------------------------
class OwnerCategoryView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def get(self, request):
        r = get_owner_restaurant(request.user)
        cats = MenuCategory.objects.filter(restaurant=r).prefetch_related('items')
        return Response(MenuCategorySerializer(cats, many=True).data)

    def post(self, request):
        r = get_owner_restaurant(request.user)
        name = request.data.get('name', '').strip()
        if not name:
            return Response({'name': 'Required.'}, status=400)
        if MenuCategory.objects.filter(restaurant=r, name=name).exists():
            return Response({'name': 'Category already exists.'}, status=400)
        cat = MenuCategory.objects.create(
            restaurant=r, name=name,
            sort_order=MenuCategory.objects.filter(restaurant=r).count()
        )
        return Response(MenuCategorySerializer(cat).data, status=201)


class OwnerCategoryDetailView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def _get_category(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            return MenuCategory.objects.get(pk=pk, restaurant=r)
        except MenuCategory.DoesNotExist:
            return None

    def patch(self, request, pk):
        cat = self._get_category(request, pk)
        if not cat:
            return Response(status=404)
        name = request.data.get('name', cat.name).strip()
        cat.name = name
        cat.save(update_fields=['name'])
        return Response(MenuCategorySerializer(cat).data)

    def delete(self, request, pk):
        cat = self._get_category(request, pk)
        if not cat:
            return Response(status=404)
        # Move items to uncategorized
        cat.items.update(menu_category=None)
        cat.delete()
        return Response(status=204)


class OwnerCategoryReorderView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request):
        r = get_owner_restaurant(request.user)
        ids = request.data.get('ids', [])
        for i, cat_id in enumerate(ids):
            MenuCategory.objects.filter(pk=cat_id, restaurant=r).update(sort_order=i)
        return Response({'ok': True})


# ------------------------------------------------------------------
# Menu Items
# ------------------------------------------------------------------
class OwnerItemView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        r = get_owner_restaurant(request.user)
        qs = MenuItem.objects.filter(restaurant=r).select_related('menu_category').prefetch_related(
            'variants', 'addon_groups__addons'
        )
        # Filters
        cat_id = request.query_params.get('category')
        food_type = request.query_params.get('food_type')
        available = request.query_params.get('available')
        q = request.query_params.get('q')
        if cat_id:
            qs = qs.filter(menu_category_id=cat_id)
        if food_type:
            qs = qs.filter(food_type=food_type)
        if available is not None:
            qs = qs.filter(is_available=(available == 'true'))
        if q:
            qs = qs.filter(name__icontains=q)
        return Response(OwnerMenuItemSerializer(qs, many=True, context={'request': request}).data)

    def post(self, request):
        r = get_owner_restaurant(request.user)
        serializer = OwnerMenuItemSerializer(data=request.data, context={'request': request, 'restaurant': r})
        if serializer.is_valid():
            item = serializer.save(restaurant=r)
            # Handle variants
            variants = request.data.get('variants', [])
            if isinstance(variants, str):
                import json
                try:
                    variants = json.loads(variants)
                except Exception:
                    variants = []
            for v in variants:
                ItemVariant.objects.create(menu_item=item, name=v['name'], price=v['price'])
            return Response(OwnerMenuItemSerializer(item, context={'request': request}).data, status=201)
        return Response(serializer.errors, status=400)


class OwnerItemDetailView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def _get_item(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            return MenuItem.objects.get(pk=pk, restaurant=r)
        except MenuItem.DoesNotExist:
            return None

    def get(self, request, pk):
        item = self._get_item(request, pk)
        if not item:
            return Response(status=404)
        return Response(OwnerMenuItemSerializer(item, context={'request': request}).data)

    def patch(self, request, pk):
        item = self._get_item(request, pk)
        if not item:
            return Response(status=404)
        s = OwnerMenuItemSerializer(item, data=request.data, partial=True, context={'request': request})
        if s.is_valid():
            s.save()
            return Response(s.data)
        return Response(s.errors, status=400)

    def delete(self, request, pk):
        item = self._get_item(request, pk)
        if not item:
            return Response(status=404)
        item.delete()
        return Response(status=204)


class OwnerItemToggleView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            item = MenuItem.objects.get(pk=pk, restaurant=r)
        except MenuItem.DoesNotExist:
            return Response(status=404)
        item.is_available = not item.is_available
        item.save(update_fields=['is_available'])
        return Response({'is_available': item.is_available})


class OwnerBulkAvailabilityView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request):
        r = get_owner_restaurant(request.user)
        ids = request.data.get('ids', [])
        is_available = request.data.get('is_available', True)
        MenuItem.objects.filter(pk__in=ids, restaurant=r).update(is_available=is_available)
        return Response({'ok': True, 'updated': len(ids)})


# ------------------------------------------------------------------
# Owner Orders
# ------------------------------------------------------------------
class OwnerOrderListView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def get(self, request):
        r = get_owner_restaurant(request.user)
        qs = Order.objects.filter(restaurant=r).select_related(
            'user', 'delivery_partner'
        ).prefetch_related('items__menu_item').order_by('-created_at')

        # Filters
        status_filter = request.query_params.get('status')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        updated_after = request.query_params.get('updated_after')

        if status_filter:
            qs = qs.filter(status=status_filter)
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)
        if updated_after:
            qs = qs.filter(updated_at__gt=updated_after)

        # For live board: only return recent non-terminal orders if no filter
        if not status_filter and not updated_after and not date_from:
            qs = qs.filter(
                status__in=['PLACED', 'ACCEPTED', 'PREPARING', 'READY']
            ) | Order.objects.filter(
                restaurant=r,
                created_at__gte=timezone.now() - timedelta(hours=24)
            ).select_related('user', 'delivery_partner').prefetch_related('items__menu_item').order_by('-created_at')
            qs = qs.distinct()

        return Response(OwnerOrderSerializer(qs[:100], many=True).data)


class OwnerOrderAcceptView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            order = Order.objects.get(pk=pk, restaurant=r, status='PLACED')
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found or not in PLACED status.'}, status=404)
        prep_time = request.data.get('prep_time_min', r.prep_time_min or 20)
        order.status = 'ACCEPTED'
        order.accepted_at = timezone.now()
        order.prep_time_min = prep_time
        order.save(update_fields=['status', 'accepted_at', 'prep_time_min'])
        OrderEvent.objects.create(order=order, status='ACCEPTED')
        # Notify customer
        Notification.objects.create(
            user=order.user,
            title='Order Accepted! 🎉',
            body=f'Your order #{order.id} has been accepted. Estimated prep time: {prep_time} mins.',
            order=order,
        )
        return Response({'status': 'ACCEPTED', 'prep_time_min': prep_time})


class OwnerOrderRejectView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            order = Order.objects.get(pk=pk, restaurant=r, status='PLACED')
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=404)
        reason = request.data.get('reason', 'Restaurant is busy.')
        order.status = 'REJECTED'
        order.rejection_reason = reason
        order.save(update_fields=['status', 'rejection_reason'])
        OrderEvent.objects.create(order=order, status='REJECTED')
        # Notify customer
        Notification.objects.create(
            user=order.user,
            title='Order Rejected 😔',
            body=f'Your order #{order.id} was rejected. Reason: {reason}',
            order=order,
        )
        return Response({'status': 'REJECTED'})


class OwnerOrderPreparingView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            order = Order.objects.get(pk=pk, restaurant=r, status='ACCEPTED')
        except Order.DoesNotExist:
            return Response({'detail': 'Order not in ACCEPTED status.'}, status=404)
        order.status = 'PREPARING'
        order.save(update_fields=['status'])
        OrderEvent.objects.create(order=order, status='PREPARING')
        return Response({'status': 'PREPARING'})


class OwnerOrderReadyView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            order = Order.objects.get(pk=pk, restaurant=r, status='PREPARING')
        except Order.DoesNotExist:
            return Response({'detail': 'Order not in PREPARING status.'}, status=404)
        order.status = 'READY'
        order.save(update_fields=['status'])
        OrderEvent.objects.create(order=order, status='READY')
        Notification.objects.create(
            user=order.user,
            title='Food Ready! 🍽️',
            body=f'Your order #{order.id} is ready and waiting for a rider.',
            order=order,
        )
        return Response({'status': 'READY'})


class OwnerOrderExportView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def get(self, request):
        r = get_owner_restaurant(request.user)
        qs = Order.objects.filter(restaurant=r).prefetch_related('items__menu_item').order_by('-created_at')[:500]
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Order ID', 'Date', 'Customer', 'Status', 'Total', 'Payment', 'Items'])
        for o in qs:
            items_str = ', '.join(f"{i.quantity}x {i.menu_item.name}" for i in o.items.all())
            writer.writerow([
                o.id, o.created_at.strftime('%Y-%m-%d %H:%M'),
                o.user.username, o.status, o.total, o.payment_method, items_str
            ])
        from django.http import HttpResponse
        response = HttpResponse(output.getvalue(), content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="orders_{r.slug}.csv"'
        return response


# ------------------------------------------------------------------
# Analytics
# ------------------------------------------------------------------
class OwnerAnalyticsView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def get(self, request):
        r = get_owner_restaurant(request.user)
        days = int(request.query_params.get('days', 30))
        since = timezone.now() - timedelta(days=days)

        delivered = Order.objects.filter(
            restaurant=r, status='DELIVERED', created_at__gte=since
        )
        total_orders = delivered.count()
        total_revenue = delivered.aggregate(s=Sum('total'))['s'] or 0
        avg_order_value = delivered.aggregate(a=Avg('total'))['a'] or 0
        avg_rating = r.reviews.filter(created_at__gte=since).aggregate(a=Avg('restaurant_rating'))['a'] or r.avg_rating

        # Daily revenue for chart
        from django.db.models.functions import TruncDate
        daily = (
            delivered
            .annotate(date=TruncDate('created_at'))
            .values('date')
            .annotate(revenue=Sum('total'), orders=Count('id'))
            .order_by('date')
        )

        # Orders by hour
        from django.db.models.functions import ExtractHour
        by_hour = (
            delivered
            .annotate(hour=ExtractHour('created_at'))
            .values('hour')
            .annotate(count=Count('id'))
            .order_by('hour')
        )

        # Status breakdown (all orders in period)
        all_orders = Order.objects.filter(restaurant=r, created_at__gte=since)
        status_breakdown = (
            all_orders.values('status').annotate(count=Count('id'))
        )

        # Top items
        top_items = (
            OrderItem.objects.filter(order__restaurant=r, order__status='DELIVERED', order__created_at__gte=since)
            .values('menu_item__name')
            .annotate(total_qty=Sum('quantity'))
            .order_by('-total_qty')[:5]
        )

        return Response({
            'total_orders': total_orders,
            'total_revenue': float(total_revenue),
            'avg_order_value': float(avg_order_value),
            'avg_rating': float(avg_rating),
            'daily': list(daily),
            'by_hour': [{'hour': h['hour'], 'count': h['count']} for h in by_hour],
            'status_breakdown': list(status_breakdown),
            'top_items': list(top_items),
        })


# ------------------------------------------------------------------
# Owner Coupons
# ------------------------------------------------------------------
class OwnerCouponView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def get(self, request):
        r = get_owner_restaurant(request.user)
        coupons = Coupon.objects.filter(restaurant=r).order_by('-id')
        return Response(OwnerCouponSerializer(coupons, many=True).data)

    def post(self, request):
        r = get_owner_restaurant(request.user)
        s = OwnerCouponSerializer(data=request.data)
        if s.is_valid():
            s.save(restaurant=r)
            return Response(s.data, status=201)
        return Response(s.errors, status=400)


class OwnerCouponDetailView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def _get(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            return Coupon.objects.get(pk=pk, restaurant=r)
        except Coupon.DoesNotExist:
            return None

    def patch(self, request, pk):
        coupon = self._get(request, pk)
        if not coupon:
            return Response(status=404)
        s = OwnerCouponSerializer(coupon, data=request.data, partial=True)
        if s.is_valid():
            s.save()
            return Response(s.data)
        return Response(s.errors, status=400)

    def delete(self, request, pk):
        coupon = self._get(request, pk)
        if not coupon:
            return Response(status=404)
        coupon.delete()
        return Response(status=204)


# ------------------------------------------------------------------
# Owner Reviews
# ------------------------------------------------------------------
class OwnerReviewView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def get(self, request):
        r = get_owner_restaurant(request.user)
        qs = Review.objects.filter(restaurant=r).select_related('user').order_by('-created_at')
        rating_filter = request.query_params.get('rating')
        if rating_filter:
            qs = qs.filter(restaurant_rating=int(rating_filter))
        return Response(OwnerReviewSerializer(qs, many=True).data)


class OwnerReviewReplyView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            review = Review.objects.get(pk=pk, restaurant=r)
        except Review.DoesNotExist:
            return Response(status=404)
        reply = request.data.get('reply', '').strip()
        if not reply:
            return Response({'reply': 'Reply cannot be empty.'}, status=400)
        review.owner_reply = reply
        review.replied_at = timezone.now()
        review.save(update_fields=['owner_reply', 'replied_at'])
        return Response(OwnerReviewSerializer(review).data)


# ------------------------------------------------------------------
# Settlements
# ------------------------------------------------------------------
class OwnerSettlementView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def get(self, request):
        r = get_owner_restaurant(request.user)
        days = int(request.query_params.get('days', 30))
        since = timezone.now() - timedelta(days=days)

        from django.db.models.functions import TruncDate
        daily = (
            Order.objects.filter(restaurant=r, status='DELIVERED', created_at__gte=since)
            .annotate(date=TruncDate('created_at'))
            .values('date')
            .annotate(
                orders=Count('id'),
                gross=Sum('total'),
                commission=Sum('commission_amount'),
                earning=Sum('restaurant_earning'),
            )
            .order_by('-date')
        )

        total_earning = Order.objects.filter(
            restaurant=r, status='DELIVERED', created_at__gte=since
        ).aggregate(s=Sum('restaurant_earning'))['s'] or 0

        return Response({
            'total_earning': float(total_earning),
            'daily': list(daily),
            'commission_percent': float(r.commission_percent),
        })
