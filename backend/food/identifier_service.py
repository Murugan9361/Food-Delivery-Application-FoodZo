import re
import logging
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from django.db import transaction, IntegrityError
from django.db.models import Q
from rest_framework import status
from rest_framework.response import Response

from food.models import (
    UserProfile, Restaurant, RiderProfile, PlatformSetting,
    Order, Wallet, AuditLog
)

logger = logging.getLogger(__name__)


def normalize_phone_number(phone_raw):
    """
    Normalizes Indian phone numbers across:
    - 10 digits: "9876543210" -> "+919876543210"
    - with 0 prefix: "09876543210" -> "+919876543210"
    - with +91: "+91 98765-43210" -> "+919876543210"
    - with spaces or dashes
    Returns normalized +91XXXXXXXXXX or original stripped string if invalid.
    """
    if not phone_raw:
        return ""
    s = str(phone_raw).strip()
    digits = re.sub(r'\D', '', s)
    if digits.startswith('91') and len(digits) == 12:
        return f"+{digits}"
    if digits.startswith('0') and len(digits) == 11:
        return f"+91{digits[1:]}"
    if len(digits) == 10:
        return f"+91{digits}"
    if s.startswith('+') and len(digits) >= 10:
        return f"+{digits}"
    return s


def normalize_vehicle_number(veh_raw):
    """Normalizes vehicle registration plate: removes dashes/spaces and uppercases."""
    if not veh_raw:
        return ""
    return re.sub(r'[\s\-]', '', str(veh_raw)).strip().upper()


def get_identifier_retention_days():
    """Returns platform retention days for deleted accounts (default 30)."""
    try:
        ps = PlatformSetting.get_settings()
        val = getattr(ps, 'identifier_retention_days', 30)
        return int(val) if val is not None else 30
    except Exception:
        return 30


def is_retention_expired(deleted_at, retention_days=None):
    """
    Checks if a soft-deleted record has exceeded retention period.
    retention_days == 0 means released immediately upon delete.
    """
    if not deleted_at:
        return False
    if retention_days is None:
        retention_days = get_identifier_retention_days()
    if retention_days <= 0:
        return True
    return deleted_at + timedelta(days=retention_days) <= timezone.now()


def user_has_history(user):
    """
    Returns True if user has any orders, deliveries, payments, earnings,
    wallet transactions, or support tickets that must preserve identity/audit references.
    """
    if not user:
        return False

    # 1. Orders as customer
    if Order.objects.filter(user=user).exists():
        return True

    # 2. Deliveries as rider
    if Order.objects.filter(delivery_partner=user).exists():
        return True

    # 3. Earnings / payouts
    from food.models import RiderEarning, Payout
    if RiderEarning.objects.filter(rider=user).exists():
        return True
    if Payout.objects.filter(rider=user).exists():
        return True

    # 4. Owned restaurant has orders
    if hasattr(user, 'owned_restaurants') and user.owned_restaurants.filter(orders__isnull=False).exists():
        return True

    # 5. Wallet balance or transactions
    try:
        from food.models import WalletTransaction
        wallet = getattr(user, 'wallet', None)
        if wallet and (wallet.balance > 0 or WalletTransaction.objects.filter(wallet=wallet).exists()):
            return True
    except Exception:
        pass

    # 6. Support tickets
    try:
        from food.models import SupportTicket
        if SupportTicket.objects.filter(user=user).exists():
            return True
    except Exception:
        pass

    return False


def anonymize_user(user, reason='Identifier retention expired', actor=None):
    """
    Anonymizes a user so their identifiers (username, email, phone) are completely freed
    while preserving historical relations, snapshots, and audit logs.
    """
    if not user:
        return False

    before = {
        'username': user.username,
        'email': user.email,
        'phone': getattr(user.profile, 'phone', '') if hasattr(user, 'profile') else ''
    }

    user_id = user.id
    # Free identifiers
    user.username = f"deleted_{user_id}"
    user.email = f"deleted+{user_id}@invalid.local"
    user.first_name = "Deleted"
    user.last_name = "User"
    user.is_active = False
    user.save(update_fields=['username', 'email', 'first_name', 'last_name', 'is_active'])

    if hasattr(user, 'profile'):
        prof = user.profile
        prof.full_name = "Deleted user"
        prof.phone = ""
        prof.fssai_number = ""
        prof.gstin_number = ""
        prof.avatar_url = ""
        prof.is_deleted = True
        if not prof.deleted_at:
            prof.deleted_at = timezone.now()
        prof.save()

    # Free rider vehicle number
    if hasattr(user, 'rider_profile'):
        rp = user.rider_profile
        rp.vehicle_number = ""
        rp.save(update_fields=['vehicle_number'])

    # Free restaurant name & slug
    if hasattr(user, 'owned_restaurants'):
        for rest in user.owned_restaurants.all():
            rest.name = f"Deleted Restaurant {rest.id}"
            rest.slug = f"deleted-restaurant-{rest.id}"
            rest.is_deleted = True
            if not rest.deleted_at:
                rest.deleted_at = timezone.now()
            rest.save(update_fields=['name', 'slug', 'is_deleted', 'deleted_at'])

    AuditLog.objects.create(
        actor=actor,
        action='USER_ANONYMIZE',
        target_type='User',
        target_id=str(user_id),
        before=before,
        after={'username': user.username, 'email': user.email, 'phone': ''},
        reason=reason
    )
    return True


