from rest_framework import serializers
from django.contrib.auth.models import User
from decimal import Decimal
from .models import (
    UserProfile, Restaurant, MenuItem, Order, OrderItem,
    Coupon, Address, Favorite, Review, OrderEvent,
    MenuCategory, ItemVariant, AddonGroup, Addon,
    Collection, Wallet, WalletTransaction, Notification, SupportTicket
)


from rest_framework import serializers
from django.contrib.auth.models import User
from decimal import Decimal
from .models import (
    UserProfile, Restaurant, MenuItem, Order, OrderItem,
    Coupon, Address, Favorite, Review, OrderEvent,
    MenuCategory, ItemVariant, AddonGroup, Addon,
    Collection, Wallet, WalletTransaction, Notification, SupportTicket
)
from .validators import (
    sanitize_text,
    validate_full_name,
    validate_username_pattern,
    is_username_reserved,
    normalize_and_validate_email,
    normalize_and_validate_phone,
    validate_password_strength,
    validate_india_coordinates,
    validate_fssai,
    validate_gstin,
    validate_vehicle_number,
    validate_age,
)


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True)
    role = serializers.ChoiceField(choices=['CUSTOMER', 'RIDER', 'RESTAURANT_OWNER', 'DELIVERY'])
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    honeypot = serializers.CharField(required=False, allow_blank=True)
    date_of_birth = serializers.DateField(required=False, allow_null=True)

    # Rider fields
    vehicle_type = serializers.CharField(required=False, allow_blank=True)
    vehicle_number = serializers.CharField(required=False, allow_blank=True)
    emergency_contact = serializers.CharField(required=False, allow_blank=True)

    # Restaurant Owner fields
    restaurant_name = serializers.CharField(required=False, allow_blank=True)
    restaurant_address = serializers.CharField(required=False, allow_blank=True)
    restaurant_cuisine = serializers.CharField(required=False, allow_blank=True)
    fssai_number = serializers.CharField(required=False, allow_blank=True)
    gstin_number = serializers.CharField(required=False, allow_blank=True)
    lat = serializers.FloatField(required=False, allow_null=True)
    lng = serializers.FloatField(required=False, allow_null=True)

    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            try:
                data = data.dict()
            except Exception:
                data = dict(data)
        elif hasattr(data, 'copy'):
            try:
                data = dict(data)
            except Exception:
                data = data.copy()
        elif isinstance(data, dict):
            data = dict(data)
        if isinstance(data, dict):
            dob = data.get('date_of_birth')
            if not dob or str(dob).strip().lower() in ('', 'null', 'undefined', 'none'):
                data.pop('date_of_birth', None)
            elif isinstance(dob, str):
                dob_clean = dob.strip()
                try:
                    from datetime import datetime
                    datetime.strptime(dob_clean, '%Y-%m-%d')
                    data['date_of_birth'] = dob_clean
                except ValueError:
                    data.pop('date_of_birth', None)
            if 'lat' in data and (data['lat'] == '' or data['lat'] is None):
                data['lat'] = None
            if 'lng' in data and (data['lng'] == '' or data['lng'] is None):
                data['lng'] = None
            for empty_key in ['fssai_number', 'gstin_number', 'emergency_contact', 'vehicle_number', 'restaurant_cuisine', 'phone']:
                if empty_key in data and (data[empty_key] is None or str(data[empty_key]).strip().lower() in ('null', 'undefined')):
                    data[empty_key] = ''
        return super().to_internal_value(data)

    def validate_honeypot(self, value):
        if value and value.strip():
            raise serializers.ValidationError("Bot activity detected.")
        return value

    def validate(self, attrs):
        # 1. Full name
        if attrs.get('full_name'):
            try:
                attrs['full_name'] = validate_full_name(attrs['full_name'])
            except Exception as e:
                raise serializers.ValidationError({'full_name': str(e.message if hasattr(e, 'message') else e)})

        # 2. Username
        raw_username = attrs.get('username', '')
        try:
            clean_username = validate_username_pattern(raw_username)
        except Exception as e:
            raise serializers.ValidationError({'username': str(e.message if hasattr(e, 'message') else e)})

        if is_username_reserved(clean_username):
            raise serializers.ValidationError({'username': "This username is reserved by the platform."})
        attrs['username'] = clean_username

        # 3. Email
        raw_email = attrs.get('email', '')
        try:
            clean_email = normalize_and_validate_email(raw_email)
            attrs['email'] = clean_email
        except Exception as e:
            raise serializers.ValidationError({'email': str(e.message if hasattr(e, 'message') else e)})

        # 4. Phone
        raw_phone = attrs.get('phone', '')
        if raw_phone:
            try:
                clean_phone = normalize_and_validate_phone(raw_phone)
                attrs['phone'] = clean_phone
            except Exception as e:
                raise serializers.ValidationError({'phone': str(e.message if hasattr(e, 'message') else e)})

        # 4b. Identifier conflict checks across active and soft-deleted rows
        from food.identifier_service import check_identifier_conflicts
        req_role = attrs.get('role', 'CUSTOMER')
        has_conflicts, conflict_data = check_identifier_conflicts(
            username=attrs.get('username'),
            email=attrs.get('email'),
            phone=attrs.get('phone'),
            vehicle_number=attrs.get('vehicle_number') if req_role in ['RIDER', 'DELIVERY'] else None,
            fssai_number=attrs.get('fssai_number') if req_role == 'RESTAURANT_OWNER' else None,
            restaurant_name=attrs.get('restaurant_name') if req_role == 'RESTAURANT_OWNER' else None,
            is_admin=False,
        )
        if has_conflicts:
            raise serializers.ValidationError(conflict_data['errors'])

        # 5. Password
        raw_password = attrs.get('password', '')
        try:
            validate_password_strength(raw_password, user_context={
                'username': attrs['username'],
                'email': attrs['email'],
                'full_name': attrs.get('full_name', ''),
            })
        except Exception as e:
            raise serializers.ValidationError({'password': str(e.message if hasattr(e, 'message') else e)})

        # 6. Role-specific validation
        role = attrs.get('role', 'CUSTOMER')
        dob = attrs.get('date_of_birth')

        if role == 'CUSTOMER':
            if dob:
                try:
                    validate_age(dob, 13, "Customer")
                except Exception as e:
                    raise serializers.ValidationError({'date_of_birth': str(e.message if hasattr(e, 'message') else e)})

        elif role in ['RIDER', 'DELIVERY']:
            if dob:
                try:
                    validate_age(dob, 18, "Rider")
                except Exception as e:
                    raise serializers.ValidationError({'date_of_birth': str(e.message if hasattr(e, 'message') else e)})
            v_num = attrs.get('vehicle_number')
            if v_num:
                try:
                    validate_vehicle_number(v_num)
                except Exception as e:
                    raise serializers.ValidationError({'vehicle_number': str(e.message if hasattr(e, 'message') else e)})
            e_contact = attrs.get('emergency_contact')
            if e_contact and attrs.get('phone'):
                # Normalize emergency contact digits
                own_digits = ''.join(filter(str.isdigit, attrs.get('phone', '')))[-10:]
                em_digits = ''.join(filter(str.isdigit, e_contact))[-10:]
                if own_digits and em_digits and own_digits == em_digits:
                    raise serializers.ValidationError({'emergency_contact': "Emergency contact cannot be your own phone number."})

        elif role == 'RESTAURANT_OWNER':
            r_name = attrs.get('restaurant_name', '')
            if r_name and not (2 <= len(r_name.strip()) <= 80):
                raise serializers.ValidationError({'restaurant_name': "Restaurant name must be between 2 and 80 characters."})
            fssai = attrs.get('fssai_number')
            if fssai:
                try:
                    validate_fssai(fssai)
                except Exception as e:
                    raise serializers.ValidationError({'fssai_number': str(e.message if hasattr(e, 'message') else e)})
            gstin = attrs.get('gstin_number')
            if gstin:
                try:
                    validate_gstin(gstin)
                except Exception as e:
                    raise serializers.ValidationError({'gstin_number': str(e.message if hasattr(e, 'message') else e)})
            lat = attrs.get('lat')
            lng = attrs.get('lng')
            if lat is not None and lng is not None:
                try:
                    validate_india_coordinates(lat, lng)
                except Exception as e:
                    raise serializers.ValidationError({'coordinates': str(e.message if hasattr(e, 'message') else e)})

        return attrs

    def create(self, validated_data):
        role = validated_data.pop('role')
        if role == 'DELIVERY':
            role = 'RIDER'
        phone = validated_data.pop('phone', '')
        full_name = validated_data.pop('full_name', '')
        dob = validated_data.pop('date_of_birth', None)
        fssai = validated_data.pop('fssai_number', '')
        gstin = validated_data.pop('gstin_number', '')
        validated_data.pop('honeypot', None)

        # Rider fields
        v_type = validated_data.pop('vehicle_type', 'Bike')
        v_num = validated_data.pop('vehicle_number', '')
        e_contact = validated_data.pop('emergency_contact', '')

        # Owner fields
        r_name = validated_data.pop('restaurant_name', '')
        r_addr = validated_data.pop('restaurant_address', '')
        r_cuisine = validated_data.pop('restaurant_cuisine', 'Multi-cuisine')
        lat = validated_data.pop('lat', 13.0827)
        lng = validated_data.pop('lng', 80.2707)

        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
        )
        profile = UserProfile.objects.create(
            user=user,
            role=role,
            phone=phone,
            full_name=full_name,
            date_of_birth=dob,
            fssai_number=fssai,
            gstin_number=gstin,
            is_email_verified=False,
        )

        if role == 'RIDER':
            from .models import RiderProfile
            RiderProfile.objects.get_or_create(
                user=user,
                defaults={
                    'approval_status': 'PENDING',
                    'vehicle_type': v_type or 'Bike',
                    'vehicle_number': v_num or '',
                    'emergency_contact': e_contact or '',
                }
            )

        if role == 'RESTAURANT_OWNER' and r_name:
            Restaurant.objects.create(
                owner=user,
                name=r_name,
                cuisine=r_cuisine or 'Multi-cuisine',
                cuisines=r_cuisine or '',
                address=r_addr,
                lat=lat or 13.0827,
                lng=lng or 80.2707,
                is_approved=False,
                is_open=False,
            )

        return user


class UserProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.CharField(source='user.email', read_only=True)

    class Meta:
        model = UserProfile
        fields = [
            'username', 'email', 'role', 'phone', 'full_name',
            'avatar_url', 'is_online', 'referral_code',
            'sms_notifications_enabled', 'email_notifications_enabled'
        ]


class ItemVariantSerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemVariant
        fields = ['id', 'name', 'price']


class AddonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Addon
        fields = ['id', 'name', 'price', 'is_available']


class AddonGroupSerializer(serializers.ModelSerializer):
    addons = AddonSerializer(many=True, read_only=True)

    class Meta:
        model = AddonGroup
        fields = ['id', 'name', 'min_select', 'max_select', 'addons']


class MenuItemSerializer(serializers.ModelSerializer):
    variants = ItemVariantSerializer(many=True, read_only=True)
    addon_groups = AddonGroupSerializer(many=True, read_only=True)

    class Meta:
        model = MenuItem
        fields = [
            'id', 'name', 'description', 'price', 'is_veg', 'food_type',
            'spice_level', 'category', 'menu_category', 'is_bestseller',
            'image_url', 'image', 'is_available', 'prep_time_min',
            'sort_order', 'variants', 'addon_groups'
        ]


class MenuCategorySerializer(serializers.ModelSerializer):
    items = MenuItemSerializer(many=True, read_only=True)

    class Meta:
        model = MenuCategory
        fields = ['id', 'name', 'sort_order', 'items']


