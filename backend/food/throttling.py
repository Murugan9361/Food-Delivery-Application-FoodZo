from django.conf import settings
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class AdminLoginThrottle(AnonRateThrottle):
    scope = 'admin_login'
    rate = '5/min'

    def allow_request(self, request, view):
        username = str(request.data.get('username', '')).lower()
        # Enforce on superadmin login attempts or explicit admin endpoints
        if 'admin' in username:
            return super().allow_request(request, view)
        return True


class SuperAdminWriteThrottle(UserRateThrottle):
    scope = 'superadmin_write'
    rate = '60/min'

    def allow_request(self, request, view):
        if request.method in ['POST', 'PUT', 'PATCH', 'DELETE']:
            return super().allow_request(request, view)
        return True


class DeliverRateThrottle(UserRateThrottle):
    scope = 'deliver_rate'
    rate = '20/min'


class RegenerateOTPThrottle(UserRateThrottle):
    scope = 'regenerate_otp'
    rate = '10/min'

