from django.db import models
from django.contrib.auth.models import User
from django.utils.text import slugify
from django.utils import timezone
import uuid


class UserProfile(models.Model):
    ROLE_CHOICES = [
        ('CUSTOMER', 'Customer'),
        ('DELIVERY', 'Delivery Partner'),
        ('RESTAURANT_OWNER', 'Restaurant Owner'),
        ('ADMIN', 'Admin'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='CUSTOMER')
    phone = models.CharField(max_length=15, blank=True)
    full_name = models.CharField(max_length=150, blank=True)
    avatar_url = models.URLField(blank=True)
    is_online = models.BooleanField(default=True)
    referral_code = models.CharField(max_length=12, unique=True, blank=True)
    current_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    current_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    last_location_time = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.referral_code:
            self.referral_code = uuid.uuid4().hex[:8].upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class Restaurant(models.Model):
    owner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='owned_restaurants')
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True)
    cuisine = models.CharField(max_length=100)
    cuisines = models.CharField(max_length=255, blank=True)
    address = models.TextField()
    image_url = models.URLField(blank=True)
    banner_url = models.URLField(blank=True)
    logo = models.ImageField(upload_to='restaurant_logos/', null=True, blank=True)
    banner = models.ImageField(upload_to='restaurant_banners/', null=True, blank=True)
    lat = models.DecimalField(max_digits=9, decimal_places=6)
    lng = models.DecimalField(max_digits=9, decimal_places=6)
    is_open = models.BooleanField(default=True)
    is_pure_veg = models.BooleanField(default=False)
    is_approved = models.BooleanField(default=False)
    is_accepting_orders = models.BooleanField(default=True)
    avg_rating = models.DecimalField(max_digits=2, decimal_places=1, default=4.2, db_index=True)
    rating_count = models.PositiveIntegerField(default=0)
    delivery_time_min = models.PositiveIntegerField(default=30)
    price_for_two = models.PositiveIntegerField(default=300)
    offer_text = models.CharField(max_length=100, blank=True)
    opening_time = models.TimeField(null=True, blank=True)
    closing_time = models.TimeField(null=True, blank=True)
    min_order = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    prep_time_min = models.PositiveIntegerField(default=20)
    delivery_radius_km = models.DecimalField(max_digits=5, decimal_places=2, default=7)
    commission_percent = models.DecimalField(max_digits=5, decimal_places=2, default=15)
    packaging_charge = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    holiday_dates = models.JSONField(default=list, blank=True)
    opening_hours = models.JSONField(default=list, blank=True)

    @property
    def is_currently_open(self):
        if not self.is_open or not self.is_accepting_orders:
            return False

        now = timezone.localtime()
        today_str = now.strftime('%Y-%m-%d')
        if self.holiday_dates and isinstance(self.holiday_dates, list) and today_str in self.holiday_dates:
            return False

        if self.opening_hours and isinstance(self.opening_hours, list) and len(self.opening_hours) > 0:
            weekday_name = now.strftime('%A')
            day_sched = None
            for s in self.opening_hours:
                if isinstance(s, dict) and s.get('day', '').lower() == weekday_name.lower():
                    day_sched = s
                    break

            if day_sched:
                if day_sched.get('is_closed', False):
                    return False
                curr_time_str = now.strftime('%H:%M')
                open_1 = day_sched.get('open')
                close_1 = day_sched.get('close')
                in_shift_1 = False
                if open_1 and close_1:
                    in_shift_1 = open_1 <= curr_time_str <= close_1

                in_shift_2 = False
                open_2 = day_sched.get('open2')
                close_2 = day_sched.get('close2')
                if open_2 and close_2:
                    in_shift_2 = open_2 <= curr_time_str <= close_2

                return in_shift_1 or in_shift_2

        if self.opening_time and self.closing_time:
            curr_time = now.time()
            return self.opening_time <= curr_time <= self.closing_time

        return True

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)
            slug = base
            n = 1
            while Restaurant.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    class Meta:
        indexes = [
            models.Index(fields=['lat']),
            models.Index(fields=['lng']),
        ]


class MenuCategory(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='categories')
    name = models.CharField(max_length=100)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['sort_order', 'id']
        unique_together = ('restaurant', 'name')

    def __str__(self):
        return f"{self.restaurant.name} / {self.name}"


