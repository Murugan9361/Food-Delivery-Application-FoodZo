import hmac
import hashlib
import secrets
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from django.core.cache import cache

from .alert_engine import create_alert_if_not_exists

_OTP_MEMORY_STORE = {}


def compute_otp_hash(order_id: int, plain_otp: str) -> str:
    """Compute HMAC-SHA256 hash using Django SECRET_KEY and order_id."""
    key = settings.SECRET_KEY.encode('utf-8')
    msg = f"{order_id}:{plain_otp.strip()}".encode('utf-8')
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def generate_and_set_order_otp(order) -> str:
    """
    Generate a 4-digit cryptographic OTP, store ONLY its hash on the order,
    and return the plain OTP so it can be passed exclusively to the customer.
    Never persists plain OTP to database or logs.
    """
    plain_otp = f"{secrets.randbelow(9000) + 1000:04d}"
    order.otp_hash = compute_otp_hash(order.id, plain_otp)
    order.otp_expires_at = timezone.now() + timedelta(hours=2)
    order.otp_attempts = 0
    order.otp_locked_until = None
    order.otp_used_at = None
    order.delivery_otp = ''  # Never stored in plain text in DB
    order.save(update_fields=[
        'otp_hash', 'otp_expires_at', 'otp_attempts',
        'otp_locked_until', 'otp_used_at', 'delivery_otp'
    ])
    # Store in memory and cache for customer access
    _OTP_MEMORY_STORE[order.id] = plain_otp
    try:
        cache.set(f"order_plain_otp_{order.id}", plain_otp, timeout=7200)
    except Exception:
        pass
    return plain_otp


def get_customer_plain_otp(order) -> str:
    """
    Retrieve plain OTP for customer display.
    If not in memory or cache, reconstructs using secret_key + order.id + hash match.
    """
    if not order or not order.otp_hash:
        return ''

    # 1. In-memory
    if order.id in _OTP_MEMORY_STORE:
        return _OTP_MEMORY_STORE[order.id]

    # 2. Cache
    try:
        cached = cache.get(f"order_plain_otp_{order.id}")
        if cached:
            _OTP_MEMORY_STORE[order.id] = cached
            return cached
    except Exception:
        pass

    # 3. Deterministic search across 1000..9999 (takes <15ms)
    key = settings.SECRET_KEY.encode('utf-8')
    order_prefix = f"{order.id}:".encode('utf-8')
    target_hash = order.otp_hash
    for candidate in range(1000, 10000):
        c_str = f"{candidate:04d}"
        h = hmac.new(key, order_prefix + c_str.encode('utf-8'), hashlib.sha256).hexdigest()
        if h == target_hash:
            _OTP_MEMORY_STORE[order.id] = c_str
            return c_str

    return ''


def verify_delivery_otp(order, candidate_otp: str):
    """
    Verify candidate delivery OTP with constant-time comparison.
    Returns: (success: bool, error_msg: str, http_status: int)
    """
    if not candidate_otp or not str(candidate_otp).strip():
        return False, 'Delivery OTP is required.', 400

    candidate_str = str(candidate_otp).strip()

    if order.status != 'OUT_FOR_DELIVERY':
        return False, f'Cannot verify OTP when order is in {order.status} status.', 400

    if order.otp_used_at is not None:
        return False, 'This OTP has already been used.', 409

    now = timezone.now()

    # Check lock
    if order.otp_locked_until and now < order.otp_locked_until:
        unlock_iso = order.otp_locked_until.isoformat()
        return False, f'Delivery is locked due to too many failed attempts. Try again after {unlock_iso}.', 429

    # Check expiry
    if order.otp_expires_at and now > order.otp_expires_at:
        return False, 'Delivery OTP has expired. Ask the customer to regenerate.', 400

    if not order.otp_hash:
        return False, 'No delivery OTP was generated for this order.', 400

    candidate_hash = compute_otp_hash(order.id, candidate_str)
    is_valid = hmac.compare_digest(order.otp_hash, candidate_hash)

    if not is_valid:
        order.otp_attempts += 1
        remaining = max(0, 5 - order.otp_attempts)

        if order.otp_attempts >= 5:
            order.otp_locked_until = now + timedelta(minutes=5)
            order.save(update_fields=['otp_attempts', 'otp_locked_until'])

            # Raise admin alert for locked delivery OTP
            create_alert_if_not_exists(
                alert_type='STUCK_ORDER',
                severity='HIGH',
                message=(
                    f'Order #{order.id} locked for 5 minutes due to 5 consecutive wrong OTP attempts '
                    f'by rider {order.delivery_partner.username if order.delivery_partner else "Unknown"}.'
                ),
                order=order,
            )
            return False, 'Delivery is locked for 5 minutes due to 5 failed OTP attempts.', 429

        order.save(update_fields=['otp_attempts'])
        return False, f'Invalid OTP. {remaining} attempt(s) remaining.', 400

    # Valid OTP
    order.otp_used_at = now
    order.save(update_fields=['otp_used_at'])
    return True, '', 200
