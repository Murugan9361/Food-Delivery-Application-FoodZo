import hmac
import hashlib
from django.conf import settings
from django.core.signing import TimestampSigner, BadSignature, SignatureExpired

_SIGNER_SALT = 'foodzo-order-tracking'


def generate_signed_tracking_link(order_id: int) -> str:
    """
    Generate a signed, expiring tracking link for SMS notifications.
    Contains NO sensitive data (no OTP, no phone, no secret).
    Valid for 24 hours.
    """
    signer = TimestampSigner(salt=_SIGNER_SALT)
    token = signer.sign(str(order_id))
    site_url = getattr(settings, 'SITE_URL', 'http://localhost:5173').rstrip('/')
    return f"{site_url}/t/{token}"


def verify_signed_tracking_token(token: str, max_age_seconds: int = 86400):
    """
    Verify the signed token and return the integer order_id.
    Returns None if signature is invalid or token is older than max_age_seconds.
    """
    if not token:
        return None
    signer = TimestampSigner(salt=_SIGNER_SALT)
    try:
        order_id_str = signer.unsign(token, max_age=max_age_seconds)
        return int(order_id_str)
    except (BadSignature, SignatureExpired, ValueError, TypeError):
        return None
