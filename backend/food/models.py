from django.db import models
from django.contrib.auth.models import User
from django.utils.text import slugify
from django.utils import timezone
from decimal import Decimal
import uuid


class SoftDeleteQuerySet(models.QuerySet):
    def delete(self):
        return self.update(is_deleted=True, deleted_at=timezone.now())

    def hard_delete(self):
        return super().delete()

    def active(self):
        return self.filter(is_deleted=False)

    def deleted(self):
        return self.filter(is_deleted=True)


class SoftDeleteManager(models.Manager):
    def get_queryset(self):
        return SoftDeleteQuerySet(self.model, using=self._db).filter(is_deleted=False)

    def all_with_deleted(self):
        return SoftDeleteQuerySet(self.model, using=self._db)

    def deleted_only(self):
        return SoftDeleteQuerySet(self.model, using=self._db).filter(is_deleted=True)


class SoftDeleteModel(models.Model):
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='%(app_label)s_%(class)s_deleted_set'
    )

    objects = SoftDeleteManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

    def delete(self, using=None, keep_parents=False, deleted_by=None):
        self.is_deleted = True
        self.deleted_at = timezone.now()
        if deleted_by:
            self.deleted_by = deleted_by
        self.save(update_fields=['is_deleted', 'deleted_at', 'deleted_by'])

    def restore(self):
        self.is_deleted = False
        self.deleted_at = None
        self.deleted_by = None
        self.save(update_fields=['is_deleted', 'deleted_at', 'deleted_by'])


