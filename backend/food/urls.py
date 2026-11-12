from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from food.views.auth_views import (
    RegisterView, LoginView, MeView, VerifyEmailView,
    ResendOtpView, ForgotPasswordView, ResetPasswordView, CheckAvailabilityView
)
from food.views.customer_views import (
    BannersView, CuisinesView,
    RestaurantListView, RestaurantDetailView, SearchSuggestView,
    CouponValidateView, CouponListView, RestaurantOffersView,
    AddressListCreateView, AddressDetailView,
    FavoriteToggleView, FavoriteListView,
    OrderCreateView, OrderListView, OrderDetailView, OrderCancelView,
    OrderReorderView, OrderReviewView, CustomerLocationView, ProfileView,
    WalletView, NotificationListView, CollectionListView, SupportTicketView,
    OrderOTPRegenerateView, OrderRateRiderView, CustomerOrderMessagesView, CustomerCallProxyView,
    TrackingLinkResolveView, PaymentConfigView
)
from food.views.rider_views import (
    RiderProfileView, RiderOnboardingDocumentsView, RiderStatusView,
    RiderHeartbeatView, RiderOffersView, RiderOfferAcceptView, RiderOfferDeclineView,
    RiderActiveOrdersView, RiderOrdersHistoryView, RiderReachedRestaurantView,
    RiderOrderDelayedView, RiderPickedUpView, RiderReachedCustomerView,
    RiderCustomerUnreachableView, RiderUnableToDeliverView, RiderDeliverView,
    RiderOrderCancelView as RiderCancelView, RiderOrderMessagesView, RiderCallProxyView,
    RiderEarningsSummaryView, RiderEarningsBreakdownView, RiderIncentivesView,
    RiderCashView, RiderRatingsView, RiderDemandZonesView, RiderSOSView,
    RiderSupportTicketView
)
from food.views.rider_feed_views import (
    RiderIncomingOrdersView, RiderIncomingOrderAcceptView, RiderIncomingOrderSkipView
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
    OwnerOrderPreparingView, OwnerOrderReadyView, OwnerOrderStatusView, OwnerOrderExportView,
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
    SuperAdminOrderListView, SuperAdminOrderDetailView, SuperAdminOrderTraceView, SuperAdminOrderReassignView,
    SuperAdminOrderCancelView, SuperAdminOrderForceStatusView,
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
    SuperAdminRevealRiderPhoneView,
    SuperAdminOverviewView,
    SuperAdminRecordDepositView, SuperAdminPlatformSettingsView, SuperAdminIncentivePlanListCreateView,
    SuperAdminSendTestEmailView, SuperAdminEmailLogsView, SuperAdminEmailLogResendView,
    SuperAdminEmailTemplateListView, SuperAdminEmailTemplateDetailView,
    SuperAdminBannerListCreateView, SuperAdminBannerDetailView,
    SuperAdminDisposableDomainView, SuperAdminReservedUsernameView,
    SuperAdminTrashListView, SuperAdminRestoreView,
    SuperAdminCustomerWalletAdjustView, SuperAdminUserUnlockOtpView, SuperAdminUserForceVerifyView
)
from food.views.superadmin_user_views import (
    SuperAdminUserListCreateView, SuperAdminUserDetailView,
    SuperAdminUserResetPasswordView, SuperAdminUserDeactivateView,
    SuperAdminUserReactivateView, SuperAdminUserForceLogoutView,
    SuperAdminUserRestoreView, SuperAdminUserHardDeleteView,
    SuperAdminUserTrashListView as SuperAdminUserTrashView, SuperAdminUserBulkActionView,
    SuperAdminUserImportCsvView, SuperAdminUserReleaseIdentifiersView,
    SuperAdminUserAvailabilityView, SuperAdminUserToggleActiveView,
    SuperAdminUserExportView
)
from food.views.rider_board_views import (
    SuperAdminOrderRidersView, OwnerOrderRidersView,
    SuperAdminOrderDispatchView, OwnerOrderDispatchView,
    SuperAdminRiderPhoneRevealView, SuperAdminNotifyAllRidersView
)
from food.views.webhook_views import TwilioStatusWebhookView
from food.views.address_pin_views import (
    RiderOrderPinsView,
    RiderPinDetailView,
    RiderAddressIssueView,
    CustomerOrderPinsView,
    CustomerPinResponseView,
    SuperAdminOrderAddressIssuesView,
    SuperAdminResolveAddressIssueView,
)
from food.views.superadmin_notification_views import (
    SuperAdminSmsStatusView,
    SuperAdminSendTestSmsView,
    SuperAdminEmailStatusView,
    SuperAdminSendTestEmailView,
    SuperAdminNotificationLogsView,
    SuperAdminNotificationLogsExportView,
    SuperAdminNotificationResendView,
    SuperAdminOrderNotificationsView,
    SuperAdminSmsTemplateListView,
    SuperAdminSmsTemplateDetailView,
)

