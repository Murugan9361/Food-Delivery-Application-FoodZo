from datetime import timedelta
from decimal import Decimal
import math
import random

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.core.cache import cache
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from ..models import (
    Restaurant, MenuItem, ItemVariant, Addon, Order, OrderItem,
    Coupon, CouponUsage, Address, Favorite, Review, OrderEvent, Wallet,
    WalletTransaction, Notification, Collection, SupportTicket, CustomerProfile
)
from ..serializers import (
    RestaurantDetailSerializer, RestaurantListSerializer,
    OrderSerializer, OrderCreateSerializer, MenuItemSerializer,
    AddressSerializer, ReviewSerializer, CouponSerializer,
    UserProfileSerializer, WalletSerializer, NotificationSerializer,
    CollectionSerializer, SupportTicketSerializer
)
from ..permissions import IsCustomer
from ..utils import validate_coordinates, haversine
from ..email_service import send_email_async


class SearchThrottle(UserRateThrottle):
    rate = '30/min'


class LocationThrottle(UserRateThrottle):
    scope = 'location'


def check_auto_cancel_orders():
    """Lazy check: Cancel orders in PLACED status older than 5 minutes and refund wallet payments."""
    cutoff = timezone.now() - timedelta(minutes=5)
    stale_orders = Order.objects.filter(status='PLACED', created_at__lte=cutoff)
    for o in stale_orders:
        o.status = 'CANCELLED'
        o.save(update_fields=['status'])
        OrderEvent.objects.create(order=o, status='CANCELLED')
        # If paid by wallet, refund
        if o.payment_method == 'WALLET' and o.payment_status == 'PAID':
            try:
                wallet = Wallet.objects.get(user=o.user)
                wallet.balance += o.total
                wallet.save(update_fields=['balance'])
                WalletTransaction.objects.create(
                    wallet=wallet, amount=o.total, type='CREDIT',
                    description=f'Refund for auto-cancelled Order #{o.id}'
                )
                o.payment_status = 'REFUNDED'
                o.save(update_fields=['payment_status'])
            except Wallet.DoesNotExist:
                pass
        Notification.objects.create(
            user=o.user,
            title='Order Cancelled',
            body=f'Order #{o.id} was automatically cancelled because the restaurant did not accept it within 5 minutes. Full refund processed if paid.',
            order=o
        )


BANNERS_DATA = [
    {
        'id': 1,
        'title': '50% OFF up to ₹100',
        'subtitle': 'Use code WELCOME50 on your first order',
        'code': 'WELCOME50',
        'image': 'https://images.unsplash.com/photo-1504674900247-0877df9cc836?w=800&auto=format&fit=crop&q=80',
        'bg_gradient': 'linear-gradient(135deg, #FF6B35 0%, #FFA07A 100%)',
    },
    {
        'id': 2,
        'title': 'Flat ₹75 OFF on Biryani Feast',
        'subtitle': 'Orders above ₹399 · Use FLAT75',
        'code': 'FLAT75',
        'image': 'https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=800&auto=format&fit=crop&q=80',
        'bg_gradient': 'linear-gradient(135deg, #7C3AED 0%, #C084FC 100%)',
    },
    {
        'id': 3,
        'title': 'Free Delivery on All Orders',
        'subtitle': 'Valid on orders above ₹199 · Use FREEDEL',
        'code': 'FREEDEL',
        'image': 'https://images.unsplash.com/photo-1513104890138-7c749659a591?w=800&auto=format&fit=crop&q=80',
        'bg_gradient': 'linear-gradient(135deg, #059669 0%, #34D399 100%)',
    },
    {
        'id': 4,
        'title': 'Sweet Cravings? 20% OFF',
        'subtitle': 'Top dessert parlors · Use SWEET20',
        'code': 'SWEET20',
        'image': 'https://images.unsplash.com/photo-1551024709-8f23befc6f87?w=800&auto=format&fit=crop&q=80',
        'bg_gradient': 'linear-gradient(135deg, #DB2777 0%, #F472B6 100%)',
    },
]

CUISINES_DATA = [
    {'name': 'All', 'icon': 'Utensils'},
    {'name': 'South Indian', 'icon': 'Coffee'},
    {'name': 'Biryani', 'icon': 'Flame'},
    {'name': 'North Indian', 'icon': 'Soup'},
    {'name': 'Pizza', 'icon': 'Pizza'},
    {'name': 'Burgers', 'icon': 'Sandwich'},
    {'name': 'Chinese', 'icon': 'UtensilsCrossed'},
    {'name': 'Desserts', 'icon': 'Cake'},
]


class BannersView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(BANNERS_DATA)


class CuisinesView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(CUISINES_DATA)


class RestaurantListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        check_auto_cancel_orders()
        qs = Restaurant.objects.filter(is_approved=True).prefetch_related('items')

        # Cache user favorites to prevent N+1
        if request.user.is_authenticated:
            request._cached_user_favs = set(
                Favorite.objects.filter(user=request.user).values_list('restaurant_id', flat=True)
            )

        # GPS coordinates
        user_lat = request.query_params.get('lat')
        user_lng = request.query_params.get('lng')
        has_coords = False
        u_lat, u_lng = None, None
        if user_lat and user_lng:
            try:
                u_lat = float(user_lat)
                u_lng = float(user_lng)
                has_coords = True
            except ValueError:
                pass

        # Optional bounding box pre-filter if radius provided
        radius_km = request.query_params.get('radius_km')
        if has_coords and radius_km:
            try:
                r_km = float(radius_km)
                lat_deg = r_km / 111.0
                lng_deg = r_km / (111.0 * max(0.1, math.cos(math.radians(u_lat))))
                qs = qs.filter(
                    lat__gte=u_lat - lat_deg, lat__lte=u_lat + lat_deg,
                    lng__gte=u_lng - lng_deg, lng__lte=u_lng + lng_deg
                )
            except ValueError:
                pass

        # Search query
        q = request.query_params.get('q', '').strip()
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(cuisine__icontains=q) | Q(cuisines__icontains=q))

        # Cuisine filter
        cuisine = request.query_params.get('cuisine', '').strip()
        if cuisine and cuisine.lower() != 'all':
            qs = qs.filter(Q(cuisine__icontains=cuisine) | Q(cuisines__icontains=cuisine))

        # Pure veg filter
        if request.query_params.get('veg') == '1':
            qs = qs.filter(is_pure_veg=True)

        # Rating filter
        rating_gte = request.query_params.get('rating_gte')
        if rating_gte:
            try:
                qs = qs.filter(avg_rating__gte=float(rating_gte))
            except ValueError:
                pass

        # Offers filter
        if request.query_params.get('offers') == '1':
            qs = qs.filter(~Q(offer_text=''))

        # Calculate distances if user coordinates available
        restaurants_list = list(qs)
        if has_coords:
            for r in restaurants_list:
                dist_meters = haversine(u_lat, u_lng, float(r.lat), float(r.lng))
                r._computed_distance = round(dist_meters / 1000.0, 1)

            # Serviceable filter
            if request.query_params.get('serviceable_only') == '1':
                restaurants_list = [
                    r for r in restaurants_list
                    if r._computed_distance <= float(r.delivery_radius_km or 7)
                ]

        # Sorting
        sort = request.query_params.get('sort', 'relevance')
        if sort == 'rating':
            restaurants_list.sort(key=lambda r: (r.avg_rating, r.rating_count), reverse=True)
        elif sort == 'delivery_time':
            restaurants_list.sort(key=lambda r: r.delivery_time_min)
        elif sort == 'cost_low':
            restaurants_list.sort(key=lambda r: r.price_for_two)
        elif sort == 'cost_high':
            restaurants_list.sort(key=lambda r: r.price_for_two, reverse=True)
        elif sort == 'distance' and has_coords:
            restaurants_list.sort(key=lambda r: getattr(r, '_computed_distance', 9999))
        else:
            # Relevance: open first, accepting orders, then rating
            restaurants_list.sort(key=lambda r: (r.is_accepting_orders, r.is_open, r.avg_rating), reverse=True)

        from rest_framework.pagination import PageNumberPagination
        paginator = PageNumberPagination()
        paginator.page_size = 12
        result = paginator.paginate_queryset(restaurants_list, request)
        serializer = RestaurantListSerializer(result, many=True, context={'request': request})
        return paginator.get_paginated_response(serializer.data)


class RestaurantDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        try:
            restaurant = Restaurant.objects.prefetch_related(
                'items__variants', 'items__addon_groups__addons',
                'categories__items', 'reviews__user'
            ).get(pk=pk)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        # Compute distance if lat/lng passed
        user_lat = request.query_params.get('lat')
        user_lng = request.query_params.get('lng')
        if user_lat and user_lng:
            try:
                dist_m = haversine(float(user_lat), float(user_lng), float(restaurant.lat), float(restaurant.lng))
                restaurant._computed_distance = round(dist_m / 1000.0, 1)
            except ValueError:
                pass

        serializer = RestaurantDetailSerializer(restaurant, context={'request': request})
        return Response(serializer.data)


class SearchSuggestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [SearchThrottle]

    def get(self, request):
        q = request.query_params.get('q', '').strip()
        if not q or len(q) < 2:
            return Response({'restaurants': [], 'dishes': []})

        restaurants = Restaurant.objects.filter(
            Q(name__icontains=q) | Q(cuisine__icontains=q) | Q(cuisines__icontains=q),
            is_approved=True
        )[:5]

        dishes = MenuItem.objects.filter(
            name__icontains=q, is_available=True, restaurant__is_approved=True
        ).select_related('restaurant')[:8]

        return Response({
            'restaurants': [
                {
                    'id': r.id,
                    'name': r.name,
                    'cuisine': r.cuisine,
                    'image_url': r.image_url,
                    'avg_rating': float(r.avg_rating),
                    'delivery_time_min': r.delivery_time_min,
                }
                for r in restaurants
            ],
            'dishes': [
                {
                    'id': d.id,
                    'name': d.name,
                    'price': float(d.price),
                    'is_veg': d.is_veg,
                    'restaurant_id': d.restaurant.id,
                    'restaurant_name': d.restaurant.name,
                    'image_url': d.image_url,
                }
                for d in dishes
            ]
        })


class CouponListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        now = timezone.now()
        restaurant_id = request.query_params.get('restaurant')
        qs = Coupon.objects.filter(is_active=True).filter(
            Q(valid_from__isnull=True) | Q(valid_from__lte=now)
        ).filter(
            Q(valid_to__isnull=True) | Q(valid_to__gte=now)
        )
        if restaurant_id:
            qs = qs.filter(Q(restaurant_id=restaurant_id) | Q(restaurant__isnull=True))
        else:
            qs = qs.filter(restaurant__isnull=True)

        return Response(CouponSerializer(qs, many=True).data)


class RestaurantOffersView(APIView):
    """GET /api/restaurants/<restaurant_id>/offers/ - returns active visible coupons for this restaurant."""
    permission_classes = [AllowAny]

    def get(self, request, restaurant_id):
        now = timezone.now()
        qs = Coupon.objects.filter(is_active=True, is_visible=True).filter(
            Q(restaurant_id=restaurant_id) | Q(restaurant__isnull=True)
        )
        if qs.exists():
            valid_list = []
            for c in qs:
                if c.valid_from and c.valid_from > now:
                    continue
                if c.valid_to and c.valid_to < now:
                    continue
                if c.usage_limit_total and c.usages.count() >= c.usage_limit_total:
                    continue
                valid_list.append(c)
            return Response(CouponSerializer(valid_list, many=True).data)
        return Response([])