class MenuItem(models.Model):
    FOOD_TYPE_CHOICES = [
        ('VEG', 'Veg'),
        ('NON_VEG', 'Non-Veg'),
        ('EGG', 'Egg'),
    ]
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='items')
    menu_category = models.ForeignKey(MenuCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name='items')
    # keep legacy text field for backward compat; will be populated from menu_category.name
    category = models.CharField(max_length=100, default='Main Course', db_index=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=7, decimal_places=2)
    is_veg = models.BooleanField(default=True)
    food_type = models.CharField(max_length=10, choices=FOOD_TYPE_CHOICES, default='VEG')
    spice_level = models.PositiveSmallIntegerField(default=0)  # 0-3
    is_bestseller = models.BooleanField(default=False)
    image_url = models.URLField(blank=True)
    image = models.ImageField(upload_to='menu_items/', null=True, blank=True)
    is_available = models.BooleanField(default=True)
    prep_time_min = models.PositiveIntegerField(default=15)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['sort_order', 'id']

    def __str__(self):
        return f"{self.name} ({self.restaurant.name})"


class ItemVariant(models.Model):
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name='variants')
    name = models.CharField(max_length=100)  # e.g. Half, Full
    price = models.DecimalField(max_digits=7, decimal_places=2)

    def __str__(self):
        return f"{self.menu_item.name} - {self.name}"


class AddonGroup(models.Model):
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name='addon_groups')
    name = models.CharField(max_length=100)
    min_select = models.PositiveSmallIntegerField(default=0)
    max_select = models.PositiveSmallIntegerField(default=1)

    def __str__(self):
        return f"{self.menu_item.name} / {self.name}"


class Addon(models.Model):
    group = models.ForeignKey(AddonGroup, on_delete=models.CASCADE, related_name='addons')
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    is_available = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.group.name} / {self.name}"


class Coupon(models.Model):
    DISCOUNT_TYPES = [
        ('PERCENT', 'Percent'),
        ('FLAT', 'Flat'),
    ]
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, null=True, blank=True, related_name='coupons')
    code = models.CharField(max_length=30, unique=True)
    title = models.CharField(max_length=150, blank=True)
    description = models.TextField(blank=True)
    discount_type = models.CharField(max_length=10, choices=DISCOUNT_TYPES)
    value = models.DecimalField(max_digits=7, decimal_places=2)
    min_order = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    max_discount = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    valid_from = models.DateTimeField(null=True, blank=True)
    valid_to = models.DateTimeField(null=True, blank=True)
    usage_limit_total = models.PositiveIntegerField(null=True, blank=True)
    usage_limit_per_user = models.PositiveIntegerField(default=1)
    applicable_days = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    is_visible = models.BooleanField(default=True)
    first_order_only = models.BooleanField(default=False)

    def __str__(self):
        return self.code


class CouponUsage(models.Model):
    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name='usages')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='coupon_usages')
    order = models.ForeignKey('Order', on_delete=models.CASCADE, related_name='coupon_usages')
    amount = models.DecimalField(max_digits=7, decimal_places=2)
    used_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} used {self.coupon.code} on #{self.order_id}"


