from rest_framework.permissions import BasePermission
from .models import Restaurant


class IsCustomer(BasePermission):
    message = "Access denied. This endpoint is for customers only."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            hasattr(request.user, 'profile') and
            request.user.profile.role == 'CUSTOMER'
        )


class IsDeliveryPartner(BasePermission):
    message = "Access denied. This endpoint is for riders only."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            hasattr(request.user, 'profile') and
            request.user.profile.role in ['RIDER', 'DELIVERY']
        )


IsRider = IsDeliveryPartner


class IsApprovedRider(BasePermission):
    message = "Your rider account is pending approval by super admin."

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated and hasattr(request.user, 'profile')):
            return False
        if request.user.profile.role not in ['RIDER', 'DELIVERY']:
            return False
        if hasattr(request.user, 'rider_profile'):
            return request.user.rider_profile.approval_status == 'APPROVED'
        return True


class IsRestaurantOwner(BasePermission):
    message = "Access denied. This endpoint is for restaurant owners only."

    def has_permission(self, request, view):
        if not (request.user.is_authenticated and hasattr(request.user, 'profile')):
            return False
        if request.user.profile.role != 'RESTAURANT_OWNER':
            return False
        return True


class IsApprovedRestaurantOwner(BasePermission):
    message = "Your restaurant is pending approval by admin."

    def has_permission(self, request, view):
        if not (request.user.is_authenticated and hasattr(request.user, 'profile')):
            return False
        if request.user.profile.role != 'RESTAURANT_OWNER':
            return False
        # Check if they own an approved restaurant
        try:
            restaurant = Restaurant.objects.get(owner=request.user)
            if restaurant.approval_status != 'APPROVED' and not restaurant.is_approved:
                self.message = "Your restaurant is pending approval by admin."
                return False
        except Restaurant.DoesNotExist:
            self.message = "No restaurant found for this account."
            return False
        return True


class IsSuperAdmin(BasePermission):
    message = "Super Admin privileges required."

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if not hasattr(request.user, 'profile'):
            return False
        return request.user.profile.role == 'SUPER_ADMIN' or request.user.is_superuser
