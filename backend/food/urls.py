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
    WalletView, NotificationListView, CollectionListView, SupportTicketView,
    OrderOTPRegenerateView
)
from food.views.delivery_views import (
    DeliveryOnlineToggleView, AvailableOrdersView, AcceptOrderView,
    DeliveryMyOrdersView, DeliveryStatusView, DeliveryLocationView,
    DeliveryEarningsView, DeliveryOffersView, OrderDeliverView,
    RiderOrderCancelView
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
from food.views.superadmin_views import (
    SuperAdminDashboardView, SuperAdminMapView, SuperAdminRiderTrailView,
    SuperAdminRestaurantListView, SuperAdminRestaurantDetailView, SuperAdminRestaurantOrdersView,
    SuperAdminRestaurantMenuView, SuperAdminRestaurantApproveView, SuperAdminRestaurantRejectView,
    SuperAdminRestaurantSuspendView, SuperAdminRestaurantReactivateView, SuperAdminRestaurantForceCloseView,
    SuperAdminRestaurantForceOpenView, SuperAdminRestaurantCommissionView,
    SuperAdminRiderListView, SuperAdminRiderDetailView, SuperAdminRiderApproveView,
    SuperAdminRiderRejectView, SuperAdminRiderSuspendView, SuperAdminRiderReactivateView,
    SuperAdminRiderForceOfflineView, SuperAdminRevealPhoneView,
    SuperAdminOrderListView, SuperAdminOrderDetailView, SuperAdminOrderReassignView,
    SuperAdminOrderCancelView, SuperAdminOrderForceStatusView, SuperAdminOrderDispatchView,
    SuperAdminOrderForceCompleteView,
    SuperAdminCustomerListView, SuperAdminCustomerDetailView, SuperAdminCustomerBlockView,
    SuperAdminCustomerUnblockView,
    SuperAdminCouponView, SuperAdminCouponDetailView, SuperAdminReviewListView,
    SuperAdminReviewHideView, SuperAdminReviewRestoreView, SuperAdminPayoutListView,
    SuperAdminPayoutGenerateView, SuperAdminPayoutMarkPaidView, SuperAdminSettingsView,
    SuperAdminAnnouncementView, SuperAdminSupportTicketView,
    SuperAdminAlertListView, SuperAdminAlertAcknowledgeView, SuperAdminAlertResolveView,
    SuperAdminAuditLogView, SuperAdminExportOrdersView, SuperAdminExportPayoutsView,
    SuperAdminExportAuditView, SuperAdminUserRoleView, SuperAdminDeleteAdminView,
    SuperAdminRestaurantCategoryListView, SuperAdminRestaurantCategoryDetailView,
    SuperAdminRestaurantItemListView, SuperAdminRestaurantItemDetailView,
    SuperAdminRestaurantItemToggleView, SuperAdminNearbyRidersView,
    SuperAdminRevealRiderPhoneView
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
    path('orders/<int:pk>/otp/regenerate/', OrderOTPRegenerateView.as_view(), name='order-otp-regenerate'),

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
    path('delivery/orders/<int:pk>/cancel/', RiderOrderCancelView.as_view(), name='delivery-cancel'),
    path('delivery/orders/<int:pk>/deliver/', OrderDeliverView.as_view(), name='delivery-deliver'),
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

    # Super Admin APIs (/api/superadmin/...)
    path('superadmin/dashboard/', SuperAdminDashboardView.as_view(), name='superadmin-dashboard'),
    path('superadmin/map/', SuperAdminMapView.as_view(), name='superadmin-map'),
    path('superadmin/riders/<int:pk>/trail/', SuperAdminRiderTrailView.as_view(), name='superadmin-rider-trail'),

    # Restaurants
    path('superadmin/restaurants/', SuperAdminRestaurantListView.as_view(), name='superadmin-restaurants'),
    path('superadmin/restaurants/<int:pk>/', SuperAdminRestaurantDetailView.as_view(), name='superadmin-restaurant-detail'),
    path('superadmin/restaurants/<int:pk>/orders/', SuperAdminRestaurantOrdersView.as_view(), name='superadmin-restaurant-orders'),
    path('superadmin/restaurants/<int:pk>/menu/', SuperAdminRestaurantMenuView.as_view(), name='superadmin-restaurant-menu'),
    path('superadmin/restaurants/<int:pk>/approve/', SuperAdminRestaurantApproveView.as_view(), name='superadmin-restaurant-approve'),
    path('superadmin/restaurants/<int:pk>/reject/', SuperAdminRestaurantRejectView.as_view(), name='superadmin-restaurant-reject'),
    path('superadmin/restaurants/<int:pk>/suspend/', SuperAdminRestaurantSuspendView.as_view(), name='superadmin-restaurant-suspend'),
    path('superadmin/restaurants/<int:pk>/reactivate/', SuperAdminRestaurantReactivateView.as_view(), name='superadmin-restaurant-reactivate'),
    path('superadmin/restaurants/<int:pk>/force-close/', SuperAdminRestaurantForceCloseView.as_view(), name='superadmin-restaurant-force-close'),
    path('superadmin/restaurants/<int:pk>/force-open/', SuperAdminRestaurantForceOpenView.as_view(), name='superadmin-restaurant-force-open'),
    path('superadmin/restaurants/<int:pk>/commission/', SuperAdminRestaurantCommissionView.as_view(), name='superadmin-restaurant-commission'),
    path('superadmin/restaurants/<int:restaurant_pk>/nearby-riders/', SuperAdminNearbyRidersView.as_view(), name='superadmin-restaurant-nearby-riders'),
    path('superadmin/restaurants/<int:restaurant_id>/categories/', SuperAdminRestaurantCategoryListView.as_view(), name='superadmin-restaurant-categories'),
    path('superadmin/restaurants/<int:restaurant_id>/categories/<int:pk>/', SuperAdminRestaurantCategoryDetailView.as_view(), name='superadmin-restaurant-category-detail'),
    path('superadmin/restaurants/<int:restaurant_id>/items/', SuperAdminRestaurantItemListView.as_view(), name='superadmin-restaurant-items'),
    path('superadmin/restaurants/<int:restaurant_id>/items/<int:pk>/', SuperAdminRestaurantItemDetailView.as_view(), name='superadmin-restaurant-item-detail'),
    path('superadmin/restaurants/<int:restaurant_id>/items/<int:pk>/toggle/', SuperAdminRestaurantItemToggleView.as_view(), name='superadmin-restaurant-item-toggle'),

    # Riders
    path('superadmin/riders/', SuperAdminRiderListView.as_view(), name='superadmin-riders'),
    path('superadmin/riders/<int:pk>/', SuperAdminRiderDetailView.as_view(), name='superadmin-rider-detail'),
    path('superadmin/riders/<int:pk>/approve/', SuperAdminRiderApproveView.as_view(), name='superadmin-rider-approve'),
    path('superadmin/riders/<int:pk>/reject/', SuperAdminRiderRejectView.as_view(), name='superadmin-rider-reject'),
    path('superadmin/riders/<int:pk>/suspend/', SuperAdminRiderSuspendView.as_view(), name='superadmin-rider-suspend'),
    path('superadmin/riders/<int:pk>/reactivate/', SuperAdminRiderReactivateView.as_view(), name='superadmin-rider-reactivate'),
    path('superadmin/riders/<int:pk>/force-offline/', SuperAdminRiderForceOfflineView.as_view(), name='superadmin-rider-force-offline'),
    path('superadmin/riders/<int:pk>/reveal-phone/', SuperAdminRevealPhoneView.as_view(), {'target_type': 'rider'}, name='superadmin-rider-reveal-phone'),

    # Orders & Intervention
    path('superadmin/orders/', SuperAdminOrderListView.as_view(), name='superadmin-orders'),
    path('superadmin/orders/<int:pk>/', SuperAdminOrderDetailView.as_view(), name='superadmin-order-detail'),
    path('superadmin/orders/<int:pk>/reassign-rider/', SuperAdminOrderReassignView.as_view(), name='superadmin-order-reassign'),
    path('superadmin/orders/<int:pk>/cancel/', SuperAdminOrderCancelView.as_view(), name='superadmin-order-cancel'),
    path('superadmin/orders/<int:pk>/force-status/', SuperAdminOrderForceStatusView.as_view(), name='superadmin-order-force-status'),
    path('superadmin/orders/<int:pk>/force-complete/', SuperAdminOrderForceCompleteView.as_view(), name='superadmin-order-force-complete'),
    path('superadmin/orders/<int:pk>/dispatch/', SuperAdminOrderDispatchView.as_view(), name='superadmin-order-dispatch'),
    path('superadmin/orders/<int:pk>/nearby-riders/', SuperAdminNearbyRidersView.as_view(), name='superadmin-order-nearby-riders'),

    # Customers
    path('superadmin/customers/', SuperAdminCustomerListView.as_view(), name='superadmin-customers'),
    path('superadmin/customers/<int:pk>/', SuperAdminCustomerDetailView.as_view(), name='superadmin-customer-detail'),
    path('superadmin/customers/<int:pk>/block/', SuperAdminCustomerBlockView.as_view(), name='superadmin-customer-block'),
    path('superadmin/customers/<int:pk>/unblock/', SuperAdminCustomerUnblockView.as_view(), name='superadmin-customer-unblock'),
    path('superadmin/customers/<int:pk>/reveal-phone/', SuperAdminRevealPhoneView.as_view(), {'target_type': 'customer'}, name='superadmin-customer-reveal-phone'),

    # Platform (Coupons, Reviews, Payouts, Settings, Announcements, Tickets)
    path('superadmin/coupons/', SuperAdminCouponView.as_view(), name='superadmin-coupons'),
    path('superadmin/coupons/<int:pk>/', SuperAdminCouponDetailView.as_view(), name='superadmin-coupon-detail'),
    path('superadmin/reviews/', SuperAdminReviewListView.as_view(), name='superadmin-reviews'),
    path('superadmin/reviews/<int:pk>/hide/', SuperAdminReviewHideView.as_view(), name='superadmin-review-hide'),
    path('superadmin/reviews/<int:pk>/restore/', SuperAdminReviewRestoreView.as_view(), name='superadmin-review-restore'),
    path('superadmin/payouts/', SuperAdminPayoutListView.as_view(), name='superadmin-payouts'),
    path('superadmin/payouts/generate/', SuperAdminPayoutGenerateView.as_view(), name='superadmin-payouts-generate'),
    path('superadmin/payouts/<int:pk>/mark-paid/', SuperAdminPayoutMarkPaidView.as_view(), name='superadmin-payouts-mark-paid'),
    path('superadmin/settings/', SuperAdminSettingsView.as_view(), name='superadmin-settings'),
    path('superadmin/announcements/', SuperAdminAnnouncementView.as_view(), name='superadmin-announcements'),
    path('superadmin/support/tickets/', SuperAdminSupportTicketView.as_view(), name='superadmin-support-tickets'),
    path('superadmin/support/tickets/<int:pk>/', SuperAdminSupportTicketView.as_view(), name='superadmin-support-ticket-detail'),

    # Alerts
    path('superadmin/alerts/', SuperAdminAlertListView.as_view(), name='superadmin-alerts'),
    path('superadmin/alerts/<int:pk>/acknowledge/', SuperAdminAlertAcknowledgeView.as_view(), name='superadmin-alert-acknowledge'),
    path('superadmin/alerts/<int:pk>/resolve/', SuperAdminAlertResolveView.as_view(), name='superadmin-alert-resolve'),

    # Audit & Exports
    path('superadmin/audit/', SuperAdminAuditLogView.as_view(), name='superadmin-audit'),
    path('superadmin/exports/orders/', SuperAdminExportOrdersView.as_view(), name='superadmin-export-orders'),
    path('superadmin/exports/payouts/', SuperAdminExportPayoutsView.as_view(), name='superadmin-export-payouts'),
    path('superadmin/exports/audit/', SuperAdminExportAuditView.as_view(), name='superadmin-export-audit'),

    # Hardening & User Role Management
    path('superadmin/users/<int:pk>/role/', SuperAdminUserRoleView.as_view(), name='superadmin-user-role'),
    path('superadmin/admins/<int:pk>/', SuperAdminDeleteAdminView.as_view(), name='superadmin-admin-delete'),
]