class Address(models.Model):
    LABEL_CHOICES = [
        ('Home', 'Home'),
        ('Work', 'Work'),
        ('Other', 'Other'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    label = models.CharField(max_length=20, choices=LABEL_CHOICES, default='Home')
    address_line = models.TextField()
    landmark = models.CharField(max_length=200, blank=True)
    lat = models.DecimalField(max_digits=9, decimal_places=6)
    lng = models.DecimalField(max_digits=9, decimal_places=6)
    is_default = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.label}: {self.address_line[:30]}"


class Favorite(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favorites', db_index=True)
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='favorited_by')

    class Meta:
        unique_together = ('user', 'restaurant')

    def __str__(self):
        return f"{self.user.username} -> {self.restaurant.name}"


class Collection(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.CharField(max_length=200, blank=True)
    image = models.URLField(blank=True)
    restaurants = models.ManyToManyField(Restaurant, related_name='collections', blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['sort_order']

    def __str__(self):
        return self.name


class Wallet(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='wallet')
    balance = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    def __str__(self):
        return f"{self.user.username} Wallet: ₹{self.balance}"


class WalletTransaction(models.Model):
    TYPE_CHOICES = [('CREDIT', 'Credit'), ('DEBIT', 'Debit')]
    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='transactions')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    type = models.CharField(max_length=6, choices=TYPE_CHOICES)
    description = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.type} ₹{self.amount} - {self.description}"


class Order(models.Model):
    STATUS_CHOICES = [
        ('PLACED', 'Placed'),
        ('ACCEPTED', 'Accepted'),
        ('PREPARING', 'Preparing'),
        ('READY', 'Ready'),
        ('OUT_FOR_DELIVERY', 'Out for Delivery'),
        ('DELIVERED', 'Delivered'),
        ('CANCELLED', 'Cancelled'),
        ('REJECTED', 'Rejected'),
    ]
    PAYMENT_METHODS = [
        ('COD', 'Cash on Delivery'),
        ('UPI', 'UPI'),
        ('CARD', 'Card'),
        ('WALLET', 'Wallet'),
    ]
    PAYMENT_STATUS = [
        ('PENDING', 'Pending'),
        ('PAID', 'Paid'),
        ('REFUNDED', 'Refunded'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    restaurant = models.ForeignKey(Restaurant, on_delete=models.PROTECT, related_name='orders')
    address = models.TextField()
    phone = models.CharField(max_length=15)
    dest_lat = models.DecimalField(max_digits=9, decimal_places=6)
    dest_lng = models.DecimalField(max_digits=9, decimal_places=6)

    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    delivery_fee = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    tax = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    platform_fee = models.DecimalField(max_digits=5, decimal_places=2, default=5)
    discount = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    tip = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    restaurant_earning = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    commission_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    coupon_code = models.CharField(max_length=30, blank=True)
    payment_method = models.CharField(max_length=10, choices=PAYMENT_METHODS, default='COD')
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS, default='PENDING')
    instructions = models.TextField(blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PLACED', db_index=True)
    delivery_partner = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='deliveries'
    )
    rider_payout = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    partner_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    partner_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    location_updated_at = models.DateTimeField(null=True, blank=True)
    customer_live_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    customer_live_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    customer_location_updated_at = models.DateTimeField(null=True, blank=True)
    delivery_otp = models.CharField(max_length=6, blank=True)
    is_manual_location = models.BooleanField(default=False)
    customer_location_source = models.CharField(max_length=10, default='GPS')
    rider_location_source = models.CharField(max_length=10, default='GPS')
    manual_checkin_stage = models.CharField(max_length=30, blank=True)

    estimated_minutes = models.PositiveIntegerField(default=35)
    accepted_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    prep_time_min = models.PositiveIntegerField(null=True, blank=True)
    scheduled_for = models.DateTimeField(null=True, blank=True)
    dispatch_wave = models.PositiveSmallIntegerField(default=0)
    alert_rider_near_restaurant = models.BooleanField(default=False)
    alert_rider_arrived_restaurant = models.BooleanField(default=False)
    alert_rider_near_customer = models.BooleanField(default=False)
    alert_rider_arrived_customer = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['delivery_partner']),
        ]

    def __str__(self):
        return f"Order #{self.id} by {self.user.username}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    menu_item = models.ForeignKey(MenuItem, on_delete=models.PROTECT, related_name='order_items')
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=7, decimal_places=2)
    unit_price = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    variant_name = models.CharField(max_length=100, blank=True)
    addons = models.JSONField(default=list)

    def __str__(self):
        return f"{self.quantity}x {self.menu_item.name}"


class OrderEvent(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='events')
    status = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Order #{self.order_id} -> {self.status}"


class Review(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='review')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='reviews', db_index=True)
    restaurant_rating = models.PositiveSmallIntegerField()
    rider_rating = models.PositiveSmallIntegerField(null=True, blank=True)
    comment = models.TextField(blank=True)
    owner_reply = models.TextField(blank=True)
    replied_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review for {self.restaurant.name} ({self.restaurant_rating}*)"


class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications', db_index=True)
    title = models.CharField(max_length=200)
    body = models.TextField()
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification for {self.user.username}: {self.title}"


class SupportTicket(models.Model):
    ISSUE_TYPES = [
        ('ORDER', 'Order Issue'),
        ('PAYMENT', 'Payment Issue'),
        ('ACCOUNT', 'Account Issue'),
        ('OTHER', 'Other'),
    ]
    STATUS_CHOICES = [
        ('OPEN', 'Open'),
        ('IN_PROGRESS', 'In Progress'),
        ('RESOLVED', 'Resolved'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tickets')
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True)
    issue_type = models.CharField(max_length=20, choices=ISSUE_TYPES, default='OTHER')
    message = models.TextField()
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='OPEN')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Ticket #{self.id} - {self.issue_type}"


class DeliveryOffer(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('ACCEPTED', 'Accepted'),
        ('REJECTED', 'Rejected'),
        ('EXPIRED', 'Expired'),
        ('CANCELLED', 'Cancelled'),
    ]
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='delivery_offers')
    rider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='delivery_offers')
    wave = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Offer Order #{self.order_id} -> {self.rider.username} ({self.status})"

