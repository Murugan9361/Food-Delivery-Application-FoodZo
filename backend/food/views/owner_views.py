"""
Owner API Views - all endpoints derive restaurant from request.user.
Never trust restaurant_id from client for owner operations.
"""
import csv
import io
import json
import random
from datetime import timedelta
from decimal import Decimal
from PIL import Image

from django.contrib.auth.models import User
from django.core.files.uploadedfile import InMemoryUploadedFile
from django.db.models import Sum, Count, Avg, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import (
    Restaurant, MenuCategory, MenuItem, ItemVariant, AddonGroup, Addon,
    Order, OrderEvent, OrderItem, Review, Coupon, Notification, Wallet,
    WalletTransaction, CouponUsage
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


def process_and_convert_webp(image_file, max_size=(1200, 1200)):
    """Validates image size (<= 2MB), resizes and converts to WebP format."""
    if image_file.size > 2 * 1024 * 1024:
        raise ValueError('Image file size exceeds 2 MB limit.')
    img = Image.open(image_file)
    if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
        img = img.convert('RGBA')
    else:
        img = img.convert('RGB')
    img.thumbnail(max_size, Image.Resampling.LANCZOS)
    output = io.BytesIO()
    img.save(output, format='WEBP', quality=85)
    output.seek(0)
    base_name = image_file.name.rsplit('.', 1)[0]
    return InMemoryUploadedFile(
        output, 'ImageField', f"{base_name}.webp", 'image/webp', output.getbuffer().nbytes, None
    )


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

        try:
            data = request.data.copy()
        except Exception:
            data = request.data.dict() if hasattr(request.data, 'dict') else dict(request.data)

        # Handle multipart image uploads with 2MB validation and WebP conversion
        for img_field in ['logo', 'banner']:
            img_file = request.FILES.get(img_field) or (data.get(img_field) if hasattr(data.get(img_field), 'size') else None)
            if img_file:
                try:
                    converted_img = process_and_convert_webp(img_file)
                    data[img_field] = converted_img
                except ValueError as ve:
                    return Response({img_field: [str(ve)]}, status=status.HTTP_400_BAD_REQUEST)
                except Exception as ex:
                    return Response({img_field: ['Invalid image format.']}, status=status.HTTP_400_BAD_REQUEST)

        # Handle JSON strings from form multipart data for opening_hours and holiday_dates
        for json_field in ['opening_hours', 'holiday_dates']:
            if json_field in data and isinstance(data[json_field], str):
                try:
                    data[json_field] = json.loads(data[json_field])
                except Exception:
                    pass

        serializer = OwnerRestaurantSerializer(r, data=data, partial=True, context={'request': request})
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
            cat = MenuCategory.objects.get(pk=pk, restaurant=r)
            return cat, 200
        except MenuCategory.DoesNotExist:
            return None, 404

    def patch(self, request, pk):
        cat, status_code = self._get_category(request, pk)
        if not cat:
            return Response({'detail': 'Category not found or forbidden.'}, status=status_code)
        name = request.data.get('name', cat.name).strip()
        cat.name = name
        cat.save(update_fields=['name'])
        return Response(MenuCategorySerializer(cat).data)

    def delete(self, request, pk):
        cat, status_code = self._get_category(request, pk)
        if not cat:
            return Response({'detail': 'Category not found or forbidden.'}, status=status_code)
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
            if item.menu_category and (not item.category or item.category == 'Main Course'):
                item.category = item.menu_category.name
                item.save(update_fields=['category'])
            # Handle variants
            variants = request.data.get('variants', [])
            if isinstance(variants, str):
                import json
                try:
                    variants = json.loads(variants)
                except Exception:
                    variants = []
            for v in variants:
                if isinstance(v, dict) and v.get('name') and v.get('price') is not None:
                    try:
                        ItemVariant.objects.create(menu_item=item, name=str(v['name']).strip(), price=v['price'])
                    except Exception:
                        pass
            return Response(OwnerMenuItemSerializer(item, context={'request': request}).data, status=201)
        return Response(serializer.errors, status=400)


class OwnerItemDetailView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def _get_item(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            item = MenuItem.objects.get(pk=pk, restaurant=r)
            return item, 200
        except MenuItem.DoesNotExist:
            return None, 404

    def get(self, request, pk):
        item, code = self._get_item(request, pk)
        if not item:
            return Response({'detail': 'Item not found or forbidden.'}, status=code)
        return Response(OwnerMenuItemSerializer(item, context={'request': request}).data)

    def patch(self, request, pk):
        item, code = self._get_item(request, pk)
        if not item:
            return Response({'detail': 'Item not found or forbidden.'}, status=code)
        r = get_owner_restaurant(request.user)
        s = OwnerMenuItemSerializer(item, data=request.data, partial=True, context={'request': request, 'restaurant': r})
        if s.is_valid():
            item = s.save()
            if item.menu_category and (not item.category or item.category == 'Main Course'):
                item.category = item.menu_category.name
                item.save(update_fields=['category'])
            if 'variants' in request.data:
                variants = request.data.get('variants', [])
                if isinstance(variants, str):
                    import json
                    try:
                        variants = json.loads(variants)
                    except Exception:
                        variants = []
                item.variants.all().delete()
                for v in variants:
                    if isinstance(v, dict) and v.get('name') and v.get('price') is not None:
                        try:
                            ItemVariant.objects.create(menu_item=item, name=str(v['name']).strip(), price=v['price'])
                        except Exception:
                            pass
            return Response(OwnerMenuItemSerializer(item, context={'request': request}).data)
        return Response(s.errors, status=400)

    def delete(self, request, pk):
        item, code = self._get_item(request, pk)
        if not item:
            return Response({'detail': 'Item not found or forbidden.'}, status=code)
        OrderItem.objects.filter(menu_item=item).update(menu_item=None)
        item.delete()
        return Response(status=204)


class OwnerItemToggleView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            item = MenuItem.objects.get(pk=pk)
            if item.restaurant != r:
                return Response({'detail': 'You cannot edit another restaurant products.'}, status=403)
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

        # Lazy check: auto-cancel stale PLACED orders older than 5 minutes
        five_mins_ago = timezone.now() - timedelta(minutes=5)
        stale_orders = Order.objects.filter(restaurant=r, status='PLACED', created_at__lt=five_mins_ago)
        for stale in stale_orders:
            stale.status = 'CANCELLED'
            stale.rejection_reason = 'Auto-cancelled: Restaurant did not accept within 5 minutes.'
            if stale.payment_method == 'WALLET' or stale.payment_status == 'PAID':
                w, _ = Wallet.objects.get_or_create(user=stale.user)
                w.balance += stale.total
                w.save(update_fields=['balance'])
                WalletTransaction.objects.create(
                    wallet=w,
                    amount=stale.total,
                    type='CREDIT',
                    description=f'Refund for auto-cancelled Order #{stale.id}'
                )
                stale.payment_status = 'REFUNDED'
            stale.save(update_fields=['status', 'rejection_reason', 'payment_status', 'updated_at'])
            OrderEvent.objects.create(order=stale, status='CANCELLED')
            Notification.objects.create(
                user=stale.user,
                title='Order Auto-Cancelled',
                body=f'Order #{stale.id} was auto-cancelled because the restaurant was unable to accept it in time. Full refund processed.',
                order=stale,
            )

        qs = Order.objects.filter(restaurant=r).select_related(
            'user', 'delivery_partner', 'delivery_partner__profile'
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
            try:
                from django.utils.dateparse import parse_datetime
                clean_val = updated_after.replace(' ', '+')
                parsed_dt = parse_datetime(clean_val) or parse_datetime(updated_after)
                if parsed_dt:
                    qs = qs.filter(updated_at__gt=parsed_dt)
                else:
                    qs = qs.filter(updated_at__gt=updated_after)
            except Exception:
                pass

        # For live board: if no filter, return active + recent 24h orders
        if not status_filter and not updated_after and not date_from:
            active_qs = Order.objects.filter(
                restaurant=r,
                status__in=['PLACED', 'ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']
            ).select_related('user', 'delivery_partner', 'delivery_partner__profile').prefetch_related('items__menu_item')
            recent_qs = Order.objects.filter(
                restaurant=r,
                created_at__gte=timezone.now() - timedelta(hours=24)
            ).select_related('user', 'delivery_partner', 'delivery_partner__profile').prefetch_related('items__menu_item')
            qs = (active_qs | recent_qs).distinct().order_by('-created_at')

        return Response(OwnerOrderSerializer(qs[:120], many=True).data)


class OwnerOrderAcceptView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            order = Order.objects.get(pk=pk, restaurant=r)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        # Enforce server-side transition rule
        if order.status != 'PLACED':
            return Response(
                {'detail': f'Conflict: Order #{order.id} is already in {order.status} state. Cannot accept.'},
                status=status.HTTP_409_CONFLICT
            )

        prep_time = int(request.data.get('prep_time_min') or r.prep_time_min or 20)
        if not order.delivery_otp:
            order.delivery_otp = f"{random.randint(1000, 9999)}"

        order.status = 'ACCEPTED'
        order.accepted_at = timezone.now()
        order.prep_time_min = prep_time
        order.save(update_fields=['status', 'accepted_at', 'prep_time_min', 'delivery_otp', 'updated_at'])
        OrderEvent.objects.create(order=order, status='ACCEPTED')

        # Customer notification
        Notification.objects.create(
            user=order.user,
            title='Order Accepted! 🎉',
            body=f'Your order #{order.id} has been accepted by {r.name}. Estimated prep time: {prep_time} mins.',
            order=order,
        )
        from ..notifications.service import notify_customer
        notify_customer('ORDER_ACCEPTED', order, extra={'prep': prep_time})
        # Owner confirmation notification
        Notification.objects.create(
            user=request.user,
            title=f'Order #{order.id} Accepted',
            body=f'Prep started ({prep_time} min).',
            order=order
        )
        # Notify available riders
        riders = User.objects.filter(profile__role__in=['RIDER', 'DELIVERY'], profile__is_online=True)[:5]
        for rider in riders:
            Notification.objects.create(
                user=rider,
                title='New Order Nearby!',
                body=f'Order #{order.id} accepted at {r.name}. Ready for delivery soon.',
                order=order
            )

        return Response({
            'status': 'ACCEPTED',
            'prep_time_min': prep_time,
            'delivery_otp': order.delivery_otp,
        })


class OwnerOrderRejectView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            order = Order.objects.get(pk=pk, restaurant=r)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status != 'PLACED':
            return Response(
                {'detail': f'Conflict: Order #{order.id} is already in {order.status} state. Cannot reject.'},
                status=status.HTTP_409_CONFLICT
            )

        reason = request.data.get('reason', '').strip() or 'Restaurant is currently busy and unable to accept this order.'
        order.status = 'REJECTED'
        order.rejection_reason = reason

        # Process refund for customer if paid
        if order.payment_method == 'WALLET' or order.payment_status == 'PAID':
            w, _ = Wallet.objects.get_or_create(user=order.user)
            w.balance += order.total
            w.save(update_fields=['balance'])
            WalletTransaction.objects.create(
                wallet=w,
                amount=order.total,
                type='CREDIT',
                description=f'Refund for rejected Order #{order.id}: {reason}'
            )
            order.payment_status = 'REFUNDED'
        else:
            order.payment_status = 'REFUNDED'

        order.save(update_fields=['status', 'rejection_reason', 'payment_status', 'updated_at'])
        OrderEvent.objects.create(order=order, status='REJECTED')

        Notification.objects.create(
            user=order.user,
            title='Order Rejected 😔',
            body=f'Your order #{order.id} was rejected by {r.name}. Reason: {reason}. Full refund processed.',
            order=order,
        )
        from ..notifications.service import notify_customer
        notify_customer('ORDER_REJECTED', order, extra={'reason': reason, 'refund': order.total})
        return Response({'status': 'REJECTED', 'payment_status': order.payment_status})


class OwnerOrderPreparingView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            order = Order.objects.get(pk=pk, restaurant=r)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status != 'ACCEPTED':
            return Response(
                {'detail': f'Conflict: Order #{order.id} is in {order.status} state, must be ACCEPTED to start preparing.'},
                status=status.HTTP_409_CONFLICT
            )

        order.status = 'PREPARING'
        order.save(update_fields=['status', 'updated_at'])
        OrderEvent.objects.create(order=order, status='PREPARING')

        Notification.objects.create(
            user=order.user,
            title='Meal is being prepared! 🍳',
            body=f'{r.name} is preparing your food.',
            order=order,
        )
        return Response({'status': 'PREPARING'})


class OwnerOrderReadyView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            order = Order.objects.get(pk=pk, restaurant=r)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status not in ['ACCEPTED', 'PREPARING']:
            return Response(
                {'detail': f'Conflict: Order #{order.id} is in {order.status} state, must be ACCEPTED or PREPARING to mark ready.'},
                status=status.HTTP_409_CONFLICT
            )

        if not order.delivery_otp:
            order.delivery_otp = f"{random.randint(1000, 9999)}"

        order.status = 'READY'
        order.save(update_fields=['status', 'delivery_otp', 'updated_at'])
        OrderEvent.objects.create(order=order, status='READY')

        Notification.objects.create(
            user=order.user,
            title='Order Ready for Pickup! 🍽️',
            body=f'Your order #{order.id} is packed and ready for delivery partner pickup.',
            order=order,
        )
        # Notify riders
        riders = User.objects.filter(profile__role__in=['RIDER', 'DELIVERY'], profile__is_online=True)[:5]
        for rider in riders:
            Notification.objects.create(
                user=rider,
                title='Pickup Ready!',
                body=f'Order #{order.id} at {r.name} is ready for pickup!',
                order=order
            )

        # Trigger auto-dispatch wave 1 if no rider assigned yet
        if order.delivery_partner is None:
            from ..dispatch import dispatch_order_wave
            dispatch_order_wave(order, wave=1)

        return Response({'status': 'READY', 'delivery_otp': order.delivery_otp})


class OwnerOrderStatusView(APIView):
    """POST /api/owner/orders/<pk>/status/ - dispatches to preparing/ready/accepted/rejected"""
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        new_status = request.data.get('status', '').upper()
        if new_status == 'PREPARING':
            return OwnerOrderPreparingView().post(request, pk)
        elif new_status == 'READY':
            return OwnerOrderReadyView().post(request, pk)
        elif new_status == 'ACCEPTED':
            return OwnerOrderAcceptView().post(request, pk)
        elif new_status == 'REJECTED':
            return OwnerOrderRejectView().post(request, pk)
        return Response({'detail': f'Invalid status {new_status}'}, status=status.HTTP_400_BAD_REQUEST)


class OwnerOrderDispatchView(APIView):
    """POST /api/owner/orders/<pk>/dispatch/ - Triggers auto-dispatch wave or manual rider dispatch (TC271, TC302, TC303, TC304)."""
    permission_classes = [IsApprovedRestaurantOwner]

    def post(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            order = Order.objects.get(pk=pk, restaurant=r)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        rider_id = request.data.get('rider_id')
        wave = int(request.data.get('wave', (order.dispatch_wave or 0) + 1))

        from ..dispatch import dispatch_order_wave, manual_dispatch_rider
        if rider_id:
            try:
                target_rider = User.objects.get(pk=rider_id, profile__role__in=['RIDER', 'DELIVERY'])
                result = manual_dispatch_rider(order, target_rider)
                return Response(result)
            except User.DoesNotExist:
                return Response({'detail': 'Rider not found.'}, status=status.HTTP_404_NOT_FOUND)

        result = dispatch_order_wave(order, wave=wave)
        return Response(result)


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
        coupons = Coupon.objects.filter(restaurant=r).prefetch_related('usages').order_by('-id')
        return Response(OwnerCouponSerializer(coupons, many=True).data)

    def post(self, request):
        r = get_owner_restaurant(request.user)
        try:
            data = request.data.copy()
        except Exception:
            data = request.data.dict() if hasattr(request.data, 'dict') else dict(request.data)

        # Normalize and validate code
        code = str(data.get('code', '')).strip().upper()
        if not code:
            return Response({'code': ['Coupon code is required.']}, status=400)
        if Coupon.objects.filter(code=code).exists():
            return Response({'code': ['A coupon with this code already exists.']}, status=400)
        data['code'] = code

        # Validate discount value
        dtype = data.get('discount_type', 'PERCENT')
        try:
            val = Decimal(str(data.get('value', 0)))
            if dtype == 'PERCENT' and not (1 <= val <= 100):
                return Response({'value': ['Percentage discount must be between 1 and 100.']}, status=400)
            elif dtype == 'FLAT' and val <= 0:
                return Response({'value': ['Flat discount must be greater than 0.']}, status=400)
        except Exception:
            return Response({'value': ['Invalid discount value.']}, status=400)

        # Validate dates
        valid_from = data.get('valid_from')
        valid_to = data.get('valid_to')
        if valid_from and valid_to and valid_to < valid_from:
            return Response({'valid_to': ['End date cannot be earlier than start date.']}, status=400)

        s = OwnerCouponSerializer(data=data)
        if s.is_valid():
            s.save(restaurant=r)
            return Response(s.data, status=201)
        return Response(s.errors, status=400)


class OwnerCouponDetailView(APIView):
    permission_classes = [IsApprovedRestaurantOwner]

    def _get(self, request, pk):
        r = get_owner_restaurant(request.user)
        try:
            return Coupon.objects.prefetch_related('usages').get(pk=pk, restaurant=r)
        except Coupon.DoesNotExist:
            return None

    def get(self, request, pk):
        coupon = self._get(request, pk)
        if not coupon:
            return Response({'detail': 'Coupon not found.'}, status=404)
        return Response(OwnerCouponSerializer(coupon).data)

    def patch(self, request, pk):
        coupon = self._get(request, pk)
        if not coupon:
            return Response({'detail': 'Coupon not found.'}, status=404)

        try:
            data = request.data.copy()
        except Exception:
            data = request.data.dict() if hasattr(request.data, 'dict') else dict(request.data)

        if 'code' in data:
            code = str(data.get('code', '')).strip().upper()
            if not code:
                return Response({'code': ['Coupon code cannot be empty.']}, status=400)
            if Coupon.objects.filter(code=code).exclude(pk=coupon.pk).exists():
                return Response({'code': ['A coupon with this code already exists.']}, status=400)
            data['code'] = code

        if 'value' in data or 'discount_type' in data:
            dtype = data.get('discount_type', coupon.discount_type)
            try:
                val = Decimal(str(data.get('value', coupon.value)))
                if dtype == 'PERCENT' and not (1 <= val <= 100):
                    return Response({'value': ['Percentage discount must be between 1 and 100.']}, status=400)
                elif dtype == 'FLAT' and val <= 0:
                    return Response({'value': ['Flat discount must be greater than 0.']}, status=400)
            except Exception:
                return Response({'value': ['Invalid discount value.']}, status=400)

        s = OwnerCouponSerializer(coupon, data=data, partial=True)
        if s.is_valid():
            s.save()
            return Response(s.data)
        return Response(s.errors, status=400)

    def delete(self, request, pk):
        coupon = self._get(request, pk)
        if not coupon:
            return Response({'detail': 'Coupon not found.'}, status=404)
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
