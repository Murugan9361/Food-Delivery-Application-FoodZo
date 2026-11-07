from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from food.views.auth_views import RegisterView, LoginView, MeView
from food.views.customer_views import (
    BannersView, CuisinesView,
    RestaurantListView, RestaurantDetailView, SearchSuggestView,
    CouponValidateView, CouponListView,
    AddressListCreateView, AddressDetailView,
    FavoriteToggleView, FavoriteListView,
    OrderCreateView, OrderListView, OrderDetailView, OrderCancelView,
    OrderReorderView, OrderReviewView, CustomerLocationView, ProfileView
)
from food.views.delivery_views import (
    DeliveryOnlineToggleView, AvailableOrdersView, AcceptOrderView,
    DeliveryMyOrdersView, DeliveryStatusView, DeliveryLocationView,
    DeliveryEarningsView
)

urlpatterns = [
    # Auth
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('me/', MeView.as_view(), name='me'),
    path('profile/', ProfileView.as_view(), name='profile'),

    # Home / Discovery
    path('banners/', BannersView.as_view(), name='banners'),
    path('cuisines/', CuisinesView.as_view(), name='cuisines'),
    path('search/suggest/', SearchSuggestView.as_view(), name='search-suggest'),
    path('restaurants/', RestaurantListView.as_view(), name='restaurants'),
    path('restaurants/<int:pk>/', RestaurantDetailView.as_view(), name='restaurant-detail'),

    # Coupons
    path('coupons/', CouponListView.as_view(), name='coupons'),
    path('coupons/validate/', CouponValidateView.as_view(), name='coupon-validate'),

    # Addresses
    path('addresses/', AddressListCreateView.as_view(), name='addresses'),
    path('addresses/<int:pk>/', AddressDetailView.as_view(), name='address-detail'),

    # Favorites
    path('favorites/', FavoriteListView.as_view(), name='favorites'),
    path('favorites/<int:restaurant_id>/toggle/', FavoriteToggleView.as_view(), name='favorite-toggle'),

    # Customer Orders
    path('orders/', OrderListView.as_view(), name='orders'),
    path('orders/create/', OrderCreateView.as_view(), name='order-create'),
    path('orders/<int:pk>/', OrderDetailView.as_view(), name='order-detail'),
    path('orders/<int:pk>/cancel/', OrderCancelView.as_view(), name='order-cancel'),
    path('orders/<int:pk>/reorder/', OrderReorderView.as_view(), name='order-reorder'),
    path('orders/<int:pk>/review/', OrderReviewView.as_view(), name='order-review'),
    path('orders/<int:pk>/customer-location/', CustomerLocationView.as_view(), name='customer-location'),

    # Delivery Partner
    path('delivery/online/', DeliveryOnlineToggleView.as_view(), name='delivery-online'),
    path('delivery/available/', AvailableOrdersView.as_view(), name='delivery-available'),
    path('delivery/orders/<int:pk>/accept/', AcceptOrderView.as_view(), name='delivery-accept'),
    path('delivery/my-orders/', DeliveryMyOrdersView.as_view(), name='delivery-my-orders'),
    path('delivery/orders/<int:pk>/status/', DeliveryStatusView.as_view(), name='delivery-status'),
    path('delivery/orders/<int:pk>/location/', DeliveryLocationView.as_view(), name='delivery-location'),
    path('delivery/earnings/', DeliveryEarningsView.as_view(), name='delivery-earnings'),
]