class UserProfile(models.Model):
    ROLE_CHOICES = [
        ('CUSTOMER', 'Customer'),
        ('RESTAURANT_OWNER', 'Restaurant Owner'),
        ('RIDER', 'Rider'),
        ('SUPER_ADMIN', 'Super Admin'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='CUSTOMER')
    phone = models.CharField(max_length=15, blank=True)
    full_name = models.CharField(max_length=150, blank=True)
    avatar_url = models.URLField(max_length=500, blank=True)
    is_online = models.BooleanField(default=True)
    referral_code = models.CharField(max_length=12, unique=True, blank=True)
    current_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    current_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    last_location_time = models.DateTimeField(null=True, blank=True)
    must_change_password = models.BooleanField(default=False)

    # Email OTP & Verification
    is_email_verified = models.BooleanField(default=False)
    email_otp_hash = models.CharField(max_length=128, blank=True)
    email_otp_expires_at = models.DateTimeField(null=True, blank=True)
    email_otp_attempts = models.IntegerField(default=0)
    email_otp_locked_until = models.DateTimeField(null=True, blank=True)
    email_otp_last_sent_at = models.DateTimeField(null=True, blank=True)
    email_notifications_enabled = models.BooleanField(default=True)
    sms_notifications_enabled = models.BooleanField(default=True)

    # Extended registration fields
    date_of_birth = models.DateField(null=True, blank=True)
    fssai_number = models.CharField(max_length=14, blank=True)
    gstin_number = models.CharField(max_length=15, blank=True)

    # Soft delete
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='deleted_user_profiles')

    # Concurrency & Invalidation
    version = models.IntegerField(default=1)
    force_logged_out_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.referral_code:
            self.referral_code = uuid.uuid4().hex[:8].upper()
        if self.role == 'DELIVERY':
            self.role = 'RIDER'
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class Restaurant(SoftDeleteModel):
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
    APPROVAL_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('SUSPENDED', 'Suspended'),
    ]
    is_open = models.BooleanField(default=True)
    is_pure_veg = models.BooleanField(default=False)
    is_approved = models.BooleanField(default=False)
    approval_status = models.CharField(max_length=20, choices=APPROVAL_STATUS_CHOICES, default='PENDING', db_index=True)
    status_reason = models.TextField(blank=True)
    status_changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='restaurant_status_changes')
    status_changed_at = models.DateTimeField(null=True, blank=True)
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
        if self.approval_status == 'APPROVED':
            self.is_approved = True
        elif self.approval_status in ['REJECTED', 'SUSPENDED']:
            self.is_approved = False
        elif self.is_approved:
            self.approval_status = 'APPROVED'
        else:
            self.is_approved = False
            self.approval_status = 'PENDING'
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    class Meta:
        indexes = [
            models.Index(fields=['lat']),
            models.Index(fields=['lng']),
            models.Index(fields=['approval_status']),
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


class MenuItem(SoftDeleteModel):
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
    image_url = models.URLField(max_length=500, blank=True)
    image = models.ImageField(upload_to='menu_items/', null=True, blank=True)
    is_available = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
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


class Coupon(SoftDeleteModel):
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
    verified_pin_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    verified_pin_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    verified_pin_note = models.CharField(max_length=200, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)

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

    def credit(self, amount, description=''):
        amt = Decimal(str(amount))
        self.balance += amt
        self.save(update_fields=['balance'])
        return WalletTransaction.objects.create(
            wallet=self,
            amount=amt,
            type='CREDIT',
            description=description or 'Wallet Credit'
        )

    def debit(self, amount, description=''):
        amt = Decimal(str(amount))
        if self.balance < amt:
            raise ValueError('Insufficient wallet balance.')
        self.balance -= amt
        self.save(update_fields=['balance'])
        return WalletTransaction.objects.create(
            wallet=self,
            amount=amt,
            type='DEBIT',
            description=description or 'Wallet Debit'
        )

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

    def delete(self, *args, **kwargs):
        raise PermissionError("Wallet transactions cannot be deleted.")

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
    otp_hash = models.CharField(max_length=128, blank=True)
    otp_expires_at = models.DateTimeField(null=True, blank=True)
    otp_attempts = models.PositiveSmallIntegerField(default=0)
    otp_locked_until = models.DateTimeField(null=True, blank=True)
    otp_used_at = models.DateTimeField(null=True, blank=True)
    otp_regenerate_count = models.PositiveSmallIntegerField(default=0)
    otp_bypassed = models.BooleanField(default=False)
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
    delivery_step = models.CharField(max_length=30, default='ASSIGNED', blank=True)
    reached_restaurant_at = models.DateTimeField(null=True, blank=True)
    picked_up_at = models.DateTimeField(null=True, blank=True)
    reached_customer_at = models.DateTimeField(null=True, blank=True)
    handover_code = models.CharField(max_length=6, blank=True, default='')
    order_delayed_reported = models.BooleanField(default=False)
    customer_unreachable_count = models.PositiveSmallIntegerField(default=0)
    customer_unreachable_at = models.DateTimeField(null=True, blank=True)
    cod_cash_collected = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    cod_mismatch_warning = models.BooleanField(default=False)
    internal_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['delivery_partner']),
        ]

    def delete(self, *args, **kwargs):
        raise PermissionError("Order records are financial and audit-critical and cannot be deleted.")

    def __str__(self):
        return f"Order #{self.id} by {self.user.username}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    menu_item = models.ForeignKey(MenuItem, on_delete=models.SET_NULL, null=True, blank=True, related_name='order_items')
    item_name = models.CharField(max_length=200, blank=True)
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=7, decimal_places=2)
    unit_price = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    variant_name = models.CharField(max_length=100, blank=True)
    addons = models.JSONField(default=list)

    def save(self, *args, **kwargs):
        if not self.item_name and self.menu_item:
            self.item_name = self.menu_item.name
        super().save(*args, **kwargs)

    def __str__(self):
        name = self.item_name or (self.menu_item.name if self.menu_item else "Deleted Item")
        return f"{self.quantity}x {name}"


