from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from food.views.auth_views import RegisterView, LoginView, MeView
from food.views.customer_views import (
    BannersView, CuisinesView,
    RestaurantListView, RestaurantDetailView, SearchSuggestView,
    CouponValidateView, CouponListView, RestaurantOffersView,
    AddressListCreateView, AddressDetailView,
    FavoriteToggleView, FavoriteListView,
    OrderCreateView, OrderListView, OrderDetailView, OrderCancelView,
    OrderReorderView, OrderReviewView, CustomerLocationView, ProfileView,
    WalletView, NotificationListView, CollectionListView, SupportTicketView
)
from food.views.delivery_views import (
    DeliveryOnlineToggleView, AvailableOrdersView, AcceptOrderView,
    DeliveryMyOrdersView, DeliveryStatusView, DeliveryLocationView,
    DeliveryEarningsView, DeliveryOffersView
)
from food.views.owner_views import (
    OwnerRestaurantView, OwnerRestaurantStatusView, OwnerToggleOpenView,
    OwnerCategoryView, OwnerCategoryDetailView, OwnerCategoryReorderView,
    OwnerItemView, OwnerItemDetailView, OwnerItemToggleView, OwnerBulkAvailabilityView,
    OwnerOrderListView, OwnerOrderAcceptView, OwnerOrderRejectView,
    OwnerOrderPreparingView, OwnerOrderReadyView, OwnerOrderExportView,
    OwnerAnalyticsView, OwnerCouponView, OwnerCouponDetailView,
    OwnerReviewView, OwnerReviewReplyView, OwnerSettlementView,
    OwnerOrderDispatchView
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
    path('collections/', CollectionListView.as_view(), name='collections'),
    path('search/suggest/', SearchSuggestView.as_view(), name='search-suggest'),
    path('restaurants/', RestaurantListView.as_view(), name='restaurants'),
    path('restaurants/<int:pk>/', RestaurantDetailView.as_view(), name='restaurant-detail'),
    path('restaurants/<int:restaurant_id>/offers/', RestaurantOffersView.as_view(), name='restaurant-offers'),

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

    # Wallet
    path('wallet/', WalletView.as_view(), name='wallet'),

    # Notifications
    path('notifications/', NotificationListView.as_view(), name='notifications'),

    # Support
    path('support/tickets/', SupportTicketView.as_view(), name='support-tickets'),

    # Delivery Partner
    path('delivery/online/', DeliveryOnlineToggleView.as_view(), name='delivery-online'),
    path('delivery/available/', AvailableOrdersView.as_view(), name='delivery-available'),
    path('delivery/offers/', DeliveryOffersView.as_view(), name='delivery-offers'),
    path('delivery/orders/<int:pk>/accept/', AcceptOrderView.as_view(), name='delivery-accept'),
    path('delivery/my-orders/', DeliveryMyOrdersView.as_view(), name='delivery-my-orders'),
    path('delivery/orders/<int:pk>/status/', DeliveryStatusView.as_view(), name='delivery-status'),
    path('delivery/orders/<int:pk>/location/', DeliveryLocationView.as_view(), name='delivery-location'),
    path('delivery/earnings/', DeliveryEarningsView.as_view(), name='delivery-earnings'),

    # Restaurant Owner APIs (/api/owner/...)
    path('owner/restaurant/', OwnerRestaurantView.as_view(), name='owner-restaurant'),
    path('owner/restaurant/status/', OwnerRestaurantStatusView.as_view(), name='owner-restaurant-status'),
    path('owner/restaurant/toggle-open/', OwnerToggleOpenView.as_view(), name='owner-toggle-open'),
    path('owner/categories/', OwnerCategoryView.as_view(), name='owner-categories'),
    path('owner/categories/<int:pk>/', OwnerCategoryDetailView.as_view(), name='owner-category-detail'),
    path('owner/categories/reorder/', OwnerCategoryReorderView.as_view(), name='owner-categories-reorder'),
    path('owner/items/', OwnerItemView.as_view(), name='owner-items'),
    path('owner/items/<int:pk>/', OwnerItemDetailView.as_view(), name='owner-item-detail'),
    path('owner/items/<int:pk>/toggle/', OwnerItemToggleView.as_view(), name='owner-item-toggle'),
    path('owner/items/bulk-availability/', OwnerBulkAvailabilityView.as_view(), name='owner-bulk-availability'),
    path('owner/orders/', OwnerOrderListView.as_view(), name='owner-orders'),
    path('owner/orders/<int:pk>/accept/', OwnerOrderAcceptView.as_view(), name='owner-order-accept'),
    path('owner/orders/<int:pk>/reject/', OwnerOrderRejectView.as_view(), name='owner-order-reject'),
    path('owner/orders/<int:pk>/preparing/', OwnerOrderPreparingView.as_view(), name='owner-order-preparing'),
    path('owner/orders/<int:pk>/ready/', OwnerOrderReadyView.as_view(), name='owner-order-ready'),
    path('owner/orders/<int:pk>/dispatch/', OwnerOrderDispatchView.as_view(), name='owner-order-dispatch'),
    path('owner/orders/export/', OwnerOrderExportView.as_view(), name='owner-orders-export'),
    path('owner/analytics/', OwnerAnalyticsView.as_view(), name='owner-analytics'),
    path('owner/coupons/', OwnerCouponView.as_view(), name='owner-coupons'),
    path('owner/coupons/<int:pk>/', OwnerCouponDetailView.as_view(), name='owner-coupon-detail'),
    path('owner/reviews/', OwnerReviewView.as_view(), name='owner-reviews'),
    path('owner/reviews/<int:pk>/reply/', OwnerReviewReplyView.as_view(), name='owner-review-reply'),
    path('owner/settlements/', OwnerSettlementView.as_view(), name='owner-settlements'),
]