class CouponValidateView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request):
        code = request.data.get('code', '').strip().upper()
        subtotal = Decimal(str(request.data.get('subtotal', 0)))
        restaurant_id = request.data.get('restaurant_id')

        try:
            coupon = Coupon.objects.get(code=code, is_active=True)
        except Coupon.DoesNotExist:
            return Response({'valid': False, 'detail': 'Invalid coupon code.'}, status=status.HTTP_400_BAD_REQUEST)

        # Check restaurant restriction
        if coupon.restaurant_id and restaurant_id and coupon.restaurant_id != int(restaurant_id):
            return Response({
                'valid': False,
                'detail': f'This coupon is valid only at {coupon.restaurant.name}.'
            }, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        if coupon.valid_from and coupon.valid_from > now:
            return Response({'valid': False, 'detail': 'Coupon not yet active.'}, status=status.HTTP_400_BAD_REQUEST)
        if coupon.valid_to and coupon.valid_to < now:
            return Response({'valid': False, 'detail': 'Coupon has expired.'}, status=status.HTTP_400_BAD_REQUEST)

        # Check total usage limit
        if coupon.usage_limit_total and coupon.usages.count() >= coupon.usage_limit_total:
            return Response({'valid': False, 'detail': 'Coupon usage limit has been reached.'}, status=status.HTTP_400_BAD_REQUEST)

        # Check per-user usage limit
        if coupon.usage_limit_per_user and coupon.usages.filter(user=request.user).count() >= coupon.usage_limit_per_user:
            return Response({
                'valid': False,
                'detail': f'You have already redeemed this coupon {coupon.usage_limit_per_user} time(s).'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Check applicable days
        if coupon.applicable_days and isinstance(coupon.applicable_days, list) and len(coupon.applicable_days) > 0:
            today_name = now.strftime('%A').lower()
            allowed = [str(d).lower() for d in coupon.applicable_days]
            if today_name not in allowed:
                return Response({
                    'valid': False,
                    'detail': f'This coupon is valid only on {", ".join(coupon.applicable_days)}.'
                }, status=status.HTTP_400_BAD_REQUEST)

        if subtotal < coupon.min_order:
            return Response({
                'valid': False,
                'detail': f'Minimum order value of ₹{coupon.min_order} required for this coupon.'
            }, status=status.HTTP_400_BAD_REQUEST)

        if coupon.first_order_only:
            past_orders = Order.objects.filter(user=request.user).exclude(status='CANCELLED').exists()
            if past_orders:
                return Response({
                    'valid': False,
                    'detail': 'Coupon is valid only for your first order.'
                }, status=status.HTTP_400_BAD_REQUEST)

        if coupon.discount_type == 'PERCENT':
            discount = round((subtotal * coupon.value) / Decimal('100.0'), 2)
            if coupon.max_discount and discount > coupon.max_discount:
                discount = coupon.max_discount
        else:
            discount = min(subtotal, coupon.value)

        return Response({
            'valid': True,
            'code': coupon.code,
            'discount': float(discount),
            'description': coupon.description,
            'title': coupon.title,
        })


class AddressListCreateView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request):
        addresses = Address.objects.filter(user=request.user).order_by('-is_default', '-id')
        return Response(AddressSerializer(addresses, many=True).data)

    def post(self, request):
        serializer = AddressSerializer(data=request.data)
        if serializer.is_valid():
            if serializer.validated_data.get('is_default'):
                Address.objects.filter(user=request.user).update(is_default=False)
            addr = serializer.save(user=request.user)
            return Response(AddressSerializer(addr).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AddressDetailView(APIView):
    permission_classes = [IsCustomer]

    def patch(self, request, pk):
        try:
            addr = Address.objects.get(pk=pk, user=request.user)
        except Address.DoesNotExist:
            return Response({'detail': 'Address not found.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = AddressSerializer(addr, data=request.data, partial=True)
        if serializer.is_valid():
            if serializer.validated_data.get('is_default'):
                Address.objects.filter(user=request.user).exclude(pk=pk).update(is_default=False)
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        try:
            addr = Address.objects.get(pk=pk, user=request.user)
        except Address.DoesNotExist:
            return Response({'detail': 'Address not found.'}, status=status.HTTP_404_NOT_FOUND)
        addr.delete()
        return Response({'status': 'deleted'}, status=status.HTTP_204_NO_CONTENT)


class FavoriteToggleView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, restaurant_id):
        try:
            restaurant = Restaurant.objects.get(pk=restaurant_id)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)

        fav, created = Favorite.objects.get_or_create(user=request.user, restaurant=restaurant)
        if not created:
            fav.delete()
            return Response({'is_favorite': False, 'message': 'Removed from favorites.'})
        return Response({'is_favorite': True, 'message': 'Added to favorites.'})


class FavoriteListView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request):
        favs = Favorite.objects.filter(user=request.user).select_related('restaurant')
        restaurants = [f.restaurant for f in favs]
        serializer = RestaurantListSerializer(restaurants, many=True, context={'request': request})
        return Response(serializer.data)


class OrderCreateView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request):
        check_auto_cancel_orders()

        # Check blocked customer (TC370 & TC865)
        cp = CustomerProfile.objects.filter(user=request.user).first()
        if cp and cp.is_blocked:
            reason = cp.blocked_reason or 'Contact support for details.'
            return Response({'detail': f'Your account has been blocked: {reason}'}, status=status.HTTP_403_FORBIDDEN)

        # TC866: Double click protection (Idempotency key or rapid duplicate submission)
        idemp_key = request.headers.get('Idempotency-Key') or request.data.get('idempotency_key')
        if idemp_key:
            cached_order_id = cache.get(f"order_idemp_{request.user.id}_{idemp_key}")
            if cached_order_id:
                existing = Order.objects.filter(id=cached_order_id).first()
                if existing:
                    return Response(OrderSerializer(existing, context={'request': request}).data, status=status.HTTP_200_OK)

        serializer = OrderCreateSerializer(data=request.data, context={'request': request})
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data

        try:
            restaurant = Restaurant.objects.get(pk=data['restaurant'])
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_400_BAD_REQUEST)

        if not restaurant.is_approved:
            return Response({'detail': 'Restaurant is currently unavailable.'}, status=status.HTTP_400_BAD_REQUEST)

        if not restaurant.is_accepting_orders:
            return Response({'detail': f'{restaurant.name} is currently not accepting orders.'}, status=status.HTTP_400_BAD_REQUEST)

        if not restaurant.is_currently_open:
            return Response({'detail': f'{restaurant.name} is currently closed.'}, status=status.HTTP_400_BAD_REQUEST)

        # Resolve destination address & lat/lng
        dest_lat = data.get('dest_lat')
        dest_lng = data.get('dest_lng')
        address_text = data.get('address', '')

        if data.get('address_id'):
            try:
                saved_addr = Address.objects.get(id=data['address_id'], user=request.user)
                dest_lat = saved_addr.lat
                dest_lng = saved_addr.lng
                address_text = f"{saved_addr.label}: {saved_addr.address_line}"
                if saved_addr.landmark:
                    address_text += f" (Near {saved_addr.landmark})"
            except Address.DoesNotExist:
                return Response({'detail': 'Saved address not found.'}, status=status.HTTP_400_BAD_REQUEST)

        if dest_lat is None or dest_lng is None or not address_text:
            return Response({'detail': 'Delivery address and coordinates are required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            validate_coordinates(dest_lat, dest_lng)
        except ValueError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        # Check delivery radius
        dist_meters = haversine(float(restaurant.lat), float(restaurant.lng), float(dest_lat), float(dest_lng))
        dist_km = dist_meters / 1000.0
        max_radius = float(restaurant.delivery_radius_km or 7.0)
        if dist_km > max_radius:
            return Response({
                'detail': f'Delivery location ({dist_km:.1f} km away) is outside {restaurant.name}\'s delivery radius of {max_radius:.1f} km.'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Check scheduling (TC296, TC297)
        scheduled_for = data.get('scheduled_for')
        if scheduled_for:
            if scheduled_for < timezone.now() + timedelta(minutes=30):
                return Response({
                    'detail': 'Scheduled delivery must be at least 30 minutes in advance.'
                }, status=status.HTTP_400_BAD_REQUEST)

            if restaurant.opening_time and restaurant.closing_time:
                try:
                    sched_time = scheduled_for.astimezone(timezone.get_current_timezone()).time()
                except Exception:
                    sched_time = scheduled_for.time()
                if restaurant.opening_time <= restaurant.closing_time:
                    if not (restaurant.opening_time <= sched_time <= restaurant.closing_time):
                        return Response({
                            'detail': f'Scheduled delivery time is outside restaurant opening hours ({restaurant.opening_time.strftime("%H:%M")} - {restaurant.closing_time.strftime("%H:%M")}).'
                        }, status=status.HTTP_400_BAD_REQUEST)
                else:
                    if not (sched_time >= restaurant.opening_time or sched_time <= restaurant.closing_time):
                        return Response({
                            'detail': f'Scheduled delivery time is outside restaurant opening hours ({restaurant.opening_time.strftime("%H:%M")} - {restaurant.closing_time.strftime("%H:%M")}).'
                        }, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            menu_item_ids = [item['menu_item'] for item in data['items']]
            menu_items = {
                mi.id: mi for mi in MenuItem.objects.filter(
                    id__in=menu_item_ids, restaurant=restaurant
                ).prefetch_related('variants', 'addon_groups__addons')
            }

            for item_data in data['items']:
                mid = item_data['menu_item']
                if mid not in menu_items:
                    return Response(
                        {'detail': f'Item ID {mid} does not belong to {restaurant.name}.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                if not menu_items[mid].is_available:
                    return Response(
                        {'detail': f'{menu_items[mid].name} is currently sold out.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

            # Compute Subtotal and item unit prices from DB
            subtotal = Decimal('0.00')
            processed_items = []

            for item_data in data['items']:
                mi = menu_items[item_data['menu_item']]
                item_qty = item_data['quantity']
                variant_name = item_data.get('variant_name', '').strip()
                addons_data = item_data.get('addons', [])

                # Determine base / variant price
                unit_price = mi.price
                if variant_name:
                    variant = mi.variants.filter(name__iexact=variant_name).first()
                    if variant:
                        unit_price = variant.price

                # Validate and sum addons
                validated_addons = []
                if addons_data:
                    for ad in addons_data:
                        ad_id = ad.get('id')
                        ad_obj = Addon.objects.filter(pk=ad_id, group__menu_item=mi, is_available=True).first()
                        if ad_obj:
                            unit_price += ad_obj.price
                            validated_addons.append({'id': ad_obj.id, 'name': ad_obj.name, 'price': float(ad_obj.price)})

                line_price = unit_price * item_qty
                subtotal += line_price

                processed_items.append({
                    'menu_item': mi,
                    'quantity': item_qty,
                    'unit_price': unit_price,
                    'price': line_price,
                    'variant_name': variant_name,
                    'addons': validated_addons,
                })

            # Check min order
            if subtotal < restaurant.min_order:
                return Response({
                    'detail': f'Minimum order amount for {restaurant.name} is ₹{restaurant.min_order}.'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Compute Delivery Fee from PlatformSetting (TC378)
            from ..models import PlatformSetting
            ps = PlatformSetting.get_settings()

            if subtotal >= ps.free_delivery_above:
                delivery_fee = Decimal('0.00')
            else:
                raw_fee = ps.delivery_fee_base + (Decimal(str(dist_km)) * ps.delivery_fee_per_km)
                delivery_fee = min(ps.delivery_fee_cap, max(ps.delivery_fee_base, round(raw_fee, 2)))

            # Tax and platform fee from PlatformSetting
            tax = round(subtotal * (ps.tax_percent / Decimal('100.00')), 2)
            platform_fee = ps.platform_fee
            tip = Decimal(str(data.get('tip', 0)))

            # Packaging Charge
            packaging_charge = Decimal(str(restaurant.packaging_charge or 0))

            # Validate Coupon
            discount = Decimal('0.00')
            coupon_code = data.get('coupon_code', '').strip().upper()
            applied_coupon = None
            if coupon_code:
                try:
                    c = Coupon.objects.get(code=coupon_code, is_active=True)
                    # Check restaurant restriction
                    if not c.restaurant or c.restaurant_id == restaurant.id:
                        now = timezone.now()
                        is_valid = True
                        if c.valid_from and c.valid_from > now: is_valid = False
                        if c.valid_to and c.valid_to < now: is_valid = False
                        if subtotal < c.min_order: is_valid = False
                        if c.usage_limit_total and c.usages.count() >= c.usage_limit_total: is_valid = False
                        if c.usage_limit_per_user and c.usages.filter(user=request.user).count() >= c.usage_limit_per_user: is_valid = False
                        if c.applicable_days and isinstance(c.applicable_days, list) and len(c.applicable_days) > 0:
                            today_name = now.strftime('%A').lower()
                            allowed = [str(d).lower() for d in c.applicable_days]
                            if today_name not in allowed: is_valid = False
                        if c.first_order_only and Order.objects.filter(user=request.user).exclude(status='CANCELLED').exists():
                            is_valid = False

                        if is_valid:
                            applied_coupon = c
                            if c.discount_type == 'PERCENT':
                                discount = round((subtotal * c.value) / Decimal('100.0'), 2)
                                if c.max_discount and discount > c.max_discount:
                                    discount = c.max_discount
                            else:
                                discount = min(subtotal, c.value)
                        else:
                            coupon_code = ''
                    else:
                        coupon_code = ''
                except Coupon.DoesNotExist:
                    coupon_code = ''

            # Total (including packaging charge)
            total = max(Decimal('0.00'), (subtotal + delivery_fee + tax + platform_fee + tip + packaging_charge - discount))

            # Rider payout = 60% of delivery_fee + full tip
            rider_payout = round((delivery_fee * Decimal('0.60')) + tip, 2)

            # Estimated minutes = restaurant prep time + delivery time min + 3 min per km
            prep_est = restaurant.prep_time_min or 20
            est_mins = prep_est + int(dist_km * 3)

            # Restaurant earning & commission
            comm_pct = Decimal(str(restaurant.commission_percent or 15))
            commission_amount = round((subtotal - discount) * (comm_pct / Decimal('100.0')), 2)
            restaurant_earning = max(Decimal('0.00'), (subtotal - discount) - commission_amount + packaging_charge)

            # Payment handling
            payment_method = data.get('payment_method', 'COD')
            payment_status = 'PENDING'

            if payment_method in ['UPI', 'CARD']:
                payment_status = 'PAID'
            elif payment_method == 'WALLET':
                wallet, _ = Wallet.objects.get_or_create(user=request.user)
                if wallet.balance < total:
                    return Response({
                        'detail': f'Insufficient wallet balance (₹{wallet.balance}). Please top up or choose another payment method.'
                    }, status=status.HTTP_400_BAD_REQUEST)
                wallet.balance -= total
                wallet.save(update_fields=['balance'])
                payment_status = 'PAID'

            # 4-digit Delivery OTP
            delivery_otp = f"{random.randint(1000, 9999)}"

            order = Order.objects.create(
                user=request.user,
                restaurant=restaurant,
                address=address_text,
                phone=data['phone'],
                dest_lat=dest_lat,
                dest_lng=dest_lng,
                subtotal=subtotal,
                delivery_fee=delivery_fee,
                tax=tax,
                platform_fee=platform_fee,
                discount=discount,
                tip=tip,
                total=total,
                restaurant_earning=restaurant_earning,
                commission_amount=commission_amount,
                coupon_code=coupon_code,
                payment_method=payment_method,
                payment_status=payment_status,
                instructions=data.get('instructions', ''),
                scheduled_for=scheduled_for,
                rider_payout=rider_payout,
                estimated_minutes=est_mins,
                delivery_otp=delivery_otp,
            )

            # Record CouponUsage if coupon was applied
            if applied_coupon and discount > 0:
                CouponUsage.objects.create(
                    coupon=applied_coupon,
                    user=request.user,
                    order=order,
                    amount=discount
                )

            # Record wallet debit transaction after order ID is available
            if payment_method == 'WALLET':
                WalletTransaction.objects.create(
                    wallet=wallet,
                    amount=total,
                    type='DEBIT',
                    description=f'Payment for Order #{order.id}'
                )

            # Create items with variant and addon snapshots
            order_items = [
                OrderItem(
                    order=order,
                    menu_item=pi['menu_item'],
                    item_name=pi['menu_item'].name,
                    quantity=pi['quantity'],
                    price=pi['price'],
                    unit_price=pi['unit_price'],
                    variant_name=pi['variant_name'],
                    addons=pi['addons'],
                )
                for pi in processed_items
            ]
            OrderItem.objects.bulk_create(order_items)

            # Create initial OrderEvent
            OrderEvent.objects.create(order=order, status='PLACED')

            # Create RiderBoard snapshot and notify superadmin & owner (TC716)
            from ..rider_board import create_or_update_rider_board
            create_or_update_rider_board(order)

            # Create user notification
            Notification.objects.create(
                user=request.user,
                title='Order Placed Successfully! 🎉',
                body=f'Your order #{order.id} from {restaurant.name} has been placed. Total: ₹{total}.',
                order=order,
            )

            # Send notifications (SMS + Email)
            from ..notifications.service import notify_customer
            notify_customer('ORDER_PLACED', order)

        full_order = Order.objects.select_related(
            'restaurant', 'delivery_partner'
        ).prefetch_related('items__menu_item', 'events', 'review').get(pk=order.pk)

        if idemp_key:
            cache.set(f"order_idemp_{request.user.id}_{idemp_key}", order.pk, timeout=60)

        return Response(OrderSerializer(full_order).data, status=status.HTTP_201_CREATED)


class OrderListView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request):
        check_auto_cancel_orders()
        orders = Order.objects.filter(user=request.user).select_related(
            'restaurant', 'delivery_partner'
        ).prefetch_related('items__menu_item', 'events', 'review').order_by('-created_at')

        from rest_framework.pagination import PageNumberPagination
        paginator = PageNumberPagination()
        paginator.page_size = 10
        result = paginator.paginate_queryset(orders, request)
        serializer = OrderSerializer(result, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        return OrderCreateView().post(request)


class OrderDetailView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request, pk):
        check_auto_cancel_orders()
        try:
            order = Order.objects.select_related(
                'restaurant', 'delivery_partner'
            ).prefetch_related('items__menu_item', 'events', 'review').get(pk=pk, user=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(OrderSerializer(order, context={'request': request}).data)


class OrderCancelView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, user=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status != 'PLACED':
            return Response(
                {'detail': f'Cannot cancel order in "{order.get_status_display()}" status.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        order.status = 'CANCELLED'
        order.save(update_fields=['status'])
        OrderEvent.objects.create(order=order, status='CANCELLED')

        # If paid via wallet, refund balance
        if order.payment_method == 'WALLET' and order.payment_status == 'PAID':
            try:
                wallet = Wallet.objects.get(user=request.user)
                wallet.balance += order.total
                wallet.save(update_fields=['balance'])
                WalletTransaction.objects.create(
                    wallet=wallet, amount=order.total, type='CREDIT',
                    description=f'Refund for cancelled Order #{order.id}'
                )
                order.payment_status = 'REFUNDED'
                order.save(update_fields=['payment_status'])
            except Wallet.DoesNotExist:
                pass

        Notification.objects.create(
            user=request.user,
            title='Order Cancelled',
            body=f'Order #{order.id} has been cancelled.',
            order=order
        )

        from ..notifications.service import notify_customer
        notify_customer('ORDER_CANCELLED', order, extra={'reason': 'Customer cancelled', 'refund': order.total})

        return Response({'status': 'CANCELLED', 'message': 'Order successfully cancelled.'})


class OrderReorderView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, pk):
        try:
            order = Order.objects.prefetch_related('items__menu_item', 'restaurant').get(pk=pk, user=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        available_items = []
        for item in order.items.all():
            mi = item.menu_item
            if mi.is_available:
                available_items.append({
                    'id': mi.id,
                    'name': mi.name,
                    'price': float(item.unit_price or mi.price),
                    'is_veg': mi.is_veg,
                    'image_url': mi.image_url,
                    'qty': item.quantity,
                    'variant_name': item.variant_name,
                    'addons': item.addons,
                })

        return Response({
            'restaurant_id': order.restaurant.id,
            'restaurant_name': order.restaurant.name,
            'items': available_items,
        })


class OrderReviewView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, user=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status != 'DELIVERED':
            return Response({'detail': 'Reviews can only be submitted after the order is DELIVERED.'}, status=status.HTTP_400_BAD_REQUEST)

        if hasattr(order, 'review'):
            return Response({'detail': 'You have already reviewed this order.'}, status=status.HTTP_400_BAD_REQUEST)

        rest_rating = int(request.data.get('restaurant_rating', 5))
        rider_rating = request.data.get('rider_rating')
        if rider_rating is not None:
            rider_rating = int(rider_rating)
        comment = request.data.get('comment', '').strip()

        if not (1 <= rest_rating <= 5):
            return Response({'detail': 'Restaurant rating must be between 1 and 5.'}, status=status.HTTP_400_BAD_REQUEST)

        review = Review.objects.create(
            order=order,
            user=request.user,
            restaurant=order.restaurant,
            restaurant_rating=rest_rating,
            rider_rating=rider_rating,
            comment=comment,
        )

        # Update restaurant average rating
        rest = order.restaurant
        all_revs = Review.objects.filter(restaurant=rest)
        count = all_revs.count()
        avg = sum(r.restaurant_rating for r in all_revs) / float(count)
        rest.avg_rating = round(Decimal(str(avg)), 1)
        rest.rating_count = count
        rest.save(update_fields=['avg_rating', 'rating_count'])

        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)


class OrderRateRiderView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, user=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status != 'DELIVERED':
            return Response({'detail': 'Rider can only be rated after delivery.'}, status=status.HTTP_400_BAD_REQUEST)

        if not order.delivery_partner:
            return Response({'detail': 'No rider was assigned to this order.'}, status=status.HTTP_400_BAD_REQUEST)

        from ..models import RiderRating
        if hasattr(order, 'rider_rating'):
            return Response({'detail': 'You have already rated the rider for this order.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            rating_val = int(request.data.get('rating', 5))
            if not 1 <= rating_val <= 5:
                raise ValueError()
        except (TypeError, ValueError):
            return Response({'detail': 'Rating must be an integer between 1 and 5.'}, status=status.HTTP_400_BAD_REQUEST)

        comment = request.data.get('comment', '').strip()

        rider_rating = RiderRating.objects.create(
            order=order,
            rider=order.delivery_partner,
            customer=request.user,
            rating=rating_val,
            comment=comment
        )

        return Response({
            'id': rider_rating.id,
            'rating': rider_rating.rating,
            'comment': rider_rating.comment,
            'message': 'Thank you! Rider rated successfully.'
        }, status=status.HTTP_201_CREATED)


class CustomerOrderMessagesView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, user=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        from ..models import OrderMessage
        msgs = OrderMessage.objects.filter(order=order).order_by('created_at')
        return Response([
            {
                'id': m.id,
                'sender': m.sender.username,
                'sender_role': m.sender_role,
                'text': m.text,
                'created_at': m.created_at.isoformat()
            } for m in msgs
        ])

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, user=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status not in ['ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']:
            return Response({'detail': 'Chat is only active during order delivery.'}, status=status.HTTP_400_BAD_REQUEST)

        raw_text = request.data.get('text', '').strip()
        if not raw_text:
            return Response({'detail': 'Message cannot be empty.'}, status=status.HTTP_400_BAD_REQUEST)

        from .rider_views import clean_profanity
        clean_text = clean_profanity(raw_text)

        from ..models import OrderMessage
        msg = OrderMessage.objects.create(
            order=order,
            sender=request.user,
            sender_role='CUSTOMER',
            text=clean_text
        )

        return Response({
            'id': msg.id,
            'sender': request.user.username,
            'sender_role': 'CUSTOMER',
            'text': clean_text,
            'created_at': msg.created_at.isoformat()
        }, status=status.HTTP_201_CREATED)


class CustomerCallProxyView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, user=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        ext = f"{order.id:04d}"
        return Response({
            'proxy_number': f"+91 8000-FOODZO-{ext}",
            'display_number': f"+91 8000 366 396 ext {ext}",
            'target': 'RIDER',
            'order_id': order.id,
            'expires_in_minutes': 30,
            'message': 'Connecting via secure masked proxy. Your real phone number is protected.'
        })



class CustomerLocationView(APIView):
    permission_classes = [IsCustomer]
    throttle_classes = [LocationThrottle]

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, user=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status not in ['PLACED', 'ACCEPTED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY']:
            return Response({'detail': 'Order is not in an active tracking state.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            lat = float(request.data.get('lat'))
            lng = float(request.data.get('lng'))
            validate_coordinates(lat, lng)
        except (TypeError, ValueError) as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        source = request.data.get('source', 'GPS')
        confirmed = request.data.get('confirmed') in [True, 'true', 'True', '1', 1]

        if source == 'MANUAL':
            # Check distance from initial dest_lat, dest_lng
            dist_m = haversine(lat, lng, float(order.dest_lat), float(order.dest_lng))
            dist_km = dist_m / 1000.0
            if dist_km > 2.0 and not confirmed:
                return Response({
                    'detail': f'New manual location is {dist_km:.1f} km away from your original delivery pin. Please confirm to proceed.',
                    'requires_confirmation': True,
                    'distance_km': round(dist_km, 2)
                }, status=status.HTTP_400_BAD_REQUEST)

            order.is_manual_location = True
            order.customer_location_source = 'MANUAL'
            order.dest_lat = lat
            order.dest_lng = lng
        else:
            order.customer_location_source = 'GPS'

        order.customer_live_lat = lat
        order.customer_live_lng = lng
        order.customer_location_updated_at = timezone.now()

        if not order.delivery_otp:
            order.delivery_otp = f"{random.randint(1000, 9999)}"

        order.save(update_fields=[
            'customer_live_lat', 'customer_live_lng', 'customer_location_updated_at',
            'is_manual_location', 'customer_location_source', 'dest_lat', 'dest_lng',
            'delivery_otp'
        ])

        return Response({
            'status': 'ok',
            'source': order.customer_location_source,
            'customer_live_lat': float(order.customer_live_lat),
            'customer_live_lng': float(order.customer_live_lng),
            'delivery_otp': order.delivery_otp,
        })


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = getattr(request.user, 'profile', None)
        if not profile:
            from ..models import UserProfile
            profile = UserProfile.objects.create(user=request.user)
        return Response(UserProfileSerializer(profile).data)

    def patch(self, request):
        profile = getattr(request.user, 'profile', None)
        if not profile:
            from ..models import UserProfile
            profile = UserProfile.objects.create(user=request.user)

        full_name = request.data.get('full_name')
        phone = request.data.get('phone')
        avatar_url = request.data.get('avatar_url')
        sms_notif = request.data.get('sms_notifications_enabled')
        email_notif = request.data.get('email_notifications_enabled')

        if full_name is not None:
            profile.full_name = full_name
        if phone is not None:
            profile.phone = phone
        if avatar_url is not None:
            profile.avatar_url = avatar_url
        if sms_notif is not None:
            if isinstance(sms_notif, str):
                profile.sms_notifications_enabled = sms_notif.lower() in ['true', '1']
            else:
                profile.sms_notifications_enabled = bool(sms_notif)
        if email_notif is not None:
            if isinstance(email_notif, str):
                profile.email_notifications_enabled = email_notif.lower() in ['true', '1']
            else:
                profile.email_notifications_enabled = bool(email_notif)

        profile.save()
        return Response(UserProfileSerializer(profile).data)


# -------------------------------------------------------------
# Customer Wallet, Notifications, Collections, Support
# -------------------------------------------------------------
class WalletView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request):
        wallet, _ = Wallet.objects.get_or_create(user=request.user)
        return Response(WalletSerializer(wallet).data)

    def post(self, request):
        amount = Decimal(str(request.data.get('amount', 0)))
        if amount <= 0:
            return Response({'detail': 'Top-up amount must be greater than zero.'}, status=status.HTTP_400_BAD_REQUEST)

        wallet, _ = Wallet.objects.get_or_create(user=request.user)
        wallet.balance += amount
        wallet.save(update_fields=['balance'])
        tx = WalletTransaction.objects.create(
            wallet=wallet,
            amount=amount,
            type='CREDIT',
            description='Wallet Top-up'
        )
        return Response(WalletSerializer(wallet).data)


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        notifications = Notification.objects.filter(user=request.user).order_by('-created_at')[:30]
        unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
        return Response({
            'unread_count': unread_count,
            'notifications': NotificationSerializer(notifications, many=True).data
        })

    def patch(self, request):
        notif_id = request.data.get('id')
        if notif_id:
            Notification.objects.filter(pk=notif_id, user=request.user).update(is_read=True)
        else:
            Notification.objects.filter(user=request.user).update(is_read=True)
        return Response({'ok': True})


class CollectionListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        collections = Collection.objects.prefetch_related('restaurants').order_by('sort_order')
        data = []
        for col in collections:
            rest_data = RestaurantListSerializer(
                col.restaurants.filter(is_approved=True)[:6],
                many=True,
                context={'request': request}
            ).data
            data.append({
                'id': col.id,
                'name': col.name,
                'slug': col.slug,
                'description': col.description,
                'image': col.image,
                'restaurants': rest_data,
            })
        return Response(data)


class SupportTicketView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tickets = SupportTicket.objects.filter(user=request.user).order_by('-created_at')
        return Response(SupportTicketSerializer(tickets, many=True).data)

    def post(self, request):
        s = SupportTicketSerializer(data=request.data)
        if s.is_valid():
            ticket = s.save(user=request.user)
            return Response(SupportTicketSerializer(ticket).data, status=status.HTTP_201_CREATED)
        return Response(s.errors, status=status.HTTP_400_BAD_REQUEST)


class OrderOTPRegenerateView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, pk):
        from ..models import Order
        from django.shortcuts import get_object_or_404
        from ..otp_utils import generate_and_set_order_otp
        from ..throttling import RegenerateOTPThrottle

        # Enforce throttling
        throttle = RegenerateOTPThrottle()
        if not throttle.allow_request(request, self):
            return Response({'detail': 'Request was throttled. Please wait before regenerating OTP.'}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        order = get_object_or_404(Order, pk=pk)
        if order.user_id != request.user.id:
            return Response({'detail': 'You can only regenerate OTP for your own orders.'}, status=status.HTTP_403_FORBIDDEN)

        if order.status != 'OUT_FOR_DELIVERY':
            return Response({'detail': f'Cannot regenerate OTP when order is in {order.status} status.'}, status=status.HTTP_400_BAD_REQUEST)

        if order.otp_regenerate_count >= 3:
            return Response({'detail': 'Maximum OTP regenerations reached for this order. Limit is 3.'}, status=status.HTTP_400_BAD_REQUEST)

        new_otp = generate_and_set_order_otp(order)
        order.otp_regenerate_count += 1
        order.save(update_fields=['otp_regenerate_count'])

        from ..notifications.service import notify_customer
        notify_customer('DELIVERY_OTP_REISSUED', order, extra={'otp': new_otp})

        return Response({
            'delivery_otp': new_otp,
            'otp_regenerate_count': order.otp_regenerate_count,
            'remaining_regenerations': max(0, 3 - order.otp_regenerate_count),
            'message': 'New delivery OTP generated successfully. Share with your delivery rider upon arrival.'
        })


class TrackingLinkResolveView(APIView):
    """GET /api/tracking-link/<token>/ - Resolves signed short tracking link to order ID."""
    permission_classes = [AllowAny]

    def get(self, request, token):
        from ..notifications.security import verify_signed_tracking_token
        order_id = verify_signed_tracking_token(token)
        if not order_id:
            return Response({'detail': 'Invalid or expired tracking link.'}, status=status.HTTP_400_BAD_REQUEST)
        return Response({
            'order_id': order_id,
            'redirect_url': f'/track/{order_id}',
            'status': 'VALID',
        })


class PaymentConfigView(APIView):
    """GET /api/payment-config/ - Public payment handle and gateway configuration."""
    permission_classes = [AllowAny]

    def get(self, request):
        from ..models import PlatformSetting
        from django.conf import settings
        ps = PlatformSetting.get_settings()
        handle = getattr(ps, 'razorpay_handle', None) or getattr(settings, 'RAZORPAY_HANDLE', 'razorpay.me/@murugan9348')
        merchant = getattr(ps, 'razorpay_merchant_name', None) or getattr(settings, 'RAZORPAY_MERCHANT_NAME', 'Murugan')
        upi_id = getattr(ps, 'razorpay_upi_id', None) or getattr(settings, 'RAZORPAY_UPI_ID', 'murugan9348@razorpay')

        clean_handle = handle.replace('https://', '').replace('http://', '').strip('/')
        url = f"https://{clean_handle}"

        return Response({
            'razorpay_handle': clean_handle,
            'razorpay_url': url,
            'razorpay_merchant_name': merchant,
            'upi_id': upi_id,
            'accepted_methods': ['UPI', 'COD', 'WALLET', 'CARD'],
        })