class OrderEvent(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='events')
    status = models.CharField(max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Order #{self.order_id} -> {self.status}"


class DeliveryPin(models.Model):
    KIND_CHOICES = [
        ('DROP_POINT', 'Drop Point'),
        ('LANDMARK', 'Landmark'),
        ('ISSUE_CORRECTION', 'Issue Correction'),
    ]
    SOURCE_CHOICES = [
        ('GPS', 'GPS'),
        ('MANUAL', 'Manual'),
    ]
    CUSTOMER_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('ADJUSTED', 'Adjusted'),
        ('REJECTED', 'Rejected'),
    ]

    order = models.ForeignKey('Order', on_delete=models.CASCADE, related_name='delivery_pins')
    rider = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='rider_delivery_pins')
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default='DROP_POINT')
    lat = models.DecimalField(max_digits=9, decimal_places=6)
    lng = models.DecimalField(max_digits=9, decimal_places=6)
    accuracy_m = models.FloatField(null=True, blank=True)
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default='GPS')
    note = models.CharField(max_length=200, blank=True)
    gate = models.CharField(max_length=50, blank=True)
    floor = models.CharField(max_length=50, blank=True)
    landmark = models.CharField(max_length=150, blank=True)
    customer_status = models.CharField(max_length=15, choices=CUSTOMER_STATUS_CHOICES, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Pin #{self.id} for Order #{self.order_id} ({self.kind} - {self.customer_status})"


class AddressIssue(models.Model):
    TYPE_CHOICES = [
        ('WRONG_PIN', 'Wrong Location Pin'),
        ('INCOMPLETE', 'Incomplete Address Details'),
        ('NOT_FOUND', 'Address Not Found'),
    ]
    STATUS_CHOICES = [
        ('OPEN', 'Open'),
        ('CUSTOMER_RESPONDED', 'Customer Responded'),
        ('ADMIN_RESOLVED', 'Admin Resolved'),
    ]

    order = models.ForeignKey('Order', on_delete=models.CASCADE, related_name='address_issues')
    rider = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reported_address_issues')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='WRONG_PIN')
    corrected_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    corrected_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    note = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OPEN')
    resolved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='resolved_address_issues')
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Issue #{self.id} on Order #{self.order_id} ({self.type} - {self.status})"


class Review(SoftDeleteModel):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='review')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='reviews', db_index=True)
    restaurant_rating = models.PositiveSmallIntegerField()
    rider_rating = models.PositiveSmallIntegerField(null=True, blank=True)
    comment = models.TextField(blank=True)
    owner_reply = models.TextField(blank=True)
    platform_reply = models.TextField(blank=True)
    replied_at = models.DateTimeField(null=True, blank=True)
    is_hidden = models.BooleanField(default=False, db_index=True)
    hidden_reason = models.TextField(blank=True)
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
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_tickets')
    issue_type = models.CharField(max_length=20, choices=ISSUE_TYPES, default='OTHER')
    message = models.TextField()
    admin_reply = models.TextField(blank=True)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='OPEN')
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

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
    is_direct = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Offer Order #{self.order_id} -> {self.rider.username} ({self.status})"


class RiderBoard(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='rider_board')
    snapshot = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"RiderBoard for Order #{self.order_id}"


class RiderProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='rider_profile')
    approval_status = models.CharField(max_length=20, choices=Restaurant.APPROVAL_STATUS_CHOICES, default='APPROVED', db_index=True)
    status_reason = models.TextField(blank=True)
    vehicle_type = models.CharField(max_length=50, blank=True, default='Bike')
    vehicle_number = models.CharField(max_length=50, blank=True)
    id_proof_url = models.URLField(blank=True)
    photo_url = models.URLField(blank=True, default='')
    vehicle_rc_url = models.URLField(blank=True, default='')
    vehicle_licence_url = models.URLField(blank=True, default='')
    bank_masked = models.CharField(max_length=100, blank=True, default='')
    emergency_contact = models.CharField(max_length=50, blank=True, default='')
    cash_in_hand = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    availability_status = models.CharField(max_length=20, default='OFFLINE')
    break_count_today = models.PositiveIntegerField(default=0)
    last_break_date = models.DateField(null=True, blank=True)
    break_start_time = models.DateTimeField(null=True, blank=True)
    total_completed_orders = models.PositiveIntegerField(default=0)
    acceptance_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('100.00'))
    joined_at = models.DateTimeField(auto_now_add=True)
    status_changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='rider_status_changes')
    status_changed_at = models.DateTimeField(null=True, blank=True)
    cancellations_count = models.PositiveIntegerField(default=0)

    class Meta:
        indexes = [
            models.Index(fields=['approval_status']),
        ]

    @property
    def completeness_percentage(self):
        fields = [
            bool(self.user.get_full_name() or self.user.username),
            bool(getattr(self.user.profile, 'phone', '')),
            bool(self.photo_url),
            bool(self.vehicle_type),
            bool(self.vehicle_number),
            bool(self.vehicle_rc_url or self.id_proof_url),
            bool(self.vehicle_licence_url or self.id_proof_url),
            bool(self.bank_masked),
            bool(self.emergency_contact),
        ]
        completed = sum(1 for f in fields if f)
        return int((completed / len(fields)) * 100)

    def __str__(self):
        return f"Rider {self.user.username} ({self.approval_status})"


class CustomerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='customer_profile')
    is_blocked = models.BooleanField(default=False, db_index=True)
    blocked_reason = models.TextField(blank=True)

    def __str__(self):
        return f"Customer {self.user.username} (Blocked: {self.is_blocked})"


class AuditLog(models.Model):
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    action = models.CharField(max_length=100)
    target_type = models.CharField(max_length=100)
    target_id = models.CharField(max_length=100, blank=True)
    before = models.JSONField(default=dict, blank=True)
    after = models.JSONField(default=dict, blank=True)
    reason = models.TextField(blank=True)
    ip = models.CharField(max_length=45, blank=True)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['created_at']),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise PermissionError("AuditLog records are immutable and cannot be updated.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("AuditLog records are immutable and cannot be deleted.")

    def __str__(self):
        return f"[{self.created_at}] {self.actor} - {self.action} on {self.target_type}#{self.target_id}"


class AdminAlert(models.Model):
    TYPE_CHOICES = [
        ('NO_RIDER_FOUND', 'No Rider Found'),
        ('STUCK_ORDER', 'Stuck Order'),
        ('RIDER_OFFLINE_ACTIVE_ORDER', 'Rider Offline with Active Order'),
        ('RESTAURANT_NOT_ACCEPTING', 'Restaurant Not Accepting'),
        ('ORDER_DELAYED', 'Order Delayed'),
        ('RESTAURANT_PENDING', 'Restaurant Pending Approval'),
        ('RIDER_PENDING', 'Rider Pending Approval'),
        ('RIDER_FAR_PIN', 'Rider Far Pin'),
        ('ADDRESS_ISSUE', 'Address Issue'),
    ]
    SEVERITY_CHOICES = [
        ('INFO', 'Info'),
        ('WARN', 'Warning'),
        ('CRITICAL', 'Critical'),
    ]
    STATUS_CHOICES = [
        ('OPEN', 'Open'),
        ('ACKNOWLEDGED', 'Acknowledged'),
        ('RESOLVED', 'Resolved'),
    ]
    type = models.CharField(max_length=50, choices=TYPE_CHOICES)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default='WARN', db_index=True)
    order = models.ForeignKey(Order, on_delete=models.CASCADE, null=True, blank=True, related_name='admin_alerts')
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, null=True, blank=True, related_name='admin_alerts')
    rider = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='admin_alerts')
    message = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OPEN', db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    acknowledged_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='acknowledged_alerts')
    resolved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='resolved_alerts')
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['severity']),
        ]

    def __str__(self):
        return f"[{self.severity}] {self.type} - {self.status}"


