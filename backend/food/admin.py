from django.contrib import admin
from .models import (
    UserProfile, Restaurant, MenuItem, Order, OrderItem,
    Coupon, CouponUsage, Address, Favorite, Review, OrderEvent,
    MenuCategory, ItemVariant, AddonGroup, Addon,
    Collection, Wallet, WalletTransaction, Notification, SupportTicket
)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'phone', 'full_name', 'referral_code', 'is_online')
    list_filter = ('role', 'is_online')
    search_fields = ('user__username', 'phone', 'full_name', 'referral_code')


class MenuCategoryInline(admin.TabularInline):
    model = MenuCategory
    extra = 1


@admin.action(description="Approve selected restaurants")
def approve_restaurants(modeladmin, request, queryset):
    queryset.update(is_approved=True, is_accepting_orders=True)


@admin.action(description="Suspend / Unapprove selected restaurants")
def suspend_restaurants(modeladmin, request, queryset):
    queryset.update(is_approved=False, is_accepting_orders=False)


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'cuisine', 'is_approved', 'is_accepting_orders', 'avg_rating', 'delivery_time_min', 'is_pure_veg')
    list_editable = ('is_approved', 'is_accepting_orders', 'is_pure_veg')
    list_filter = ('is_approved', 'is_accepting_orders', 'is_pure_veg', 'is_open')
    search_fields = ('name', 'cuisine', 'owner__username')
    prepopulated_fields = {'slug': ('name',)}
    actions = [approve_restaurants, suspend_restaurants]
    inlines = [MenuCategoryInline]


class ItemVariantInline(admin.TabularInline):
    model = ItemVariant
    extra = 1


class AddonInline(admin.TabularInline):
    model = Addon
    extra = 1


@admin.register(AddonGroup)
class AddonGroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'menu_item', 'min_select', 'max_select')
    inlines = [AddonInline]


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'restaurant', 'menu_category', 'price', 'food_type', 'is_bestseller', 'is_available')
    list_editable = ('is_available', 'is_bestseller', 'food_type')
    list_filter = ('restaurant', 'food_type', 'is_bestseller', 'is_available')
    search_fields = ('name', 'restaurant__name')
    inlines = [ItemVariantInline]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('menu_item', 'quantity', 'price', 'variant_name', 'addons')


class OrderEventInline(admin.TabularInline):
    model = OrderEvent
    extra = 0
    readonly_fields = ('status', 'created_at')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'user', 'restaurant', 'total', 'status', 'payment_method',
        'payment_status', 'delivery_partner', 'scheduled_for', 'created_at'
    )
    list_editable = ('status', 'payment_status')
    list_filter = ('status', 'payment_method', 'payment_status')
    inlines = [OrderItemInline, OrderEventInline]
    readonly_fields = (
        'user', 'restaurant', 'subtotal', 'delivery_fee', 'tax', 'discount',
        'total', 'restaurant_earning', 'commission_amount', 'created_at', 'updated_at'
    )


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ('code', 'title', 'restaurant', 'discount_type', 'value', 'min_order', 'is_active', 'is_visible', 'first_order_only')
    list_editable = ('is_active',)
    list_filter = ('discount_type', 'is_active', 'is_visible', 'first_order_only')
    search_fields = ('code', 'title', 'restaurant__name')


@admin.register(CouponUsage)
class CouponUsageAdmin(admin.ModelAdmin):
    list_display = ('coupon', 'user', 'order', 'amount', 'used_at')
    list_filter = ('coupon', 'used_at')
    search_fields = ('user__username', 'coupon__code')


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('user', 'label', 'address_line', 'is_default')


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ('user', 'restaurant')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('restaurant', 'user', 'restaurant_rating', 'rider_rating', 'created_at')


@admin.register(Collection)
class CollectionAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'sort_order')
    prepopulated_fields = {'slug': ('name',)}
    filter_horizontal = ('restaurants',)


class WalletTransactionInline(admin.TabularInline):
    model = WalletTransaction
    extra = 0
    readonly_fields = ('amount', 'type', 'description', 'created_at')


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ('user', 'balance')
    inlines = [WalletTransactionInline]


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'title', 'is_read', 'created_at')
    list_filter = ('is_read',)


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'issue_type', 'status', 'created_at')
    list_filter = ('status', 'issue_type')