urlpatterns = [
    # Auth
    path('register/', RegisterView.as_view(), name='register'),
    path('auth/register/', RegisterView.as_view(), name='auth-register'),
    path('login/', LoginView.as_view(), name='login'),
    path('auth/login/', LoginView.as_view(), name='auth-login'),
    path('auth/verify-email/', VerifyEmailView.as_view(), name='verify-email'),
    path('auth/resend-otp/', ResendOtpView.as_view(), name='resend-otp'),
    path('auth/forgot-password/', ForgotPasswordView.as_view(), name='forgot-password'),
    path('auth/reset-password/', ResetPasswordView.as_view(), name='reset-password'),
    path('auth/check-availability/', CheckAvailabilityView.as_view(), name='check-availability'),
    path('auth/availability/', CheckAvailabilityView.as_view(), name='auth-availability'),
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

    # Delivery Partner (Legacy compatibility)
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

    # Modern Rider Workflow APIs (/api/rider/...)
    path('rider/profile/', RiderProfileView.as_view(), name='rider-profile'),
    path('rider/onboarding/documents/', RiderOnboardingDocumentsView.as_view(), name='rider-onboarding-documents'),
    path('rider/status/', RiderStatusView.as_view(), name='rider-status'),
    path('rider/heartbeat/', RiderHeartbeatView.as_view(), name='rider-heartbeat'),
    path('rider/incoming/', RiderIncomingOrdersView.as_view(), name='rider-incoming-feed'),
    path('rider/incoming/<int:pk>/accept/', RiderIncomingOrderAcceptView.as_view(), name='rider-incoming-accept'),
    path('rider/incoming/<int:pk>/skip/', RiderIncomingOrderSkipView.as_view(), name='rider-incoming-skip'),
    path('rider/offers/', RiderOffersView.as_view(), name='rider-offers'),
    path('rider/offers/<int:pk>/accept/', RiderOfferAcceptView.as_view(), name='rider-offer-accept'),
    path('rider/offers/<int:pk>/decline/', RiderOfferDeclineView.as_view(), name='rider-offer-decline'),
    path('rider/orders/active/', RiderActiveOrdersView.as_view(), name='rider-orders-active'),
    path('rider/orders/history/', RiderOrdersHistoryView.as_view(), name='rider-orders-history'),
    path('rider/orders/<int:pk>/reached-restaurant/', RiderReachedRestaurantView.as_view(), name='rider-reached-restaurant'),
    path('rider/orders/<int:pk>/order-delayed/', RiderOrderDelayedView.as_view(), name='rider-order-delayed'),
    path('rider/orders/<int:pk>/picked-up/', RiderPickedUpView.as_view(), name='rider-picked-up'),
    path('rider/orders/<int:pk>/reached-customer/', RiderReachedCustomerView.as_view(), name='rider-reached-customer'),
    path('rider/orders/<int:pk>/customer-unreachable/', RiderCustomerUnreachableView.as_view(), name='rider-customer-unreachable'),
    path('rider/orders/<int:pk>/unable-to-deliver/', RiderUnableToDeliverView.as_view(), name='rider-unable-to-deliver'),
    path('rider/orders/<int:pk>/deliver/', RiderDeliverView.as_view(), name='rider-deliver'),
    path('rider/orders/<int:pk>/cancel/', RiderCancelView.as_view(), name='rider-cancel'),
    path('rider/orders/<int:pk>/messages/', RiderOrderMessagesView.as_view(), name='rider-order-messages'),
    path('rider/orders/<int:pk>/call/', RiderCallProxyView.as_view(), name='rider-call-proxy'),
    path('rider/earnings/summary/', RiderEarningsSummaryView.as_view(), name='rider-earnings-summary'),
    path('rider/earnings/breakdown/', RiderEarningsBreakdownView.as_view(), name='rider-earnings-breakdown'),
    path('rider/earnings/payouts/', RiderEarningsBreakdownView.as_view(), name='rider-earnings-payouts'),
    path('rider/incentives/', RiderIncentivesView.as_view(), name='rider-incentives'),
    path('rider/cash/', RiderCashView.as_view(), name='rider-cash'),
    path('rider/ratings/', RiderRatingsView.as_view(), name='rider-ratings'),
    path('rider/demand-zones/', RiderDemandZonesView.as_view(), name='rider-demand-zones'),
    path('rider/sos/', RiderSOSView.as_view(), name='rider-sos'),
    path('rider/support/tickets/', RiderSupportTicketView.as_view(), name='rider-support-tickets'),

    # Customer Rider Interaction
    path('customer/orders/<int:pk>/rate-rider/', OrderRateRiderView.as_view(), name='customer-rate-rider'),
    path('orders/<int:pk>/rate-rider/', OrderRateRiderView.as_view(), name='orders-rate-rider'),
    path('customer/orders/<int:pk>/messages/', CustomerOrderMessagesView.as_view(), name='customer-order-messages'),
    path('customer/orders/<int:pk>/call/', CustomerCallProxyView.as_view(), name='customer-call-proxy'),
    path('orders/<int:pk>/call/', CustomerCallProxyView.as_view(), name='orders-call-proxy'),

    # Rider Drop Point Pins & Address Issues (Part B)
    path('rider/orders/<int:order_id>/pins/', RiderOrderPinsView.as_view(), name='rider-order-pins'),
    path('pins/<int:pin_id>/', RiderPinDetailView.as_view(), name='rider-pin-detail'),
    path('pins/', RiderOrderPinsView.as_view(), name='rider-pins-list'),
    path('rider/orders/<int:order_id>/address-issue/', RiderAddressIssueView.as_view(), name='rider-address-issue'),
    path('orders/<int:order_id>/pins/', CustomerOrderPinsView.as_view(), name='customer-order-pins'),
    path('orders/<int:order_id>/pin-response/', CustomerPinResponseView.as_view(), name='customer-pin-response'),
    path('superadmin/orders/<int:pk>/address-issues/', SuperAdminOrderAddressIssuesView.as_view(), name='superadmin-order-address-issues'),
    path('superadmin/orders/<int:pk>/address-issues/<int:issue_id>/resolve/', SuperAdminResolveAddressIssueView.as_view(), name='superadmin-resolve-address-issue'),
    path('superadmin/address-issues/<int:pk>/resolve/', SuperAdminResolveAddressIssueView.as_view(), name='superadmin-resolve-address-issue-direct'),

    # SuperAdmin Deposit & Settings for Rider
    path('superadmin/riders/<int:pk>/record-deposit/', SuperAdminRecordDepositView.as_view(), name='superadmin-record-deposit'),
    path('superadmin/platform-settings/', SuperAdminPlatformSettingsView.as_view(), name='superadmin-platform-settings'),
    path('superadmin/settings/platform/', SuperAdminPlatformSettingsView.as_view(), name='superadmin-settings-platform'),
    path('superadmin/incentives/', SuperAdminIncentivePlanListCreateView.as_view(), name='superadmin-incentives'),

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
    path('owner/orders/live/', OwnerOrderListView.as_view(), name='owner-orders-live'),
    path('owner/orders/<int:pk>/accept/', OwnerOrderAcceptView.as_view(), name='owner-order-accept'),
    path('owner/orders/<int:pk>/reject/', OwnerOrderRejectView.as_view(), name='owner-order-reject'),
    path('owner/orders/<int:pk>/preparing/', OwnerOrderPreparingView.as_view(), name='owner-order-preparing'),
    path('owner/orders/<int:pk>/ready/', OwnerOrderReadyView.as_view(), name='owner-order-ready'),
    path('owner/orders/<int:pk>/status/', OwnerOrderStatusView.as_view(), name='owner-order-status'),
    path('owner/orders/<int:pk>/riders/', OwnerOrderRidersView.as_view(), name='owner-order-riders'),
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
    path('superadmin/orders/<int:pk>/trace/', SuperAdminOrderTraceView.as_view(), name='superadmin-order-trace'),
    path('superadmin/orders/<int:pk>/reassign-rider/', SuperAdminOrderReassignView.as_view(), name='superadmin-order-reassign'),
    path('superadmin/orders/<int:pk>/reassign/', SuperAdminOrderReassignView.as_view(), name='superadmin-order-reassign-alias'),
    path('superadmin/orders/<int:pk>/cancel/', SuperAdminOrderCancelView.as_view(), name='superadmin-order-cancel'),
    path('superadmin/orders/<int:pk>/force-status/', SuperAdminOrderForceStatusView.as_view(), name='superadmin-order-force-status'),
    path('superadmin/orders/<int:pk>/force-complete/', SuperAdminOrderForceCompleteView.as_view(), name='superadmin-order-force-complete'),
    path('superadmin/orders/<int:pk>/riders/', SuperAdminOrderRidersView.as_view(), name='superadmin-order-riders'),
    path('superadmin/orders/<int:pk>/riders/<int:rider_id>/reveal-phone/', SuperAdminRiderPhoneRevealView.as_view(), name='superadmin-order-rider-reveal-phone'),
    path('superadmin/orders/<int:pk>/dispatch/', SuperAdminOrderDispatchView.as_view(), name='superadmin-order-dispatch'),
    path('superadmin/orders/<int:pk>/nearby-riders/', SuperAdminNearbyRidersView.as_view(), name='superadmin-order-nearby-riders'),
    path('superadmin/riders/notify-all/', SuperAdminNotifyAllRidersView.as_view(), name='superadmin-riders-notify-all'),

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

    # Super Admin Overview Cockpit
    path('superadmin/overview/', SuperAdminOverviewView.as_view(), name='superadmin-overview'),

    # Hardening & User Management
    path('superadmin/users/', SuperAdminUserListCreateView.as_view(), name='superadmin-users-list-create'),
    path('superadmin/users/availability/', SuperAdminUserAvailabilityView.as_view(), name='superadmin-user-availability'),
    path('superadmin/users/bulk/', SuperAdminUserBulkActionView.as_view(), name='superadmin-users-bulk'),
    path('superadmin/users/export/', SuperAdminUserExportView.as_view(), name='superadmin-users-export'),
    path('superadmin/users/import-csv/', SuperAdminUserImportCsvView.as_view(), name='superadmin-users-import-csv'),
    path('superadmin/users/trash/', SuperAdminUserTrashView.as_view(), name='superadmin-users-trash'),
    path('superadmin/users/<int:pk>/', SuperAdminUserDetailView.as_view(), name='superadmin-user-detail'),
    path('superadmin/users/<int:pk>/reset-password/', SuperAdminUserResetPasswordView.as_view(), name='superadmin-user-reset-password'),
    path('superadmin/users/<int:pk>/deactivate/', SuperAdminUserDeactivateView.as_view(), name='superadmin-user-deactivate'),
    path('superadmin/users/<int:pk>/reactivate/', SuperAdminUserReactivateView.as_view(), name='superadmin-user-reactivate'),
    path('superadmin/users/<int:pk>/toggle-active/', SuperAdminUserToggleActiveView.as_view(), name='superadmin-user-toggle-active'),
    path('superadmin/users/<int:pk>/force-logout/', SuperAdminUserForceLogoutView.as_view(), name='superadmin-user-force-logout'),
    path('superadmin/users/<int:pk>/restore/', SuperAdminUserRestoreView.as_view(), name='superadmin-user-restore'),
    path('superadmin/users/<int:pk>/release-identifiers/', SuperAdminUserReleaseIdentifiersView.as_view(), name='superadmin-user-release-identifiers'),
    path('superadmin/users/<int:pk>/hard-delete/', SuperAdminUserHardDeleteView.as_view(), name='superadmin-user-hard-delete'),
    path('superadmin/users/<int:pk>/role/', SuperAdminUserRoleView.as_view(), name='superadmin-user-role'),
    path('superadmin/users/<int:pk>/unlock-otp/', SuperAdminUserUnlockOtpView.as_view(), name='superadmin-user-unlock-otp'),
    path('superadmin/users/<int:pk>/force-verify/', SuperAdminUserForceVerifyView.as_view(), name='superadmin-user-force-verify'),
    path('superadmin/admins/<int:pk>/', SuperAdminDeleteAdminView.as_view(), name='superadmin-admin-delete'),

    # Email subsystem & testing
    path('superadmin/send-test-email/', SuperAdminSendTestEmailView.as_view(), name='superadmin-send-test-email'),
    path('superadmin/email-logs/', SuperAdminEmailLogsView.as_view(), name='superadmin-email-logs'),
    path('superadmin/email-logs/<int:pk>/resend/', SuperAdminEmailLogResendView.as_view(), name='superadmin-email-log-resend'),
    path('superadmin/email-templates/', SuperAdminEmailTemplateListView.as_view(), name='superadmin-email-templates'),
    path('superadmin/email-templates/<str:key>/', SuperAdminEmailTemplateDetailView.as_view(), name='superadmin-email-template-detail'),

    # Banners
    path('superadmin/banners/', SuperAdminBannerListCreateView.as_view(), name='superadmin-banners'),
    path('superadmin/banners/<int:pk>/', SuperAdminBannerDetailView.as_view(), name='superadmin-banner-detail'),

    # Disposable Domains & Reserved Usernames
    path('superadmin/disposable-domains/', SuperAdminDisposableDomainView.as_view(), name='superadmin-disposable-domains'),
    path('superadmin/disposable-domains/<int:pk>/', SuperAdminDisposableDomainView.as_view(), name='superadmin-disposable-domain-delete'),
    path('superadmin/reserved-usernames/', SuperAdminReservedUsernameView.as_view(), name='superadmin-reserved-usernames'),
    path('superadmin/reserved-usernames/<int:pk>/', SuperAdminReservedUsernameView.as_view(), name='superadmin-reserved-username-delete'),

    # Soft Delete Trash & Restore
    path('superadmin/trash/', SuperAdminTrashListView.as_view(), name='superadmin-trash'),
    path('superadmin/trash/restore/', SuperAdminRestoreView.as_view(), name='superadmin-restore'),

    # Customer Wallet Adjustment
    path('superadmin/customers/<int:pk>/wallet/', SuperAdminCustomerWalletAdjustView.as_view(), name='superadmin-customer-wallet-adjust'),

    # =====================================================
    # TWILIO SMS & NOTIFICATION ENDPOINTS
    # =====================================================
    # Webhooks
    path('webhooks/twilio/status/', TwilioStatusWebhookView.as_view(), name='twilio-status-webhook'),

    # Public Signed Tracking Link
    path('t/<str:token>/', TrackingLinkResolveView.as_view(), name='tracking-link-resolve'),

    # Public Payment Handle & Gateway Configuration
    path('payment-config/', PaymentConfigView.as_view(), name='payment-config'),

    # Superadmin Email & SMS Status & Test
    path('superadmin/email/status/', SuperAdminEmailStatusView.as_view(), name='superadmin-email-status'),
    path('superadmin/email/send-test/', SuperAdminSendTestEmailView.as_view(), name='superadmin-email-send-test'),
    path('superadmin/sms/status/', SuperAdminSmsStatusView.as_view(), name='superadmin-sms-status'),
    path('superadmin/sms/send-test/', SuperAdminSendTestSmsView.as_view(), name='superadmin-sms-send-test'),
    path('superadmin/settings/email-status/', SuperAdminEmailStatusView.as_view(), name='superadmin-settings-email-status'),
    path('superadmin/settings/send-test-email/', SuperAdminSendTestEmailView.as_view(), name='superadmin-settings-email-send-test'),
    path('superadmin/settings/sms-status/', SuperAdminSmsStatusView.as_view(), name='superadmin-settings-sms-status'),
    path('superadmin/settings/send-test-sms/', SuperAdminSendTestSmsView.as_view(), name='superadmin-settings-sms-send-test'),

    # Superadmin Unified Notification Logs
    path('superadmin/notifications/logs/', SuperAdminNotificationLogsView.as_view(), name='superadmin-notification-logs'),
    path('superadmin/notifications/logs/export/', SuperAdminNotificationLogsExportView.as_view(), name='superadmin-notification-logs-export'),
    path('superadmin/notifications/logs/<str:channel>/<int:log_id>/resend/', SuperAdminNotificationResendView.as_view(), name='superadmin-notification-resend'),

    # Superadmin Order Notifications Tab
    path('superadmin/orders/<int:pk>/notifications/', SuperAdminOrderNotificationsView.as_view(), name='superadmin-order-notifications'),

    # Superadmin SMS Templates
    path('superadmin/sms/templates/', SuperAdminSmsTemplateListView.as_view(), name='superadmin-sms-templates'),
    path('superadmin/sms/templates/<str:event>/', SuperAdminSmsTemplateDetailView.as_view(), name='superadmin-sms-template-detail'),
    path('superadmin/sms/templates/<str:event>/restore/', SuperAdminSmsTemplateDetailView.as_view(), name='superadmin-sms-template-restore'),

    # Superadmin Button Tour & Registry Route Aliases
    path('superadmin/live-map/', SuperAdminMapView.as_view(), name='superadmin-live-map-alias'),
    path('superadmin/audit-logs/', SuperAdminAuditLogView.as_view(), name='superadmin-audit-logs-alias'),
    path('superadmin/audit-logs/export/', SuperAdminExportAuditView.as_view(), name='superadmin-audit-logs-export-alias'),
    path('superadmin/notification-logs/', SuperAdminNotificationLogsView.as_view(), name='superadmin-notification-logs-alias'),
    path('superadmin/notification-logs/<str:channel>/', SuperAdminNotificationLogsView.as_view(), name='superadmin-notification-logs-chan-alias'),
    path('superadmin/notification-logs/<str:channel>/<int:log_id>/retry/', SuperAdminNotificationResendView.as_view(), name='superadmin-notification-retry-alias'),
    path('superadmin/notification-logs/<int:pk>/retry/', SuperAdminEmailLogResendView.as_view(), name='superadmin-notification-log-retry-pk-alias'),
    path('superadmin/customers/<int:pk>/wallet-adjust/', SuperAdminCustomerWalletAdjustView.as_view(), name='superadmin-customer-wallet-adjust-alias'),
    path('superadmin/customers/<int:pk>/suspend/', SuperAdminCustomerBlockView.as_view(), name='superadmin-customer-suspend-alias'),
    path('superadmin/alerts/<int:pk>/dismiss/', SuperAdminAlertAcknowledgeView.as_view(), name='superadmin-alert-dismiss-alias'),
    path('superadmin/settings/retention/', SuperAdminPlatformSettingsView.as_view(), name='superadmin-settings-retention-alias'),
    path('superadmin/restaurants/<int:pk>/toggle-status/', SuperAdminRestaurantForceOpenView.as_view(), name='superadmin-restaurant-toggle-status-alias'),
]