class Payout(models.Model):
    PAYEE_TYPE_CHOICES = [
        ('RESTAURANT', 'Restaurant'),
        ('RIDER', 'Rider'),
    ]
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PAID', 'Paid'),
    ]
    payee_type = models.CharField(max_length=20, choices=PAYEE_TYPE_CHOICES)
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, null=True, blank=True, related_name='payouts')
    rider = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='rider_payouts')
    period_start = models.DateField()
    period_end = models.DateField()
    gross = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    commission = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    net = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING', db_index=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    reference = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status']),
        ]

    def __str__(self):
        target = self.restaurant.name if self.restaurant else (self.rider.username if self.rider else 'Unknown')
        return f"Payout #{self.id} to {target} (₹{self.net} - {self.status})"


class PlatformSetting(models.Model):
    delivery_fee_base = models.DecimalField(max_digits=6, decimal_places=2, default=30.00)
    delivery_fee_per_km = models.DecimalField(max_digits=6, decimal_places=2, default=5.00)
    delivery_fee_cap = models.DecimalField(max_digits=6, decimal_places=2, default=150.00)
    free_delivery_above = models.DecimalField(max_digits=8, decimal_places=2, default=500.00)
    platform_fee = models.DecimalField(max_digits=6, decimal_places=2, default=5.00)
    tax_percent = models.DecimalField(max_digits=5, decimal_places=2, default=5.00)
    default_commission_percent = models.DecimalField(max_digits=5, decimal_places=2, default=15.00)
    default_dispatch_radius_km = models.DecimalField(max_digits=5, decimal_places=2, default=5.00)
    offer_expiry_seconds = models.PositiveIntegerField(default=30)
    auto_cancel_minutes = models.PositiveIntegerField(default=5)
    rider_base_fare = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('25.00'))
    rider_rate_per_km = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('8.00'))
    rider_waiting_rate_per_min = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('1.50'))
    rider_max_waiting_pay = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('30.00'))
    rider_peak_bonus = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('10.00'))
    peak_bonus_enabled = models.BooleanField(default=True)
    rider_rain_bonus = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('15.00'))
    rain_bonus_enabled = models.BooleanField(default=False)
    cash_in_hand_limit = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('2000.00'))
    rider_feed_radius_km = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('5.00'))
    identifier_retention_days = models.IntegerField(default=30)
    razorpay_handle = models.CharField(max_length=200, default='razorpay.me/@murugan9348')
    razorpay_merchant_name = models.CharField(max_length=100, default='Murugan')
    razorpay_upi_id = models.CharField(max_length=100, default='murugan9348@razorpay', blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def get_settings(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj

    def __str__(self):
        return f"Platform Settings (Platform Fee: ₹{self.platform_fee}, Comm: {self.default_commission_percent}%)"


class Announcement(models.Model):
    AUDIENCE_CHOICES = [
        ('OWNERS', 'Restaurant Owners'),
        ('RIDERS', 'Delivery Partners'),
        ('CUSTOMERS', 'Customers'),
        ('ALL', 'All Users'),
    ]
    title = models.CharField(max_length=200)
    body = models.TextField()
    audience = models.CharField(max_length=20, choices=AUDIENCE_CHOICES, default='ALL')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Announcement: {self.title} ({self.audience})"


class RiderLocationHistory(models.Model):
    rider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='location_history')
    lat = models.DecimalField(max_digits=9, decimal_places=6)
    lng = models.DecimalField(max_digits=9, decimal_places=6)
    heading = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['rider', 'created_at']),
        ]

    def __str__(self):
        return f"Rider {self.rider.username} at ({self.lat}, {self.lng}) on {self.created_at}"


class RiderShiftLog(models.Model):
    rider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='shift_logs')
    start_time = models.DateTimeField(default=timezone.now)
    end_time = models.DateTimeField(null=True, blank=True)
    total_online_minutes = models.PositiveIntegerField(default=0)
    orders_completed = models.PositiveIntegerField(default=0)
    earnings = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))

    class Meta:
        ordering = ['-start_time']

    def __str__(self):
        return f"Shift for {self.rider.username} started at {self.start_time}"


