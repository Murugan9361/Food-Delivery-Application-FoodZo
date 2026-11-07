from django.contrib import admin
from .models import (
    UserProfile, Restaurant, MenuItem, Order, OrderItem,
    Coupon, Address, Favorite, Review, OrderEvent
)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'phone', 'full_name', 'is_online')
    list_filter = ('role', 'is_online')


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ('name', 'cuisine', 'avg_rating', 'delivery_time_min', 'is_pure_veg', 'is_open')
    list_editable = ('is_open', 'is_pure_veg')
    search_fields = ('name', 'cuisine')


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'restaurant', 'category', 'price', 'is_veg', 'is_bestseller', 'is_available')
    list_editable = ('is_available', 'is_bestseller')
    list_filter = ('restaurant', 'category', 'is_veg', 'is_bestseller', 'is_available')
    search_fields = ('name', 'restaurant__name')


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('menu_item', 'quantity', 'price')


class OrderEventInline(admin.TabularInline):
    model = OrderEvent
    extra = 0
    readonly_fields = ('status', 'created_at')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'restaurant', 'total', 'status', 'payment_method', 'payment_status', 'delivery_partner', 'created_at')
    list_editable = ('status', 'payment_status')
    list_filter = ('status', 'payment_method', 'payment_status')
    inlines = [OrderItemInline, OrderEventInline]
    readonly_fields = ('user', 'restaurant', 'subtotal', 'delivery_fee', 'tax', 'discount', 'total', 'created_at')


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ('code', 'discount_type', 'value', 'min_order', 'is_active', 'first_order_only')
    list_editable = ('is_active',)


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('user', 'label', 'address_line', 'is_default')


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ('user', 'restaurant')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('restaurant', 'user', 'restaurant_rating', 'rider_rating', 'created_at')
