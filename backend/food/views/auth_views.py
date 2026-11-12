import re
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from ..email_service import send_email_async
from ..models import Restaurant, UserProfile, Wallet
from ..otp_utils import generate_and_set_email_otp, verify_email_otp
from ..serializers import RegisterSerializer
from ..throttling import AdminLoginThrottle
from ..validators import (
    is_email_disposable,
    is_username_reserved,
    validate_password_strength,
    validate_username_pattern,
)


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        data = request.data.copy()
        role = data.get('role', 'CUSTOMER')

        # Admin roles can NEVER be chosen at public registration (TC317, TC451)
        if role in ['ADMIN', 'SUPER_ADMIN']:
            return Response(
                {'role': 'Super admin and admin roles cannot be chosen at public registration.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate early for RESTAURANT_OWNER required fields
        if role == 'RESTAURANT_OWNER':
            required = ['restaurant_name', 'restaurant_address']
            for field in required:
                if not data.get(field):
                    return Response(
                        {field: 'This field is required for restaurant owners.'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

        # Early check for identifier conflicts (active and soft-deleted rows under retention)
        from ..identifier_service import check_identifier_conflicts, format_integrity_error_response
        has_conflicts, conflict_data = check_identifier_conflicts(
            username=data.get('username'),
            email=data.get('email'),
            phone=data.get('phone'),
            vehicle_number=data.get('vehicle_number') if role in ['RIDER', 'DELIVERY'] else None,
            fssai_number=data.get('fssai_number') if role == 'RESTAURANT_OWNER' else None,
            restaurant_name=data.get('restaurant_name') if role == 'RESTAURANT_OWNER' else None,
            is_admin=False,
            request=request
        )
        if has_conflicts:
            return Response(conflict_data, status=status.HTTP_400_BAD_REQUEST)

        serializer = RegisterSerializer(data=data)
        if serializer.is_valid():
            try:
                user = serializer.save()
            except IntegrityError as e:
                return format_integrity_error_response(e, is_admin=False)

            Wallet.objects.get_or_create(user=user)

            # Generate 6-digit email OTP and send async verification email
            plain_otp = generate_and_set_email_otp(user.profile)
            send_email_async(
                to_email=user.email,
                template_name='verify_email',
                subject='Verify Your Email Address - FoodZo',
                context={'user': user, 'otp': plain_otp},
                user=user,
                is_security=True,
            )

            refresh = RefreshToken.for_user(user)
            request_role = data.get('role', user.profile.role)
            resp_payload = {
                'message': 'Registration successful. Please verify your email with the OTP sent to your email address.',
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'username': user.username,
                'email': user.email,
                'role': request_role,
                'is_email_verified': False,
            }
            if getattr(settings, 'DEBUG', False):
                resp_payload['dev_otp'] = plain_otp
            return Response(resp_payload, status=status.HTTP_201_CREATED)

        err_keys = set(serializer.errors.keys())
        if err_keys.intersection({'username', 'email', 'phone', 'vehicle_number', 'fssai_number', 'restaurant_name'}):
            resp_errors = {k: list(v) if isinstance(v, (list, tuple)) else [str(v)] for k, v in serializer.errors.items()}
            return Response({'code': 'duplicate', 'errors': resp_errors, 'details': {}}, status=status.HTTP_400_BAD_REQUEST)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email', '').strip().lower()
        otp = str(request.data.get('otp', '')).strip()

        if not email or not otp:
            return Response({'detail': 'Email and 6-digit OTP are required.'}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(email__iexact=email).first()
        if not user or not hasattr(user, 'profile'):
            return Response({'detail': 'No account found with this email address.'}, status=status.HTTP_404_NOT_FOUND)

        success, message, code = verify_email_otp(user.profile, otp)
        if not success:
            return Response({'detail': message}, status=code)

        # Issue tokens upon successful email verification
        refresh = RefreshToken.for_user(user)
        return Response({
            'detail': 'Email verified successfully!',
            'is_email_verified': True,
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'username': user.username,
            'role': user.profile.role,
        }, status=status.HTTP_200_OK)


class ResendOtpView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email', '').strip().lower()
        if not email:
            return Response({'detail': 'Email is required.'}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(email__iexact=email).first()
        if not user or not hasattr(user, 'profile'):
            # Generic message to avoid email enumeration
            return Response({'detail': 'If this email is registered, a new OTP has been sent.'}, status=status.HTTP_200_OK)

        profile = user.profile
        now = timezone.now()

        # Enforce 60-second cooldown
        if profile.email_otp_last_sent_at and (now - profile.email_otp_last_sent_at).total_seconds() < 60:
            remaining_sec = int(60 - (now - profile.email_otp_last_sent_at).total_seconds())
            return Response(
                {'detail': f'Please wait {remaining_sec} seconds before requesting a new OTP.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )

        # Generate and dispatch new OTP
        plain_otp = generate_and_set_email_otp(profile)
        send_email_async(
            to_email=user.email,
            template_name='verify_email',
            subject='Your New Verification OTP - FoodZo',
            context={'user': user, 'otp': plain_otp},
            user=user,
            is_security=True,
        )

        resp_data = {'detail': 'A new verification OTP has been sent to your email.'}
        if getattr(settings, 'DEBUG', False):
            resp_data['dev_otp'] = plain_otp
        return Response(resp_data, status=status.HTTP_200_OK)


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email', '').strip().lower()
        if not email:
            return Response({'detail': 'Email is required.'}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(email__iexact=email).first()
        if user and hasattr(user, 'profile'):
            plain_otp = generate_and_set_email_otp(user.profile)
            send_email_async(
                to_email=user.email,
                template_name='reset_password',
                subject='Password Reset OTP - FoodZo',
                context={'user': user, 'otp': plain_otp},
                user=user,
                is_security=True,
            )

        # Always return generic message to prevent account enumeration
        return Response({
            'detail': 'If an account exists with this email, a password reset OTP has been sent.'
        }, status=status.HTTP_200_OK)


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email', '').strip().lower()
        otp = str(request.data.get('otp', '')).strip()
        new_password = request.data.get('new_password', '')
        confirm_password = request.data.get('confirm_password', '')

        if not email or not otp or not new_password:
            return Response(
                {'detail': 'Email, OTP, and new password are required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if confirm_password and new_password != confirm_password:
            return Response({'detail': 'Passwords do not match.'}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.filter(email__iexact=email).first()
        if not user or not hasattr(user, 'profile'):
            return Response({'detail': 'Invalid request.'}, status=status.HTTP_400_BAD_REQUEST)

        # Verify OTP
        success, message, code = verify_email_otp(user.profile, otp)
        if not success:
            return Response({'detail': message}, status=code)

        # Validate password strength
        try:
            validate_password_strength(new_password, user_context={
                'username': user.username,
                'email': user.email,
                'full_name': user.profile.full_name,
            })
        except Exception as e:
            msg = e.message if hasattr(e, 'message') else str(e)
            return Response({'detail': msg}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(new_password)
        user.save()

        return Response({
            'detail': 'Password has been reset successfully. Please log in with your new password.'
        }, status=status.HTTP_200_OK)


class CheckAvailabilityView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        check_type = (request.query_params.get('type') or request.query_params.get('field') or '').strip().lower()
        value = request.query_params.get('value', '').strip()

        if not check_type or not value:
            return Response({'available': False, 'reason': 'Type and value are required.'}, status=status.HTTP_400_BAD_REQUEST)

        from ..identifier_service import check_identifier_conflicts

        if check_type == 'username':
            try:
                clean = validate_username_pattern(value)
            except Exception as e:
                return Response({'available': False, 'reason': str(e.message if hasattr(e, 'message') else e)})

            if is_username_reserved(clean):
                return Response({'available': False, 'reason': 'This username is reserved by the platform.'})

            has_conflicts, conflict_data = check_identifier_conflicts(username=clean, is_admin=False, request=request)
            if has_conflicts and 'username' in conflict_data['errors']:
                return Response({'available': False, 'reason': conflict_data['errors']['username'][0]})

            return Response({'available': True, 'reason': 'Username is available.'})

        elif check_type == 'email':
            email = value.lower()
            if not re.match(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$', email):
                return Response({'available': False, 'reason': 'Invalid email address format.'})

            if is_email_disposable(email):
                return Response({'available': False, 'reason': 'Disposable email domains are not allowed.'})

            has_conflicts, conflict_data = check_identifier_conflicts(email=email, is_admin=False, request=request)
            if has_conflicts and 'email' in conflict_data['errors']:
                return Response({'available': False, 'reason': conflict_data['errors']['email'][0]})

            return Response({'available': True, 'reason': 'Email is available.'})

        elif check_type in ['phone', 'mobile']:
            has_conflicts, conflict_data = check_identifier_conflicts(phone=value, is_admin=False, request=request)
            if has_conflicts and 'phone' in conflict_data['errors']:
                return Response({'available': False, 'reason': conflict_data['errors']['phone'][0]})

            return Response({'available': True, 'reason': 'Phone number is available.'})

        return Response({'available': False, 'reason': f'Unsupported check type: {check_type}'}, status=status.HTTP_400_BAD_REQUEST)


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AdminLoginThrottle]

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        user = authenticate(username=username, password=password)
        if not user:
            return Response({'detail': 'Invalid credentials.'}, status=status.HTTP_401_UNAUTHORIZED)

        # Check email verification for registered users
        profile = getattr(user, 'profile', None)
        if profile and not profile.is_email_verified and profile.role != 'SUPER_ADMIN':
            resp = {
                'detail': 'Email not verified. Please verify your email before logging in.',
                'email': user.email,
                'code': 'EMAIL_NOT_VERIFIED',
            }
            if getattr(settings, 'DEBUG', False):
                plain_otp = generate_and_set_email_otp(profile)
                send_email_async(
                    to_email=user.email,
                    template_name='verify_email',
                    subject='Verify Your Email Address - FoodZo',
                    context={'user': user, 'otp': plain_otp},
                    user=user,
                    is_security=True,
                )
                resp['dev_otp'] = plain_otp
            return Response(resp, status=status.HTTP_403_FORBIDDEN)

        refresh = RefreshToken.for_user(user)
        role = profile.role if profile else 'CUSTOMER'

        # Super Admin session: 8 hours JWT lifetime (TC318)
        if role == 'SUPER_ADMIN':
            refresh.set_exp(lifetime=timedelta(hours=8))
            refresh.access_token.set_exp(lifetime=timedelta(hours=8))

        # For owner, include approval status
        extra = {}
        if role == 'RESTAURANT_OWNER':
            try:
                r = Restaurant.objects.get(owner=user)
                extra['restaurant_approved'] = r.is_approved
                extra['restaurant_id'] = r.id
            except Restaurant.DoesNotExist:
                extra['restaurant_approved'] = False

        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'username': user.username,
            'role': role,
            'user': {
                'id': user.id,
                'username': user.username,
                'role': role,
            },
            **extra,
        })


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        u = request.user
        role = u.profile.role if hasattr(u, 'profile') else 'CUSTOMER'
        data = {
            'username': u.username,
            'email': u.email,
            'role': role,
            'is_email_verified': getattr(u.profile, 'is_email_verified', True)
        }
        if role == 'RESTAURANT_OWNER':
            try:
                r = Restaurant.objects.get(owner=u)
                data['restaurant_approved'] = r.is_approved
                data['restaurant_id'] = r.id
            except Restaurant.DoesNotExist:
                data['restaurant_approved'] = False
        return Response(data)