class RiderOrderStep(models.Model):
    STEP_CHOICES = [
        ('ASSIGNED', 'Assigned'),
        ('REACHED_RESTAURANT', 'Reached Restaurant'),
        ('PICKED_UP', 'Picked Up'),
        ('REACHED_CUSTOMER', 'Reached Customer'),
        ('DELIVERED', 'Delivered'),
    ]
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='rider_steps')
    rider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='order_steps')
    step = models.CharField(max_length=30, choices=STEP_CHOICES)
    lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    accuracy = models.FloatField(default=10.0)
    source = models.CharField(max_length=20, default='GPS')
    timestamp = models.DateTimeField(default=timezone.now)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return f"Step {self.step} on Order #{self.order_id} by {self.rider.username} at {self.timestamp}"


class RiderEarning(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='rider_earning', null=True, blank=True)
    rider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='rider_earnings')
    base_fare = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('25.00'))
    distance_fare = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    waiting_pay = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    surge = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    incentive = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    peak_bonus = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    rain_bonus = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    tip = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    deduction = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    total = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('0.00'))
    status = models.CharField(max_length=20, default='SETTLED')  # PENDING, SETTLED, PAID
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def delete(self, *args, **kwargs):
        raise PermissionError("Rider earnings are financial records and cannot be deleted.")

    def __str__(self):
        return f"Earning ₹{self.total} for Rider {self.rider.username} (Order #{self.order_id})"


class IncentivePlan(models.Model):
    PERIOD_CHOICES = [
        ('DAILY', 'Daily'),
        ('WEEKLY', 'Weekly'),
        ('MONTHLY', 'Monthly'),
    ]
    name = models.CharField(max_length=100)
    period = models.CharField(max_length=20, choices=PERIOD_CHOICES, default='WEEKLY')
    target_orders = models.PositiveIntegerField(default=25)
    reward = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal('500.00'))
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.target_orders} orders = ₹{self.reward})"


class RiderIncentiveProgress(models.Model):
    rider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='incentive_progresses')
    plan = models.ForeignKey(IncentivePlan, on_delete=models.CASCADE, related_name='progresses')
    period_start = models.DateField()
    period_end = models.DateField()
    completed_orders = models.PositiveIntegerField(default=0)
    is_reward_paid = models.BooleanField(default=False)
    reward_paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('rider', 'plan', 'period_start')

    def __str__(self):
        return f"{self.rider.username} on {self.plan.name}: {self.completed_orders}/{self.plan.target_orders}"


class CashDeposit(models.Model):
    rider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cash_deposits')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='recorded_deposits')
    reference = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']

    def delete(self, *args, **kwargs):
        raise PermissionError("Cash deposits are financial records and cannot be deleted.")

    def __str__(self):
        return f"Cash Deposit ₹{self.amount} by {self.rider.username}"


class RiderRating(models.Model):
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='rider_rating')
    rider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ratings_received')
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ratings_given')
    rating = models.PositiveSmallIntegerField(default=5)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Rating {self.rating}★ for Rider {self.rider.username} on Order #{self.order_id}"


class SOSAlert(models.Model):
    rider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sos_alerts')
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True, related_name='sos_alerts')
    lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    status = models.CharField(max_length=20, default='CRITICAL')  # CRITICAL, RESOLVED
    alert_time = models.DateTimeField(default=timezone.now, db_index=True)
    resolved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='resolved_sos')
    resolved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-alert_time']

    def __str__(self):
        return f"SOS Alert ({self.status}) from Rider {self.rider.username} at {self.alert_time}"


class OrderMessage(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='order_messages_sent')
    sender_role = models.CharField(max_length=20)  # RIDER, CUSTOMER
    text = models.TextField()
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Msg on Order #{self.order_id} from {self.sender_role}: {self.text[:30]}"