def release_expired_deleted_users():
    """
    Scans soft-deleted users whose retention period has expired and anonymizes them.
    Idempotent; returns count of newly released users.
    """
    retention_days = get_identifier_retention_days()
    now = timezone.now()
    cutoff = now - timedelta(days=retention_days) if retention_days > 0 else now

    expired_profiles = UserProfile.objects.filter(
        is_deleted=True,
        deleted_at__lte=cutoff
    ).exclude(user__username__startswith='deleted_')

    released_count = 0
    for prof in expired_profiles:
        anonymize_user(prof.user, reason='Automatic retention expiration')
        released_count += 1

    return released_count


def check_identifier_conflicts(
    username=None,
    email=None,
    phone=None,
    vehicle_number=None,
    fssai_number=None,
    restaurant_name=None,
    exclude_user_id=None,
    is_admin=False,
    request=None
):
    """
    Comprehensive multi-field identifier conflict checker.
    Looks across ALL rows (active and deleted).
    Performs lazy release if a conflict is with an expired soft-deleted user.
    Returns: (has_conflicts: bool, response_dict: dict or None)
    """
    retention_days = get_identifier_retention_days()
    errors = {}
    details = {}

    clean_username = str(username).strip().lower() if username else None
    clean_email = str(email).strip().lower() if email else None
    clean_phone = normalize_phone_number(phone) if phone else None
    clean_veh = normalize_vehicle_number(vehicle_number) if vehicle_number else None
    clean_fssai = str(fssai_number).strip().upper() if fssai_number else None
    clean_rname = str(restaurant_name).strip() if restaurant_name else None

    # Helper to evaluate conflict with a user
    def evaluate_user_conflict(field_name, u, custom_active_msg=None):
        if not u or (exclude_user_id and u.id == exclude_user_id):
            return

        prof = getattr(u, 'profile', None)
        is_deleted = bool(prof and prof.is_deleted)
        deleted_at = prof.deleted_at if prof else None

        # Lazy release check: if retention expired, release now!
        if is_deleted and is_retention_expired(deleted_at, retention_days):
            if not user_has_history(u):
                u.delete()
            else:
                anonymize_user(u, reason='Lazy release on identifier collision', actor=request.user if request and request.user.is_authenticated else None)
            return  # Conflict resolved by lazy release!

        # Record conflict
        if is_admin:
            if is_deleted and deleted_at:
                date_str = deleted_at.strftime('%Y-%m-%d')
                rel_date = deleted_at + timedelta(days=retention_days)
                rel_str = rel_date.strftime('%Y-%m-%d')
                msg = f"This {field_name} belongs to a deleted account (deleted on {date_str}, identifiers reserved until {rel_str})."
                errors.setdefault(field_name, []).append(msg)
                details[field_name] = {
                    'is_deleted': True,
                    'user_id': u.id,
                    'name': prof.full_name if prof else u.username,
                    'deleted_at': deleted_at.isoformat(),
                    'release_on': rel_date.isoformat(),
                    'can_restore': True
                }
            else:
                name = prof.full_name if prof and prof.full_name else u.username
                role = prof.role if prof else 'CUSTOMER'
                username_str = u.username
                msg = custom_active_msg or f"This {field_name} already belongs to {username_str} ({name}, {role})"
                errors.setdefault(field_name, []).append(msg)
                details[field_name] = {
                    'is_deleted': False,
                    'user_id': u.id,
                    'username': username_str,
                    'name': name,
                    'role': role
                }
        else:
            # Public message (no account enumeration)
            if field_name == 'email':
                errors.setdefault(field_name, []).append("This email is already registered. Log in or reset your password.")
            elif field_name == 'username':
                errors.setdefault(field_name, []).append("This username is already taken. Please choose another.")
            elif field_name == 'phone':
                errors.setdefault(field_name, []).append("This phone number is already registered. Log in or reset your password.")
            else:
                errors.setdefault(field_name, []).append(f"This {field_name} is already registered.")

    # 1. Check Username
    if clean_username:
        matched_user = User.objects.filter(username__iexact=clean_username).first()
        if matched_user:
            evaluate_user_conflict('username', matched_user)

    # 2. Check Email
    if clean_email:
        matched_user = User.objects.filter(email__iexact=clean_email).first()
        if matched_user:
            evaluate_user_conflict('email', matched_user)

    # 3. Check Phone
    if clean_phone:
        matched_prof = UserProfile.objects.filter(phone=clean_phone).first()
        if not matched_prof:
            # Also check without +91 / with plain digits if not yet normalized
            digits = re.sub(r'\D', '', clean_phone)[-10:]
            matched_prof = UserProfile.objects.filter(
                Q(phone=clean_phone) | Q(phone=digits) | Q(phone=f"0{digits}") | Q(phone=f"+91{digits}")
            ).first()
        if matched_prof:
            evaluate_user_conflict('phone', matched_prof.user)

    # 4. Check Vehicle Number
    if clean_veh:
        # Check all rider profiles including deleted users
        rp = RiderProfile.objects.filter(vehicle_number__iexact=clean_veh).first()
        if not rp:
            # compare normalized plates
            for cand in RiderProfile.objects.exclude(vehicle_number=''):
                if normalize_vehicle_number(cand.vehicle_number) == clean_veh:
                    rp = cand
                    break
        if rp and (not exclude_user_id or rp.user_id != exclude_user_id):
            u = rp.user
            prof = getattr(u, 'profile', None)
            is_deleted = bool(prof and prof.is_deleted)
            deleted_at = prof.deleted_at if prof else None

            if is_deleted and is_retention_expired(deleted_at, retention_days):
                anonymize_user(u, reason='Lazy release on vehicle collision')
            else:
                msg = f"Vehicle number '{clean_veh}' is already registered."
                if is_admin and is_deleted and deleted_at:
                    msg = f"This vehicle number belongs to a deleted rider account (deleted on {deleted_at.strftime('%Y-%m-%d')})."
                    details['vehicle_number'] = {'is_deleted': True, 'user_id': u.id, 'can_restore': True}
                elif is_admin:
                    details['vehicle_number'] = {'is_deleted': False, 'user_id': u.id}
                errors.setdefault('vehicle_number', []).append(msg)

    # 5. Check FSSAI Number
    if clean_fssai:
        fssai_prof = UserProfile.objects.filter(fssai_number__iexact=clean_fssai).first()
        if fssai_prof and (not exclude_user_id or fssai_prof.user_id != exclude_user_id):
            u = fssai_prof.user
            is_deleted = bool(fssai_prof.is_deleted)
            deleted_at = fssai_prof.deleted_at

            if is_deleted and is_retention_expired(deleted_at, retention_days):
                anonymize_user(u, reason='Lazy release on FSSAI collision')
            else:
                msg = f"FSSAI license number '{clean_fssai}' is already registered."
                if is_admin and is_deleted and deleted_at:
                    msg = f"This FSSAI number belongs to a deleted restaurant owner (deleted on {deleted_at.strftime('%Y-%m-%d')})."
                    details['fssai_number'] = {'is_deleted': True, 'user_id': u.id, 'can_restore': True}
                elif is_admin:
                    details['fssai_number'] = {'is_deleted': False, 'user_id': u.id}
                errors.setdefault('fssai_number', []).append(msg)

    # 6. Check Restaurant Name
    if clean_rname:
        # Check all restaurants including soft deleted (using all_objects or objects.all_with_deleted)
        rest = Restaurant.all_objects.filter(name__iexact=clean_rname).first()
        if rest and (not exclude_user_id or (rest.owner_id and rest.owner_id != exclude_user_id)):
            is_deleted = bool(rest.is_deleted)
            deleted_at = rest.deleted_at
            if is_deleted and is_retention_expired(deleted_at, retention_days):
                # Anonymize restaurant
                rest.name = f"Deleted Restaurant {rest.id}"
                rest.slug = f"deleted-restaurant-{rest.id}"
                rest.save()
            else:
                msg = f"A restaurant with name '{clean_rname}' already exists."
                if is_admin and is_deleted and deleted_at:
                    msg = f"Restaurant '{clean_rname}' belongs to a deleted account (deleted on {deleted_at.strftime('%Y-%m-%d')})."
                    details['restaurant_name'] = {'is_deleted': True, 'restaurant_id': rest.id}
                elif is_admin:
                    details['restaurant_name'] = {'is_deleted': False, 'restaurant_id': rest.id}
                errors.setdefault('restaurant_name', []).append(msg)

    if errors:
        return True, {
            'code': 'duplicate',
            'errors': errors,
            'details': details
        }

    return False, None


def format_integrity_error_response(e, is_admin=False):
    """
    Translates database IntegrityError into structured HTTP 400 response.
    Never returns 500 on uniqueness violations.
    """
    err_str = str(e).lower()
    errors = {}

    if 'username' in err_str:
        errors['username'] = ["This username is already taken. Please choose another." if not is_admin else "Username already exists in the system."]
    if 'email' in err_str:
        errors['email'] = ["This email is already registered. Log in or reset your password." if not is_admin else "Email already registered in the system."]
    if 'phone' in err_str:
        errors['phone'] = ["This phone number is already registered." if not is_admin else "Phone number already exists in the system."]
    if 'vehicle' in err_str:
        errors['vehicle_number'] = ["This vehicle number is already registered."]
    if 'fssai' in err_str:
        errors['fssai_number'] = ["This FSSAI license number is already registered."]
    if 'slug' in err_str or 'restaurant' in err_str or 'name' in err_str:
        errors['restaurant_name'] = ["A restaurant with this name or slug already exists."]

    if not errors:
        errors['detail'] = ["A record with conflicting unique identifiers already exists."]

    return Response({
        'code': 'duplicate',
        'errors': errors,
        'details': {}
    }, status=status.HTTP_400_BAD_REQUEST)
