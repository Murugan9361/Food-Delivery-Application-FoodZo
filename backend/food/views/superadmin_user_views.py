import csv
import io
import re
import secrets
import string
from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.core.cache import cache
from django.db import transaction, models
from django.db.models import Q, Count, Sum
from django.http import HttpResponse
from django.utils import timezone
from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination

from ..models import (
    UserProfile, CustomerProfile, RiderProfile, Restaurant, Address,
    Wallet, AuditLog, Order, WalletTransaction, RiderEarning, CashDeposit
)
from ..permissions import IsSuperAdmin
from ..validators import (
    validate_full_name, validate_username_pattern, is_username_reserved,
    normalize_and_validate_email, normalize_and_validate_phone,
    validate_password_strength, validate_india_coordinates,
    validate_fssai, validate_gstin, validate_vehicle_number, validate_age
)
from ..email_service import send_email_async
from .superadmin_views import log_admin_action, require_reason, SuperAdminWriteThrottle


class UserPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


def generate_secure_password(length=12):
    """Generates a random secure password with letters, digits, and special chars."""
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    while True:
        pw = ''.join(secrets.choice(alphabet) for _ in range(length))
        try:
            validate_password_strength(pw)
            return pw
        except Exception:
            continue


class SuperAdminUserListCreateView(APIView):
    """
    GET /api/superadmin/users/ - List users with filters, sort, pagination 20, and CSV export.
    POST /api/superadmin/users/ - Create user in any role with strict validation.
    """
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def get(self, request):
        role = request.query_params.get('role')
        user_status = request.query_params.get('status')
        email_verified = request.query_params.get('email_verified')
        search = request.query_params.get('search')
        ordering = request.query_params.get('ordering', '-id')
        export = request.query_params.get('export')

        qs = User.objects.select_related('profile', 'rider_profile').prefetch_related(
            'owned_restaurants', 'addresses'
        )

        # Soft delete filtering: active list excludes deleted by default unless status=DELETED
        if user_status and user_status.upper() == 'DELETED':
            qs = qs.filter(profile__is_deleted=True)
        else:
            qs = qs.filter(profile__is_deleted=False)

        # Role filtering
        if role and role.upper() != 'ALL':
            role_upper = role.upper()
            if role_upper == 'RIDER':
                qs = qs.filter(profile__role__in=['RIDER', 'DELIVERY'])
            else:
                qs = qs.filter(profile__role=role_upper)

        # Status filtering
        if user_status and user_status.upper() != 'ALL' and user_status.upper() != 'DELETED':
            stat_upper = user_status.upper()
            if stat_upper == 'ACTIVE':
                qs = qs.filter(is_active=True)
            elif stat_upper == 'DEACTIVATED':
                qs = qs.filter(is_active=False)
            elif stat_upper == 'SUSPENDED':
                qs = qs.filter(
                    models.Q(rider_profile__approval_status='SUSPENDED') |
                    models.Q(owned_restaurants__approval_status='SUSPENDED') |
                    models.Q(customer_profile__is_blocked=True)
                )
            elif stat_upper == 'PENDING':
                qs = qs.filter(
                    models.Q(rider_profile__approval_status='PENDING') |
                    models.Q(owned_restaurants__approval_status='PENDING')
                )

        # Email verified filter
        if email_verified is not None and email_verified != '':
            is_verified = str(email_verified).lower() in ('true', '1')
            qs = qs.filter(profile__is_email_verified=is_verified)

        # Search filter
        if search:
            s = search.strip()
            qs = qs.filter(
                Q(username__icontains=s) |
                Q(email__icontains=s) |
                Q(profile__full_name__icontains=s) |
                Q(profile__phone__icontains=s)
            )

        # Ordering
        valid_orderings = ['id', '-id', 'username', '-username', 'date_joined', '-date_joined']
        if ordering in valid_orderings:
            qs = qs.order_by(ordering)
        else:
            qs = qs.order_by('-id')

        # CSV Export
        if export == 'csv':
            response = HttpResponse(content_type='text/csv')
            response['Content-Disposition'] = 'attachment; filename="users_export.csv"'
            writer = csv.writer(response)
            writer.writerow(['ID', 'Username', 'Email', 'Role', 'Full Name', 'Phone', 'Active', 'Email Verified', 'Date Joined'])
            for u in qs:
                prof = getattr(u, 'profile', None)
                writer.writerow([
                    u.id,
                    u.username,
                    u.email,
                    prof.role if prof else '',
                    prof.full_name if prof else '',
                    prof.phone if prof else '',
                    u.is_active,
                    prof.is_email_verified if prof else False,
                    u.date_joined.strftime('%Y-%m-%d %H:%M:%S') if u.date_joined else ''
                ])
            return response

        paginator = UserPagination()
        page = paginator.paginate_queryset(qs, request)

        results = []
        for u in page:
            prof = getattr(u, 'profile', None)
            u_role = prof.role if prof else 'CUSTOMER'
            user_data = {
                'id': u.id,
                'username': u.username,
                'email': u.email,
                'role': u_role,
                'full_name': prof.full_name if prof else '',
                'phone': prof.phone if prof else '',
                'is_active': u.is_active,
                'is_email_verified': prof.is_email_verified if prof else False,
                'is_deleted': prof.is_deleted if prof else False,
                'version': prof.version if prof else 1,
                'date_joined': u.date_joined,
            }
            if u_role == 'RESTAURANT_OWNER':
                rest = u.owned_restaurants.first()
                if rest:
                    user_data['restaurant'] = {
                        'id': rest.id,
                        'name': rest.name,
                        'cuisines': rest.cuisine,
                        'is_open': rest.is_open,
                        'approval_status': rest.approval_status
                    }
            elif u_role in ['RIDER', 'DELIVERY']:
                rp = getattr(u, 'rider_profile', None)
                user_data['rider'] = {
                    'vehicle_type': rp.vehicle_type if rp else 'Bike',
                    'vehicle_number': rp.vehicle_number if rp else '',
                    'approval_status': rp.approval_status if rp else 'APPROVED',
                    'is_online': prof.is_online if prof else False,
                }
            results.append(user_data)

        return paginator.get_paginated_response(results)

    def post(self, request):
        data = request.data
        raw_username = str(data.get('username', '')).strip()
        role = str(data.get('role', 'CUSTOMER')).upper()
        if role == 'DELIVERY':
            role = 'RIDER'

        # 1. Validate Username format
        try:
            username = validate_username_pattern(raw_username)
            if is_username_reserved(username):
                return Response({'username': ['This username is reserved. Please choose another.']}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({'username': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)

        # 2. Validate Full Name
        full_name_in = data.get('full_name') or data.get('name') or username.replace('_', ' ')
        try:
            full_name = validate_full_name(full_name_in)
        except Exception as e:
            return Response({'full_name': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)

        # 3. Validate Email format
        email_in = str(data.get('email', f"{username}@foodzo.local")).strip().lower()
        try:
            email = normalize_and_validate_email(email_in)
        except Exception as e:
            return Response({'email': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)

        # 4. Validate Phone format
        phone_in = str(data.get('phone', ''))
        phone = ""
        if phone_in:
            try:
                phone = normalize_and_validate_phone(phone_in)
            except Exception as e:
                return Response({'phone': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)

        # 5. Password: Set or Generate
        generate_temp = data.get('generate_password', False)
        password_in = str(data.get('password', ''))
        temp_password = None

        if generate_temp or not password_in:
            temp_password = generate_secure_password()
            password = temp_password
        else:
            try:
                validate_password_strength(password_in, user_context={'username': username, 'full_name': full_name, 'email': email})
                password = password_in
            except Exception as e:
                return Response({'password': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)

        valid_roles = ['CUSTOMER', 'RESTAURANT_OWNER', 'RIDER', 'SUPER_ADMIN']
        if role not in valid_roles:
            return Response({'role': [f'Invalid role. Choose from {", ".join(valid_roles)}.']}, status=status.HTTP_400_BAD_REQUEST)

        # 6. Role-specific validation
        if role == 'RESTAURANT_OWNER':
            rest_name = data.get('restaurant_name') or data.get('name') or f"{full_name}'s Kitchen"
            cuisines = data.get('cuisines') or data.get('cuisine') or 'Multi-cuisine'
            address = data.get('address') or data.get('restaurant_address') or 'Chennai'
            fssai = data.get('fssai_number', '')
            if fssai:
                try:
                    fssai = validate_fssai(fssai)
                except Exception as e:
                    return Response({'fssai_number': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)

            gstin = data.get('gstin_number', '')
            if gstin:
                try:
                    gstin = validate_gstin(gstin)
                except Exception as e:
                    return Response({'gstin_number': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)

            lat_val = data.get('lat', 13.0850)
            lng_val = data.get('lng', 80.2101)
            try:
                lat_d, lng_d = validate_india_coordinates(lat_val, lng_val)
            except Exception as e:
                return Response({'coordinates': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)

        elif role == 'RIDER':
            dob = data.get('date_of_birth')
            if dob:
                try:
                    validate_age(dob, min_age=18, role_name="Rider")
                except Exception as e:
                    return Response({'date_of_birth': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)

            v_num = data.get('vehicle_number', '')
            if v_num:
                try:
                    v_num = validate_vehicle_number(v_num)
                except Exception as e:
                    return Response({'vehicle_number': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)

        elif role == 'CUSTOMER':
            dob = data.get('date_of_birth')
            if dob:
                try:
                    validate_age(dob, min_age=13, role_name="Customer")
                except Exception as e:
                    return Response({'date_of_birth': [str(e)]}, status=status.HTTP_400_BAD_REQUEST)

        # 7. Check all conflicting fields together across active and soft-deleted rows
        from food.identifier_service import check_identifier_conflicts, format_integrity_error_response
        has_conflicts, conflict_data = check_identifier_conflicts(
            username=username,
            email=email,
            phone=phone,
            vehicle_number=v_num if role == 'RIDER' else None,
            fssai_number=fssai if role == 'RESTAURANT_OWNER' else None,
            restaurant_name=rest_name if role == 'RESTAURANT_OWNER' else None,
            is_admin=True,
            request=request
        )
        if has_conflicts:
            return Response(conflict_data, status=status.HTTP_400_BAD_REQUEST)

        # 8. Create User and Role Entity in Single Transaction
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                    first_name=full_name[:30]
                )
                if role == 'SUPER_ADMIN':
                    user.is_staff = True
                    user.is_superuser = True
                    user.save()
    
                profile, _ = UserProfile.objects.get_or_create(user=user)
                profile.role = role
                profile.full_name = full_name
                profile.phone = phone
                profile.is_email_verified = True
                profile.must_change_password = bool(temp_password)
                profile.save()
    
                Wallet.objects.get_or_create(user=user)
    
                extra_response_data = {}
    
                if role == 'RESTAURANT_OWNER':
                    restaurant = Restaurant.objects.create(
                        owner=user,
                        name=rest_name,
                        cuisine=cuisines,
                        cuisines=cuisines,
                        address=address,
                        lat=Decimal(str(lat_d)),
                        lng=Decimal(str(lng_d)),
                        opening_hours=data.get('opening_hours', '09:00 - 23:00'),
                        min_order=Decimal(str(data.get('min_order', 100))),
                        delivery_radius_km=Decimal(str(data.get('delivery_radius_km', 8))),
                        image_url=data.get('logo_url', ''),
                        banner_url=data.get('banner_url', ''),
                        is_approved=True,
                        approval_status='APPROVED',
                        is_open=True,
                        is_accepting_orders=True,
                    )
                    extra_response_data['restaurant'] = {
                        'id': restaurant.id,
                        'name': restaurant.name,
                        'cuisines': restaurant.cuisine,
                        'address': restaurant.address,
                        'lat': float(restaurant.lat),
                        'lng': float(restaurant.lng),
                    }
    
                elif role == 'RIDER':
                    v_type = data.get('vehicle_type', 'Bike')
                    rider_profile, _ = RiderProfile.objects.get_or_create(
                        user=user,
                        defaults={
                            'vehicle_type': v_type,
                            'vehicle_number': data.get('vehicle_number', ''),
                            'approval_status': 'APPROVED',
                        }
                    )
                    r_lat = data.get('lat')
                    r_lng = data.get('lng')
                    if r_lat is not None and r_lng is not None:
                        profile.current_lat = Decimal(str(r_lat))
                        profile.current_lng = Decimal(str(r_lng))
                        profile.is_online = True
                        profile.last_location_time = timezone.now()
                        profile.save()
    
                    extra_response_data['rider'] = {
                        'vehicle_type': v_type,
                        'vehicle_number': rider_profile.vehicle_number,
                        'approval_status': 'APPROVED',
                    }
    
                elif role == 'CUSTOMER':
                    CustomerProfile.objects.get_or_create(user=user)
                    addr_line = data.get('default_address') or data.get('address')
                    if addr_line:
                        c_lat = Decimal(str(data.get('lat', '13.0569')))
                        c_lng = Decimal(str(data.get('lng', '80.2425')))
                        addr = Address.objects.create(
                            user=user,
                            label=data.get('address_label', 'Home'),
                            address_line=addr_line,
                            lat=c_lat,
                            lng=c_lng,
                            is_default=True
                        )
                        extra_response_data['customer'] = {
                            'default_address': addr.address_line,
                            'lat': float(addr.lat),
                            'lng': float(addr.lng),
                        }
    
                # Audit Log
                log_admin_action(
                    request,
                    'USER_CREATE',
                    'User',
                    user.id,
                    {},
                    {'username': user.username, 'role': role, 'full_name': full_name},
                    data.get('reason', f"Created {role} user {username}")
                )
        except IntegrityError as e:
            return format_integrity_error_response(e, is_admin=True)

        # Send welcome email if requested
        if data.get('send_welcome_email', True) and user.email:
            send_email_async(
                to_email=user.email,
                template_name='verify_email',
                subject='Welcome to FoodZo! Your Account Credentials',
                context={
                    'user': user,
                    'username': user.username,
                    'temp_password': temp_password,
                    'role': role
                },
                user=user
            )

        resp_payload = {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'role': role,
            'full_name': full_name,
            'phone': phone,
            'is_active': user.is_active,
            'is_email_verified': True,
            'must_change_password': profile.must_change_password,
            'temp_password': temp_password,
            'date_joined': user.date_joined,
            **extra_response_data
        }
        return Response(resp_payload, status=status.HTTP_201_CREATED)


class SuperAdminUserDetailView(APIView):
    """
    GET /api/superadmin/users/<pk>/ - Detailed profile with orders count, wallet, and status history.
    PATCH /api/superadmin/users/<pk>/ - Edit user and role data with optimistic concurrency (409 on stale version).
    DELETE /api/superadmin/users/<pk>/ - Soft delete with reason.
    """
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def get(self, request, pk):
        try:
            u = User.objects.select_related('profile', 'rider_profile').prefetch_related(
                'owned_restaurants', 'addresses'
            ).get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        prof = getattr(u, 'profile', None)
        u_role = prof.role if prof else 'CUSTOMER'

        # Orders count & wallet
        wallet, _ = Wallet.objects.get_or_create(user=u)
        orders_count = Order.objects.filter(
            Q(user=u) | Q(delivery_partner=u) | Q(restaurant__owner=u)
        ).count()

        # Status history from audit log
        history_qs = AuditLog.objects.filter(
            target_type='User',
            target_id=str(u.id)
        ).order_by('-created_at')[:10]
        status_history = [
            {
                'action': h.action,
                'reason': h.reason,
                'created_at': h.created_at,
                'actor': h.actor.username if h.actor else 'system',
            }
            for h in history_qs
        ]

        data = {
            'id': u.id,
            'username': u.username,
            'email': u.email,
            'role': u_role,
            'full_name': prof.full_name if prof else '',
            'phone': prof.phone if prof else '',
            'is_active': u.is_active,
            'is_email_verified': prof.is_email_verified if prof else False,
            'is_deleted': prof.is_deleted if prof else False,
            'version': prof.version if prof else 1,
            'must_change_password': getattr(prof, 'must_change_password', False) if prof else False,
            'orders_count': orders_count,
            'wallet_balance': float(wallet.balance),
            'status_history': status_history,
            'date_joined': u.date_joined,
            'last_login': u.last_login,
        }

        if u_role == 'RESTAURANT_OWNER':
            rest = u.owned_restaurants.first()
            if rest:
                data['restaurant'] = {
                    'id': rest.id,
                    'name': rest.name,
                    'cuisine': rest.cuisine,
                    'cuisines': rest.cuisines,
                    'address': rest.address,
                    'lat': float(rest.lat),
                    'lng': float(rest.lng),
                    'is_open': rest.is_open,
                    'is_accepting_orders': rest.is_accepting_orders,
                    'approval_status': rest.approval_status,
                }
        elif u_role in ['RIDER', 'DELIVERY']:
            rp = getattr(u, 'rider_profile', None)
            data['rider'] = {
                'vehicle_type': rp.vehicle_type if rp else 'Bike',
                'vehicle_number': rp.vehicle_number if rp else '',
                'approval_status': rp.approval_status if rp else 'APPROVED',
                'is_online': prof.is_online if prof else False,
                'lat': float(prof.current_lat) if prof and prof.current_lat else None,
                'lng': float(prof.current_lng) if prof and prof.current_lng else None,
            }

        return Response(data)

    def patch(self, request, pk):
        try:
            u = User.objects.select_related('profile', 'rider_profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        data = request.data
        prof = u.profile

        # Optimistic concurrency check (TC763)
        client_version = data.get('version')
        if client_version is not None and int(client_version) < prof.version:
            return Response({
                'detail': 'Conflict: User data has been modified by another administrator.',
                'code': 'STALE_DATA',
                'server_version': prof.version
            }, status=status.HTTP_409_CONFLICT)

        old_val = {'full_name': prof.full_name, 'phone': prof.phone, 'email': u.email, 'role': prof.role}

        # Role change guard (TC750): only between non-admin roles, never last superadmin
        if 'role' in data and data['role'].upper() != prof.role:
            target_role = data['role'].upper()
            if prof.role == 'SUPER_ADMIN' or target_role == 'SUPER_ADMIN':
                active_sa = User.objects.filter(profile__role='SUPER_ADMIN', is_active=True).count()
                if prof.role == 'SUPER_ADMIN' and active_sa <= 1:
                    return Response({'detail': 'The last active super admin cannot be demoted or role-changed.'}, status=status.HTTP_400_BAD_REQUEST)
                return Response({'detail': 'Role changes are only permitted between non-admin roles (Customer, Rider, Restaurant Owner).'}, status=status.HTTP_400_BAD_REQUEST)
            prof.role = target_role

        # Check identifier conflicts before updating
        new_username = data.get('username') if 'username' in data and data['username'].strip().lower() != u.username.lower() else None
        new_email = data.get('email') if 'email' in data and data['email'].strip().lower() != u.email.lower() else None
        new_phone = data.get('phone') if 'phone' in data and data['phone'].strip() != prof.phone else None
        new_veh = data.get('vehicle_number') if 'vehicle_number' in data and hasattr(u, 'rider_profile') and data['vehicle_number'].strip() != u.rider_profile.vehicle_number else None
        new_fssai = data.get('fssai_number') if 'fssai_number' in data and data['fssai_number'].strip() != prof.fssai_number else None
        new_rname = data.get('restaurant_name') if 'restaurant_name' in data and u.owned_restaurants.exists() and data['restaurant_name'].strip() != u.owned_restaurants.first().name else None

        if any([new_username, new_email, new_phone, new_veh, new_fssai, new_rname]):
            from food.identifier_service import check_identifier_conflicts
            has_conflicts, conflict_data = check_identifier_conflicts(
                username=new_username,
                email=new_email,
                phone=new_phone,
                vehicle_number=new_veh,
                fssai_number=new_fssai,
                restaurant_name=new_rname,
                exclude_user_id=u.id,
                is_admin=True,
                request=request
            )
            if has_conflicts:
                return Response(conflict_data, status=status.HTTP_400_BAD_REQUEST)

        if 'username' in data and new_username:
            u.username = new_username

        if 'full_name' in data or 'name' in data:
            name = data.get('full_name') or data.get('name')
            prof.full_name = name
            u.first_name = name[:30]

        if 'phone' in data:
            from food.identifier_service import normalize_phone_number
            prof.phone = normalize_phone_number(data['phone'])

        if 'email' in data:
            u.email = str(data['email']).strip().lower()

        # Increment version on update
        prof.version += 1

        from food.identifier_service import format_integrity_error_response, normalize_vehicle_number
        try:
            u.save()
            prof.save()

            # Update role-specific fields
            if prof.role == 'RESTAURANT_OWNER':
                rest = Restaurant.objects.filter(owner=u).first()
                if rest:
                    if 'restaurant_name' in data:
                        rest.name = data['restaurant_name']
                    if 'cuisines' in data:
                        rest.cuisines = data['cuisines']
                    rest.save()

            elif prof.role in ['RIDER', 'DELIVERY']:
                if hasattr(u, 'rider_profile'):
                    if 'vehicle_type' in data:
                        u.rider_profile.vehicle_type = data['vehicle_type']
                    if 'vehicle_number' in data:
                        u.rider_profile.vehicle_number = normalize_vehicle_number(data['vehicle_number'])
                    u.rider_profile.save()
        except IntegrityError as e:
            return format_integrity_error_response(e, is_admin=True)

        new_val = {'full_name': prof.full_name, 'phone': prof.phone, 'email': u.email, 'role': prof.role}
        log_admin_action(request, 'USER_UPDATE', 'User', u.id, old_val, new_val, data.get('reason', 'User edited by admin'))
        return self.get(request, pk)

    def delete(self, request, pk):
        """Soft delete user with reason (TC755, TC757, TC758)."""
        reason, err = require_reason(request)
        if err:
            return err

        try:
            u = User.objects.select_related('profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        if u.id == request.user.id:
            return Response({'detail': 'You cannot delete your own account.'}, status=status.HTTP_400_BAD_REQUEST)

        if hasattr(u, 'profile') and u.profile.role == 'SUPER_ADMIN':
            active_sa_count = User.objects.filter(profile__role='SUPER_ADMIN', is_active=True, profile__is_deleted=False).count()
            if active_sa_count <= 1:
                return Response({'detail': 'The last active super admin cannot be deleted or deactivated.'}, status=status.HTTP_400_BAD_REQUEST)

        prof = u.profile
        prof.is_deleted = True
        prof.deleted_at = timezone.now()
        prof.deleted_by = request.user
        prof.save()

        u.is_active = False
        u.save()

        log_admin_action(request, 'USER_SOFT_DELETE', 'User', u.id, {'is_deleted': False}, {'is_deleted': True}, reason)

        from food.identifier_service import get_identifier_retention_days, user_has_history, anonymize_user
        retention_days = get_identifier_retention_days()
        if retention_days <= 0:
            if not user_has_history(u):
                username_cached = u.username
                u.delete()
                log_admin_action(request, 'USER_HARD_DELETE', 'User', pk, {}, {}, reason)
                return Response({'detail': f'User {username_cached} permanently deleted and identifiers released.', 'is_deleted': True})
            else:
                anonymize_user(u, reason=f'Released immediately upon delete (retention=0): {reason}', actor=request.user)
                return Response({'detail': f'User {u.username} deleted and identifiers released.', 'is_deleted': True})

        return Response({'detail': f'User {u.username} has been soft-deleted and moved to Trash.', 'is_deleted': True})


class SuperAdminUserResetPasswordView(APIView):
    """
    POST /api/superadmin/users/<pk>/reset-password/
    Admin sets new password or generates temporary password. Old stops working, must_change_password set.
    """
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        try:
            u = User.objects.select_related('profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        gen_temp = request.data.get('generate_password', False)
        new_password = request.data.get('new_password') or request.data.get('password')

        if gen_temp or not new_password:
            temp_pw = generate_secure_password()
            new_password = temp_pw
        else:
            try:
                validate_password_strength(new_password)
                temp_pw = None
            except Exception as e:
                pw_err = str(e.message if hasattr(e, 'message') else e)
                return Response({'password': [pw_err]}, status=status.HTTP_400_BAD_REQUEST)

        u.set_password(new_password)
        u.save()

        prof = u.profile
        prof.must_change_password = True
        prof.save()

        log_admin_action(request, 'USER_RESET_PASSWORD', 'User', u.id, {}, {'password_reset': True}, request.data.get('reason', 'Password reset by admin'))

        if u.email:
            send_email_async(
                to_email=u.email,
                template_name='reset_password',
                subject='Password Reset Notification - FoodZo',
                context={'user': u, 'temp_password': temp_pw or 'Updated by administrator'},
                user=u
            )

        resp = {'detail': f'Password for user {u.username} has been reset successfully.'}
        if temp_pw:
            resp['temp_password'] = temp_pw
        return Response(resp)


class SuperAdminUserDeactivateView(APIView):
    """
    POST /api/superadmin/users/<pk>/deactivate/
    Deactivates user. Requires reason.
    """
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err:
            return err

        try:
            u = User.objects.select_related('profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        if u.id == request.user.id or (hasattr(u, 'profile') and u.profile.role == 'SUPER_ADMIN' and User.objects.filter(profile__role='SUPER_ADMIN', is_active=True).count() <= 1):
            return Response({'detail': 'You cannot deactivate your own account. The last active super admin cannot be deactivated or deleted.'}, status=status.HTTP_400_BAD_REQUEST)

        u.is_active = False
        u.save()

        log_admin_action(request, 'USER_DEACTIVATE', 'User', u.id, {'is_active': True}, {'is_active': False}, reason)

        if u.email:
            send_email_async(
                to_email=u.email,
                template_name='base_email',
                subject='Account Deactivation Notice - FoodZo',
                context={'user': u, 'title': 'Account Deactivated', 'message': f'Your account was deactivated: {reason}'},
                user=u
            )

        return Response({'detail': f'User {u.username} deactivated successfully.'})


class SuperAdminUserReactivateView(APIView):
    """
    POST /api/superadmin/users/<pk>/reactivate/
    Reactivates user. Requires reason.
    """
    permission_classes = [IsSuperAdmin]
    throttle_classes = [SuperAdminWriteThrottle]

    def post(self, request, pk):
        reason, err = require_reason(request)
        if err:
            return err

        try:
            u = User.objects.select_related('profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        u.is_active = True
        u.save()

        log_admin_action(request, 'USER_REACTIVATE', 'User', u.id, {'is_active': False}, {'is_active': True}, reason)

        if u.email:
            send_email_async(
                to_email=u.email,
                template_name='base_email',
                subject='Account Reactivation Notice - FoodZo',
                context={'user': u, 'title': 'Account Reactivated', 'message': f'Your account has been reactivated: {reason}'},
                user=u
            )

        return Response({'detail': f'User {u.username} reactivated successfully.'})


class SuperAdminUserToggleActiveView(APIView):
    """
    POST/PATCH /api/superadmin/users/<pk>/toggle-active/
    Toggles is_active on user and logs admin action.
    """
    permission_classes = [IsSuperAdmin]

    def post(self, request, pk):
        try:
            u = User.objects.select_related('profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        before = {'is_active': u.is_active}
        u.is_active = not u.is_active
        u.save()

        action = 'USER_REACTIVATE' if u.is_active else 'USER_DEACTIVATE'
        log_admin_action(request, action, 'User', u.id, before, {'is_active': u.is_active}, 'Toggled active state')
        return Response({'detail': f'User {u.username} active status set to {u.is_active}.', 'is_active': u.is_active})

    patch = post


class SuperAdminUserForceLogoutView(APIView):
    """
    POST /api/superadmin/users/<pk>/force-logout/
    Invalidates all existing tokens for the user.
    """
    permission_classes = [IsSuperAdmin]

    def post(self, request, pk):
        try:
            u = User.objects.select_related('profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        prof = u.profile
        prof.force_logged_out_at = timezone.now()
        prof.save()

        # Invalidate outstanding tokens if blacklist is installed
        try:
            from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken
            tokens = OutstandingToken.objects.filter(user=u)
            for t in tokens:
                BlacklistedToken.objects.get_or_create(token=t)
        except Exception:
            pass

        log_admin_action(request, 'USER_FORCE_LOGOUT', 'User', u.id, {}, {'forced_logout': True}, request.data.get('reason', 'Force logout by admin'))
        return Response({'detail': f'User {u.username} tokens have been invalidated successfully.'})


class SuperAdminUserRestoreView(APIView):
    """
    POST /api/superadmin/users/<pk>/restore/
    Restores soft-deleted user from Trash. Blocks if identifiers conflict with an active account.
    """
    permission_classes = [IsSuperAdmin]

    def post(self, request, pk):
        reason = request.data.get('reason', 'Restored from trash by admin').strip()
        try:
            u = User.objects.select_related('profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        prof = u.profile
        if not prof.is_deleted:
            return Response({'detail': 'User is already active.'}, status=status.HTTP_400_BAD_REQUEST)

        target_username = request.data.get('username', '').strip() or u.username
        target_email = request.data.get('email', '').strip().lower() or u.email

        # Check for conflicts with currently active users
        active_conflict = User.objects.filter(
            Q(username__iexact=target_username) | Q(email__iexact=target_email)
        ).exclude(pk=u.pk).filter(profile__is_deleted=False).first()

        if not active_conflict and prof.phone:
            active_prof = UserProfile.objects.filter(phone=prof.phone, is_deleted=False).exclude(user=u).first()
            if active_prof:
                active_conflict = active_prof.user

        if active_conflict:
            return Response({
                'code': 'duplicate',
                'detail': f'Cannot restore user {target_username}: Identifiers conflict with active user {active_conflict.username}.',
                'conflict_user_id': active_conflict.id
            }, status=status.HTTP_400_BAD_REQUEST)

        before = {'is_deleted': True, 'is_active': False}
        prof.is_deleted = False
        prof.deleted_at = None
        prof.deleted_by = None
        prof.save()

        u.username = target_username
        u.email = target_email
        u.is_active = True
        u.save()

        # Restore owned restaurant if owner
        if prof.role == 'RESTAURANT_OWNER':
            for rest in u.owned_restaurants.all():
                rest.is_deleted = False
                rest.deleted_at = None
                rest.save()

        log_admin_action(request, 'USER_RESTORE', 'User', u.id, before, {'is_deleted': False, 'is_active': True}, reason)
        return Response({'detail': f'User {u.username} has been restored successfully.'})


class SuperAdminUserReleaseIdentifiersView(APIView):
    """
    POST /api/superadmin/users/<pk>/release-identifiers/
    Release identifiers now: needs reason, is audited.
    If user has NO history -> hard deletes.
    If user has history -> anonymizes user (username deleted_<id>, email deleted+<id>@invalid.local, phone null)
    so identifiers become free while old orders, earnings and audit rows stay intact.
    """
    permission_classes = [IsSuperAdmin]

    def post(self, request, pk):
        reason = request.data.get('reason', '').strip()
        if not reason:
            return Response({'detail': 'A reason is required to release identifiers.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            u = User.objects.select_related('profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        from food.identifier_service import user_has_history, anonymize_user
        if not user_has_history(u):
            # No history: permanent hard delete
            uname = u.username
            u_id = u.id
            u.delete()
            AuditLog.objects.create(
                actor=request.user,
                action='USER_HARD_DELETE',
                target_type='User',
                target_id=str(u_id),
                before={'username': uname},
                after={'deleted': True},
                reason=reason
            )
            return Response({
                'detail': f'User {uname} permanently deleted and identifiers released.',
                'action': 'HARD_DELETED'
            })
        else:
            # Has history: anonymize
            anonymize_user(u, reason=reason, actor=request.user)
            return Response({
                'detail': f'User {u.id} anonymized and identifiers released.',
                'action': 'ANONYMIZED'
            })


class SuperAdminUserAvailabilityView(APIView):
    """
    GET /api/superadmin/users/availability/?field=...&value=...
    Admin availability check returning user_id, active/deleted reason, and full collision details.
    """
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        field = request.query_params.get('field') or request.query_params.get('type')
        value = request.query_params.get('value', '').strip()
        if not field or not value:
            return Response({'available': False, 'reason': 'Field and value are required.'}, status=status.HTTP_400_BAD_REQUEST)

        from food.identifier_service import check_identifier_conflicts
        kwargs = {field: value, 'is_admin': True, 'request': request}
        has_conflicts, conflict_data = check_identifier_conflicts(**kwargs)
        if has_conflicts:
            det = conflict_data['details'].get(field, {})
            msg = conflict_data['errors'].get(field, ['Identifier unavailable'])[0]
            return Response({
                'available': False,
                'status': 'DELETED' if det.get('is_deleted') else 'ACTIVE',
                'reason': msg,
                'user_id': det.get('user_id'),
                'details': det,
                'message': msg
            })
        return Response({'available': True, 'status': 'AVAILABLE', 'reason': 'available'})


class SuperAdminUserHardDeleteView(APIView):
    """
    DELETE /api/superadmin/users/<pk>/hard-delete/
    Hard delete allowed ONLY for users in trash and with 0 orders/earnings/financial/audit history.
    """
    permission_classes = [IsSuperAdmin]

    def delete(self, request, pk):
        reason, err = require_reason(request)
        if err:
            return err

        try:
            u = User.objects.select_related('profile').get(pk=pk)
        except User.DoesNotExist:
            return Response({'detail': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)

        if not u.profile.is_deleted:
            return Response({'detail': 'User must be moved to Trash before permanent deletion.'}, status=status.HTTP_400_BAD_REQUEST)

        # Check for financial or operational records
        from food.identifier_service import user_has_history
        if user_has_history(u):
            return Response({
                'detail': 'Hard delete blocked: User has associated orders, earnings, wallet transactions, or history. Release identifiers (anonymize) instead.',
                'blocked': True
            }, status=status.HTTP_400_BAD_REQUEST)

        username = u.username
        u.delete()
        log_admin_action(request, 'USER_HARD_DELETE', 'User', pk, {}, {}, reason)
        return Response({'detail': f'User {username} permanently deleted.'})

    post = delete


class SuperAdminUserTrashListView(APIView):
    """
    GET /api/superadmin/users/trash/
    Lists all soft-deleted users in trash.
    """
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        qs = User.objects.filter(profile__is_deleted=True).select_related('profile', 'profile__deleted_by').order_by('-profile__deleted_at')
        results = [
            {
                'id': u.id,
                'username': u.username,
                'email': u.email,
                'role': u.profile.role,
                'full_name': u.profile.full_name,
                'deleted_at': u.profile.deleted_at,
                'deleted_by': u.profile.deleted_by.username if u.profile.deleted_by else 'system'
            }
            for u in qs
        ]
        return Response(results)


class SuperAdminUserBulkActionView(APIView):
    """
    POST /api/superadmin/users/bulk/
    Bulk actions: deactivate, reactivate, delete, restore, export
    """
    permission_classes = [IsSuperAdmin]

    def post(self, request):
        ids = request.data.get('ids', [])
        action = request.data.get('action')
        reason = request.data.get('reason', f'Bulk {action} by admin')

        if not ids or not isinstance(ids, list):
            return Response({'detail': 'List of user IDs is required.'}, status=status.HTTP_400_BAD_REQUEST)

        valid_actions = ['deactivate', 'reactivate', 'delete', 'restore', 'export']
        if action not in valid_actions:
            return Response({'detail': f'Invalid action. Choose from {", ".join(valid_actions)}.'}, status=status.HTTP_400_BAD_REQUEST)

        target_users = User.objects.filter(id__in=ids).select_related('profile')
        processed = []
        skipped = []

        for u in target_users:
            # Self protection
            if u.id == request.user.id:
                skipped.append({'id': u.id, 'reason': 'Cannot perform action on your own account'})
                continue

            # Last superadmin protection
            if u.profile.role == 'SUPER_ADMIN':
                active_sa = User.objects.filter(profile__role='SUPER_ADMIN', is_active=True, profile__is_deleted=False).count()
                if active_sa <= 1 and action in ['deactivate', 'delete']:
                    skipped.append({'id': u.id, 'reason': 'Cannot deactivate or delete the last super admin'})
                    continue

            if action == 'deactivate':
                u.is_active = False
                u.save()
                log_admin_action(request, 'USER_DEACTIVATE', 'User', u.id, {}, {'is_active': False}, reason)
                processed.append(u.id)

            elif action == 'reactivate':
                u.is_active = True
                u.save()
                log_admin_action(request, 'USER_REACTIVATE', 'User', u.id, {}, {'is_active': True}, reason)
                processed.append(u.id)

            elif action == 'delete':
                u.profile.is_deleted = True
                u.profile.deleted_at = timezone.now()
                u.profile.deleted_by = request.user
                u.profile.save()
                u.is_active = False
                u.save()
                log_admin_action(request, 'USER_SOFT_DELETE', 'User', u.id, {}, {'is_deleted': True}, reason)
                processed.append(u.id)

            elif action == 'restore':
                u.profile.is_deleted = False
                u.profile.deleted_at = None
                u.profile.deleted_by = None
                u.profile.save()
                u.is_active = True
                u.save()
                log_admin_action(request, 'USER_RESTORE', 'User', u.id, {}, {'is_deleted': False}, reason)
                processed.append(u.id)

        return Response({
            'detail': f'Bulk {action} completed.',
            'action': action,
            'processed_count': len(processed),
            'processed_ids': processed,
            'skipped_count': len(skipped),
            'skipped': skipped
        })


class SuperAdminUserImportCsvView(APIView):
    """
    POST /api/superadmin/users/import-csv/
    Imports users from CSV with dry-run mode, row-by-row error report, and transactional commit.
    """
    permission_classes = [IsSuperAdmin]

    def post(self, request):
        dry_run = request.data.get('dry_run', True)
        if isinstance(dry_run, str):
            dry_run = dry_run.lower() in ('true', '1')

        csv_file = request.FILES.get('file')
        csv_text = request.data.get('csv_text')

        if csv_file:
            decoded = csv_file.read().decode('utf-8-sig', errors='ignore')
        elif csv_text:
            decoded = csv_text
        else:
            return Response({'detail': 'Please provide a CSV file or csv_text.'}, status=status.HTTP_400_BAD_REQUEST)

        reader = csv.DictReader(io.StringIO(decoded))
        errors = []
        valid_rows = []
        seen_usernames = {}
        seen_emails = {}
        seen_phones = {}

        from food.identifier_service import check_identifier_conflicts, normalize_phone_number

        for row_idx, row in enumerate(reader, start=1):
            username = str(row.get('username', '')).strip()
            role = str(row.get('role', 'CUSTOMER')).strip().upper()
            email = str(row.get('email', '')).strip().lower()
            full_name = str(row.get('full_name', row.get('name', username))).strip()
            phone = str(row.get('phone', '')).strip()
            password = str(row.get('password', ''))

            row_errs = []

            # Check required fields
            if not username:
                row_errs.append('Username is required.')
            else:
                u_lower = username.lower()
                if u_lower in seen_usernames:
                    row_errs.append(f'Duplicate username "{username}" within CSV file (row {seen_usernames[u_lower]}).')
                else:
                    seen_usernames[u_lower] = row_idx

            if not email:
                row_errs.append('Email is required.')
            else:
                e_lower = email.lower()
                if e_lower in seen_emails:
                    row_errs.append(f'Duplicate email "{email}" within CSV file (row {seen_emails[e_lower]}).')
                else:
                    seen_emails[e_lower] = row_idx

            clean_phone = ''
            if phone:
                clean_phone = normalize_phone_number(phone)
                p_key = clean_phone or phone
                if p_key in seen_phones:
                    row_errs.append(f'Duplicate phone "{phone}" within CSV file (row {seen_phones[p_key]}).')
                else:
                    seen_phones[p_key] = row_idx

            if role not in ['CUSTOMER', 'RIDER', 'RESTAURANT_OWNER', 'SUPER_ADMIN']:
                row_errs.append(f'Invalid role "{role}".')

            # Multi-field identifier conflict check across active and deleted rows
            if username and email:
                has_conflicts, conflict_data = check_identifier_conflicts(
                    username=username,
                    email=email,
                    phone=clean_phone or phone,
                    is_admin=True,
                    request=request
                )
                if has_conflicts:
                    for f_name, msgs in conflict_data['errors'].items():
                        for m in msgs:
                            row_errs.append(m)

            if password:
                try:
                    validate_password_strength(password)
                except Exception as e:
                    row_errs.append(str(e.message if hasattr(e, 'message') else e))
            else:
                password = generate_secure_password()

            if row_errs:
                errors.append({'row': row_idx, 'username': username, 'errors': row_errs})
            else:
                valid_rows.append({
                    'username': username,
                    'role': role,
                    'email': email,
                    'full_name': full_name,
                    'phone': clean_phone or phone,
                    'password': password
                })

        if errors or dry_run:
            return Response({
                'dry_run': dry_run,
                'total_rows': row_idx if 'row_idx' in locals() else 0,
                'valid_count': len(valid_rows),
                'error_count': len(errors),
                'errors': errors,
                'status': 'SUCCESS' if not errors else 'VALIDATION_FAILED'
            }, status=status.HTTP_200_OK if not errors else status.HTTP_400_BAD_REQUEST)

        # Commit transactionally
        with transaction.atomic():
            created_users = []
            for item in valid_rows:
                u = User.objects.create_user(
                    username=item['username'],
                    email=item['email'],
                    password=item['password'],
                    first_name=item['full_name'][:30]
                )
                prof, _ = UserProfile.objects.get_or_create(user=u)
                prof.role = item['role']
                prof.full_name = item['full_name']
                prof.phone = item['phone']
                prof.is_email_verified = True
                prof.save()
                Wallet.objects.get_or_create(user=u)
                created_users.append(u.username)

            log_admin_action(request, 'CSV_USER_IMPORT', 'User', 0, {}, {'count': len(created_users)}, f'Imported {len(created_users)} users')

        return Response({
            'detail': f'Successfully imported {len(created_users)} users.',
            'imported_count': len(created_users),
            'usernames': created_users
        }, status=status.HTTP_201_CREATED)


class SuperAdminUserExportView(APIView):
    """
    GET /api/superadmin/users/export/
    Exports active and trash users to CSV.
    """
    permission_classes = [IsSuperAdmin]

    def get(self, request):
        import csv
        from django.http import HttpResponse
        qs = User.objects.all().select_related('profile').order_by('-date_joined')
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="users_export.csv"'

        writer = csv.writer(response)
        writer.writerow(['ID', 'Username', 'Email', 'Role', 'Date Joined', 'Active'])
        for u in qs[:2000]:
            role = u.profile.role if hasattr(u, 'profile') else 'CUSTOMER'
            writer.writerow([u.id, u.username, u.email, role, u.date_joined.strftime('%Y-%m-%d %H:%M:%S'), u.is_active])
        return response