# =====================================================
# NEW MODELS: EmailLog, Banner, EmailTemplate, DisposableDomain, ReservedUsername
# =====================================================

class EmailLog(models.Model):
    STATUS_CHOICES = [
        ('QUEUED', 'Queued'),
        ('SENT', 'Sent'),
        ('FAILED', 'Failed'),
    ]
    to_email = models.EmailField(db_index=True)
    template = models.CharField(max_length=100, db_index=True)
    event = models.CharField(max_length=50, blank=True, db_index=True)
    channel = models.CharField(max_length=20, default='EMAIL', db_index=True)
    subject = models.CharField(max_length=255)
    body_text = models.TextField(blank=True)
    body_html = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='QUEUED', db_index=True)
    attempts = models.IntegerField(default=0)
    error_message = models.TextField(blank=True)
    related_order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True, related_name='email_logs')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['related_order', 'event', 'channel'],
                condition=models.Q(related_order__isnull=False) & ~models.Q(event=''),
                name='unique_order_event_email'
            )
        ]

    def __str__(self):
        return f"{self.template} -> {self.to_email} ({self.status})"


class SmsLog(models.Model):
    STATUS_CHOICES = [
        ('QUEUED', 'Queued'),
        ('SENT', 'Sent'),
        ('DELIVERED', 'Delivered'),
        ('UNDELIVERED', 'Undelivered'),
        ('FAILED', 'Failed'),
    ]
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True, related_name='sms_logs')
    event = models.CharField(max_length=50, db_index=True)
    to_phone = models.CharField(max_length=30, db_index=True)  # Masked e.g. +91******10
    raw_phone_e164 = models.CharField(max_length=30, blank=True)
    provider_sid = models.CharField(max_length=100, blank=True, db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='QUEUED', db_index=True)
    error_code = models.CharField(max_length=50, blank=True)
    error_message = models.TextField(blank=True)
    attempts = models.IntegerField(default=0)
    body_masked = models.TextField()
    segments = models.IntegerField(default=1)
    channel = models.CharField(max_length=20, default='SMS', db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['order', 'event', 'channel'],
                condition=models.Q(order__isnull=False),
                name='unique_order_event_sms'
            )
        ]

    def __str__(self):
        return f"SMS [{self.event}] -> {self.to_phone} ({self.status})"


class SmsTemplate(models.Model):
    event = models.CharField(max_length=50, unique=True, db_index=True)
    template_text = models.TextField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.event}: {self.template_text[:40]}"


class Banner(SoftDeleteModel):
    title = models.CharField(max_length=150)
    image_url = models.URLField(max_length=500)
    target_url = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    display_order = models.IntegerField(default=0)
    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['display_order', '-created_at']

    def __str__(self):
        return self.title


class EmailTemplate(models.Model):
    template_key = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=150)
    subject = models.CharField(max_length=255)
    body_html = models.TextField()
    body_text = models.TextField(blank=True)
    available_variables = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.template_key})"


class DisposableDomain(models.Model):
    domain = models.CharField(max_length=255, unique=True)
    reason = models.CharField(max_length=255, blank=True, default='Disposable email provider')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.domain


class ReservedUsername(models.Model):
    username = models.CharField(max_length=100, unique=True)
    reason = models.CharField(max_length=255, blank=True, default='System reserved')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.username


class RiderOrderView(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='rider_views')
    rider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='order_views')
    first_seen_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('order', 'rider')
        indexes = [
            models.Index(fields=['order', 'rider']),
            models.Index(fields=['first_seen_at']),
        ]

    def __str__(self):
        return f"Order #{self.order_id} seen by {self.rider.username} at {self.first_seen_at}"


class RiderOrderSkip(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='rider_skips')
    rider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='order_skips')
    skipped_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('order', 'rider')
        indexes = [
            models.Index(fields=['order', 'rider']),
        ]

    def __str__(self):
        return f"Order #{self.order_id} skipped by {self.rider.username}"




