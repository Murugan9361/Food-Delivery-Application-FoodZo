import datetime
from django.utils import timezone
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.exceptions import AuthenticationFailed


class SafeJWTAuthentication(JWTAuthentication):
    """
    Extends SimpleJWT's JWTAuthentication to:
    1. Reject inactive / deactivated users immediately
    2. Reject soft-deleted users
    3. Invalidate access tokens issued before a user's force_logged_out_at timestamp
    """
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if not user or not user.is_active:
            raise AuthenticationFailed('User is inactive or deactivated.', code='user_inactive')

        if hasattr(user, 'profile') and user.profile.is_deleted:
            raise AuthenticationFailed('User account has been deleted.', code='user_deleted')

        if hasattr(user, 'profile') and user.profile.force_logged_out_at:
            iat = validated_token.get('iat')
            if iat:
                try:
                    iat_dt = datetime.datetime.fromtimestamp(iat, tz=datetime.timezone.utc)
                    if iat_dt < user.profile.force_logged_out_at:
                        raise AuthenticationFailed('Session terminated by administrator. Please log in again.', code='token_invalidated')
                except (ValueError, TypeError, OverflowError):
                    pass

        return user
