from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.throttling import UserRateThrottle
from django.db import transaction
from django.utils import timezone
from django.db.models import Q
from decimal import Decimal

from ..models import (
    Restaurant, MenuItem, Order, OrderItem,
    Coupon, Address, Favorite, Review, OrderEvent
)
from ..serializers import (
    RestaurantDetailSerializer, RestaurantListSerializer,
    OrderSerializer, OrderCreateSerializer, MenuItemSerializer,
    AddressSerializer, ReviewSerializer, CouponSerializer, UserProfileSerializer
)
from ..permissions import IsCustomer
from ..utils import validate_coordinates, haversine


class SearchThrottle(UserRateThrottle):
    rate = '30/min'


class LocationThrottle(UserRateThrottle):
    scope = 'location'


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
    {'name': 'Pizza', 'icon': 'Pizza'},
    {'name': 'North Indian', 'icon': 'Soup'},
    {'name': 'Chinese', 'icon': 'Salad'},
    {'name': 'Desserts', 'icon': 'IceCream'},
    {'name': 'Healthy', 'icon': 'Apple'},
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
        qs = Restaurant.objects.all().prefetch_related('items')

        # Cache user favorites to prevent N+1
        if request.user.is_authenticated:
            request._cached_user_favs = set(
                Favorite.objects.filter(user=request.user).values_list('restaurant_id', flat=True)
            )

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

        # Sorting
        sort = request.query_params.get('sort', 'relevance')
        if sort == 'rating':
            qs = qs.order_by('-avg_rating', '-rating_count')
        elif sort == 'delivery_time':
            qs = qs.order_by('delivery_time_min')
        elif sort == 'cost_low':
            qs = qs.order_by('price_for_two')
        elif sort == 'cost_high':
            qs = qs.order_by('-price_for_two')
        else:
            qs = qs.order_by('-is_open', '-avg_rating', 'id')

        from rest_framework.pagination import PageNumberPagination
        paginator = PageNumberPagination()
        paginator.page_size = 12
        result = paginator.paginate_queryset(qs, request)
        serializer = RestaurantListSerializer(result, many=True, context={'request': request})
        return paginator.get_paginated_response(serializer.data)


class RestaurantDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        try:
            restaurant = Restaurant.objects.prefetch_related(
                'items', 'reviews__user'
            ).get(pk=pk)
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_404_NOT_FOUND)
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
            Q(name__icontains=q) | Q(cuisine__icontains=q)
        ).only('id', 'name', 'cuisine', 'image_url', 'avg_rating', 'delivery_time_min')[:5]

        dishes = MenuItem.objects.filter(
            name__icontains=q, is_available=True
        ).select_related('restaurant').only(
            'id', 'name', 'price', 'is_veg', 'image_url', 'restaurant__id', 'restaurant__name'
        )[:5]

        res_data = [
            {
                'id': r.id,
                'name': r.name,
                'cuisine': r.cuisine,
                'image_url': r.image_url,
                'avg_rating': float(r.avg_rating),
                'delivery_time_min': r.delivery_time_min,
            }
            for r in restaurants
        ]

        dish_data = [
            {
                'id': d.id,
                'name': d.name,
                'price': float(d.price),
                'is_veg': d.is_veg,
                'image_url': d.image_url,
                'restaurant_id': d.restaurant.id,
                'restaurant_name': d.restaurant.name,
            }
            for d in dishes
        ]

        return Response({'restaurants': res_data, 'dishes': dish_data})


class CouponValidateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        code = request.data.get('code', '').strip().upper()
        subtotal = Decimal(str(request.data.get('subtotal', 0)))

        try:
            coupon = Coupon.objects.get(code=code, is_active=True)
        except Coupon.DoesNotExist:
            return Response({'valid': False, 'message': 'Invalid coupon code.'}, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        if coupon.valid_from and coupon.valid_from > now:
            return Response({'valid': False, 'message': 'Coupon is not active yet.'}, status=status.HTTP_400_BAD_REQUEST)
        if coupon.valid_to and coupon.valid_to < now:
            return Response({'valid': False, 'message': 'Coupon has expired.'}, status=status.HTTP_400_BAD_REQUEST)

        if subtotal < coupon.min_order:
            return Response({
                'valid': False,
                'message': f'Minimum order amount of ₹{coupon.min_order} required for this coupon.'
            }, status=status.HTTP_400_BAD_REQUEST)

        if coupon.first_order_only:
            has_orders = Order.objects.filter(user=request.user).exclude(status='CANCELLED').exists()
            if has_orders:
                return Response({
                    'valid': False,
                    'message': 'This coupon is valid only on your first order.'
                }, status=status.HTTP_400_BAD_REQUEST)

        # Calculate discount
        if coupon.discount_type == 'PERCENT':
            discount = (subtotal * coupon.value) / Decimal('100.0')
            if coupon.max_discount and discount > coupon.max_discount:
                discount = coupon.max_discount
        else:
            discount = coupon.value
            if discount > subtotal:
                discount = subtotal

        return Response({
            'valid': True,
            'code': coupon.code,
            'discount': float(round(discount, 2)),
            'message': f'Coupon applied! You saved ₹{discount:.2f}',
        })


class CouponListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        coupons = Coupon.objects.filter(is_active=True).order_by('min_order')
        return Response(CouponSerializer(coupons, many=True).data)


class AddressListCreateView(APIView):
    permission_classes = [IsAuthenticated]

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
    permission_classes = [IsAuthenticated]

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
    permission_classes = [IsAuthenticated]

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
    permission_classes = [IsAuthenticated]

    def get(self, request):
        favs = Favorite.objects.filter(user=request.user).select_related('restaurant')
        restaurants = [f.restaurant for f in favs]
        serializer = RestaurantListSerializer(restaurants, many=True, context={'request': request})
        return Response(serializer.data)


class OrderCreateView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data

        try:
            restaurant = Restaurant.objects.get(pk=data['restaurant'])
        except Restaurant.DoesNotExist:
            return Response({'detail': 'Restaurant not found.'}, status=status.HTTP_400_BAD_REQUEST)

        if not restaurant.is_open:
            return Response({'detail': 'Restaurant is currently closed.'}, status=status.HTTP_400_BAD_REQUEST)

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

        with transaction.atomic():
            menu_item_ids = [item['menu_item'] for item in data['items']]
            menu_items = {
                mi.id: mi for mi in MenuItem.objects.filter(
                    id__in=menu_item_ids, restaurant=restaurant
                )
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

            # Compute Subtotal
            subtotal = Decimal('0.00')
            for item_data in data['items']:
                mi = menu_items[item_data['menu_item']]
                subtotal += mi.price * item_data['quantity']

            # Compute Delivery Fee: 20 + 6 per km (max 80); free if subtotal >= 499
            dist_meters = haversine(restaurant.lat, restaurant.lng, dest_lat, dest_lng)
            dist_km = dist_meters / 1000.0

            if subtotal >= Decimal('499.00'):
                delivery_fee = Decimal('0.00')
            else:
                raw_fee = Decimal('20.00') + (Decimal(str(dist_km)) * Decimal('6.00'))
                delivery_fee = min(Decimal('80.00'), max(Decimal('25.00'), round(raw_fee, 2)))

            # Tax: 5% of subtotal; platform_fee: 5
            tax = round(subtotal * Decimal('0.05'), 2)
            platform_fee = Decimal('5.00')
            tip = Decimal(str(data.get('tip', 0)))

            # Validate Coupon
            discount = Decimal('0.00')
            coupon_code = data.get('coupon_code', '').strip().upper()
            if coupon_code:
                try:
                    c = Coupon.objects.get(code=coupon_code, is_active=True)
                    now = timezone.now()
                    is_valid = True
                    if c.valid_from and c.valid_from > now: is_valid = False
                    if c.valid_to and c.valid_to < now: is_valid = False
                    if subtotal < c.min_order: is_valid = False
                    if c.first_order_only and Order.objects.filter(user=request.user).exclude(status='CANCELLED').exists():
                        is_valid = False

                    if is_valid:
                        if c.discount_type == 'PERCENT':
                            discount = round((subtotal * c.value) / Decimal('100.0'), 2)
                            if c.max_discount and discount > c.max_discount:
                                discount = c.max_discount
                        else:
                            discount = min(subtotal, c.value)
                    else:
                        coupon_code = ''
                except Coupon.DoesNotExist:
                    coupon_code = ''

            # Total
            total = max(Decimal('0.00'), (subtotal + delivery_fee + tax + platform_fee + tip - discount))

            # Rider payout = 60% of delivery_fee + full tip
            rider_payout = round((delivery_fee * Decimal('0.60')) + tip, 2)

            # Estimated minutes = restaurant delivery_time_min + 3 min per km
            est_mins = restaurant.delivery_time_min + int(dist_km * 3)

            # Payment handling (test mode mock)
            payment_method = data.get('payment_method', 'COD')
            payment_status = 'PAID' if payment_method in ['UPI', 'CARD'] else 'PENDING'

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
                coupon_code=coupon_code,
                payment_method=payment_method,
                payment_status=payment_status,
                instructions=data.get('instructions', ''),
                rider_payout=rider_payout,
                estimated_minutes=est_mins,
            )

            # Create items
            order_items = [
                OrderItem(
                    order=order,
                    menu_item=menu_items[item_data['menu_item']],
                    quantity=item_data['quantity'],
                    price=menu_items[item_data['menu_item']].price,
                )
                for item_data in data['items']
            ]
            OrderItem.objects.bulk_create(order_items)

            # Create initial OrderEvent
            OrderEvent.objects.create(order=order, status='PLACED')

        full_order = Order.objects.select_related(
            'restaurant', 'delivery_partner'
        ).prefetch_related('items__menu_item', 'events', 'review').get(pk=order.pk)

        return Response(OrderSerializer(full_order).data, status=status.HTTP_201_CREATED)


class OrderListView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request):
        orders = Order.objects.filter(user=request.user).select_related(
            'restaurant', 'delivery_partner'
        ).prefetch_related('items__menu_item', 'events', 'review').order_by('-created_at')

        from rest_framework.pagination import PageNumberPagination
        paginator = PageNumberPagination()
        paginator.page_size = 10
        result = paginator.paginate_queryset(orders, request)
        serializer = OrderSerializer(result, many=True)
        return paginator.get_paginated_response(serializer.data)


class OrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            order = Order.objects.select_related(
                'restaurant', 'delivery_partner'
            ).prefetch_related('items__menu_item', 'events', 'review').get(pk=pk, user=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(OrderSerializer(order).data)


class OrderCancelView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, pk):
        try:
            order = Order.objects.get(pk=pk, user=request.user)
        except Order.DoesNotExist:
            return Response({'detail': 'Order not found.'}, status=status.HTTP_404_NOT_FOUND)

        if order.status != 'PLACED':
            return Response(
                {'detail': f'Cannot cancel order once it is {order.status}. Only PLACED orders can be cancelled.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        order.status = 'CANCELLED'
        order.save(update_fields=['status'])
        OrderEvent.objects.create(order=order, status='CANCELLED')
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
                    'price': float(mi.price),
                    'is_veg': mi.is_veg,
                    'image_url': mi.image_url,
                    'qty': item.quantity,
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


class CustomerLocationView(APIView):
    permission_classes = [IsCustomer]
    throttle_classes = [LocationThrottle]

    def post(self, request, pk):
        try:
            lat = float(request.data.get('lat'))
            lng = float(request.data.get('lng'))
            validate_coordinates(lat, lng)
        except (TypeError, ValueError) as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        updated = Order.objects.filter(
            pk=pk, user=request.user, status__in=['READY', 'OUT_FOR_DELIVERY']
        ).update(
            customer_live_lat=lat,
            customer_live_lng=lng,
            customer_location_updated_at=timezone.now(),
        )

        if not updated:
            return Response({'detail': 'Order not found or not in a shareable state.'}, status=status.HTTP_400_BAD_REQUEST)

        return Response({'status': 'ok'})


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

        if full_name is not None:
            profile.full_name = full_name
        if phone is not None:
            profile.phone = phone
        if avatar_url is not None:
            profile.avatar_url = avatar_url

        profile.save()
        return Response(UserProfileSerializer(profile).data)