class RestaurantListSerializer(serializers.ModelSerializer):
    is_favorite = serializers.SerializerMethodField()
    distance_km = serializers.SerializerMethodField()
    delivery_eta_minutes = serializers.SerializerMethodField()
    is_serviceable = serializers.SerializerMethodField()

    offer_text = serializers.SerializerMethodField()
    is_currently_open = serializers.BooleanField(read_only=True)

    class Meta:
        model = Restaurant
        fields = [
            'id', 'name', 'slug', 'cuisine', 'cuisines', 'address', 'image_url', 'banner_url',
            'logo', 'banner', 'lat', 'lng', 'is_open', 'is_accepting_orders', 'is_currently_open', 'is_pure_veg',
            'avg_rating', 'rating_count', 'delivery_time_min', 'price_for_two', 'offer_text',
            'min_order', 'delivery_radius_km', 'packaging_charge', 'is_favorite', 'distance_km',
            'delivery_eta_minutes', 'is_serviceable'
        ]

    def get_offer_text(self, obj):
        best_coupon = obj.coupons.filter(is_active=True, is_visible=True).first()
        if best_coupon:
            if best_coupon.discount_type == 'PERCENT':
                return f"{int(best_coupon.value)}% OFF UPTO ₹{int(best_coupon.max_discount or 100)}"
            return f"FLAT ₹{int(best_coupon.value)} OFF"
        return obj.offer_text or ''

    def get_is_favorite(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            favs = getattr(request, '_cached_user_favs', None)
            if favs is not None:
                return obj.id in favs
            return Favorite.objects.filter(user=request.user, restaurant=obj).exists()
        return False

    def get_distance_km(self, obj):
        return getattr(obj, '_computed_distance', None)

    def get_delivery_eta_minutes(self, obj):
        dist = getattr(obj, '_computed_distance', None)
        if dist is not None:
            # 15 min base + 3 min per km
            return int(15 + (dist * 3))
        return obj.delivery_time_min

    def get_is_serviceable(self, obj):
        dist = getattr(obj, '_computed_distance', None)
        if dist is not None:
            radius = float(obj.delivery_radius_km or 7)
            return dist <= radius
        return True


class ReviewSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Review
        fields = [
            'id', 'user_name', 'restaurant_rating', 'rider_rating',
            'comment', 'owner_reply', 'replied_at', 'created_at'
        ]


class RestaurantDetailSerializer(serializers.ModelSerializer):
    categories = serializers.SerializerMethodField()
    bestsellers = serializers.SerializerMethodField()
    is_favorite = serializers.SerializerMethodField()
    reviews = serializers.SerializerMethodField()
    distance_km = serializers.SerializerMethodField()
    is_serviceable = serializers.SerializerMethodField()
    is_currently_open = serializers.BooleanField(read_only=True)
    offer_text = serializers.SerializerMethodField()

    class Meta:
        model = Restaurant
        fields = [
            'id', 'name', 'slug', 'cuisine', 'cuisines', 'address', 'image_url', 'banner_url',
            'logo', 'banner', 'lat', 'lng', 'is_open', 'is_accepting_orders', 'is_currently_open', 'is_pure_veg',
            'avg_rating', 'rating_count', 'delivery_time_min', 'price_for_two', 'offer_text',
            'min_order', 'delivery_radius_km', 'packaging_charge', 'opening_hours', 'holiday_dates',
            'is_favorite', 'distance_km', 'is_serviceable',
            'bestsellers', 'categories', 'reviews'
        ]

    def get_offer_text(self, obj):
        best_coupon = obj.coupons.filter(is_active=True, is_visible=True).first()
        if best_coupon:
            if best_coupon.discount_type == 'PERCENT':
                return f"{int(best_coupon.value)}% OFF UPTO ₹{int(best_coupon.max_discount or 100)}"
            return f"FLAT ₹{int(best_coupon.value)} OFF"
        return obj.offer_text or ''

    def get_is_favorite(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return Favorite.objects.filter(user=request.user, restaurant=obj).exists()
        return False

    def get_distance_km(self, obj):
        return getattr(obj, '_computed_distance', None)

    def get_is_serviceable(self, obj):
        dist = getattr(obj, '_computed_distance', None)
        if dist is not None:
            radius = float(obj.delivery_radius_km or 7)
            return dist <= radius
        return True

    def get_bestsellers(self, obj):
        items = obj.items.filter(is_available=True, is_bestseller=True).prefetch_related('variants', 'addon_groups__addons')
        return MenuItemSerializer(items, many=True).data

    def get_categories(self, obj):
        # Prefer MenuCategory relations if any exist
        menu_cats = obj.categories.prefetch_related('items__variants', 'items__addon_groups__addons')
        if menu_cats.exists():
            return [
                {
                    'id': cat.id,
                    'name': cat.name,
                    'category': cat.name,
                    'items': MenuItemSerializer(cat.items.filter(is_available=True), many=True).data
                }
                for cat in menu_cats
            ]
        # Fallback to category text grouping
        items = obj.items.filter(is_available=True).prefetch_related('variants', 'addon_groups__addons')
        grouped = {}
        for item in items:
            grouped.setdefault(item.category, []).append(item)
        return [
            {'id': idx + 1, 'name': cat, 'category': cat, 'items': MenuItemSerializer(cat_items, many=True).data}
            for idx, (cat, cat_items) in enumerate(grouped.items())
        ]

    def get_reviews(self, obj):
        revs = obj.reviews.select_related('user').order_by('-created_at')[:5]
        return ReviewSerializer(revs, many=True).data


class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = [
            'id', 'code', 'title', 'description', 'discount_type', 'value', 'min_order',
            'max_discount', 'valid_from', 'valid_to', 'usage_limit_total', 'usage_limit_per_user',
            'applicable_days', 'first_order_only', 'is_active', 'is_visible', 'restaurant'
        ]


class AddressSerializer(serializers.ModelSerializer):
    has_verified_pin = serializers.SerializerMethodField()

    class Meta:
        model = Address
        fields = [
            'id', 'label', 'address_line', 'landmark', 'lat', 'lng', 'is_default',
            'verified_pin_lat', 'verified_pin_lng', 'verified_pin_note', 'verified_at',
            'has_verified_pin'
        ]

    def get_has_verified_pin(self, obj):
        return bool(obj.verified_pin_lat is not None and obj.verified_pin_lng is not None)


class OrderItemSerializer(serializers.ModelSerializer):
    menu_item_name = serializers.SerializerMethodField()
    is_veg = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = [
            'id', 'menu_item', 'menu_item_name', 'is_veg',
            'quantity', 'price', 'unit_price', 'variant_name', 'addons'
        ]

    def get_menu_item_name(self, obj):
        if obj.menu_item:
            return obj.menu_item.name
        return obj.item_name or "Item"

    def get_is_veg(self, obj):
        if obj.menu_item:
            return obj.menu_item.is_veg
        return True


class OrderEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderEvent
        fields = ['status', 'created_at']


class OrderCreateItemSerializer(serializers.Serializer):
    menu_item = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    variant_name = serializers.CharField(required=False, allow_blank=True, default='')
    addons = serializers.ListField(child=serializers.DictField(), required=False, default=list)


class OrderCreateSerializer(serializers.Serializer):
    restaurant = serializers.IntegerField()

    def to_internal_value(self, data):
        if isinstance(data, dict):
            data = data.copy()
            if 'restaurant_id' in data and 'restaurant' not in data:
                data['restaurant'] = data['restaurant_id']
            if 'lat' in data and 'dest_lat' not in data:
                data['dest_lat'] = data['lat']
            if 'lng' in data and 'dest_lng' not in data:
                data['dest_lng'] = data['lng']
            if ('phone' not in data or not data.get('phone')) and self.context.get('request'):
                u = self.context['request'].user
                prof = getattr(u, 'profile', None)
                data['phone'] = getattr(prof, 'phone', '9876543210') or '9876543210'
        return super().to_internal_value(data)
    address_id = serializers.IntegerField(required=False, allow_null=True)
    address = serializers.CharField(required=False, allow_blank=True)
    phone = serializers.CharField(max_length=15)
    dest_lat = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    dest_lng = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True)
    coupon_code = serializers.CharField(required=False, allow_blank=True)
    tip = serializers.DecimalField(max_digits=7, decimal_places=2, default=Decimal('0.00'), min_value=Decimal('0.00'))
    payment_method = serializers.ChoiceField(choices=['COD', 'UPI', 'CARD', 'WALLET'], default='COD')
    instructions = serializers.CharField(required=False, allow_blank=True)
    scheduled_for = serializers.DateTimeField(required=False, allow_null=True)
    items = OrderCreateItemSerializer(many=True, min_length=1)


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    events = OrderEventSerializer(many=True, read_only=True)
    review = ReviewSerializer(read_only=True)
    restaurant_name = serializers.CharField(source='restaurant.name', read_only=True)
    restaurant_lat = serializers.DecimalField(source='restaurant.lat', max_digits=9, decimal_places=6, read_only=True)
    restaurant_lng = serializers.DecimalField(source='restaurant.lng', max_digits=9, decimal_places=6, read_only=True)
    delivery_partner_username = serializers.CharField(source='delivery_partner.username', read_only=True, allow_null=True)

    class Meta:
        model = Order
        fields = [
            'id', 'restaurant', 'restaurant_name', 'restaurant_lat', 'restaurant_lng',
            'address', 'phone', 'dest_lat', 'dest_lng',
            'subtotal', 'delivery_fee', 'tax', 'platform_fee', 'discount', 'tip', 'total',
            'coupon_code', 'payment_method', 'payment_status', 'instructions',
            'status', 'delivery_partner', 'delivery_partner_username',
            'partner_lat', 'partner_lng', 'location_updated_at',
            'customer_live_lat', 'customer_live_lng', 'customer_location_updated_at',
            'estimated_minutes', 'accepted_at', 'delivered_at', 'rejection_reason',
            'prep_time_min', 'scheduled_for', 'delivery_otp', 'is_manual_location',
            'customer_location_source', 'rider_location_source', 'manual_checkin_stage',
            'items', 'events', 'review', 'created_at', 'updated_at', 'delivery_step',
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        user = request.user if request else None

        # TC431 & TC889: OTP visible ONLY to the order's own customer while OUT_FOR_DELIVERY
        is_own_customer = bool(user and user.is_authenticated and user.id == instance.user_id)
        if is_own_customer and instance.status == 'OUT_FOR_DELIVERY':
            from .otp_utils import get_customer_plain_otp
            data['delivery_otp'] = get_customer_plain_otp(instance)
        else:
            data['delivery_otp'] = None

        # TC262: Customer sees rider only for own active order: hidden otherwise
        if instance.status in ['DELIVERED', 'CANCELLED', 'REJECTED'] or instance.delivery_partner_id is None:
            data['partner_lat'] = None
            data['partner_lng'] = None
            data['location_updated_at'] = None
            if instance.status in ['CANCELLED', 'REJECTED']:
                data['delivery_partner'] = None
                data['delivery_partner_username'] = None

        if instance.delivery_partner:
            rp = getattr(instance.delivery_partner, 'rider_profile', None)
            up = getattr(instance.delivery_partner, 'profile', None) or getattr(instance.delivery_partner, 'userprofile', None)
            data['delivery_partner_details'] = {
                'username': instance.delivery_partner.username,
                'name': instance.delivery_partner.get_full_name() or instance.delivery_partner.username,
                'photo_url': rp.photo_url if rp else None,
                'vehicle_type': rp.vehicle_type if rp else 'Bike',
                'vehicle_number': rp.vehicle_number if rp else '',
                'rating': float(up.rating) if up and hasattr(up, 'rating') and up.rating else 4.8,
            }
            data['finding_partner'] = False
            data['delivery_status_label'] = instance.get_status_display()
        else:
            data['delivery_partner_details'] = None
            # TC858: Customer sees "Finding a delivery partner" until a rider accepts
            if instance.status not in ['DELIVERED', 'CANCELLED', 'REJECTED']:
                data['finding_partner'] = True
                data['delivery_status_label'] = 'Finding a delivery partner'
            else:
                data['finding_partner'] = False
                data['delivery_status_label'] = instance.get_status_display()

        data['has_rated_rider'] = hasattr(instance, 'rider_rating')
        return data


class DeliveryOrderSerializer(serializers.ModelSerializer):
    restaurant_name = serializers.CharField(source='restaurant.name', read_only=True)
    restaurant_lat = serializers.DecimalField(source='restaurant.lat', max_digits=9, decimal_places=6, read_only=True)
    restaurant_lng = serializers.DecimalField(source='restaurant.lng', max_digits=9, decimal_places=6, read_only=True)
    restaurant_address = serializers.CharField(source='restaurant.address', read_only=True)
    customer_username = serializers.CharField(source='user.username', read_only=True)
    customer_phone = serializers.CharField(source='phone', read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            'id', 'restaurant', 'restaurant_name', 'restaurant_lat', 'restaurant_lng',
            'restaurant_address', 'address', 'customer_phone', 'instructions',
            'dest_lat', 'dest_lng', 'total', 'rider_payout', 'status',
            'partner_lat', 'partner_lng', 'location_updated_at',
            'customer_live_lat', 'customer_live_lng', 'customer_location_updated_at',
            'is_manual_location', 'customer_location_source',
            'rider_location_source', 'manual_checkin_stage',
            'customer_username', 'items', 'created_at',
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        user = request.user if request else None

        # TC260: Rider sees customer phone and live location only after accepting: hidden before
        is_assigned_to_me = (
            instance.delivery_partner_id is not None and
            user is not None and
            instance.delivery_partner_id == user.id
        )
        if not is_assigned_to_me:
            data['customer_phone'] = None
            data['customer_live_lat'] = None
            data['customer_live_lng'] = None
            data['customer_location_updated_at'] = None

        return data


# -------------------------------------------------------------
# Restaurant Owner Serializers
# -------------------------------------------------------------
class OwnerRestaurantSerializer(serializers.ModelSerializer):
    is_currently_open = serializers.BooleanField(read_only=True)

    class Meta:
        model = Restaurant
        fields = [
            'id', 'name', 'slug', 'cuisine', 'cuisines', 'address', 'image_url',
            'banner_url', 'logo', 'banner', 'lat', 'lng', 'is_open',
            'is_approved', 'is_accepting_orders', 'is_currently_open', 'is_pure_veg', 'avg_rating',
            'rating_count', 'delivery_time_min', 'price_for_two', 'offer_text',
            'opening_time', 'closing_time', 'min_order', 'prep_time_min',
            'delivery_radius_km', 'commission_percent', 'packaging_charge',
            'opening_hours', 'holiday_dates'
        ]
        read_only_fields = ['id', 'slug', 'is_approved', 'avg_rating', 'rating_count', 'commission_percent', 'is_currently_open']

    def validate_image_url(self, value):
        if value:
            val_str = str(value).strip()
            if len(val_str) > 500:
                raise serializers.ValidationError("Image URL must not exceed 500 characters.")
            lower = val_str.lower()
            if not (lower.startswith('http://') or lower.startswith('https://')):
                raise serializers.ValidationError("Image URL must begin with http:// or https://")
            for forbidden in ['javascript:', 'data:', 'file:', 'vbscript:', 'blob:']:
                if lower.startswith(forbidden):
                    raise serializers.ValidationError(f"Invalid image URL scheme: {forbidden}")
            return val_str
        return value

    def validate_banner_url(self, value):
        if value:
            val_str = str(value).strip()
            if len(val_str) > 500:
                raise serializers.ValidationError("Banner URL must not exceed 500 characters.")
            lower = val_str.lower()
            if not (lower.startswith('http://') or lower.startswith('https://')):
                raise serializers.ValidationError("Banner URL must begin with http:// or https://")
            for forbidden in ['javascript:', 'data:', 'file:', 'vbscript:', 'blob:']:
                if lower.startswith(forbidden):
                    raise serializers.ValidationError(f"Invalid banner URL scheme: {forbidden}")
            return val_str
        return value

    def validate(self, attrs):
        # 1. Delivery radius validation (1 to 25 km)
        radius = attrs.get('delivery_radius_km')
        if radius is not None and (radius < 1 or radius > 25):
            raise serializers.ValidationError({'delivery_radius_km': 'Delivery radius must be between 1 and 25 km.'})

        # 2. Coordinates validation
        lat = attrs.get('lat')
        lng = attrs.get('lng')
        if lat is not None and (lat < -90 or lat > 90):
            raise serializers.ValidationError({'lat': 'Latitude must be between -90 and 90.'})
        if lng is not None and (lng < -180 or lng > 180):
            raise serializers.ValidationError({'lng': 'Longitude must be between -180 and 180.'})

        # 3. Hours validation: close before open
        open_time = attrs.get('opening_time') or (self.instance.opening_time if self.instance else None)
        close_time = attrs.get('closing_time') or (self.instance.closing_time if self.instance else None)
        if open_time and close_time and close_time <= open_time:
            raise serializers.ValidationError({'closing_time': 'Closing time cannot be before or equal to opening time.'})

        return attrs


class OwnerMenuItemSerializer(serializers.ModelSerializer):
    variants = ItemVariantSerializer(many=True, read_only=True)
    addon_groups = AddonGroupSerializer(many=True, read_only=True)

    class Meta:
        model = MenuItem
        fields = [
            'id', 'name', 'description', 'price', 'is_veg', 'food_type',
            'spice_level', 'category', 'menu_category', 'is_bestseller',
            'image_url', 'image', 'is_available', 'prep_time_min',
            'sort_order', 'variants', 'addon_groups'
        ]

    def validate_name(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError("Item name is required.")
        return value.strip()

    def validate_price(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError("Price must be greater than 0.")
        return value

    def validate_image_url(self, value):
        if value:
            val_str = str(value).strip()
            if len(val_str) > 500:
                raise serializers.ValidationError("Image URL must not exceed 500 characters.")
            lower = val_str.lower()
            if not (lower.startswith('http://') or lower.startswith('https://')):
                raise serializers.ValidationError("Image URL must begin with http:// or https://")
            for forbidden in ['javascript:', 'data:', 'file:', 'vbscript:', 'blob:']:
                if lower.startswith(forbidden):
                    raise serializers.ValidationError(f"Invalid image URL scheme: {forbidden}")
            return val_str
        return value

    def validate(self, attrs):
        restaurant = self.context.get('restaurant')
        if not restaurant and self.instance:
            restaurant = self.instance.restaurant

        menu_category = attrs.get('menu_category')
        if menu_category and restaurant and menu_category.restaurant_id != restaurant.id:
            raise serializers.ValidationError({'menu_category': 'Category belongs to a different restaurant.'})

        if menu_category:
            attrs['category'] = menu_category.name

        return attrs


class OwnerOrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    customer_username = serializers.CharField(source='user.username', read_only=True)
    delivery_partner_username = serializers.CharField(source='delivery_partner.username', read_only=True, allow_null=True)
    delivery_partner_phone = serializers.CharField(source='delivery_partner.profile.phone', read_only=True, allow_null=True)

    class Meta:
        model = Order
        fields = [
            'id', 'customer_username', 'phone', 'address', 'dest_lat', 'dest_lng',
            'subtotal', 'delivery_fee', 'tax', 'platform_fee', 'discount', 'tip', 'total',
            'restaurant_earning', 'commission_amount', 'coupon_code', 'payment_method',
            'payment_status', 'instructions', 'status', 'delivery_partner_username',
            'delivery_partner_phone', 'prep_time_min', 'accepted_at', 'rejection_reason',
            'scheduled_for', 'is_manual_location', 'customer_location_source',
            'rider_location_source', 'manual_checkin_stage', 'items', 'created_at', 'updated_at',
            'handover_code', 'delivery_step', 'order_delayed_reported'
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # TC263: Owner sees rider phone only after rider accepts: hidden before
        if instance.delivery_partner_id is None:
            data['delivery_partner_phone'] = None
            data['delivery_partner_username'] = None
            # TC857: Owner sees "N riders can see this order" before pickup
            from food.models import RiderOrderView
            v_count = RiderOrderView.objects.filter(order=instance).count()
            data['visible_riders_count'] = v_count
            data['visible_riders_label'] = f"{v_count} riders can see this order"
        else:
            data['visible_riders_count'] = 0
            data['visible_riders_label'] = None
            data['assigned_rider'] = instance.delivery_partner.username
            data['assigned_rider_name'] = getattr(instance.delivery_partner.profile, 'full_name', instance.delivery_partner.username)
        return data


class OwnerCouponSerializer(serializers.ModelSerializer):
    used_count = serializers.IntegerField(source='usages.count', read_only=True)
    total_discount_given = serializers.SerializerMethodField()

    class Meta:
        model = Coupon
        fields = [
            'id', 'code', 'title', 'description', 'discount_type', 'value', 'min_order',
            'max_discount', 'valid_from', 'valid_to', 'usage_limit_total', 'usage_limit_per_user',
            'applicable_days', 'is_active', 'is_visible', 'first_order_only',
            'used_count', 'total_discount_given'
        ]

    def get_total_discount_given(self, obj):
        from django.db.models import Sum
        val = obj.usages.aggregate(s=Sum('amount'))['s']
        return float(val) if val is not None else 0.0


class OwnerReviewSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    order_id = serializers.IntegerField(source='order.id', read_only=True)

    class Meta:
        model = Review
        fields = [
            'id', 'order_id', 'user_name', 'restaurant_rating', 'rider_rating',
            'comment', 'owner_reply', 'replied_at', 'created_at'
        ]


# -------------------------------------------------------------
# Wallet, Notification, Collection Serializers
# -------------------------------------------------------------
class WalletTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalletTransaction
        fields = ['id', 'amount', 'type', 'description', 'created_at']


class WalletSerializer(serializers.ModelSerializer):
    transactions = WalletTransactionSerializer(many=True, read_only=True)

    class Meta:
        model = Wallet
        fields = ['balance', 'transactions']


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'title', 'body', 'order', 'is_read', 'created_at']


class CollectionSerializer(serializers.ModelSerializer):
    restaurants_count = serializers.IntegerField(source='restaurants.count', read_only=True)

    class Meta:
        model = Collection
        fields = ['id', 'name', 'slug', 'description', 'image', 'sort_order', 'restaurants_count']


class SupportTicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupportTicket
        fields = ['id', 'order', 'issue_type', 'message', 'status', 'created_at']
